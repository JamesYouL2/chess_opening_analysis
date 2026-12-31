"""Where are games won and lost, and does Stockfish agree with the results?

    score --job 3       Stockfish's view of every position in a sample of games from one raw file
    openings            and after every move of the opening tests
    estimate            when results are decided, what mistakes cost, and how far both agree

Stockfish's scores are turned into winning chances with a model of real results, so that a pawn
counts for what it is worth to players of that rating at that point, with that much time left.
"""

import argparse
import json
import re
from collections.abc import Sequence
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import chess
import chess.engine
import numpy as np
import polars as pl
from sklearn.ensemble import HistGradientBoostingClassifier

from chess_opening_analysis import config
from chess_opening_analysis.db import connect
from chess_opening_analysis.nodes import NODES
from chess_opening_analysis.source import download, list_shards

MATE = 3000  # centipawns
BOARD = ["pawns", "ply", "white_to_move", "rating", "difference"]
CLOCK = ["white_left", "black_left", "white_seconds", "black_seconds"]
RISING = {"pawns": 1, "difference": 1, "white_left": 1, "black_left": -1} | {
    "white_seconds": 1,
    "black_seconds": -1,
}
_MOVE = re.compile(r"([^\s{}.]+)\s*\{([^}]*)\}")
_CLOCK = re.compile(r"%clk (\d+):(\d+):(\d+)")


def parse(movetext: str) -> tuple[list[str], list[int]]:
    """Moves, and the seconds that each left on the mover's clock. Empty without clocks."""
    moves, clocks = [], []
    for move, comment in _MOVE.findall(movetext):
        found = _CLOCK.search(comment)
        if not found:
            return [], []
        hours, minutes, seconds = map(int, found.groups())
        moves.append(move.rstrip("?!"))
        clocks.append(3600 * hours + 60 * minutes + seconds)
    return moves, clocks


def sample(raw: Path, games: int, memory: str) -> list[dict[str, Any]]:
    """Random rated blitz games between people, by the rules used for the openings."""
    with connect(memory) as con:
        rows = con.execute(
            """SELECT regexp_extract(Site, '([^/]+)$', 1), movetext, TimeControl, Termination,
                (WhiteElo + BlackElo) / 2.0, WhiteElo - BlackElo,
                CASE Result WHEN '1-0' THEN 1.0 WHEN '0-1' THEN 0.0 ELSE 0.5 END
            FROM read_parquet($raw)
            WHERE regexp_matches(Event, '^(Rated )?Blitz ')
                AND WhiteTitle IS DISTINCT FROM 'BOT' AND BlackTitle IS DISTINCT FROM 'BOT'
                AND Result IN ('1-0', '0-1', '1/2-1/2')
            ORDER BY md5(Site) LIMIT $games""",
            {"raw": str(raw), "games": games},
        ).fetchall()
    columns = ["game", "movetext", "time_control", "termination", "rating", "difference", "score"]
    return [dict(zip(columns, map(_plain, row), strict=True)) for row in rows]


def _plain(value: Any) -> Any:
    return value if value is None or isinstance(value, str) else float(value)


def score_game(engine: chess.engine.SimpleEngine, nodes: int, game: dict) -> list[dict]:
    """Stockfish's score for White, and both clocks, before the first and after every move."""
    moves, clocks = parse(game["movetext"])
    base = re.match(r"(\d+)\+", game["time_control"] or "")
    if len(moves) < 10 or not base:
        return []
    board, rows = chess.Board(), []
    left = [int(base[1]), int(base[1])]
    for ply in range(len(moves) + 1):
        if ply:
            try:
                board.push_san(moves[ply - 1])
            except ValueError:
                return []
            left[(ply - 1) % 2] = clocks[ply - 1]
        if board.is_game_over():
            break
        info = engine.analyse(board, chess.engine.Limit(nodes=nodes))
        rows.append(
            {
                "game": game["game"],
                "ply": ply,
                "pawns": info["score"].white().score(mate_score=MATE) / 100,  # pyright: ignore[reportOptionalOperand, reportTypedDictNotRequiredAccess]
                "white_seconds": left[0],
                "black_seconds": left[1],
                "pieces": len(board.piece_map()),
            }
        )
    keep = ("rating", "difference", "score", "termination")
    return [
        row | {key: game[key] for key in keep} | {"base": int(base[1]), "plies": len(moves)}
        for row in rows
    ]


