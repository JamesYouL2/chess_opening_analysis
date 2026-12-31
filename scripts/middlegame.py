"""Are middlegames decided by blunders or by strategy, and does that depend on rating?

    results      splits results into what big mistakes, small losses and the clock settle
    tactics      whether mistakes at moves 11 to 30 lose material or allow mate within a few moves
    advantage    whether players blunder when ahead, level or behind
    whole        splits whole games by phase into blunders, other moves, the clock and the end
    outside      what the ratings, color, opening, form and player say about results
    structure    material and pawn structure before move 22, and what they say about the result

Needs the games of critical.yml in data/critical/games. `whole`, `tactics` and `structure` also need
one raw file, that of --job, and `tactics` needs Stockfish. `outside` needs only the local sample.
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import duckdb
import numpy as np
import polars as pl

from chess_opening_analysis.critical import (
    BOARD,
    CLOCK,
    Chances,
    changes,
    parse,
    sample,
    with_features,
)  # fmt: skip

BANDS = {"all": (0, 9999), "under 1200": (0, 1200), "1200-1599": (1200, 1600)} | {
    "1600-1999": (1600, 2000),
    "2000+": (2000, 9999),
}
VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
BLUNDER, MISTAKE = 2, 1  # pawns lost at once
FIRST, LAST = 11, 30  # moves


def in_band(name: str) -> pl.Expr:
    low, high = BANDS[name]
    return pl.col("rating").is_between(low, high, closed="left")


def load(folder: Path) -> pl.DataFrame:
    return pl.read_parquet(sorted((folder / "games").glob("*.parquet")))


def shares(games: pl.DataFrame, parts: list[str], bands: dict) -> pl.DataFrame:
    """Each part's share of the variance of results: its covariance with the result."""
    rows = []
    for band, (low, high) in bands.items():
        table = games.filter(pl.col("rating").is_between(low, high, closed="left"))
        score = table["score"].to_numpy() - table["score"].mean()
        for name in parts:
            x = table[name].to_numpy()
            each = score * (x - x.mean()) / np.var(score)
            rows.append(
                {"rating_band": band, "part": name, "games": len(table)}
                | {"share": each.mean(), "error": each.std() / len(x) ** 0.5}
            )
    return pl.DataFrame(rows)


def results(folder: Path, out: Path) -> None:
    """Shares of the variance of results: the covariance of each part's changes with the result.

    What was expected before the first move, the changes and the step from the last position to the
    result (`end`: resigning, mate, time) add up to the result, so the shares add up to 100%.
    Noise in Stockfish's scores is unrelated to results and does not count.
    """
    positions = with_features(load(folder))
    change = changes(positions, Chances(positions, BOARD + CLOCK, 20250707))
    sign = pl.when(pl.col("ply") % 2 == 1).then(0.01).otherwise(-0.01)
    middle = pl.col("move").is_between(FIRST, LAST)
    lost = pl.col("lost_pawns")
    parts = {
        "moves 1-10": (pl.col("move") < FIRST, pl.col("by_board") + pl.col("by_clock")),
        "blunders": (middle & (lost >= BLUNDER), pl.col("by_board")),
        "mistakes": (middle & lost.is_between(MISTAKE, BLUNDER, closed="left"), pl.col("by_board")),
        "small": (middle & (lost < MISTAKE), pl.col("by_board")),
        "clock": (middle, pl.col("by_clock")),
        "moves 31 on": (pl.col("move") > LAST, pl.col("by_board") + pl.col("by_clock")),
    }
    games = (
        change.sort("game", "ply")
        .group_by("game")
        .agg(
            pl.col("rating", "score").first(),
            pl.col("before").first().alias("start"),
            *((sign * what).filter(test).sum().alias(name) for name, (test, what) in parts.items()),
        )
    )
    games = games.with_columns(end=pl.col("score") - pl.sum_horizontal("start", *parts))
    shares(games, ["start", *parts, "end"], BANDS).write_csv(out / "results.csv", float_precision=4)

    # What players lose per game in moves 11 to 30, while the game is still open.
    open_ = change.filter(middle, pl.col("before").is_between(0.1, 0.9))
    rows, before = [], []
    for band in BANDS:
        table = open_.filter(in_band(band))
        size = pl.col("lost_pawns").clip(0, 10)
        rows.append(
            table.select(
                pl.lit(band).alias("rating_band"),
                moves=pl.len(),
                blunders_per_20=20 * (lost >= BLUNDER).mean(),
                mistakes_per_20=20 * lost.is_between(MISTAKE, BLUNDER, closed="left").mean(),
                pawns_by_blunders=20 * (size * (lost >= BLUNDER)).mean(),
                pawns_by_mistakes=20
                * (size * lost.is_between(MISTAKE, BLUNDER, closed="left")).mean(),
                pawns_by_small=20 * (size * (lost < MISTAKE)).mean(),
            )
        )
        # Do players err more in slightly worse positions?
        for name, low, high in (
            ("worse", -1.5, -0.5),
            ("level", -0.5, 0.5),
            ("better", 0.5, 1.5),
        ):
            here = table.filter(pl.col("pawns_before").is_between(low, high))
            wrong = (here["lost_pawns"] >= BLUNDER).to_numpy()
            # The same in winning chances, as scores in pawns grow faster in worse positions.
            costly = (here["by_board"] <= -10).to_numpy()
            before.append(
                {"rating_band": band, "position": name, "moves": len(here)}
                | {"blunders": wrong.mean(), "error": wrong.std() / len(wrong) ** 0.5}
                | {"costly": costly.mean(), "costly_error": costly.std() / len(costly) ** 0.5}
            )
    pl.concat(rows).write_csv(out / "losses.csv", float_precision=4)
    pl.DataFrame(before).write_csv(out / "pressure.csv", float_precision=4)


