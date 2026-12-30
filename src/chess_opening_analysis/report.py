"""Summarise the extracted games and decisions."""

from collections.abc import Sequence
from pathlib import Path

import polars as pl

from chess_opening_analysis.nodes import NODES


def games_per_player(games: Sequence[Path]) -> pl.DataFrame:
    counts = pl.scan_parquet(list(games)).group_by("player").len("games")
    quantiles = [
        pl.col("games").quantile(q, "nearest").alias(f"p{round(q * 100)}")
        for q in (0.25, 0.5, 0.75, 0.9, 0.99)
    ]
    return counts.select(
        pl.len().alias("players"),
        pl.col("games").mean().round(2).alias("mean"),
        *quantiles,
        pl.col("games").max().alias("max"),
        (pl.col("games") >= 2).sum().alias("players_2plus_games"),
    ).collect()


def switchers(decisions: Path) -> pl.DataFrame:
    """Per node: players seen there, those seen 2+ times, and those using 2+ choices."""
    per_player = (
        pl.scan_parquet(decisions)
        .group_by("node", "player")
        .agg(pl.len().alias("games"), pl.col("choice").n_unique().alias("choices"))
        .collect()
    )

    def summary(frame: pl.DataFrame, label: str) -> dict[str, object]:
        # A player can appear at several nodes; the "any" row counts each player once.
        def players(condition: pl.Expr) -> int:
            return frame.filter(condition)["player"].n_unique()

        return {
            "node": label,
            "decisions": frame["games"].sum(),
            "players": frame["player"].n_unique(),
            "players_2plus_games": players(pl.col("games") >= 2),
            "players_2plus_choices": players(pl.col("choices") >= 2),
        }

    rows = [summary(per_player.filter(pl.col("node") == node), node) for node in NODES]
    return pl.DataFrame([*rows, summary(per_player, "any")])
