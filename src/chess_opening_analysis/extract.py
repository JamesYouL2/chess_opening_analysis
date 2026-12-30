"""Stage 1: turn one raw shard into one row per sampled player per game."""

import hashlib
import json
import os
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from chess_opening_analysis import checks
from chess_opening_analysis.config import Sample
from chess_opening_analysis.db import connect, fetch_row

BUCKETS = 10_000
OPENING_PLIES = 10


def _threshold(sample: Sample) -> int:
    return round(sample.pct / 100 * BUCKETS)


def is_sampled(username: str, sample: Sample) -> bool:
    """Python twin of the SQL predicate, so the sample can be reproduced without DuckDB."""
    digest = hashlib.md5((sample.salt + username.lower()).encode()).hexdigest()
    return int(digest[:8], 16) % BUCKETS < _threshold(sample)


def _sampled_sql(column: str) -> str:
    # md5 rather than DuckDB's hash(), whose values may change between versions.
    return f"(('0x' || left(md5($salt || lower({column})), 8))::BIGINT % {BUCKETS}) < $threshold"


# The source holds rated games only, but Swiss events are labelled "Blitz swiss <url>",
# without the "Rated" that other blitz events carry.
_GAMES = f"""
    SELECT *,
        regexp_matches(Event, '^(Rated )?Blitz ') AS is_blitz,
        WhiteTitle IS NOT DISTINCT FROM 'BOT' OR BlackTitle IS NOT DISTINCT FROM 'BOT' AS has_bot,
        {_sampled_sql("White")} AS white_sampled,
        {_sampled_sql("Black")} AS black_sampled
    FROM read_parquet($raw)
"""

# Comments ({ [%clk ...] }), move numbers, results, NAGs and ?!-style glyphs are not moves.
_PLIES = r"""
    list_filter(
        string_split_regex(
            regexp_replace(
                regexp_replace(movetext, '\{[^}]*\}', ' ', 'g'),
                '\d+\.+|\$\d+|[?!]+|1-0|0-1|1/2-1/2|\*', ' ', 'g'),
            '\s+'),
        lambda token: token <> '')
"""

_EXTRACT = f"""
    WITH kept AS (
        SELECT * FROM ({_GAMES})
        WHERE is_blitz AND NOT has_bot AND (white_sampled OR black_sampled)
            AND Result IN ('1-0', '0-1', '1/2-1/2')
    ), parsed AS (
        SELECT * EXCLUDE (movetext), {_PLIES} AS all_plies FROM kept
    ), sides AS (
        SELECT *, unnest(['white', 'black']) AS color FROM parsed
        WHERE len(all_plies) >= $min_plies
    )
    SELECT
        regexp_extract(Site, '([^/]+)$', 1) AS game_id,
        CASE color WHEN 'white' THEN White ELSE Black END AS player,
        color,
        CASE color WHEN 'white' THEN WhiteElo ELSE BlackElo END::SMALLINT AS player_elo,
        CASE color WHEN 'white' THEN BlackElo ELSE WhiteElo END::SMALLINT AS opp_elo,
        TimeControl AS time_control,
        CASE Result
            WHEN '1/2-1/2' THEN 0.5
            WHEN '1-0' THEN (color = 'white')::INT
            ELSE (color = 'black')::INT
        END::DOUBLE AS score,
        (UTCDate::DATE + UTCTime::TIME)::TIMESTAMP AS timestamp,
        all_plies[1:{OPENING_PLIES}] AS plies,
        len(all_plies)::SMALLINT AS n_plies,
        if($full_moves, array_to_string(all_plies, ' '), NULL) AS moves
    FROM sides
    WHERE CASE color WHEN 'white' THEN white_sampled ELSE black_sampled END
    ORDER BY player, timestamp -- compresses about 15% better than file order
"""

_FUNNEL = f"""
    SELECT
        count(*) AS games_in_file,
        count(*) FILTER (is_blitz) AS rated_blitz,
        count(*) FILTER (is_blitz AND NOT has_bot) AS without_bots,
        count(*) FILTER (is_blitz AND NOT has_bot AND (white_sampled OR black_sampled))
            AS with_sampled_player
    FROM ({_GAMES})
"""


def read_sidecar(out: Path, sample: Sample, full_moves: bool = False) -> dict[str, Any] | None:
    """The record of a finished shard, or None if it must be (re)extracted.

    A shard with full moves also serves where they are not needed, but not the reverse.
    """
    sidecar = out.with_suffix(".json")
    if not (out.exists() and sidecar.exists()):
        return None
    record = json.loads(sidecar.read_text())
    if record["sample"] != asdict(sample) or (full_moves and not record["full_moves"]):
        return None
    return record


def extract_shard(
    raw: Path, out: Path, sample: Sample, full_moves: bool = False, memory_limit: str = "3GB"
) -> dict[str, Any]:
    """Write `out`, check it against `raw`, then write a sidecar JSON of counts.

    The sidecar comes last, so its presence means the parquet is complete and verified,
    and the raw file is no longer needed.
    """
    start = time.monotonic()
    out.with_suffix(".json").unlink(missing_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".parquet.tmp")

    params = {"raw": str(raw), "salt": sample.salt, "threshold": _threshold(sample)}
    with connect(memory_limit) as con:
        counts = fetch_row(con, _FUNNEL, params)
        con.execute(
            f"COPY ({_EXTRACT}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 9)",
            params | {"min_plies": sample.min_plies, "full_moves": full_moves},
        )
        counts |= fetch_row(
            con,
            """SELECT count(DISTINCT game_id) AS games_kept, count(*) AS player_game_rows,
                min(timestamp)::VARCHAR AS first_game, max(timestamp)::VARCHAR AS last_game
            FROM read_parquet($tmp)""",
            {"tmp": str(tmp)},
        )
    if wrong := checks.wrong_scores(tmp, raw):
        raise ValueError(f"{wrong} rows in {tmp} disagree with {raw}")

    record = {
        "sample": asdict(sample),
        "full_moves": full_moves,
        "counts": counts,
        "raw_bytes": raw.stat().st_size,
        "extract_seconds": round(time.monotonic() - start, 1),
    }
    os.replace(tmp, out)
    out.with_suffix(".json").write_text(json.dumps(record, indent=2))
    return record
