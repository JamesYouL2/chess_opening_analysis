from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis import config
from chess_opening_analysis.lines import combine, estimate, node_edges, positions, shrink, summarize

SETTINGS = config.load(Path(__file__).parent.parent / "config.every.toml").lines
assert SETTINGS is not None
SMALL = replace(
    SETTINGS, min_plies=2, max_plies=3, position_share=0.05, move_share=0.05, min_players=5
)


def games(edge: float, start: datetime, players: int, seed: int) -> pl.DataFrame:
    """White meets 1.e4 e6 and mostly plays 2.d4. 2.Nf3 scores `edge` more."""
    rng = np.random.default_rng(seed)
    rows = []
    for player in range(players):
        level = rng.normal(0, 0.05)  # better players may not make a move look better
        for i in range(60):
            move = "Nf3" if rng.random() < 0.1 + 0.8 * (level > 0.05) else "d4"
            chance = 0.5 + level + edge * (move == "Nf3")
            rows.append(
                {
                    "player": f"p{player}",
                    "color": "white",
                    "player_elo": 1500,
                    "opp_elo": 1500,
                    "time_control": "180+0",
                    "score": float(rng.random() < chance),
                    "timestamp": start + timedelta(hours=float(24 * i + rng.random())),
                    "plies": ["e4", "e6", move, "d5", "x"],
                }
            )
    return pl.DataFrame(rows)


@pytest.fixture
def settings(tmp_path: Path) -> config.Lines:
    curve = [
        {"color": color, "control": "180+0", "diff": 0, "expected": 0.5}
        for color in ("white", "black")
    ]
    pl.DataFrame(curve).write_parquet(tmp_path / "expected.parquet")
    return replace(SMALL, model=str(tmp_path))


def test_finds_a_better_move_and_ignores_the_player(tmp_path: Path, settings: config.Lines) -> None:
    games(0.2, datetime(2025, 6, 10), 400, 1).write_parquet(tmp_path / "games.parquet")
    files = [tmp_path / "games.parquet"]
    chosen = positions(files, settings, "1GB")
    first = chosen.filter(position="e4 e6")
    assert first["move"].to_list() == ["d4", "Nf3"]
    assert first["position_share"].to_list() == [1, 1]
    found = summarize(files, ["2025-06", "2025-07", "2025-08"], chosen, settings, "1GB")
    row = found.row(by_predicate=pl.col("position") == "e4 e6", named=True)
    assert abs(row["edge"] - 20) < 3 * row["error"]
    assert row["error"] < 4
    with pytest.raises(ValueError):
        summarize(files, ["2025-06", "2025-07"], chosen, settings, "1GB")


def test_only_games_new_to_the_move_and_after_the_first_month_count(
    tmp_path: Path, settings: config.Lines
) -> None:
    frame = games(0, datetime(2025, 6, 10), 60, 2)
    frame.write_parquet(tmp_path / "games.parquet")
    files = [tmp_path / "games.parquet"]
    chosen = positions(files, settings, "1GB")
    found = summarize(files, ["2025-06", "2025-07", "2025-08"], chosen, settings, "1GB")
    row = found.row(by_predicate=pl.col("position") == "e4 e6", named=True)
    expected = players = 0
    for _, own in frame.sort("timestamp").group_by("player"):
        later = own["timestamp"] >= datetime(2025, 7, 1)
        moves = own.with_columns(move=pl.col("plies").list.get(2)).with_columns(
            prior=pl.int_range(pl.len()).over("move"), later=later
        )
        new = moves.filter(pl.col("later"), pl.col("move") == "Nf3", pl.col("prior") < 10)
        other = moves.filter(pl.col("later"), (pl.col("move") == "d4") | (pl.col("prior") >= 10))
        if len(new) and len(other):
            expected += len(new)
            players += 1
    assert (row["games"], row["players"]) == (expected, players)


def test_too_few_players_give_no_estimate() -> None:
    cells = {
        "player": np.array([0, 0, 1, 1]),
        "code": np.array([0, 1, 0, 1]),
        "games": np.array([5, 5, 5, 5]),
        "residual": np.array([0.0, 1, 0, 1]),
    }
    assert node_edges("e4 e6", ["d4", "Nf3"], cells, SMALL) == []


def test_shrinking_recovers_the_spread() -> None:
    rng = np.random.default_rng(3)
    truth = rng.normal(0.5, 1, 2000)
    error = rng.uniform(0.3, 1.5, 2000)
    mean, sd, center, spread = shrink(truth + rng.normal(0, error), error)
    assert (center, spread) == pytest.approx((0.5, 1), abs=0.12)
    inside = np.abs(mean - truth) < 1.96 * sd
    assert inside.mean() == pytest.approx(0.95, abs=0.02)


def test_picks_are_rarely_wrong_and_are_checked_in_may() -> None:
    rng = np.random.default_rng(4)
    names = [f"p{i}" for i in range(300)]
    moves = ["usual", "a", "b", "c"]
    chosen = pl.DataFrame(
        [
            {"plies": 3, "position": p, "move": m, "position_share": 0.01, "move_share": 0.1}
            for p in names
            for m in moves
        ]
    )
    truth = {(p, m): rng.normal(0, 1.2) for p in names for m in moves[1:]}

    def seen(error: float) -> pl.DataFrame:
        rows = [
            {"position": p, "move": m, "players": 9, "games": 9, "error": error}
            | {"edge": value + rng.normal(0, error)}
            for (p, m), value in truth.items()
        ]
        return pl.DataFrame(rows)

    table, summary, overall = estimate(seen(0.6), seen(0.8), chosen, SETTINGS)  # pyright: ignore[reportArgumentType]
    picks = table.filter("pick")
    real = [truth[key] for key in picks.select("position", "move").iter_rows()]
    assert len(picks) > 40
    assert np.mean(np.array(real) < 0.5) < 0.06
    assert picks["position"].is_unique().all()
    assert overall["slope"] == pytest.approx(1, abs=0.15)
    assert summary["confirmed"].item() == overall["confirmed"] <= len(picks)


def test_buckets_are_averaged_by_games() -> None:
    buckets = pl.DataFrame(
        {
            "position": "x",
            "move": "a",
            "players": [1, 1],
            "games": [30, 10],
            "edge": [1.0, 3.0],
            "error": [0.4, 0.8],
        }
    )
    row = combine(buckets).row(0, named=True)
    assert row["edge"] == pytest.approx(1.5)
    assert row["error"] == pytest.approx((0.3**2 + 0.2**2) ** 0.5)