def score_games(path: str, nodes: int, games: list[dict]) -> list[dict]:
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        return [row for game in games for row in score_game(engine, nodes, game)]


def opening_moves(settings: config.Critical) -> pl.DataFrame:
    """Every move of the opening tests, with its edge over the usual move for newcomers."""
    lines = pl.read_csv(Path(settings.lines) / "moves.csv").select(
        "position", "move", "usual", "edge", "error", "may", "may_error"
    )
    parts = []
    for file, edge, error in (
        ("moves.csv", "edge", "error"),
        ("confirm/moves.csv", "may", "may_error"),
    ):
        parts.append(
            pl.read_csv(Path(settings.lists) / file)
            .filter(list="new")
            .select(
                pl.col("node")
                .replace_strict({node: " ".join(prefix) for node, prefix in NODES.items()})
                .alias("position"),
                pl.col("choice").alias("move"),
                "usual",
                (100 * pl.col("edge")).alias(edge),
                (100 * (pl.col("high") - pl.col("low")) / 3.92).alias(error),
                "share",
            )
        )
    first = parts[0].filter(pl.col("share") >= settings.move_share).drop("share")
    first = first.join(parts[1].drop("usual", "share"), on=["position", "move"], how="left")
    return pl.concat([first, lines]).with_columns(
        plies=pl.col("position").str.split(" ").list.eval(pl.element().filter(pl.element() != ""))
        .list.len()
    )  # fmt: skip


def score_moves(path: str, nodes: int, moves: list[tuple[str, str]]) -> list[dict]:
    """Stockfish's score after each move, for the player who made it."""
    out = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for position, move in moves:
            board = chess.Board()
            for played in position.split():
                board.push_san(played)
            side = board.turn
            board.push_san(move)
            info = engine.analyse(board, chess.engine.Limit(nodes=nodes))
            value = info["score"].pov(side).score(mate_score=MATE)  # pyright: ignore[reportTypedDictNotRequiredAccess]
            out.append({"position": position, "move": move, "pawns": value / 100})  # pyright: ignore[reportOptionalOperand]
    return out


def with_features(positions: pl.DataFrame) -> pl.DataFrame:
    return positions.with_columns(
        white_to_move=(pl.col("ply") % 2 == 0).cast(pl.Float64),
        white_left=pl.col("white_seconds") / pl.col("base"),
        black_left=pl.col("black_seconds") / pl.col("base"),
        fold=pl.col("game").rank("dense") % 5,
    ).sort("game", "ply")


class Chances:
    """White's expected score in a position, learned from other games than the one asked about."""

    def __init__(self, positions: pl.DataFrame, columns: Sequence[str], seed: int) -> None:
        self.columns = list(columns)
        self.fold = positions["fold"].to_numpy()
        self.models = {}
        x, score = positions.select(self.columns).to_numpy(), positions["score"].to_numpy()
        for fold in np.unique(self.fold):
            fit = self.fold != fold
            # A draw counts as half a win and half a loss.
            model = HistGradientBoostingClassifier(
                max_iter=200, learning_rate=0.06, max_leaf_nodes=24, min_samples_leaf=400,
                monotonic_cst=[RISING.get(c, 0) for c in self.columns], random_state=seed,
            )  # fmt: skip
            self.models[fold] = model.fit(
                np.vstack([x[fit], x[fit]]),
                np.repeat([1, 0], fit.sum()),
                sample_weight=np.concatenate([score[fit], 1 - score[fit]]),
            )

    def of(self, positions: pl.DataFrame) -> np.ndarray:
        """For the rows that it was fitted to, whose features may have been changed."""
        x, out = positions.select(self.columns).to_numpy(), np.zeros(len(positions))
        for fold, model in self.models.items():
            here = self.fold == fold
            out[here] = model.predict_proba(x[here])[:, 1]
        return out


