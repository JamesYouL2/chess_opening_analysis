"""Phase 4: are there reliable axes of playing style?

Uses the history month only, never results of games, and keeps White and Black games apart, so
that later a player's style with one color can be compared with their choices with the other.

    features [--part 1/8]   style features of every game, divided among buckets of players
    summarize --bucket 3    each player's averages, compared with others in the same opening
    axes                    adjust for Elo, find the main axes and measure their reliability
"""

import argparse
import shutil
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import polars as pl
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer

from chess_opening_analysis import config
from chess_opening_analysis.db import connect
from chess_opening_analysis.expected import CONTROL
from chess_opening_analysis.style import FEATURES, game_features

COLORS = ("white", "black")


def file_features(path: Path, out: Path, horizon: int) -> None:
    """One row per player-game that lasted at least `horizon` moves."""
    games = (
        pl.scan_parquet(path)
        .filter(pl.col("n_plies") >= 2 * horizon)
        .select("game_id", "player", "color", "player_elo", "time_control", "timestamp", "moves")
        .collect()
    )
    if games["moves"].null_count():
        raise ValueError(f"{path} has no full move lists; fetch it with --keep-moves")
    rows = [
        game_features(moves, color == "white", horizon)
        for moves, color in games.select("moves", "color").iter_rows()
    ]
    features = pl.DataFrame(
        rows, schema=dict.fromkeys(FEATURES, pl.Float32), orient="row", infer_schema_length=None
    )
    # Four plies: the moves that make a family, such as "e4 c5 Nf3 d6".
    family = pl.col("moves").str.split(" ").list.head(4).list.join(" ")
    games = games.with_columns(family=family).drop("moves")
    pl.concat([games, features], how="horizontal").write_parquet(out)


def features(
    files: Sequence[Path], out: Path, buckets: int, horizon: int, workers: int, memory_limit: str
) -> None:
    """Write `out/bucket=N/` and the totals of each opening family in `out/cells.parquet`."""
    shutil.rmtree(out, ignore_errors=True)
    parts = out / "parts"
    parts.mkdir(parents=True)
    # Spawned, because forking after Polars has started its threads can deadlock.
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        list(
            pool.map(
                file_features, files, [parts / path.name for path in files], [horizon] * len(files)
            )
        )
    totals = ", ".join(f"count({f}) AS n_{f}, sum({f}::DOUBLE) AS {f}" for f in FEATURES)
    with connect(memory_limit) as con:
        source = f"read_parquet('{parts}/*.parquet')"
        con.execute(
            f"""COPY (
                SELECT color, {CONTROL} AS control, family, count(*) AS games, {totals}
                FROM {source} GROUP BY ALL
            ) TO '{out}/cells.parquet' (FORMAT parquet)"""
        )
        con.execute(
            f"""COPY (
                SELECT player, color, player_elo, {CONTROL} AS control, family, timestamp,
                    -- A coin flip that does not depend on when the game was played.
                    ('0x' || left(md5(game_id), 1))::INT % 2 AS half,
                    {", ".join(FEATURES)},
                    ('0x' || left(md5(player), 8))::BIGINT % $buckets AS bucket
                FROM {source}
            ) TO '{out}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (bucket),
                OVERWRITE_OR_IGNORE)""",
            {"buckets": buckets},
        )
    shutil.rmtree(parts)


