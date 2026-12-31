"""Reduce games to sums per player, node and choice, in steps that can run on many machines.

`split` divides some extracted files among buckets of players. `summarize` then takes one
bucket from every split, where each player's games are complete. Its output is small and holds
everything the Phase 2 models need.
"""

import json
import shutil
from collections.abc import Sequence
from pathlib import Path

import duckdb
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.db import connect, fetch_frame, fetch_row
from chess_opening_analysis.expected import CONTROL, DIFF, SCORES_BY_DIFF, fit_expected
from chess_opening_analysis.feasibility import BAND
from chess_opening_analysis.nodes import NODE_PARAMETERS, PRIOR_GAMES, node_games_sql

FILES_AT_ONCE = 8

_SPLIT = """
    SELECT player, color, player_elo, opp_elo, time_control, score, timestamp,
        plies[1:$plies] AS plies,
        -- Not hash(), so that machines agree whatever their DuckDB version.
        ('0x' || left(md5(player), 8))::BIGINT % $buckets AS bucket
    FROM read_parquet($files, hive_partitioning = false)
    ORDER BY player, timestamp
"""


def split(
    files: Sequence[Path],
    out: Path,
    buckets: int,
    train: bool,
    memory_limit: str = "3GB",
    plies: int = 3,
) -> None:
    """Write `out/bucket=N/`, and counts of the training games for the expected score."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    paths = [str(path) for path in files]
    with connect(memory_limit) as con:
        for i in range(0, len(paths), FILES_AT_ONCE):
            con.execute(
                f"COPY ({_SPLIT}) TO '{out}' (FORMAT parquet, COMPRESSION zstd, "
                f"PARTITION_BY (bucket), FILENAME_PATTERN 'files_{i:03}_{{i}}', "
                "OVERWRITE_OR_IGNORE)",
                {"files": paths[i : i + FILES_AT_ONCE], "buckets": buckets, "plies": plies},
            )
        written = fetch_row(
            con,
            "SELECT count(*) AS rows FROM read_parquet($written)",
            {"written": f"{out}/bucket=*/*.parquet"},
        )["rows"]
        expected = sum(
            json.loads(path.with_suffix(".json").read_text())["counts"]["player_game_rows"]
            for path in files
        )
        if written != expected:
            raise ValueError(f"{written} rows written to {out}, expected {expected}")
        if train:
            counts = fetch_frame(con, SCORES_BY_DIFF, {"games": paths})
            counts.write_parquet(out / "counts.parquet")


def split_month(
    data: Path,
    month: str,
    part: str,
    out: Path,
    buckets: int,
    counts: bool,
    memory_limit: str,
    plies: int = 3,
) -> None:
    """Split the local files of one month. `part` names the output, as in fetching."""
    files = sorted((data / f"games/month={month}").glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"no files for {month} in {data}")
    label = f"{month}-{part.replace('/', '-of-')}"
    split(files, out / "split" / label, buckets, counts, memory_limit, plies)
    print(f"split {len(files)} files of {month}", flush=True)


def expected_scores(counts: Sequence[Path]) -> pl.DataFrame:
    """The curves fitted to every training game. The same in every bucket."""
    total = (
        pl.concat([pl.read_parquet(path) for path in counts])
        .group_by("color", "control", "diff")
        .agg(
            pl.col("games").sum(),
            (pl.col("score") * pl.col("games")).sum() / pl.col("games").sum(),
        )
        .sort("color", "control", "diff")
    )
    # History games can have a combination that no training game has.
    points = pl.DataFrame({"diff": range(-600, 601)}, schema={"diff": total.schema["diff"]})
    grid = total.select("color", "control").unique().join(points, how="cross")
    return fit_expected(total, grid)


# Every game at a node since the history month. Games of players without a training game drop
# out with the join to bands.
_DECISIONS = f"""
    CREATE TABLE decisions AS
    SELECT b.band, b.seen_before, d.player, d.node, d.choice, d.timestamp >= $train_start AS train,
        {PRIOR_GAMES.replace("player", "d.player")} AS prior,
        row_number() OVER (
            PARTITION BY d.player, node ORDER BY timestamp, choice) AS node_game,
        row_number() OVER (
            PARTITION BY d.player, node, choice ORDER BY timestamp) AS choice_game,
        d.score, d.score - e.expected AS residual
    FROM ({
    node_games_sql(
        "games",
        "player, timestamp, score, color, " + CONTROL + " AS control, " + DIFF + " AS diff",
    )
}) d
    JOIN bands b ON b.player = d.player
    JOIN read_parquet($expected) e
        ON e.color = d.color AND e.control = d.control AND e.diff = d.diff
"""

_SUMS = """
    SELECT node, band, player, seen_before, choice, count(*) AS games,
        sum(ln(1 + prior)) AS prior, sum(ln(1 + prior) ** 2) AS prior_squared,
        sum(score) AS score, sum(residual) AS residual,
        sum(residual * ln(1 + prior)) AS residual_prior
    FROM decisions WHERE train GROUP BY ALL