def advantage(folder: Path, out: Path) -> None:
    """Blunders by the mover's expected score before the move, in all moves of the game.

    A blunder here loses 10 points or more of expected score. The model also knows how many pieces
    are left, so that trading down when ahead is judged by how such positions really score.
    """
    positions = with_features(load(folder))
    change = changes(positions, Chances(positions, [*BOARD, *CLOCK, "pieces"], 20250707))
    before, lost = pl.col("before"), pl.col("lost_pawns")
    change = change.sort("game", "ply").with_columns(
        state=pl.when(before >= 0.65)
        .then(pl.lit("ahead"))
        .when(before > 0.35)
        .then(pl.lit("even"))
        .otherwise(pl.lit("behind")),
        after=before + pl.col("by_board") / 100,
        capture=pl.col("pieces") < pl.col("pieces").shift(1, fill_value=32).over("game"),
        real=100 * (pl.col("result") - before),
    )
    rows, pawns_rows = [], []
    for band in BANDS:
        table = change.filter(in_band(band))
        for size in (10, 20):
            wrong = table.filter(pl.col("by_board") <= -size)
            for state in ("ahead", "even", "behind"):
                here, bad = table.filter(state=state), wrong.filter(state=state)
                rows.append(
                    {
                        "rating_band": band,
                        "points_lost": size,
                        "position": state,
                        "blunders": len(bad),
                        "share_of_blunders": len(bad) / len(wrong),
                        "share_of_moves": len(here) / len(table),
                        "per_100_moves": 100 * len(bad) / len(here),
                        "still_ahead": (bad["after"] >= 0.65).mean(),
                        "now_behind": (bad["after"] <= 0.35).mean(),
                    }
                )
        # Moves that lose two pawns or more: how many matter, and what they really cost.
        wrong = table.filter(lost >= BLUNDER)
        for state in ("ahead", "even", "behind"):
            fine = table.filter(lost < 0.3, state=state)
            for kind, test in (
                ("all", pl.lit(True)),
                ("captures", pl.col("capture")),
                ("other moves", ~pl.col("capture")),
            ):
                bad = wrong.filter(test, state=state)
                same = fine.filter(test)
                pawns_rows.append(
                    {
                        "rating_band": band,
                        "position": state,
                        "kind": kind,
                        "moves": len(bad),
                        "share": len(bad) / len(wrong),
                        "harmless": (bad["by_board"] > -5).mean(),
                        "predicted": same["by_board"].mean() - bad["by_board"].mean(),  # pyright: ignore[reportOperatorIssue]
                        "real": same["real"].mean() - bad["real"].mean(),  # pyright: ignore[reportOperatorIssue]
                        "error": bad["real"].std() / len(bad) ** 0.5,  # pyright: ignore[reportOperatorIssue]
                    }
                )
    pl.DataFrame(rows).write_csv(out / "advantage.csv", float_precision=4)
    pl.DataFrame(pawns_rows).write_csv(out / "advantage_pawns.csv", float_precision=4)


