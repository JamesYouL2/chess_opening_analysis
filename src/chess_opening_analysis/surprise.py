"""Is a move's edge a surprise effect? A comparison that allows for who the opponents are.

Opponents who have often faced a move differ in other ways: they play more, and play in other
circles. So this asks how an opponent's experience with a move changes the score when a player
makes it, over and above how the same experience changes it when they make the usual move
instead. The second part is a placebo: knowing a move that is not played cannot help.

Starts from the output of `chess-opening-familiarity split`.

    face --bucket 3       count each opponent's experience with every choice
    summarize --bucket 3  sums per player and pair of choice and usual move
    estimate              edges by experience, within players
"""

import argparse
import shutil
from itertools import combinations_with_replacement
from pathlib import Path

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.db import connect
from chess_opening_analysis.familiarity import FIRST_NODES, Pool, invert, player_bucket
from chess_opening_analysis.feasibility import BAND, BANDS
from chess_opening_analysis.nodes import PRIOR_GAMES

PLAYERS_AT_ONCE = 20_000

# one: 1, x: log(1 + times the opponent faced the choice, played now or not), n: never faced it,
# z: log(1 + times at the node), w: z squared, p: log(1 + the player's own earlier games with
# the move they made), r: score minus expected.
VARIABLES: tuple[str, ...] = ("one", "x", "n", "z", "w", "p", "r")
PRODUCTS = tuple(combinations_with_replacement(VARIABLES, 2))

# Columns of the regression: a variable, and whether it only counts in games with the choice.
# Those also hold for z, so that active opponents may handle all less common moves differently.
CONTROLS = (("z", False), ("z", True), ("w", False), ("w", True), ("p", False))
BY_AMOUNT = (("one", True), ("x", True), ("x", False), *CONTROLS)
BY_FIRST_TIME = (("one", True), ("n", True), ("n", False), *CONTROLS)

# now: edge over the usual move with the experience opponents really have.
# known: edge if opponents had faced the choice as often as the usual move.
# surprise: now minus known, the part of the edge that familiarity would remove.
# slope: change in the edge for each unit of log(1 + times faced).
# placebo: the same change in score when the usual move is played instead.
# first: how much larger the edge is when the opponent has never faced the choice.
MEASURES: tuple[str, ...] = ("now", "known", "surprise", "slope", "placebo", "first")


def compared(model: Path) -> pl.DataFrame:
    """Per node, the usual move and the choices with enough data in any band."""
    frame = pl.read_csv(model / "estimates.csv").filter("enough_data")
    nodes = frame.group_by("node", maintain_order=True).agg(
        pl.col("reference").unique(), pl.col("choice").unique().sort().alias("choices")
    )
    if (nodes["reference"].list.len() != 1).any():
        raise ValueError("the usual move must be the same in every band")
    return nodes.with_columns(pl.col("reference").list.first())


def face(splits: Path, bucket: int, out: Path, buckets: int, model: Path, memory: str) -> None:
    """Add what each opponent had faced before the game, and divide among buckets of players.

    `faced` lists the counts for the usual move and then every choice if the usual move was
    played, and only the count of the choice itself if that was played.
    """
    folder = out / f"opponents-{bucket}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    nodes = compared(model)
    longest = int(nodes["choices"].list.len().max()) + 1  # pyright: ignore[reportArgumentType, reportOperatorIssue]
    counts = ", ".join(
        f"count(*) FILTER (choice = moves[{i + 1}]) OVER earlier" for i in range(longest)
    )
    files = [str(path) for path in sorted(splits.glob(f"*/bucket={bucket}/*.parquet"))]
    with connect(memory) as con:
        con.execute("CREATE TABLE nodes (node VARCHAR, moves VARCHAR[])")
        con.executemany(
            "INSERT INTO nodes VALUES (?, ?)",
            [[r["node"], [r["reference"], *r["choices"]]] for r in nodes.iter_rows(named=True)],
        )
        # Only earlier games count, so games in the same second do not count each other.
        con.execute(
            f"""COPY (
                SELECT player, node, choice, timestamp, player_elo, residual, seen,
                    CASE WHEN residual IS NULL OR place IS NULL THEN NULL
                        WHEN place = 1 THEN counts[:len(moves)]
                        ELSE [counts[place]] END::INTEGER[] AS faced,
                    {player_bucket("player")}
                FROM (
                    SELECT *, list_position(moves, choice) AS place,
                        [{counts}] AS counts, count(*) OVER earlier AS seen
                    FROM read_parquet($files, hive_partitioning = false) JOIN nodes USING (node)
                    WINDOW earlier AS (PARTITION BY opponent, node ORDER BY timestamp
                        RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 1 SECOND PRECEDING)
                )
                WHERE residual IS NOT NULL OR place IS NOT NULL
            ) TO '{folder}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (bucket),
                OVERWRITE_OR_IGNORE)""",
            {"files": files, "buckets": buckets},
        )


