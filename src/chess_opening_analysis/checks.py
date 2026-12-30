"""Data invariants, run on real output by the CLI and on synthetic games by the tests.

Each check returns the number of violating rows and is written independently of the
pipeline SQL it verifies.
"""

from collections.abc import Sequence
from pathlib import Path

from chess_opening_analysis.db import connect


def _count(sql: str, params: dict[str, object]) -> int:
    with connect() as con:
        row = con.execute(sql, params).fetchone()
    assert row is not None
    return row[0]


def duplicate_player_games(
    games: Path | Sequence[Path], ranges: Sequence[tuple[str, str]] = (("", "~"),)
) -> int:
    """`ranges` of players are checked one at a time, to bound memory."""
    paths = [str(path) for path in ([games] if isinstance(games, Path) else games)]
    return sum(
        _count(
            """SELECT count(*) FROM (
                SELECT 1 FROM read_parquet($games) WHERE player >= $first AND player < $last
                GROUP BY game_id, player HAVING count(*) > 1)""",
            {"games": paths, "first": first, "last": last},
        )
        for first, last in ranges
    )


def lost_first_moves(games: Sequence[Path], decisions: Path) -> int:
    """Difference between games as White and first moves as White, which should be one each."""
    return _count(
        """SELECT abs(
            (SELECT count(*) FROM read_parquet($games) WHERE color = 'white')
            - (SELECT count(*) FROM read_parquet($decisions) WHERE node = 'white_move_1'))""",
        {"games": [str(path) for path in games], "decisions": str(decisions)},
    )


def wrong_scores(table: Path, raw: Path) -> int:
    """Rows whose score, colour or Elos disagree with the raw game, or that match no raw game."""
    return _count(
        """SELECT count(*)
        FROM read_parquet($table) t
        LEFT JOIN (
            SELECT split_part(Site, '/', -1) AS game_id,
                Result, White, Black, WhiteElo, BlackElo
            FROM read_parquet($raw)
        ) r USING (game_id)
        WHERE NOT coalesce(
            (t.color, t.score, t.player, t.player_elo, t.opp_elo) IN (
                ('white', if(Result = '1-0', 1, if(Result = '0-1', 0, 0.5)),
                    White, WhiteElo, BlackElo),
                ('black', if(Result = '0-1', 1, if(Result = '1-0', 0, 0.5)),
                    Black, BlackElo, WhiteElo)
            ), false)""",
        {"table": str(table), "raw": str(raw)},
    )


def duplicate_decisions(table: Path) -> int:
    return _count(
        """SELECT count(*) FROM (
            SELECT 1 FROM read_parquet($table)
            GROUP BY game_id, player, node HAVING count(*) > 1)""",
        {"table": str(table)},
    )


def wrong_priors(table: Path) -> int:
    """Rows whose prior count differs from the number of strictly earlier games.

    rank() gives tied timestamps the same value, one more than the number of rows before
    them. A self-join says the same more literally, but needs billions of pairs on real data.
    """
    return _count(
        """SELECT count(*) FROM (
            SELECT prior_games_with_choice AS prior,
                rank() OVER (PARTITION BY player, node, choice ORDER BY timestamp) - 1 AS earlier
            FROM read_parquet($table)
        ) WHERE prior IS DISTINCT FROM earlier""",
        {"table": str(table)},
    )