def summarize(
    splits: Path, bucket: int, out: Path, settings: config.Phase4, memory_limit: str
) -> None:
    """Average difference from other games with the same opening, color and time control.

    One row per player, color, random half and half in time, so that halves can be compared.
    """
    out.mkdir(parents=True, exist_ok=True)
    # The usual game in each cell. Rare families are described by two plies, or together.
    means = ", ".join(f"sum({f}) / sum(n_{f}) AS mean_{f}" for f in FEATURES)
    differences = ", ".join(
        f"count({f}) AS n_{f}, sum({f}::DOUBLE - mean_{f}) AS {f}" for f in FEATURES
    )
    with connect(memory_limit) as con:
        con.execute(f"CREATE VIEW cells AS FROM read_parquet('{splits}/*/cells.parquet')")
        con.execute(
            """CREATE TABLE families AS
            WITH four AS (
                SELECT color, family, sum(games) AS games,
                    array_to_string(string_split(family, ' ')[1:2], ' ') AS two
                FROM cells GROUP BY ALL
            ), shares AS (
                SELECT *, games / sum(games) OVER (PARTITION BY color) AS four_share,
                    sum(games) OVER (PARTITION BY color, two)
                        / sum(games) OVER (PARTITION BY color) AS two_share
                FROM four
            )
            SELECT color, family, CASE WHEN four_share >= $share THEN family
                WHEN two_share >= $share THEN two ELSE 'other' END AS name
            FROM shares""",
            {"share": settings.family_share},
        )
        con.execute(
            f"""CREATE TABLE usual AS
            SELECT color, control, name, {means}
            FROM cells JOIN families USING (color, family) GROUP BY ALL"""
        )
        con.execute(
            f"""COPY (
                SELECT player, color, half, late, count(*) AS games,
                    sum(player_elo)::DOUBLE AS elo, {differences}
                FROM (
                    SELECT *, row_number() OVER (own ORDER BY timestamp, family)
                        > count(*) OVER own / 2 AS late
                    FROM read_parquet($files, hive_partitioning = false)
                    WINDOW own AS (PARTITION BY player, color)
                )
                JOIN families USING (color, family)
                JOIN usual USING (color, control, name)
                GROUP BY player, color, half, late
            ) TO '{out}/{bucket:03}.parquet' (FORMAT parquet, COMPRESSION zstd)""",
            {"files": [str(p) for p in sorted(splits.glob(f"*/bucket={bucket}/*.parquet"))]},
        )


def averages(rows: pl.DataFrame, players: pl.Series) -> np.ndarray:
    """Player x feature averages in the order of `players`. Missing ones are 0: like others."""
    totals = rows.group_by("player").agg(pl.col(c).sum() for c in rows.columns if c != "player")
    ordered = pl.DataFrame({"player": players}).join(
        totals, on="player", how="left", maintain_order="left"
    )
    return (
        ordered.select((pl.col(f) / pl.col(f"n_{f}")).fill_nan(0).fill_null(0) for f in FEATURES)
        .to_numpy()
        .astype(np.float64)
    )


def elo_curves(elo: np.ndarray, values: np.ndarray) -> np.ndarray:
    """A smooth curve of each column over Elo, at each player's Elo."""
    spline = SplineTransformer(n_knots=6, knots="quantile", include_bias=False)
    x = elo.reshape(-1, 1)
    return make_pipeline(spline, LinearRegression()).fit(x, values).predict(x)