def summarize(faced: Path, bucket: int, out: Path, model: Path, memory: str) -> None:
    """Sums over training games, for players who made both moves of a pair."""
    out.mkdir(parents=True, exist_ok=True)
    files = [str(path) for path in sorted(faced.glob(f"*/bucket={bucket}/*.parquet"))]
    sums = ", ".join(f"sum({a} * {b}) AS {a}_{b}" for a, b in PRODUCTS)
    with connect(memory) as con:
        con.execute("CREATE TABLE nodes (node VARCHAR, usual VARCHAR, choices VARCHAR[])")
        con.executemany("INSERT INTO nodes VALUES (?, ?, ?)", compared(model).rows())
        con.execute(
            f"CREATE VIEW decisions AS FROM read_parquet({files}, hive_partitioning = false)"
        )
        con.execute(
            f"""CREATE TABLE bands AS SELECT player, {BAND} AS band FROM decisions
            WHERE residual IS NOT NULL AND node IN {FIRST_NODES} GROUP BY player"""
        )
        con.execute(
            f"""COPY (
                WITH games AS (
                    SELECT node, player, choice, residual AS r, seen, faced,
                        ln(1 + {PRIOR_GAMES}) AS p
                    FROM decisions
                ), pairs AS (
                    SELECT node, player, choice, true AS played, r, seen, p,
                        faced[1] AS faced, faced[1] AS own
                    FROM games JOIN nodes USING (node)
                    WHERE faced IS NOT NULL AND choice <> usual
                    UNION ALL
                    SELECT node, player, unnest(choices), false, r, seen, p,
                        unnest(faced[2:]), faced[1]
                    FROM games JOIN nodes USING (node)
                    WHERE faced IS NOT NULL AND choice = usual
                )
                SELECT node, band, choice, player, played, sum(own) AS own, {sums}
                FROM (
                    SELECT node, player, choice, played, r, p, ln(1 + own) AS own, 1::DOUBLE AS one,
                        ln(1 + faced) AS x, (faced = 0)::DOUBLE AS n,
                        ln(1 + seen) AS z, ln(1 + seen) ** 2 AS w
                    FROM pairs
                ) JOIN bands USING (player)
                GROUP BY node, band, choice, player, played
                QUALIFY count(*) OVER (PARTITION BY node, choice, player) = 2
                ORDER BY node, band, choice
            ) TO '{out}/{bucket:03}.parquet' (FORMAT parquet, COMPRESSION zstd)"""
        )


def least_squares(
    sums: np.ndarray, terms: tuple[tuple[str, bool], ...]
) -> tuple[np.ndarray, np.ndarray]:
    """r ~ terms + player effect. Coefficients, and each player's part of their errors.

    `sums` is player x (usual move, choice) x VARIABLES x VARIABLES. Coefficients that cannot
    be estimated are missing.
    """
    where = np.array([VARIABLES.index(name) for name, _ in terms] + [VARIABLES.index("r")])
    sides = np.array([[not only for _, only in terms] + [True], [True] * (len(terms) + 1)])
    one = VARIABLES.index("one")
    parts = []
    for start in range(0, len(sums), PLAYERS_AT_ONCE):
        part = sums[start : start + PLAYERS_AT_ONCE]
        cross = np.zeros((len(part), len(where), len(where)))
        column = np.zeros((len(part), len(where)))
        for side in (0, 1):
            cross += part[:, side][:, where[:, None], where] * np.outer(sides[side], sides[side])
            column += part[:, side][:, where, one] * sides[side]
        games = part[:, :, one, one].sum(axis=1)
        cross -= column[:, :, None] * column[:, None] / games[:, None, None]
        parts.append(cross)
    cross = np.concatenate(parts)
    bread, dropped = invert(cross[:, :-1, :-1].sum(axis=0))
    beta = bread @ cross[:, :-1, -1].sum(axis=0)
    influence = (cross[:, :-1, -1] - cross[:, :-1, :-1] @ beta) @ bread
    beta[dropped] = np.nan
    games, players = sums[:, :, one, one].sum(), len(sums)
    correction = players / (players - 1) * (games - 1) / (games - len(terms) - 1)
    return beta, influence * np.sqrt(correction)


