"""Do masters' results follow Stockfish? And which moves do better or worse than it says?

    evaluate   Stockfish's score of every common move in over-the-board games of masters
    compare    each move's results beyond ratings, against that score

Needs the games of `fresh.py broadcasts`. A move is compared with the other moves in its position,
whatever the order that led there.
"""

import argparse
import math
from collections import Counter
from functools import partial
from itertools import pairwise
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import numpy as np
import polars as pl

PLIES = 10
LEAST = 100  # games of a move, to be compared
SPREAD = 35  # points, of the result of one game between masters
REAL = 1  # points, about how far moves in a position really differ
SHOWN = 0.03  # share of a repertoire's games that reach a position, for its moves to count
BLITZ_HALF = 12  # groups of players of `transpositions.py`, in each half here


def games(path: Path) -> pl.DataFrame:
    """Each game once, with White's points beyond what both ratings predict."""
    rows = pl.read_parquet(path, columns=["game_id", "player", "color", "player_elo", "opp_elo",
        "score", "plies"])  # fmt: skip
    black = rows.filter(color="black").select("game_id", black="player")
    table = rows.filter(color="white").join(black, on="game_id").sort("game_id")
    white, other = (table[x].to_numpy().astype(float) for x in ("player_elo", "opp_elo"))
    expected = 1 / (1 + 10 ** ((other - white) / 400)) - 0.5
    level = ((white + other) / 2 - 2400) / 200
    one = np.ones_like(level)
    # Draws grow with the level, and White's edge may too.
    x = np.column_stack([one, level, expected, expected**3, expected * level])
    score = table["score"].to_numpy()
    fit = np.linalg.lstsq(x, score, rcond=None)[0]
    return table.with_columns(points=100 * (score - x @ fit), raw=100 * score, gap=white - other)


def positions(lines: list[str]) -> dict[str, list[str]]:
    """Every position of a line, by its name without the counters of moves."""
    out = {}
    for line in lines:
        board = chess.Board()
        names = [board.epd()]
        for move in line.split():
            board.push_san(move)
            names.append(board.epd())
        out[line] = names
    return out


def moves(table: pl.DataFrame, processes: int) -> pl.DataFrame:
    """One row for every half-move of every game."""
    table = table.with_columns(line=pl.col("plies").list.head(PLIES).list.join(" "))
    lines = table["line"].unique().sort().to_list()
    with Pool(processes) as pool:
        found = pool.map(positions, [lines[i::64] for i in range(64)], 1)
    steps = [
        (line, ply, move, before, after)
        for part in found
        for line, names in part.items()
        for ply, (move, (before, after)) in enumerate(
            zip(line.split(), pairwise(names), strict=True)
        )
    ]
    schema = ["line", "ply", "move", "before", "after"]
    return table.join(pl.DataFrame(steps, schema=schema, orient="row"), on="line")


def score(path: str, nodes: int, names: list[str]) -> list[tuple[str, float]]:
    """In pawns for White."""
    out = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for name in names:
            info = engine.analyse(chess.Board(f"{name} 0 1"), chess.engine.Limit(nodes=nodes))
            found = info.get("score")
            assert found is not None
            out.append((name, found.white().score(mate_score=3000) / 100))
    return out


def evaluate(played: pl.DataFrame, path: str, nodes: int, processes: int, out: Path) -> None:
    count = Counter(dict(played.group_by("after").len().iter_rows()))
    todo = [name for name, n in count.most_common() if n >= LEAST]
    if out.exists():
        known = pl.read_parquet(out)
        todo = [x for x in todo if x not in set(known["epd"])]
    print(f"{len(todo)} positions", flush=True)
    with Pool(processes) as pool:
        work = partial(score, path, nodes)
        found = pool.map(work, [todo[i : i + 20] for i in range(0, len(todo), 20)], 1)
    table = pl.DataFrame([x for y in found for x in y], schema=["epd", "pawns"], orient="row")
    if out.exists():
        table = pl.concat([known, table])
    table.write_parquet(out)


def results(played: pl.DataFrame) -> pl.DataFrame:
    """Points of each move for the player who made it, with an error that treats each player's games
    as one: of all games, and of those of either half of the players."""
    own = pl.when(pl.col("ply") % 2 == 0)
    rows = played.select(
        "before", "move", "after", "ply",
        points=own.then(pl.col("points")).otherwise(-pl.col("points")),
        name=own.then(pl.col("player")).otherwise(pl.col("black")),
        elo=own.then(pl.col("player_elo")).otherwise(pl.col("opp_elo")),
    ).with_columns(half=pl.col("name").hash(1) % 2)  # fmt: skip
    key = ["before", "move", "after"]
    each = rows.group_by(*key, "name", "half").agg(
        pl.len().alias("n"), pl.col("points").sum(), pl.col("ply").min(), pl.col("elo").sum()
    )
    n, points = pl.col("n"), pl.col("points")
    left = points - n * points.sum() / n.sum()
    return each.group_by(key).agg(
        pl.col("ply").min(),
        n.sum(),
        players=pl.len(),
        elo=pl.col("elo").sum() / n.sum(),
        points=points.sum() / n.sum(),
        error=(left**2).sum().sqrt() / n.sum(),
        **{f"n{h}": n.filter(pl.col("half") == h).sum() for h in range(2)},
        **{f"points{h}": points.filter(pl.col("half") == h).sum() for h in range(2)},
    )