def endgames(game: dict) -> list[tuple[int, bool]]:
    """Pieces left before each move, and if it is an endgame: at most 6 besides pawns and kings."""
    board, rows = chess.Board(), []
    for move in parse(game["movetext"])[0]:
        pieces = board.occupied & ~board.pawns & ~board.kings
        rows.append((len(board.piece_map()), chess.popcount(pieces) <= 6))
        board.push_san(move)
    return rows


def whole(folder: Path, out: Path, raw: Path, processes: int) -> None:
    # The scored games only have the number of all pieces: find the number that fits best.
    with Pool(processes) as pool:
        seen = pool.map(endgames, sample(raw, 5000, "2GB"), 100)
    pieces, end = np.array([row for rows in seen for row in rows]).T
    fits = {n: ((pieces <= n) == (end == 1)).mean() for n in range(8, 27)}
    limit = max(fits, key=lambda n: fits[n])

    positions = with_features(load(folder))
    change = changes(positions, Chances(positions, [*BOARD, *CLOCK, "pieces"], 20250707))
    change = change.sort("game", "ply").with_columns(
        left=pl.col("pieces").shift(1, fill_value=32).over("game"),
        bad=pl.col("by_board") <= -10,
    )
    change = change.with_columns(
        phase=pl.when(pl.col("move") < FIRST)
        .then(pl.lit("opening"))
        .when(pl.col("left") > limit)
        .then(pl.lit("middlegame"))
        .otherwise(pl.lit("endgame"))
    )
    sign = pl.when(pl.col("ply") % 2 == 1).then(0.01).otherwise(-0.01)
    parts = {
        f"{phase}: {name}": (sign * pl.col("by_board")).filter(pl.col("phase") == phase, test).sum()
        for phase in ("opening", "middlegame", "endgame")
        for name, test in (("blunders", pl.col("bad")), ("other moves", ~pl.col("bad")))
    }
    ending = positions.group_by("game").agg(
        on_time=(pl.col("termination") == "Time forfeit").first(),
        last_pawns=pl.col("pawns").sort_by("ply").last(),
    )
    games = (
        change.group_by("game")
        .agg(
            pl.col("rating", "score").first(),
            pl.col("before").first().alias("rating_gap"),
            **parts,
            clock=(sign * pl.col("by_clock")).sum(),
            endgame=(pl.col("phase") == "endgame").any(),
            white=(pl.col("bad") & (pl.col("ply") % 2 == 1)).sum(),
            black=(pl.col("bad") & (pl.col("ply") % 2 == 0)).sum(),
        )
        .join(ending, on="game")
    )
    last = pl.col("score") - pl.sum_horizontal("rating_gap", *parts, "clock")
    games = games.with_columns(
        lost_on_time=pl.when("on_time").then(last).otherwise(0.0),
        end=pl.when("on_time").then(0.0).otherwise(last),
    )
    names = ["rating_gap", *parts, "clock", "lost_on_time", "end"]
    bands = BANDS | {"2200+": (2200, 9999)}
    split = shares(games, names, bands)
    reached = shares(games.filter("endgame"), names, {"reached an endgame": (0, 9999)})
    pl.concat([split, reached]).write_csv(out / "whole.csv", float_precision=4)

    rows = []
    for band, (low, high) in bands.items():
        inside = pl.col("rating").is_between(low, high, closed="left")
        table, moves = games.filter(inside), change.filter(inside)
        won = table.filter(pl.col("score") != 0.5).with_columns(
            loser=pl.when(pl.col("score") == 1).then("black").otherwise("white"),
            winner=pl.when(pl.col("score") == 1).then("white").otherwise("black"),
            # The loser's side of the last score.
            better=pl.when(pl.col("score") == 1)
            .then(-pl.col("last_pawns"))
            .otherwise("last_pawns"),
        )
        timed = won.filter("on_time")
        after = moves.with_columns(answered=pl.col("bad").shift(-1).over("game")).drop_nulls(
            "answered"
        )
        rows.append(
            {
                "rating_band": band,
                "games": len(table),
                "blunders_per_game": (table["white"] + table["black"]).mean(),
                "points_per_blunder": -moves.filter("bad")["by_board"].mean(),  # pyright: ignore[reportOptionalOperand, reportOperatorIssue]
                "loser_blundered": (won["loser"] > 0).mean(),
                "loser_blundered_more": (won["loser"] > won["winner"]).mean(),
                "same_number": (won["loser"] == won["winner"]).mean(),
                "blunder_answered_by_blunder": after.filter("bad")["answered"].mean(),
                "other_move_answered_by_blunder": after.filter(~pl.col("bad"))["answered"].mean(),
                "reach_endgame": table["endgame"].mean(),
                "end_on_time": table["on_time"].mean(),
                "level_or_better_when_lost_on_time": (timed["better"] >= 0).mean(),
                "endgame_from_pieces": limit,
                "endgame_agreement": fits[limit],
            }
        )
    pl.DataFrame(rows).write_csv(out / "whole_games.csv", float_precision=4)