def contrast(pair: pl.DataFrame) -> tuple[np.ndarray, np.ndarray, pl.Series, dict[str, float]]:
    """MEASURES for one choice, each player's part of their errors, the players, and averages."""
    pair = pair.sort("player", "played")
    players = pair["player"].gather_every(2)
    if pair["played"].to_list() != [False, True] * len(players):
        raise ValueError("every player needs both moves of the pair")
    sums = np.zeros((len(pair), len(VARIABLES), len(VARIABLES)))
    for a, b in PRODUCTS:
        i, j = VARIABLES.index(a), VARIABLES.index(b)
        sums[:, i, j] = sums[:, j, i] = pair[f"{a}_{b}"].to_numpy()
    sums = sums.reshape(len(players), 2, len(VARIABLES), len(VARIABLES))
    totals = sums.sum(axis=0)[:, 0]  # side x variable
    average = dict(zip(VARIABLES, totals[1] / totals[1, 0], strict=True))
    usual = pair.filter(~pl.col("played"))["own"].to_numpy().sum() / totals[0, 0]

    amount, amount_error = least_squares(sums, BY_AMOUNT)
    first, first_error = least_squares(sums, BY_FIRST_TIME)
    slope = np.array([term == ("x", True) for term in BY_AMOUNT], float)
    placebo = np.array([term == ("x", False) for term in BY_AMOUNT], float)
    now = np.array([average[name] if only else 0.0 for name, only in BY_AMOUNT])
    known = now + (usual - average["x"]) * slope
    weights = np.stack([now, known, now - known, slope, placebo], axis=1)
    value = np.append(amount @ weights, first[1])  # missing if any coefficient is
    error = np.column_stack([amount_error @ weights, first_error[:, 1]])
    averages = {
        "games": totals[1, 0],
        "faced": float(np.expm1(average["x"])),
        "reference_faced": float(np.expm1(usual)),
        "never_faced": average["n"],
    }
    return value, error, players, averages


def estimate(summary: Path, out: Path, model: Path, buckets: int) -> None:
    files = sorted(summary.glob("*.parquet"))
    if len(files) != buckets:
        raise ValueError(f"{len(files)} of {buckets} buckets in {summary}")
    out.mkdir(parents=True, exist_ok=True)
    pool, rows = Pool(), []
    frozen = pl.read_csv(model / "estimates.csv").filter("enough_data")
    for node, band, choice, share in frozen.select("node", "band", "choice", "share").iter_rows():
        pair = (
            pl.scan_parquet(files)
            .filter(node=node, band=BANDS.index(band), choice=choice)
            .collect()
        )
        value, error, players, averages = contrast(pair)
        if not np.isfinite(value).all():
            print(f"left out {node} {band} {choice}: experience does not vary enough")
            continue
        weight = np.array([averages["games"]])
        for group in ("all nodes", node, f"band {band}", f"{node} {band}"):
            pool.add(group, weight, value[None], error[:, None], players)
        row = {"node": node, "band": band, "choice": choice, "share": share} | averages
        se = np.sqrt(np.square(error).sum(axis=0))
        for name, v, e in zip(MEASURES, value, se, strict=True):
            row |= {name: float(v), f"{name}_se": float(e)}
        rows.append(row)
    pool.result(MEASURES).write_csv(out / "pooled.csv", float_precision=6)
    pl.DataFrame(rows).write_csv(out / "choices.csv", float_precision=6)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["face", "summarize", "estimate"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=12)
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    assert cfg.familiarity is not None
    memory, model = args.memory_limit or cfg.memory_limit, Path(cfg.familiarity.model)
    splits, folder = args.data_dir / "familiarity/split", args.data_dir / "surprise"
    if args.step == "face":
        face(splits, args.bucket, folder / "faced", args.buckets, model, memory)
    elif args.step == "summarize":
        summarize(folder / "faced", args.bucket, folder / "summary", model, memory)
    else:
        estimate(folder / "summary", folder / "results", model, args.buckets)


if __name__ == "__main__":
    main()