def within(values: np.ndarray, weight: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Beyond the average of the moves in the same position."""
    total = np.bincount(group, weight)
    return values - (np.bincount(group, weight * values) / total)[group]


def shared(one: np.ndarray, two: np.ndarray, weight: np.ndarray) -> float:
    """What two sets of results have in common: the real differences, without chance."""
    return float(weight @ (one * two) / weight.sum())


def weights(games: np.ndarray) -> np.ndarray:
    return 1 / (REAL**2 + SPREAD**2 / games)


def rest(value: str) -> pl.Expr:
    """The average of the other moves in the position."""
    n, total = pl.col("n"), (pl.col(value) * pl.col("n")).sum().over("before")
    return (total - pl.col(value) * n) / (n.sum().over("before") - n)


def compare(found: pl.DataFrame, pawns: pl.DataFrame) -> pl.DataFrame:
    """Each common move against the other common ones in its position: `edge` in points, and
    `engine` in pawns for the player. `better` is what the edge is in either half of the players,
    and `chance` the share of false finds among moves with an edge as clear as this one."""
    table = found.filter(pl.col("n") >= LEAST, pl.col("n0") >= 20, pl.col("n1") >= 20)
    table = table.join(pawns, left_on="after", right_on="epd")
    table = table.filter(pl.len().over("before") >= 2).sort("before", "move")
    sign = pl.when(pl.col("ply") % 2 == 0).then(1).otherwise(-1)
    table = table.with_columns(pawns=sign * pl.col("pawns"))
    halves = {}
    for h in ("0", "1"):
        n, points = pl.col(f"n{h}"), pl.col(f"points{h}")
        others = (points.sum().over("before") - points) / (n.sum().over("before") - n)
        halves[f"edge{h}"] = points / n - others
    others = pl.col("n").sum().over("before") - pl.col("n")
    table = table.with_columns(
        others=others,
        edge=pl.col("points") - rest("points"),
        edge_error=(pl.col("error") ** 2 + SPREAD**2 / others).sqrt(),
        engine=pl.col("pawns") - rest("pawns"),
        loss=pl.col("pawns").max().over("before") - pl.col("pawns"),
        **halves,
    )
    z = (table["edge"] / table["edge_error"]).abs().to_numpy()
    p = np.array([math.erfc(x / math.sqrt(2)) for x in z])
    order = np.argsort(-p)
    rate = np.minimum.accumulate(p[order] * len(p) / np.arange(len(p), 0, -1))
    chance = np.empty_like(p)
    chance[order] = np.minimum(rate, 1)
    return table.with_columns(chance=pl.Series(chance))


def by_loss(table: pl.DataFrame) -> pl.DataFrame:
    """How moves score against the engine's favorite among the common ones, by what they give up."""
    first = pl.col("loss").arg_min()
    each = 1 / pl.col("both")
    return (
        table.with_columns(
            less=pl.col("points") - pl.col("points").get(first).over("before"),
            both=pl.col("error") ** 2 + (pl.col("error").get(first) ** 2).over("before"),
        )
        .filter(pl.col("loss") > 0)
        .with_columns(gives=(pl.col("loss") * 10).ceil() / 10)
        .group_by(up_to="gives")
        .agg(moves=pl.len(), points=(pl.col("less") * each).sum() / each.sum(),
            error=1 / each.sum().sqrt())
        .sort("up_to")
    )  # fmt: skip


def blitz(counts: Path, played: pl.DataFrame, table: pl.DataFrame) -> pl.DataFrame:
    """Results of the same moves on Lichess, from `transpositions.py collect`, by level and half."""
    length = pl.col("ply") + 1
    lines = (
        played.lazy()
        .join(table.lazy().select("before", "move"), on=["before", "move"], how="semi")
        .select("before", "move", white=pl.col("ply") % 2 == 0,
            line=pl.col("line").str.split(" ").list.head(length).list.join(" "))
        .unique()
    )  # fmt: skip
    parts = []
    for color in ("white", "black"):
        for file in sorted(counts.glob(f"main-{color}-*.parquet")):
            half = int(file.stem[-2:]) // BLITZ_HALF % 2
            own = lines.filter(pl.col("white") == (color == "white"))
            part = pl.scan_parquet(file).join(own, on="line").with_columns(half=pl.lit(half))
            parts.append(part.select("before", "move", "level", "half", "n", "s"))
    key = ["before", "move", "level"]
    sums = [
        pl.col(x).filter(pl.col("half") == h).sum().alias(f"{x}_{h}") for x in "ns" for h in (0, 1)
    ]
    return pl.concat(parts).group_by(key).agg(sums).collect(engine="streaming")


def guide(table: pl.DataFrame, other: pl.DataFrame) -> tuple[float, float, float]:
    """Points that masters gain for each point that a move gains in blitz, and its 95% range."""
    both = other.group_by("before", "move").agg(pl.col("n_0", "n_1", "s_0", "s_1").sum())
    joined = table.join(both, on=["before", "move"])
    joined = joined.filter(pl.col("n_0") >= LEAST, pl.col("n_1") >= LEAST)
    joined = joined.filter(pl.len().over("before") >= 2).sort("before", "move")
    group = joined["before"].rank("dense").to_numpy().astype(int) - 1
    weight = weights(joined["n"].to_numpy())
    halves = [(joined[f"s_{h}"] / joined[f"n_{h}"]).to_numpy() for h in (0, 1)]
    one, two, masters = (within(x, weight, group) for x in (*halves, joined["points"].to_numpy()))
    top = np.bincount(group, weight * masters * (one + two) / 2)
    bottom = np.bincount(group, weight * one * two)
    rng = np.random.default_rng(1)
    draws = rng.integers(0, len(top), (2000, len(top)))
    low, high = np.percentile(top[draws].sum(axis=1) / bottom[draws].sum(axis=1), [2.5, 97.5])
    return float(top.sum() / bottom.sum()), float(low), float(high)


def chosen(found: pl.DataFrame, path: Path) -> pl.DataFrame:
    """How the common moves of the repertoires do, on average, against the others of masters."""
    lines = pl.read_csv(path, infer_schema_length=None).with_columns(pl.col("after").fill_null(""))
    lines = lines.filter(pl.col("reached") >= SHOWN, pl.col("move").is_not_null())
    names = {line: x[-1] for line, x in positions(lines["after"].unique().to_list()).items()}
    lines = lines.with_columns(before=pl.col("after").replace_strict(names))
    lines = lines.unique(["color", "kind", "before", "move"])
    others = pl.col("n").sum().over("before") - pl.col("n")
    edges = found.with_columns(others=others, edge=pl.col("points") - rest("points"))
    edges = edges.filter(pl.col("n") >= LEAST, pl.col("others") >= LEAST).with_columns(
        weight=1 / (REAL**2 + pl.col("error") ** 2 + SPREAD**2 / pl.col("others"))
    )
    joined = lines.join(edges, on=["before", "move"], how="left")
    weight = pl.col("weight")
    return (
        joined.group_by("color", "kind")
        .agg(
            moves=pl.len(),
            common=weight.is_not_null().sum(),
            edge=(pl.col("edge") * weight).sum() / weight.sum(),
            edge_error=1 / weight.sum().sqrt(),
        )
        .sort("kind", "color", descending=True)
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["evaluate", "compare"])
    parser.add_argument("--games", type=Path, default=Path("data/masters/masters.parquet"))
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--nodes", type=int, default=400_000)
    parser.add_argument("--processes", type=int, default=5)
    parser.add_argument("--pawns", type=Path, default=Path("data/masters/pawns.parquet"))
    parser.add_argument("--counts", type=Path, help="blitz results, to compare with")
    parser.add_argument("--out", type=Path, default=Path("reports/transpositions"))
    args = parser.parse_args()
    played = moves(games(args.games), args.processes)
    if args.step == "evaluate":
        evaluate(played, args.stockfish, args.nodes, args.processes, args.pawns)
        return
    found = results(played)
    chosen(found, args.out / "lines.csv").write_csv(
        args.out / "masters-repertoires.csv", float_precision=3
    )
    table = compare(found, pl.read_parquet(args.pawns))
    lines = played.select(
        "before", after=pl.col("line").str.split(" ").list.head(pl.col("ply")).list.join(" ")
    )
    common = lines.group_by("before", "after").len().sort("len", "after", descending=True)
    names = common.unique("before", keep="first").select("before", line="after")
    columns = ["line", "move", "n", "others", "players", "elo", "pawns", "engine", "loss", "edge"]
    columns += ["edge_error", "edge0", "edge1", "chance"]
    shown = table.join(names, on="before").select(columns).sort("chance", "line", "move")
    shown.write_csv(args.out / "masters-moves.csv", float_precision=3)
    lost = by_loss(table)
    lost.write_csv(args.out / "masters-loss.csv", float_precision=3)
    print(lost)
    group = table["before"].rank("dense").to_numpy().astype(int) - 1
    weight = weights(table["n"].to_numpy())
    halves = [(table[f"points{h}"] / table[f"n{h}"]).to_numpy() for h in (0, 1)]
    real = shared(*(within(x, weight, group) for x in halves), weight)
    print(f"{table.height} moves in {group.max() + 1} positions, that really differ by "
        f"{math.sqrt(max(real, 0)):.2f} points (standard deviation)")  # fmt: skip
    for x in (0.1, 0.2, 0.3):
        share = table.filter(pl.col("loss") <= x)["n"].sum() / table["n"].sum()
        print(f"within {x} pawns of the best common move: {share:.1%}")
    if args.counts:
        other = blitz(args.counts, played, table)
        for name, part in {"everyone": other, "2200 and up": other.filter(level=3)}.items():
            each, low, high = guide(table, part)
            print(f"{name}, masters' points for one in blitz: {each:.2f}, {low:.2f} to {high:.2f}")


if __name__ == "__main__":
    main()
