"""Stage 2: find the decision nodes in every extracted game and count prior experience."""

import math
import shutil
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

import duckdb

from chess_opening_analysis.db import connect

# Moves that lead to each node. The sampled player is to move next, so the number of moves
# fixes their colour. Matching is by exact move order; transpositions are not merged.
NODES: dict[str, tuple[str, ...]] = {
    "white_move_1": (),
    "black_vs_e4": ("e4",),
    "black_vs_d4": ("d4",),
    "white_vs_e4_e5": ("e4", "e5"),
    "white_vs_e4_c5": ("e4", "c5"),
    "white_vs_d4_d5": ("d4", "d5"),
    "white_vs_d4_Nf6": ("d4", "Nf6"),
}

# Prior counts need all of a player's games at once, but no other player's, so the table is
# built for one alphabetical range of players at a time. Extracted files are sorted by player,
# so each range reads only its own part of them.
ROWS_PER_BUCKET = 10_000_000
FIRST, LAST = "", "~"  # before and after every username, which use only [A-Za-z0-9_-]


def node_games_sql(source: str, columns: str) -> str:
    """Rows of `source` that reach a node, with its name and the choice made there.

    `source` needs the columns `color` and `plies`, and the query takes NODE_PARAMETERS.
    """
    return f"""
        SELECT {columns}, node, plies[len(prefix) + 1] AS choice
        FROM {source}
        JOIN (SELECT unnest($names) AS node, unnest($prefixes)::VARCHAR[] AS prefix)
            ON color = if(len(prefix) % 2 = 0, 'white', 'black')
            AND plies[1:len(prefix)] = prefix
    """


NODE_PARAMETERS = {"names": list(NODES), "prefixes": [list(prefix) for prefix in NODES.values()]}

# The RANGE frame ends one second before the current row, the resolution of Lichess
# timestamps. Two games with the same timestamp therefore never count each other, which a
# ROWS frame would allow in an arbitrary order.
PRIOR_GAMES = """count(*) OVER (
    PARTITION BY player, node, choice ORDER BY timestamp
    RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 1 SECOND PRECEDING
)"""

_COLUMNS = "game_id, player, color, player_elo, opp_elo, time_control, score, timestamp"
_DECISIONS = f"""
    SELECT *, {PRIOR_GAMES} AS prior_games_with_choice, strftime(timestamp, '%Y-%m') AS month
    FROM ({
    node_games_sql(
        "(FROM read_parquet($shards) WHERE player >= $first AND player < $last)", _COLUMNS
    )
})
    ORDER BY player, timestamp, game_id, node
"""


def player_ranges(
    con: duckdb.DuckDBPyConnection, shards: Sequence[str], rows: int
) -> list[tuple[str, str]]:
    """Ranges [first, last) of usernames with about `rows` rows each, covering everyone."""
    found = con.execute("SELECT sum(num_rows) FROM parquet_file_metadata($1)", [shards]).fetchone()
    count = math.ceil((found[0] or 0) / rows) if found else 1
    edges = [FIRST]
    if count > 1:
        # A few files are enough to place the edges, which only need to be roughly even.
        some = shards[:: math.ceil(len(shards) / 8)]
        shares = [i / count for i in range(1, count)]
        sql = f"SELECT quantile_disc(player, {shares}) FROM read_parquet($1)"
        found = con.execute(sql, [some]).fetchone()
        assert found is not None
        edges += sorted(set(found[0]))
    return list(pairwise([*edges, LAST]))


def build_decisions(
    shards: Sequence[Path],
    out: Path,
    memory_limit: str = "3GB",
    rows_per_bucket: int = ROWS_PER_BUCKET,
) -> list[tuple[str, str]]:
    """Rebuild `out`, a directory partitioned by month, from every extracted shard.

    Always a full rebuild, because prior counts span shards and months. Returns the range of
    players in each bucket; bucket N is in the files `month=*/bucket_N_*.parquet`.
    """
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    paths = [str(path) for path in shards]
    with connect(memory_limit) as con:
        ranges = player_ranges(con, paths, rows_per_bucket)
        for number, (first, last) in enumerate(ranges):
            con.execute(
                f"COPY ({_DECISIONS}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, "
                f"PARTITION_BY (month), FILENAME_PATTERN 'bucket_{number:03}_{{i}}', "
                "OVERWRITE_OR_IGNORE)",
                NODE_PARAMETERS | {"shards": paths, "first": first, "last": last},
            )
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
    return ranges
