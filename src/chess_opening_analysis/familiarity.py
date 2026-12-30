"""Is a move's edge a surprise effect? Does it shrink against opponents who know the move?

For each decision, counts how often the opponent had already faced the same choice at the same
node, and how often they had been at the node at all. Opponents are paired by rating, not by
what they have faced. Uses the training months, with experience counted from the history month.

    split --month 2025-07 [--part 1/2]  find decisions and opponents, in buckets of opponents
    face --bucket 3                     count each opponent's experience; buckets of players
    summarize --bucket 3                sums per player, node, choice and level of experience
    estimate                            edges by experience, within players
"""

import argparse
import shutil
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.db import connect, fetch_row
from chess_opening_analysis.expected import CONTROL, DIFF
from chess_opening_analysis.feasibility import BAND, BANDS
from chess_opening_analysis.nodes import NODE_PARAMETERS, PRIOR_GAMES, node_games_sql

FILES_AT_ONCE = 6
PLAYERS_AT_ONCE = 4000
FIRST_NODES = ("white_move_1", "black_vs_e4", "black_vs_d4")

# x: log(1 + times the opponent faced this choice), z: the same for the node, whatever the
# choice, p: log(1 + the player's own earlier games with the choice), r: score minus expected.
PAIRS = ("xx", "zz", "pp", "xz", "xp", "zp", "rx", "rz", "rp")


def player_bucket(column: str) -> str:
    return f"('0x' || left(md5({column}), 8))::BIGINT % $buckets AS bucket"


def split(
    files: Sequence[Path], out: Path, buckets: int, train: bool, model: Path, memory_limit: str
) -> None:
    """Decisions with both players' names. Both rows of a game are always in the same file."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    # History games only count towards experience.
    details = (
        "player_elo, score - expected AS residual"
        if train
        else "NULL::SMALLINT AS player_elo, NULL::DOUBLE AS residual"
    )
    games = """(
        SELECT a.*, b.player AS opponent
        FROM read_parquet($files, hive_partitioning = false) a
        JOIN (SELECT game_id, color AS other, player
            FROM read_parquet($files, hive_partitioning = false)) b
            ON a.game_id = b.game_id AND a.color <> b.other
    )"""
    columns = f"""player, opponent, timestamp, score, player_elo, color,
        {CONTROL} AS control, {DIFF} AS diff"""
    with connect(memory_limit) as con:
        for i in range(0, len(files), FILES_AT_ONCE):
            paths = [str(path) for path in files[i : i + FILES_AT_ONCE]]
            pairs = fetch_row(
                con,
                f"""SELECT count(*) AS joined,
                    (SELECT count(*) FROM read_parquet($files, hive_partitioning = false)) AS rows
                FROM {games}""",
                {"files": paths},
            )
            if pairs["joined"] != pairs["rows"]:
                raise ValueError(f"{pairs['rows'] - pairs['joined']} games lack an opponent")
            con.execute(
                f"""COPY (
                    SELECT player, opponent, node, choice, timestamp, {details},
                        {player_bucket("opponent")}
                    FROM ({node_games_sql(games, columns)}) d
                    JOIN read_parquet($expected) e USING (color, control, diff)
                ) TO '{out}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (bucket),
                    FILENAME_PATTERN 'files_{i:03}_{{i}}', OVERWRITE_OR_IGNORE)""",
                NODE_PARAMETERS
                | {
                    "files": paths,
                    "buckets": buckets,
                    "expected": str(model / "expected.parquet"),
                },
            )


def face(splits: Path, bucket: int, out: Path, buckets: int, memory_limit: str) -> None:
    """Add what each opponent had seen before the game, and divide among buckets of players."""
    folder = out / f"opponents-{bucket}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    # Only earlier games count, so games in the same second do not count each other.
    faced = PRIOR_GAMES.replace("player", "opponent")
    seen = faced.replace("opponent, node, choice", "opponent, node")
    files = [str(path) for path in sorted(splits.glob(f"*/bucket={bucket}/*.parquet"))]
    with connect(memory_limit) as con:
        con.execute(
            f"""COPY (
                SELECT player, node, choice, timestamp, player_elo, residual,
                    {faced} AS faced, {seen} AS seen, {player_bucket("player")}
                FROM read_parquet($files, hive_partitioning = false)
            ) TO '{folder}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (bucket),
                OVERWRITE_OR_IGNORE)""",
            {"files": files, "buckets": buckets},
        )


def summarize(
    faced: Path, bucket: int, out: Path, settings: config.Familiarity, memory_limit: str
) -> None:
    """Sums for training games. A player's band is their median Elo in those months."""
    out.mkdir(parents=True, exist_ok=True)
    files = [str(path) for path in sorted(faced.glob(f"*/bucket={bucket}/*.parquet"))]
    level = " + ".join(f"(faced >= {edge})::INT" for edge in settings.levels)
    sums = ", ".join(f"sum({a} * {b}) AS {a}{b}" for a, b in PAIRS)
    with connect(memory_limit) as con:
        con.execute(
            f"CREATE VIEW decisions AS FROM read_parquet({files}, hive_partitioning = false)"
        )
        con.execute(
            f"""CREATE TABLE bands AS SELECT player, {BAND} AS band FROM decisions
            WHERE residual IS NOT NULL AND node IN {FIRST_NODES} GROUP BY player"""
        )
        con.execute(
            f"""COPY (
                SELECT node, band, player, choice, {level} AS level, count(*) AS games,
                    sum(x) AS x, sum(z) AS z, sum(p) AS p, sum(r) AS r, {sums}
                FROM (
                    SELECT node, player, choice, faced, residual AS r,
                        ln(1 + faced) AS x, ln(1 + seen) AS z, ln(1 + {PRIOR_GAMES}) AS p
                    FROM decisions
                ) JOIN bands USING (player)
                WHERE r IS NOT NULL
                GROUP BY ALL
            ) TO '{out}/{bucket:03}.parquet' (FORMAT parquet, COMPRESSION zstd)"""
        )


