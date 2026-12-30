"""Stage 2: find the decision nodes in every extracted game and count prior experience."""

import shutil
from collections.abc import Sequence
from pathlib import Path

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

# The RANGE frame ends one second before the current row, the resolution of Lichess
# timestamps. Two games with the same timestamp therefore never count each other, which a
# ROWS frame would allow in an arbitrary order.
_DECISIONS = """
    WITH nodes AS (
        SELECT unnest($names) AS node, unnest($prefixes)::VARCHAR[] AS prefix
    ), decisions AS (
        SELECT game_id, player, color, player_elo, opp_elo, time_control, score, timestamp,
            node, plies[len(prefix) + 1] AS choice
        FROM read_parquet($shards)
        JOIN nodes ON color = if(len(prefix) % 2 = 0, 'white', 'black')
            AND plies[1:len(prefix)] = prefix
    )
    SELECT *,
        count(*) OVER (
            PARTITION BY player, node, choice ORDER BY timestamp
            RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 1 SECOND PRECEDING
        ) AS prior_games_with_choice,
        strftime(timestamp, '%Y-%m') AS month
    FROM decisions
    ORDER BY player, timestamp, game_id, node
"""


def build_decisions(shards: Sequence[Path], out: Path, memory_limit: str = "3GB") -> None:
    """Rebuild `out`, a directory partitioned by month, from every extracted shard.

    Always a full rebuild, because prior counts span shards and months.
    """
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with connect(memory_limit) as con:
        con.execute(
            f"COPY ({_DECISIONS}) TO '{tmp}' "
            "(FORMAT parquet, COMPRESSION zstd, PARTITION_BY (month))",
            {
                "names": list(NODES),
                "prefixes": [list(prefix) for prefix in NODES.values()],
                "shards": [str(path) for path in shards],
            },
        )
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