"""

# The same by experience: how many of the edges the player's earlier games with the choice reach.
_SUMS_BY_EXPERIENCE = """
    SELECT node, band, player, choice, {level} AS level, count(*) AS games,
        sum(score) AS score, sum(residual) AS residual
    FROM decisions WHERE train GROUP BY ALL
"""

# Residuals around a player's first game with a choice, following the settings in [phase2].
# The windows are games 11 to 20 before the switch, 1 to 10 before it, the first 10 with the
# new choice, and its later games.
_SWITCHES = """
    WITH switches AS (
        SELECT player, node, choice, node_game AS at FROM decisions
        WHERE train AND choice_game = 1 AND node_game > $before
    ), windows AS (
        SELECT s.player, s.node, s.choice, d.band, d.residual,
            CASE WHEN d.node_game < s.at - $window THEN 'earlier'
                WHEN d.node_game < s.at THEN 'just_before'
                WHEN d.choice_game <= $window THEN 'first'
                ELSE 'later' END AS period
        FROM switches s JOIN decisions d ON d.player = s.player AND d.node = s.node
            AND d.node_game >= s.at - $before
            AND (d.node_game < s.at OR d.choice = s.choice)
    )
    SELECT node, band, player, choice,
        count(*) FILTER (period IN ('first', 'later')) AS new_games,
        avg(residual) FILTER (period = 'earlier') AS earlier,
        avg(residual) FILTER (period = 'just_before') AS just_before,
        avg(residual) FILTER (period = 'first') AS first,
        avg(residual) FILTER (period = 'later') AS later
    FROM windows GROUP BY ALL
"""


def _write(con: duckdb.DuckDBPyConnection, sql: str, out: Path, params: dict[str, int]) -> None:
    con.execute(f"COPY ({sql}) TO '{out}' (FORMAT parquet, COMPRESSION zstd)", params)


def summarize(
    splits: Path,
    bucket: int,
    out: Path,
    settings: config.Phase2,
    months: Sequence[str],
    memory_limit: str = "3GB",
    model: Path | None = None,
    experience: Sequence[int] = (),
) -> None:
    """Write `out/{sums,switches}/NNN.parquet` for one bucket of players.

    `months` are the months that must be there. The training months are summed, with expected
    scores fitted to them. With a frozen `model`, only the last month is summed, with that
    model's expected scores. With `experience`, the sums are split at those numbers of earlier
    games with the choice, and there are no switches.
    """
    files = sorted(splits.glob(f"*/bucket={bucket}/*.parquet"))
    for folder in ("sums", "switches", "expected"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    expected = out / f"expected/{bucket:03}.parquet"
    if model is None:
        counts = sorted(splits.glob("*/counts.parquet"))
        expected_scores(counts).write_parquet(expected)
    else:
        shutil.copy(model / "expected.parquet", expected)

    with connect(memory_limit) as con:
        start = f"{min(settings.train) if model is None else max(months)}-01"
        con.execute(
            "CREATE VIEW games AS FROM read_parquet("
            f"{[str(path) for path in files]}, hive_partitioning = false)"
        )
        con.execute(
            f"""CREATE TABLE bands AS
            SELECT player, {BAND.replace("(player_elo)", "(recent_elo)")} AS band,
                bool_or(recent_elo IS NULL) AS seen_before
            FROM (SELECT player, if(timestamp >= $start::TIMESTAMP, player_elo, NULL) AS recent_elo
                FROM games)
            GROUP BY player HAVING count(recent_elo) > 0""",
            {"start": start},
        )
        found = {
            row[0]
            for row in con.execute(
                "SELECT DISTINCT strftime(timestamp, '%Y-%m') FROM games"
            ).fetchall()
        }
        if found != set(months):
            raise ValueError(f"bucket {bucket} has games from {sorted(found)}")
        con.execute(
            _DECISIONS.replace("$train_start", f"'{start}'::TIMESTAMP"),
            NODE_PARAMETERS | {"expected": str(expected)},
        )
        if experience:
            level = " + ".join(f"(prior >= {edge})::INT" for edge in experience)
            sums = _SUMS_BY_EXPERIENCE.format(level=level)
            _write(con, sums, out / f"sums/{bucket:03}.parquet", {})
        else:
            _write(con, _SUMS, out / f"sums/{bucket:03}.parquet", {})
            windows = {"before": settings.switch_before, "window": settings.switch_window}
            _write(con, _SWITCHES, out / f"switches/{bucket:03}.parquet", windows)
        # Each training game as White has one first move, whose score must be kept.
        check = fetch_row(
            con,
            """SELECT
                (SELECT (count(*), sum(score)) FROM games
                    WHERE color = 'white' AND timestamp >= $start::TIMESTAMP) =
                (SELECT (sum(games), sum(score)) FROM read_parquet($sums)
                    WHERE node = 'white_move_1') AS complete""",
            {"start": start, "sums": str(out / f"sums/{bucket:03}.parquet")},
        )
        if not check["complete"]:
            raise ValueError(f"bucket {bucket} lost games")