def invert(cross: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The inverse without columns that earlier ones explain, and which those are.

    Rare choices can lack any variation in experience, so that their slope is unknown.
    Rows and columns of dropped ones are zero in the inverse.
    """
    scale = np.sqrt(np.diag(cross))
    scale = np.where(scale > 0, scale, 1)
    scaled = cross / scale / scale[:, None]
    left, dropped = scaled.copy(), np.zeros(len(cross), bool)
    for i in range(len(cross)):
        if left[i, i] < 1e-8:
            dropped[i] = True
            continue
        left -= np.outer(left[:, i], left[i]) / left[i, i]
    kept = np.flatnonzero(~dropped)
    inverse = np.zeros_like(cross)
    inverse[np.ix_(kept, kept)] = np.linalg.inv(scaled[np.ix_(kept, kept)])
    return inverse / scale / scale[:, None], dropped


def least_squares(
    cell: pl.DataFrame, groups: int, slopes: bool
) -> tuple[np.ndarray, np.ndarray, np.ndarray, pl.Series]:
    """Residual ~ group + [group x x] + z + p + player effect, from sums by player and group.

    `cell` has a `code` from 0 to `groups` - 1, and group 0 is the reference. Returns the
    coefficients (groups 1 and up; then with `slopes` the x slope of every group; z; p), each
    player's part of their error, the sums per player and group, and the players.
    """
    names = ["games", "x", "z", "p", "r", *PAIRS]
    cell = cell.group_by("player", "code").agg(pl.col(names).sum())
    cell = cell.filter(pl.len().over("player") > 1)
    players = cell["player"].unique().sort()
    sums = np.zeros((len(players), groups, len(names)))
    sums[players.search_sorted(cell["player"]).to_numpy(), cell["code"].to_numpy()] = cell.select(
        names
    ).to_numpy()
    at = {name: i for i, name in enumerate(names)}
    size = 2 * groups + 2 if slopes else groups + 2
    group = np.arange(groups)

    def products(part: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """X'X and X'y of each player, after taking out the player's means."""
        cross = np.zeros((len(part), size, size))
        column = np.zeros((len(part), size))
        moment = np.zeros((len(part), size))
        blocks = [(group, "games", "")]
        if slopes:
            blocks.append((group + groups, "x", "x"))
        z, p = size - 2, size - 1
        for index, first, variable in blocks:
            column[:, index] = part[:, :, at[first]]
            moment[:, index] = part[:, :, at["r" + variable]]
            for other, name in ((z, "z"), (p, "p")):
                value = part[:, :, at[variable + name]]
                cross[:, index, other] = cross[:, other, index] = value
        cross[:, group, group] = part[:, :, at["games"]]
        if slopes:
            cross[:, group + groups, group + groups] = part[:, :, at["xx"]]
            cross[:, group, group + groups] = part[:, :, at["x"]]
            cross[:, group + groups, group] = part[:, :, at["x"]]
        for index, name in ((z, "z"), (p, "p")):
            column[:, index] = part[:, :, at[name]].sum(axis=1)
            moment[:, index] = part[:, :, at["r" + name]].sum(axis=1)
            cross[:, index, index] = part[:, :, at[name * 2]].sum(axis=1)
        cross[:, z, p] = cross[:, p, z] = part[:, :, at["zp"]].sum(axis=1)
        games = part[:, :, at["games"]].sum(axis=1)
        total = part[:, :, at["r"]].sum(axis=1)
        cross -= column[:, :, None] * column[:, None] / games[:, None, None]
        moment -= column * (total / games)[:, None]
        return cross[:, 1:, 1:], moment[:, 1:]  # without the reference

    parts = [sums[i : i + PLAYERS_AT_ONCE] for i in range(0, len(sums), PLAYERS_AT_ONCE)]
    cross_total, moment_total = np.zeros((size - 1, size - 1)), np.zeros(size - 1)
    for part in parts:
        cross, moment = products(part)
        cross_total += cross.sum(axis=0)
        moment_total += moment.sum(axis=0)
    bread, dropped = invert(cross_total)
    beta = bread @ moment_total
    beta[dropped] = np.nan
    influence = np.concatenate(
        [(moment - cross @ np.nan_to_num(beta)) @ bread for cross, moment in map(products, parts)]
    )
    games, clusters = sums[:, :, 0].sum(), len(players)
    correction = clusters / (clusters - 1) * (games - 1) / (games - size)
    return beta, influence * np.sqrt(correction), sums[:, :, : names.index("r")], players


def edges(cell: pl.DataFrame, choices: int) -> tuple[np.ndarray, np.ndarray, pl.Series]:
    """For each choice, columns of MEASURES, and each player's part of their errors."""
    beta, influence, sums, players = least_squares(cell, choices, slopes=True)
    totals = sums.sum(axis=0)
    known = totals[:, 1] / totals[:, 0]  # average x of each choice
    effects = np.eye(len(beta))[: choices - 1]
    slopes = np.eye(len(beta))[choices - 1 : 2 * choices - 1]
    # A choice needs its own effect and slope, and the slope of the reference.
    bad = np.isnan(beta)
    unknown = bad[: choices - 1] | bad[choices : 2 * choices - 1] | bad[choices - 1]
    others = np.arange(1, choices)
    now = effects + known[others, None] * slopes[1:] - known[0] * slopes[0]
    surprise = (known[0] - known[others])[:, None] * slopes[1:]
    weights = np.stack([now, now + surprise, -surprise, slopes[1:]], axis=1)
    value = weights @ np.nan_to_num(beta)
    value[unknown] = np.nan
    return value, np.tensordot(influence, weights, axes=(1, 2)), players


# now: edge over the reference with the experience opponents really have.
# known: edge if opponents had faced the choice as often as they have faced the reference.
# surprise: the difference, the part of the edge that familiarity would remove.
# slope: change in score for each unit of log(1 + times faced).
MEASURES = ("now", "known", "surprise", "slope")


class Pool:
    """Weighted averages over cells, adding up each player's errors before squaring."""

    def __init__(self) -> None:
        self.values: dict[str, list[tuple[float, np.ndarray]]] = {}
        self.errors: dict[str, list[pl.DataFrame]] = {}

    def add(
        self, group: str, weight: np.ndarray, value: np.ndarray, error: np.ndarray, who: pl.Series
    ) -> None:
        """`value` is choice x measure, `error` player x choice x measure."""
        self.values.setdefault(group, []).append((weight.sum(), weight @ value))
        total = np.tensordot(error, weight, axes=(1, 0))
        self.errors.setdefault(group, []).append(
            pl.DataFrame({"player": who}).hstack(pl.DataFrame(total, orient="row"))
        )

    def result(self, measures: Sequence[str]) -> pl.DataFrame:
        rows = []
        for group, values in self.values.items():
            weight = sum(w for w, _ in values)
            mean = np.sum([v for _, v in values], axis=0) / weight
            errors = (
                pl.concat(self.errors[group]).group_by("player").agg(pl.exclude("player").sum())
            )
            se = np.sqrt(np.square(errors.drop("player").to_numpy()).sum(axis=0)) / weight
            row: dict[str, object] = {"group": group, "games": int(weight)}
            for i, name in enumerate(measures):
                row |= {name: mean[i], f"{name}_se": se[i]}
            rows.append(row)
        return pl.DataFrame(rows)


def estimate(
    summary: Path, out: Path, settings: config.Familiarity, model: Path, buckets: int
) -> None:
    files = sorted(summary.glob("*.parquet"))
    if len(files) != buckets:
        raise ValueError(f"{len(files)} of {buckets} buckets in {summary}")
    out.mkdir(parents=True, exist_ok=True)
    estimates = pl.read_csv(model / "estimates.csv")
    levels = [f"level_{i}" for i in range(len(settings.levels) + 1)]
    pool, by_level, rows = Pool(), Pool(), []
    for (node, band), frozen in estimates.group_by("node", "band", maintain_order=True):
        if not frozen["enough_data"].any():
            continue
        # The choices and reference of Phase 2. All others share the last code.
        names = [frozen["reference"][0], *frozen["choice"]]
        codes = {name: i for i, name in enumerate(names)}
        cell = (
            pl.scan_parquet(files)
            .filter(node=node, band=BANDS.index(str(band)))
            .with_columns(
                code=pl.col("choice").replace_strict(
                    codes, default=len(names), return_dtype=pl.Int64
                )
            )
            .collect()
        )
        choices = int(cell["code"].max()) + 1  # pyright: ignore[reportArgumentType]
        value, error, players = edges(cell, choices)
        wanted = frozen["enough_data"].to_numpy()
        known = np.zeros(len(wanted), bool)
        known[: len(value)] = np.isfinite(value[: len(wanted)]).all(axis=1)
        for k in np.flatnonzero(wanted & ~known):
            print(f"left out {node} {band} {names[k + 1]}: experience does not vary enough")
        kept = np.flatnonzero(wanted & known)
        if not len(kept):
            continue
        compared = cell.filter(pl.col("code").n_unique().over("player") > 1)
        games = np.bincount(
            compared["code"].to_numpy(), compared["games"].to_numpy(), choices
        ).astype(float)
        faced = np.bincount(compared["code"].to_numpy(), compared["x"].to_numpy(), choices) / games
        for group in ("all nodes", str(node), f"{node} {band}", f"band {band}"):
            pool.add(group, games[kept + 1], value[kept], error[:, kept], players)
        for k in kept:
            row: dict[str, object] = {"node": node, "band": band, "choice": names[k + 1]}
            row |= {"games": int(games[k + 1]), "share": frozen["share"][int(k)]}
            row |= {"faced": np.expm1(faced[k + 1]), "reference_faced": np.expm1(faced[0])}
            for i, name in enumerate(MEASURES):
                se = float(np.sqrt(np.square(error[:, k, i]).sum()))
                row |= {name: value[k, i], f"{name}_se": se}
            rows.append(row)

        # The same without assuming a straight line: a separate effect for each level of
        # experience. Choices need enough games at every level, so that levels compare alike.
        count = np.zeros((choices, len(levels)))
        np.add.at(
            count,
            (compared["code"].to_numpy(), compared["level"].to_numpy()),
            compared["games"].to_numpy(),
        )
        full = [k for k in kept if count[k + 1].min() >= settings.min_level_games]
        if not full:
            continue
        # Code 0 is the reference at any level; then every other choice and level.
        occupied = np.flatnonzero(count[1:].ravel() > 0)
        position = np.full(count[1:].size, -1)
        position[occupied] = np.arange(1, len(occupied) + 1)
        place = (pl.col("code") - 1) * len(levels) + pl.col("level")
        split_cell = compared.with_columns(
            code=pl.when(pl.col("code") == 0)
            .then(0)
            .otherwise(
                place.replace_strict(
                    dict(enumerate(position.tolist())), default=0, return_dtype=pl.Int64
                )
            )
        )
        beta, influence, _, players = least_squares(split_cell, len(occupied) + 1, slopes=False)
        index = np.array(
            [[position[k * len(levels) + i] - 1 for i in range(len(levels))] for k in full]
        )
        usable = np.isfinite(beta[index]).all(axis=1)
        if not usable.any():
            continue
        index, weight = index[usable], games[np.array(full) + 1][usable]
        for group in ("all nodes", str(node)):
            by_level.add(group, weight, beta[index], influence[:, index], players)

    pool.result(MEASURES).write_csv(out / "pooled.csv", float_precision=6)
    by_level.result(levels).write_csv(out / "levels.csv", float_precision=6)
    pl.DataFrame(rows).write_csv(out / "choices.csv", float_precision=6)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["split", "face", "summarize", "estimate"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=12)
    parser.add_argument("--month")
    parser.add_argument("--part", default="1/1", help="names the output; use as for fetching")
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    training, settings = cfg.phase2, cfg.familiarity
    assert training is not None and settings is not None
    memory = args.memory_limit or cfg.memory_limit
    folder, model = args.data_dir / "familiarity", Path(settings.model)

    if args.step == "split":
        if args.month not in (training.history, *training.train):
            parser.error(f"{args.month} is not a history or training month")
        files = sorted((args.data_dir / f"games/month={args.month}").glob("*.parquet"))
        out = folder / "split" / f"{args.month}-{args.part.replace('/', '-of-')}"
        split(files, out, args.buckets, args.month in training.train, model, memory)
    elif args.step == "face":
        face(folder / "split", args.bucket, folder / "faced", args.buckets, memory)
    elif args.step == "summarize":
        summarize(folder / "faced", args.bucket, folder / "summary", settings, memory)
    else:
        estimate(folder / "summary", folder / "results", settings, model, args.buckets)


if __name__ == "__main__":
    main()