# What is known before or outside the moves. Each is a group that a player's game belongs to.
OUTSIDE = {
    "rating gap": "gap",
    "color": "color",
    "opening: first move of each side": "color || array_to_string(plies[1:2], ' ')",
    "opening: three moves each": "color || array_to_string(plies[1:6], ' ')",
    "form: rating against the last 100 games": "round(form / 20)",
    "previous game, within an hour": "previous",
    "hour of the day": "hour(timestamp)",
    "the player": "player",
}


def outside(out: Path, games: str) -> None:
    """Shares of the variance of results between groups, beyond the rating gap and color.

    Chance makes the averages of groups differ too. So only products of results of different players
    in the same group count, or of different games for the player, which chance leaves at zero.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'; SET threads = 4; SET preserve_insertion_order = false")
    con.execute(f"""CREATE TEMP TABLE played AS
        SELECT player, game_id, color, score, timestamp, plies[1:6] AS plies, month,
            round((player_elo - opp_elo) / 20) AS gap,
            CASE WHEN count(*) OVER past = 100
                THEN player_elo - avg(player_elo) OVER past END AS form,
            CASE WHEN timestamp - lag(timestamp) OVER games <= INTERVAL 1 HOUR
                THEN lag(score) OVER games END AS previous
        FROM read_parquet('{games}') WHERE month IN ('2025-06', '2025-07')
        WINDOW games AS (PARTITION BY player ORDER BY timestamp, game_id),
            past AS (PARTITION BY player ORDER BY timestamp, game_id
                ROWS BETWEEN 100 PRECEDING AND 1 PRECEDING)""")
    con.execute("DELETE FROM played WHERE month <> '2025-07' OR abs(gap) > 20")
    con.execute("""CREATE TEMP TABLE rest AS SELECT *,
        score - avg(score) OVER () AS raw,
        score - avg(score) OVER (PARTITION BY gap) AS beyond_gap,
        score - avg(score) OVER (PARTITION BY gap, color) AS beyond_both FROM played""")
    row = con.execute(
        "SELECT count(*), var_pop(score), count(DISTINCT player) FROM rest"
    ).fetchone()
    assert row
    print(f"{row[0]} games of {row[2]} players")
    rows = []
    for name, group in OUTSIDE.items():
        value = {"rating gap": "raw", "color": "beyond_gap"}.get(name, "beyond_both")
        by, least = ("game_id", 50) if name == "the player" else ("player", 1000)
        found = con.execute(f"""SELECT dense_rank() OVER (ORDER BY g) - 1, block, n, s FROM (
            SELECT {group} AS g, hash({by}) % 20 AS block, count(*) AS n, sum({value}) AS s,
                sum(count(*)) OVER (PARTITION BY {group}) AS total
            FROM rest WHERE ({group}) IS NOT NULL GROUP BY 1, 2) WHERE total >= {least}""")
        g, block, n, total = (np.asarray(c) for c in found.fetchnumpy().values())
        counts, sums = np.zeros((g.max() + 1, 20)), np.zeros((g.max() + 1, 20))
        counts[g, block.astype(int)], sums[g, block.astype(int)] = n, total

        def share(use: np.ndarray, counts: np.ndarray = counts, sums: np.ndarray = sums) -> float:
            n, s = counts[:, use], sums[:, use]
            pairs = n.sum(1) ** 2 - (n**2).sum(1)
            both = s.sum(1) ** 2 - (s**2).sum(1)
            fine = pairs > 0
            weight = n.sum(1)[fine]
            return weight @ (both[fine] / pairs[fine]) / weight.sum() / row[1]

        blocks = np.arange(20)
        without = np.array([share(blocks[blocks != b]) for b in blocks])
        rows.append(
            {"factor": name, "groups": len(counts), "games": int(counts.sum())}
            | {"share": share(blocks)}
            | {"error": np.sqrt(19 / 20 * ((without - without.mean()) ** 2).sum())}
        )
    pl.DataFrame(rows).write_csv(out / "outside.csv", float_precision=5)


def material(board: chess.Board, side: chess.Color) -> int:
    return sum(
        value * (len(board.pieces(kind, side)) - len(board.pieces(kind, not side)))
        for kind, value in VALUE.items()
    )


def outcome(
    engine: chess.engine.SimpleEngine, board: chess.Board, side: chess.Color, nodes: int
) -> tuple[int, bool]:
    """Material balance for `side` after 6 or more plies of best play, and if it gets mated.

    The line is followed until no capture comes next, so that it does not stop during an exchange.
    """
    info = engine.analyse(board, chess.engine.Limit(nodes=nodes))
    score = info["score"].pov(side)  # pyright: ignore[reportTypedDictNotRequiredAccess]
    mated = score.is_mate() and score < chess.engine.Cp(0)
    board = board.copy()
    for i, move in enumerate(info.get("pv", [])):
        if i >= 6 and not board.is_capture(move) and not board.is_check():
            break
        board.push(move)
    return material(board, side), mated


def judge(path: str, nodes: int, tasks: list[tuple[list[str], int, dict]]) -> list[dict]:
    """How a move changes the material that best play leads to, against the best move instead."""
    rows = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for moves, ply, row in tasks:
            board = chess.Board()
            for move in moves[: ply - 1]:
                board.push_san(move)
            side = board.turn
            best, _ = outcome(engine, board, side, nodes)
            board.push_san(moves[ply - 1])
            real, mated = outcome(engine, board, side, nodes)
            rows.append(row | {"material_lost": best - real, "mated": mated})
    return rows


def tactics(folder: Path, out: Path, raw: Path, job: int, path: str, processes: int) -> None:
    games = {g["game"]: parse(g["movetext"])[0] for g in sample(raw, 1000, "2GB")}
    positions = pl.read_parquet(folder / f"games/{job:03}.parquet").sort("game", "ply")
    sign = pl.when(pl.col("ply") % 2 == 1).then(1).otherwise(-1)
    moves = positions.with_columns(
        before=sign * pl.col("pawns").shift(1).over("game"),
        lost=sign * (pl.col("pawns").shift(1).over("game") - pl.col("pawns")),
    ).filter(pl.col("ply").is_between(2 * FIRST - 1, 2 * LAST), pl.col("before").is_between(-3, 3))
    kind = (
        pl.when(pl.col("lost") >= BLUNDER)
        .then(pl.lit("blunder"))
        .when(pl.col("lost") >= MISTAKE)
        .then(pl.lit("mistake"))
        .when(pl.col("lost") >= 0.5)
        .then(pl.lit("inaccuracy"))
        .otherwise(pl.lit("fine"))
    )
    moves = moves.with_columns(kind=kind)
    # Moves that lose little are common and only a comparison.
    few = [moves.filter(kind=k).sample(1500, seed=1) for k in ("inaccuracy", "fine")]
    chosen = pl.concat([moves.filter(pl.col("kind").is_in(["blunder", "mistake"])), *few])
    tasks = [
        (games[row["game"]], row["ply"], row)
        for row in chosen.select("game", "ply", "kind", "rating", "lost").iter_rows(named=True)
    ]
    work = partial(judge, path, 40_000)
    with Pool(processes) as pool:
        parts = pool.map(work, [tasks[i : i + 20] for i in range(0, len(tasks), 20)], 1)
    table = pl.DataFrame([row for part in parts for row in part], infer_schema_length=None)
    rows = []
    for band in BANDS:
        for k in ("blunder", "mistake", "inaccuracy", "fine"):
            here = table.filter(in_band(band), pl.col("kind") == k)
            lost = here["material_lost"].to_numpy()
            mated = here["mated"].to_numpy()
            tactical = mated | (lost >= 1)
            rows.append(
                {
                    "rating_band": band,
                    "kind": k,
                    "moves": len(here),
                    "tactical": tactical.mean(),
                    "error": tactical.std() / len(here) ** 0.5,
                    "piece_or_mate": (mated | (lost >= 2)).mean(),
                    "mate": mated.mean(),
                }
            )
    pl.DataFrame(rows).write_csv(out / "tactics.csv", float_precision=4)


def pawns(board: chess.Board, side: chess.Color) -> dict[str, int]:
    own, other = board.pieces(chess.PAWN, side), board.pieces(chess.PAWN, not side)
    files = [chess.square_file(s) for s in own]
    ahead = (lambda a, b: a > b) if side else (lambda a, b: a < b)
    return {
        "isolated": sum(f - 1 not in files and f + 1 not in files for f in files),
        "doubled": len(files) - len(set(files)),
        "passed": sum(
            not any(
                abs(chess.square_file(o) - chess.square_file(s)) <= 1
                and ahead(chess.square_rank(o), chess.square_rank(s))
                for o in other
            )
            for s in own
        ),
    }


def replay(game: dict) -> list[dict]:
    moves, _ = parse(game["movetext"])
    board, rows = chess.Board(), []
    for ply in range(min(60, len(moves)) + 1):
        if ply:
            board.push_san(moves[ply - 1])
        if ply in (20, 30, 42, 60):
            row = {"game": game["game"], "move": ply // 2 + 1} | {
                k: game[k] for k in ("rating", "difference", "score")
            }
            for kind in VALUE:
                name = chess.piece_name(kind)
                white, black = len(board.pieces(kind, True)), len(board.pieces(kind, False))
                row |= {f"{name}_each": (white + black) / 2, name: white - black}
            white, black = pawns(board, True), pawns(board, False)
            row |= {k: white[k] - black[k] for k in white}
            row["pieces"] = len(board.piece_map())
            rows.append(row)
    return rows


def structure(folder: Path, out: Path, raw: Path, job: int, processes: int) -> None:
    with Pool(processes) as pool:
        parts = pool.map(replay, sample(raw, 60_000, "2GB"), 200)
    table = pl.DataFrame([row for part in parts for row in part], infer_schema_length=None)
    names = [chess.piece_name(kind) for kind in VALUE]
    points = pl.sum_horizontal(
        VALUE[k] * pl.col(f"{n}_each") for k, n in zip(VALUE, names, strict=True)
    )
    gap = pl.sum_horizontal(VALUE[k] * pl.col(n) for k, n in zip(VALUE, names, strict=True))
    table = table.with_columns(points_each=points, gap=gap.abs())
    no_queens = (pl.col("queen_each") == 0).alias("no_queens")
    summary = [
        table.filter(in_band(band))
        .group_by("move")
        .agg(
            pl.lit(band).alias("rating_band"),
            pl.len().alias("games"),
            pl.col("points_each", *(f"{n}_each" for n in names), "pieces", "gap").mean(),
            (pl.col("gap") == 0).mean().alias("level"),
            (pl.col("gap") >= 3).mean().alias("ahead_by_3"),
            no_queens.mean(),
        )
        .sort("move")
        for band in BANDS
    ]
    pl.concat(summary).write_csv(out / "material.csv", float_precision=3)

    shape = ["passed", "isolated", "doubled"]
    here, rows = table.filter(pl.col("move") == 22), []
    for band in BANDS:
        part = here.filter(in_band(band))
        y = 100 * part["score"].to_numpy()
        row: dict = {"rating_band": band, "games": len(part)}
        for name, columns in (
            ("rating", ["difference"]),
            ("material", ["difference", *names]),
            ("structure", ["difference", *names, *shape]),
        ):
            x = np.column_stack([np.ones(len(part)), part.select(columns).to_numpy()])
            slope, *_ = np.linalg.lstsq(x, y, rcond=None)
            rest = y - x @ slope
            row[f"known_by_{name}"] = 1 - rest.var() / y.var()
        errors = np.sqrt(np.diag(np.linalg.inv(x.T @ x)) * rest.var())  # pyright: ignore[reportPossiblyUnboundVariable]
        for i, name in enumerate(shape):
            row |= {name: slope[i - 3], f"{name}_error": errors[i - 3]}  # pyright: ignore[reportPossiblyUnboundVariable]
        rows.append(row)
    pl.DataFrame(rows).write_csv(out / "structure.csv", float_precision=4)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "step", choices=["results", "advantage", "whole", "outside", "tactics", "structure"]
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--raw", type=Path, help="the raw file of --job")
    parser.add_argument("--job", type=int, default=7)
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("reports/middlegame"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    folder = args.data_dir / "critical"
    if args.step == "results":
        results(folder, args.out)
    elif args.step == "advantage":
        advantage(folder, args.out)
    elif args.step == "whole":
        whole(folder, args.out, args.raw, args.processes)
    elif args.step == "outside":
        outside(args.out, "data/games/*/*.parquet")
    elif args.step == "tactics":
        tactics(folder, args.out, args.raw, args.job, args.stockfish, args.processes)
    else:
        structure(folder, args.out, args.raw, args.job, args.processes)


if __name__ == "__main__":
    main()