def correlations(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Of each column of `a` with the same column of `b`."""
    a, b = a - a.mean(axis=0), b - b.mean(axis=0)
    return (a * b).sum(axis=0) / np.sqrt(np.square(a).sum(axis=0) * np.square(b).sum(axis=0))


def full_length(half: np.ndarray) -> np.ndarray:
    """Spearman-Brown: reliability of all games from the correlation between two halves."""
    return 2 * half / (1 + half)


def find_axes(
    rows: pl.DataFrame, settings: config.Phase4
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The axes, their loadings, the same checks for single features, and players' scores."""
    enough = (
        rows.group_by("player", "color")
        .agg(pl.col("games").sum())
        .filter(pl.col("games") >= settings.min_games)
        .group_by("player")
        .len()
        .filter(pl.col("len") == 2)
    )
    players = enough["player"].sort()
    rows = rows.join(enough.select("player"), on="player", how="semi")

    standard, parts, elos, unadjusted, fewest = {}, {}, {}, {}, {}
    for color in COLORS:
        own = rows.filter(color=color)
        totals = own.group_by("player").agg(pl.col("games", "elo").sum()).sort("player")
        elos[color] = (totals["elo"] / totals["games"]).to_numpy()
        fewest[color] = totals["games"].to_numpy() < 2 * settings.min_games
        numbers = own.drop("color")
        values = averages(numbers.drop("half", "late", "games", "elo"), players)
        curve = elo_curves(elos[color], values)
        scale = (values - curve).std(axis=0)
        standard[color] = (values - curve) / scale
        unadjusted[color] = values / scale
        for column in ("half", "late"):
            for side in (0, 1):
                chosen = numbers.filter(pl.col(column).cast(pl.Int8) == side)
                half = averages(chosen.drop("half", "late", "games", "elo"), players)
                parts[color, column, side] = (half - curve) / scale

    # The same axes for both colors, so that a player's two scores can be compared.
    stacked = np.concatenate([standard[color] for color in COLORS])
    variance, vectors = np.linalg.eigh(np.corrcoef(stacked, rowvar=False))
    order = np.argsort(-variance)[: settings.max_axes]
    vectors = vectors[:, order]
    vectors *= np.sign(vectors[np.abs(vectors).argmax(axis=0), np.arange(len(order))])

    def checks(weights: np.ndarray) -> dict[str, np.ndarray]:
        out = {}
        for color in COLORS:
            for column, name in (("half", "random"), ("late", "time")):
                a, b = (parts[color, column, side] @ weights for side in (0, 1))
                out[f"{name}_half_{color}"] = correlations(a, b)
                if column == "half":
                    out[f"reliability_{color}"] = full_length(out[f"{name}_half_{color}"])
                    few = fewest[color]
                    out[f"reliability_few_games_{color}"] = full_length(
                        correlations(a[few], b[few])
                    )
                else:
                    out[f"time_reliability_{color}"] = full_length(out[f"{name}_half_{color}"])
            elo = np.repeat(elos[color][:, None], weights.shape[1], axis=1)
            out[f"elo_before_{color}"] = correlations(unadjusted[color] @ weights, elo)
        out["between_colors"] = correlations(*(standard[color] @ weights for color in COLORS))
        return out

    names = [f"axis_{i + 1}" for i in range(len(order))]
    axes = pl.DataFrame(
        {"axis": names, "variance_share": variance[order] / len(FEATURES)} | checks(vectors)
    ).with_columns(
        passes=pl.min_horizontal("reliability_white", "reliability_black")
        >= settings.min_reliability
    )
    loadings = pl.DataFrame({"feature": FEATURES} | dict(zip(names, vectors.T, strict=True)))
    single = pl.DataFrame({"feature": FEATURES} | checks(np.eye(len(FEATURES))))
    scores = pl.concat(
        pl.DataFrame({"player": players, "color": color, "elo": elos[color]}).hstack(
            pl.DataFrame(standard[color] @ vectors, schema=names)
        )
        for color in COLORS
    )
    return axes, loadings, single, scores


def axes(summary: Path, out: Path, settings: config.Phase4, buckets: int) -> None:
    files = sorted(summary.glob("*.parquet"))
    if len(files) != buckets:
        raise ValueError(f"{len(files)} of {buckets} buckets in {summary}")
    out.mkdir(parents=True, exist_ok=True)
    found, loadings, single, scores = find_axes(pl.read_parquet(files), settings)
    found.write_csv(out / "axes.csv", float_precision=4)
    loadings.write_csv(out / "loadings.csv", float_precision=4)
    single.write_csv(out / "features.csv", float_precision=4)
    scores.write_parquet(out / "scores.parquet")
    print(f"{scores.height // 2} players, {found['passes'].sum()} of {found.height} axes pass")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["features", "summarize", "axes", "all"])
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=2)
    parser.add_argument("--part", default="1/1", help="names the output; use as for fetching")
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings = cfg.phase4
    assert settings is not None
    memory = args.memory_limit or cfg.memory_limit
    folder = args.data_dir / "phase_4"

    if args.step in ("features", "all"):
        files = sorted((args.data_dir / f"games/month={settings.month}").glob("*.parquet"))
        out = folder / "split" / args.part.replace("/", "-of-")
        features(files, out, args.buckets, settings.horizon, args.workers, memory)
        print(f"features of {len(files)} files", flush=True)
    if args.step in ("summarize", "all"):
        for bucket in range(args.buckets) if args.bucket is None else [args.bucket]:
            summarize(folder / "split", bucket, folder / "summary", settings, memory)
            print(f"summarized bucket {bucket}", flush=True)
    if args.step in ("axes", "all"):
        axes(folder / "summary", folder / "results", settings, args.buckets)


if __name__ == "__main__":
    main()