def decided(positions: pl.DataFrame, moves: Sequence[int]) -> pl.DataFrame:
    """Share of the variance of results known after each move. 1 once every game is over."""
    games = positions.group_by("game").agg(pl.col("score", "rating").first())
    rows = []
    for move in moves:
        here = positions.filter(pl.col("ply") == 2 * move).select("game", "board", "both")
        table = games.join(here, on="game", how="left")
        score = table["score"].to_numpy()
        row = {"move": move, "still_playing": 1 - table["board"].null_count() / len(table)}
        going = table["board"].is_not_null().to_numpy()
        for name in ("board", "both"):
            guess = table[name].fill_null(table["score"]).to_numpy()
            total = np.mean((score - score.mean()) ** 2)
            row[f"{name}_all"] = 1 - np.mean((score - guess) ** 2) / total
            left, own = score[going], guess[going]
            spread = np.sum((left - left.mean()) ** 2) if len(left) else 0
            row[f"{name}_playing"] = 1 - np.sum((left - own) ** 2) / spread if spread else None
        rows.append(row)
    return pl.DataFrame(rows)


def changes(positions: pl.DataFrame, chances: Chances) -> pl.DataFrame:
    """How each move changed the mover's expected score, in points, by board and by clock."""
    # The position before the move in full: also whose turn it was.
    moved = ["pawns", "ply", "white_to_move", "pieces"]
    before = positions.with_columns(
        pl.col(c).shift(1).over("game").alias(c) for c in [*moved, *CLOCK]
    )
    old_clock = positions.with_columns(before.select(CLOCK))
    old_board = positions.with_columns(before.select(moved))
    now, start = chances.of(positions), chances.of(before)
    clock_only, board_only = chances.of(old_board), chances.of(old_clock)
    # The order of the two is arbitrary, so both are used.
    board = ((board_only - start) + (now - clock_only)) / 2
    clock = ((clock_only - start) + (now - board_only)) / 2
    sign = np.where(positions["ply"].to_numpy() % 2 == 1, 100.0, -100.0)
    return (
        positions.select("game", "ply", "rating", "score", "pieces", "pawns", "plies")
        .with_columns(
            move=(pl.col("ply") + 1) // 2,
            by_board=pl.Series(sign * board),
            by_clock=pl.Series(sign * clock),
            before=pl.Series(np.where(sign > 0, start, 1 - start)),
            pawns_before=before["pawns"] * pl.Series(np.sign(sign)),
            lost_pawns=(before["pawns"] - positions["pawns"]) * pl.Series(np.sign(sign)),
            result=pl.when(pl.col("ply") % 2 == 1).then("score").otherwise(1 - pl.col("score")),
        )
        .filter(pl.col("ply") > 0)
    )


def by_move(change: pl.DataFrame) -> pl.DataFrame:
    """How much each move swings the expected score, and how often it is a big mistake.

    The average change says nothing: the model already expects typical play, so it is near zero.
    `swing` is the typical size of a change (root mean square), and `all_games` the squared
    changes of both players added up over all games, as a share of those of all moves and of the
    final step from the last position to the result.
    """
    games = change["game"].n_unique()
    both = pl.col("by_board") + pl.col("by_clock")
    sign = pl.when(pl.col("ply") % 2 == 1).then(1).otherwise(-1)
    # The last move of each game leads to a position that the result then settles.
    end = change.group_by("game").agg(
        pl.all().sort_by("ply").last(),
        settled=(pl.col("before") + both / 100).sort_by("ply").last(),
    )
    final = (end["result"] - end["settled"]).to_numpy() * 100
    total = change.select((both**2).sum()).item() + (final**2).sum()
    return (
        change.with_columns(both=both * sign)
        .group_by("move")
        .agg(
            reached=pl.col("game").n_unique() / games,
            swing=(pl.col("both") ** 2).mean().sqrt(),
            swing_by_board=(pl.col("by_board") ** 2).mean().sqrt(),
            swing_by_clock=(pl.col("by_clock") ** 2).mean().sqrt(),
            # Big mistakes: a tenth of a win or more at once.
            blunders=(pl.col("by_board") <= -10).mean(),
            all_games=(pl.col("both") ** 2).sum() / total,
        )
        .sort("move")
    )


def turning_points(change: pl.DataFrame) -> pl.DataFrame:
    """For games with a winner: the biggest mistake, and when the winner last was not ahead."""
    won = change.filter(pl.col("score") != 0.5).with_columns(
        # The expected score of the player who won, before the move.
        winner=pl.when(pl.col("result") == 1).then("before").otherwise(1 - pl.col("before")),
        loser_moved=pl.col("result") == 0,
    )
    biggest = won.filter("loser_moved").group_by("game").agg(
        biggest_mistake=pl.col("move").sort_by("by_board").first(),
        biggest_loss=-pl.col("by_board").min(),
    )  # fmt: skip
    turned = won.filter(pl.col("winner") <= 0.5).group_by("game").agg(turned=pl.col("move").max())
    return (
        won.group_by("game")
        .agg(pl.col("rating").first(), (pl.col("plies").first() + 1) // 2)
        .join(biggest, on="game", how="left")
        .join(turned, on="game", how="left")
    )


def mistake_costs(change: pl.DataFrame, bands: Sequence[int]) -> pl.DataFrame:
    """What losing pawns at once costs in real results, from a level position.

    `cost` is how much worse players then did than expected before the move, compared with those
    who lost less than 0.3 pawns. `predicted` is the same for the expected score after the move,
    which results should confirm.
    """
    level = change.filter(pl.col("pawns_before").abs() <= 1).with_columns(
        rating_band=pl.col("rating").cut(list(bands), left_closed=True).cast(pl.String),
        stage=pl.col("move").cut([5, 10, 15, 20, 30]).cast(pl.String),
        lost=pl.col("lost_pawns").cut([0.3, 0.6, 1, 2, 3, 5], left_closed=True).cast(pl.String),
        mistake=pl.col("lost_pawns").is_between(1, 2),
        fine=pl.col("lost_pawns") < 0.3,
        real=100 * (pl.col("result") - pl.col("before")),
        model=pl.col("by_board") + pl.col("by_clock"),
    )
    rows = []

    def add(kind: str, group: str, table: pl.DataFrame, test: pl.Expr) -> None:
        bad, good = table.filter(test), table.filter("fine")
        if len(bad) < 2 or not len(good):
            return
        rows.append(
            {
                "kind": kind,
                "group": group,
                "mistakes": len(bad),
                "share": len(bad) / len(table),
                "score_after": 100 * bad["result"].mean(),  # pyright: ignore[reportOperatorIssue]
                "cost": good["real"].mean() - bad["real"].mean(),  # pyright: ignore[reportOperatorIssue]
                "error": bad["real"].std() / len(bad) ** 0.5,  # pyright: ignore[reportOperatorIssue]
                "predicted": good["model"].mean() - bad["model"].mean(),  # pyright: ignore[reportOperatorIssue]
            }
        )

    for kind in ("stage", "rating_band"):
        for (group,), table in level.sort("move", "rating").group_by(kind, maintain_order=True):
            add(kind, str(group), table, pl.col("mistake"))
    worse = level.filter(~pl.col("fine"))
    for (group,), table in worse.sort("lost_pawns").group_by("lost", maintain_order=True):
        add("lost", str(group), pl.concat([table, level.filter("fine")]), pl.col("lost") == group)
    return pl.DataFrame(rows)


def agreement(table: pl.DataFrame, seed: int, draws: int = 1000) -> dict[str, Any]:
    """How the edges of opening moves follow Stockfish's opinion of them.

    `pawns` is the move's score less that of the usual move. The correlation is also given as it
    would be without the noise in the edges, which hides part of any real one. Ranges come from
    drawing positions again, as the moves of one are all compared with the same usual move.
    """
    x, y, error = (table[c].to_numpy() for c in ("pawns", "edge", "error"))
    _, position = np.unique(table["position"].to_numpy(), return_inverse=True)
    rng = np.random.default_rng(seed)
    count = position.max() + 1
    found = _agreement(x, y, error, np.ones(len(x)))
    again = np.array(
        [
            _agreement(
                x, y, error, np.bincount(rng.integers(0, count, count), None, count)[position]
            )
            for _ in range(draws)
        ]
    )
    names = ("points_per_pawn", "correlation", "without_noise")
    return (
        {"moves": len(table)}
        | {name: float(value) for name, value in zip(names, found, strict=True)}
        | {
            f"{name}_range": np.nanquantile(again[:, i], [0.025, 0.975]).tolist()
            for i, name in enumerate(names)
        }
        | {"rank_correlation": table.select(pl.corr("pawns", "edge", method="spearman")).item()}
    )


def _agreement(
    x: np.ndarray, y: np.ndarray, error: np.ndarray, times: np.ndarray
) -> tuple[float, float, float]:
    w = times / (error**2 + 1)  # the edges themselves differ by about a point
    w = w / w.sum()
    x, y = x - w @ x, y - w @ y
    both, spread = w @ (x * y), w @ x**2
    true = w @ y**2 - w @ error**2
    without_noise = both / np.sqrt(spread * true) if true > 0 else np.nan
    return both / spread, both / np.sqrt(spread * (w @ y**2)), without_noise


def pawn_worth(positions: pl.DataFrame, moves: Sequence[int]) -> pl.DataFrame:
    """Points per 100 games that a pawn is worth after each move, between equally rated players.

    Only up to 3 pawns either way, where it is close to a straight line.
    """
    rows = []
    for move in moves:
        here = positions.filter(pl.col("ply") == 2 * move, pl.col("pawns").abs() <= 3)
        x = here.select(pl.lit(1.0).alias("one"), "pawns", "difference").to_numpy()
        y = 100 * here["score"].to_numpy()
        inverse = np.linalg.pinv(x.T @ x)
        slope = inverse @ x.T @ y
        error = np.sqrt(inverse[1, 1] * np.var(y - x @ slope))
        rows.append({"move": move, "points_per_pawn": slope[1], "error": error})
    return pl.DataFrame(rows)


def critical_positions(
    positions: pl.DataFrame, edges: pl.DataFrame, scored: pl.DataFrame
) -> pl.DataFrame:
    """Opening positions where the choice matters most, by results and by Stockfish.

    What players give up on average by not all choosing the best move: the best one in July and
    August judged by May alone, and Stockfish's favourite judged by Stockfish. The usual move is
    the first one listed, and has an edge of 0. Moves without an estimate are left out.
    """
    usual = pl.int_range(pl.len()).over("position") == 0
    table = (
        positions.with_columns(usual=usual)
        .join(
            edges.select("position", "move", "expected", "may"), on=["position", "move"], how="left"
        )
        .join(scored, on=["position", "move"])
        .with_columns(
            pl.when("usual").then(0.0).otherwise(pl.col(c)).alias(c) for c in ("expected", "may")
        )
        .drop_nulls(["expected", "may"])
    )
    weight = pl.col("move_share") / pl.col("move_share").sum()
    return (
        table.group_by("position", maintain_order=True)
        .agg(
            pl.col("plies", "position_share").first(),
            usual=pl.col("move").filter("usual").first(),
            best=pl.col("move").sort_by("expected", descending=True).first(),
            given_up=pl.col("may").sort_by("expected", descending=True).first()
            - (weight * pl.col("may")).sum(),
            stockfish_best=pl.col("move").sort_by("pawns", descending=True).first(),
            pawns_given_up=pl.col("pawns").max() - (weight * pl.col("pawns")).sum(),
        )
        .with_columns(per_100_games=pl.col("given_up") * pl.col("position_share"))
        .sort("per_100_games", descending=True)
    )


def estimate(folder: Path, out: Path, settings: config.Critical) -> None:
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((folder / "games").glob("*.parquet"))
    if len(files) != settings.jobs:
        raise ValueError(f"{len(files)} of {settings.jobs} samples in {folder}")
    positions = with_features(pl.read_parquet(files))
    board = Chances(positions, BOARD, settings.seed)
    both = Chances(positions, BOARD + CLOCK, settings.seed)
    positions = positions.with_columns(
        board=pl.Series(board.of(positions)), both=pl.Series(both.of(positions))
    )
    change = changes(positions, both)
    bands = {"all": (0, 9999)} | {
        f"{low} to {high - 1}": (low, high)
        for low, high in zip([0, *settings.bands], [*settings.bands, 9999], strict=True)
    }
    curves, losses, turns = [], [], []
    for name, (low, high) in bands.items():
        inside = pl.col("rating").is_between(low, high, closed="left")
        label = pl.lit(name).alias("rating_band")
        curves.append(decided(positions.filter(inside), range(0, 61, 1)).select(label, pl.all()))
        losses.append(by_move(change.filter(inside)).select(label, pl.all()))
        turn = turning_points(change.filter(inside))
        for kind in ("biggest_mistake", "turned"):
            for quarter in (0.1, 0.25, 0.5, 0.75, 0.9):
                value = turn[kind].quantile(quarter, "linear")
                turns.append(
                    {"rating_band": name, "kind": kind, "quantile": quarter, "move": value}
                )
            for start in (1, 11, 21, 31, 41):
                end = start + 9 if start < 41 else 999
                share = turn[kind].is_between(start, end).sum() / len(turn)
                turns.append({"rating_band": name, "kind": f"{kind}_from_{start}", "move": share})
    pl.concat(curves).write_csv(out / "decided.csv", float_precision=4)
    pl.concat(losses).filter(pl.col("move") <= 80).write_csv(out / "by_move.csv", float_precision=4)
    pl.DataFrame(turns, infer_schema_length=None).write_csv(out / "turns.csv", float_precision=4)
    pawn_worth(positions, [3, 4, 5, 6, 8, 10, 15, 20, 30]).write_csv(
        out / "pawns.csv", float_precision=3
    )
    mistake_costs(change, settings.bands).write_csv(out / "mistakes.csv", float_precision=3)

    chosen = pl.read_csv(Path(settings.lines) / "positions.csv")
    scored = pl.read_parquet(folder / "openings.parquet")
    edges = opening_moves(settings)
    usual = edges.select("position", "usual").unique()
    base = usual.join(scored, left_on=["position", "usual"], right_on=["position", "move"])
    moves = (
        edges.join(scored, on=["position", "move"])
        .join(base.select("position", usual_pawns="pawns"), on="position")
        .with_columns(pawns=pl.col("pawns") - pl.col("usual_pawns"))
        .filter(pl.col("move") != pl.col("usual"))
    )
    moves.write_csv(out / "openings.csv", float_precision=4)
    groups = {
        "all": pl.lit(True),
        "move 1 or 2 of each side": pl.col("plies") <= 2,
        "later": pl.col("plies") > 2,
        "white": pl.col("plies") % 2 == 0,
        "black": pl.col("plies") % 2 == 1,
        "half a pawn or less apart": pl.col("pawns").abs() <= 0.5,
        "more than half a pawn apart": pl.col("pawns").abs() > 0.5,
    }
    may = moves.drop("edge", "error").rename({"may": "edge", "may_error": "error"})
    answers = {
        name: {"search": agreement(moves.filter(test), settings.seed)}
        | {"may": agreement(may.drop_nulls("edge").filter(test), settings.seed)}
        for name, test in groups.items()
    }
    lines = pl.read_csv(Path(settings.lines) / "moves.csv")
    critical = critical_positions(chosen, lines, scored)
    critical.write_csv(out / "positions.csv", float_precision=4)
    summary = {
        "games": positions["game"].n_unique(),
        "positions": len(positions),
        "lost_on_time": positions.group_by("game").agg(
            pl.col("termination").first() == "Time forfeit"
        )["termination"].mean(),
        "agreement": answers,
        "positions_correlation": float(
            np.corrcoef(critical["given_up"], critical["pawns_given_up"])[0, 1]
        ),
    }  # fmt: skip
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["score", "openings", "estimate"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--job", type=int)
    parser.add_argument("--games", type=int, help="instead of the number in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings = cfg.critical
    assert settings is not None
    folder = args.data_dir / "critical"
    (folder / "games").mkdir(parents=True, exist_ok=True)
    if args.step == "score":
        shards = list_shards(settings.month, cfg.revision)
        shard = shards[args.job * len(shards) // settings.jobs]
        raw = download(shard, cfg.revision, args.data_dir / "raw")
        games = sample(raw, args.games or settings.games, cfg.memory_limit)
        work = partial(score_games, args.stockfish, settings.nodes)
        batches = [games[i : i + 10] for i in range(0, len(games), 10)]
        rows = []
        with Pool(args.processes) as pool:
            for i, part in enumerate(pool.imap(work, batches)):
                rows += part
                if i % 10 == 9:
                    print(f"{10 * (i + 1)} games", flush=True)
        table = pl.DataFrame(rows, infer_schema_length=None)
        table.write_parquet(folder / f"games/{args.job:03}.parquet")
    elif args.step == "openings":
        edges = opening_moves(settings)
        pairs = sorted(
            {*edges.select("position", "move").iter_rows()}
            | {*edges.select("position", "usual").iter_rows()}
            | {*pl.read_csv(Path(settings.lines) / "positions.csv")
                .select("position", "move").iter_rows()}
        )  # fmt: skip
        work = partial(score_moves, args.stockfish, settings.opening_nodes)
        with Pool(args.processes) as pool:
            parts = pool.map(work, [pairs[i : i + 10] for i in range(0, len(pairs), 10)], 1)
        pl.DataFrame([row for part in parts for row in part]).write_parquet(
            folder / "openings.parquet"
        )
    else:
        estimate(folder, folder / "results", settings)


if __name__ == "__main__":
    main()
