import numpy as np
import pandas as pd
import polars as pl
import pytest
from pyfixest.estimation import feols

from chess_opening_analysis.config import Phase1
from chess_opening_analysis.expected import ExpectedScore
from chess_opening_analysis.feasibility import label_choices, simulate_scores, study_cell
from chess_opening_analysis.panel import Design


def players_and_choices(
    rng: np.random.Generator, players: int, games: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    player = np.repeat(np.arange(players), games)
    habit = rng.dirichlet([1, 1, 1], players)
    choice = np.array([rng.choice(3, p=habit[p]) for p in player])
    return player, choice, rng.integers(0, 50, len(player))


def test_estimator_matches_pyfixest() -> None:
    rng = np.random.default_rng(1)
    player, choice, prior = players_and_choices(rng, 80, 25)
    y = 0.1 * (choice == 1) + rng.normal(0, 0.2, 80)[player] + rng.normal(0, 0.5, len(player))
    beta, se = Design.build(player, choice, prior, 3).fit(y[:, None])

    frame = pd.DataFrame(
        {"y": y, "p": player, "c1": choice == 1, "c2": choice == 2, "lp": np.log1p(prior)}
    ).astype({"c1": float, "c2": float})
    reference = feols("y ~ c1 + c2 + lp | p", frame, vcov={"CRV1": "p"})
    assert beta[:, 0] == pytest.approx(np.asarray(reference.coef()), rel=1e-6)
    assert se[:, 0] == pytest.approx(np.asarray(reference.se()), rel=1e-6)


def test_expected_score_recovers_a_known_curve() -> None:
    rng = np.random.default_rng(2)
    n = 200_000
    diff = rng.normal(0, 150, n)
    color = rng.choice(["white", "black"], n)
    truth = 1 / (1 + 10 ** (-diff / 500)) + np.where(color == "white", 0.02, -0.02)
    games = pl.DataFrame(
        {
            "player_elo": 1500 + diff,
            "opp_elo": np.full(n, 1500.0),
            "color": color,
            "time_control": rng.choice(["180+0", "300+3", "420+0"], n),
            "score": (rng.random(n) < truth).astype(float),
        }
    )
    error = ExpectedScore().fit(games).predict(games) - truth
    assert np.abs(error[np.abs(diff) < 300]).max() < 0.03


def test_rare_choices_become_other() -> None:
    cell = pl.DataFrame({"choice": ["e4"] * 60 + ["d4"] * 39 + ["a4"]})
    coded, names = label_choices(cell, 0.02)
    assert names == ["e4", "d4", "other"]
    assert coded.group_by("choice").agg(pl.col("code").first()).sort("code").rows() == [
        ("e4", 0),
        ("d4", 1),
        ("a4", 2),
    ]


def test_simulated_scores_have_the_requested_means() -> None:
    mean = np.repeat([[0.1], [0.5], [0.9]], 50_000, axis=1)
    scores = simulate_scores(np.random.default_rng(4), mean)
    assert scores.shape == mean.shape
    assert set(np.unique(scores)) == {0.0, 0.5, 1.0}
    assert scores.mean(axis=1) == pytest.approx([0.1, 0.5, 0.9], abs=0.01)


def test_simulation_recovers_injected_effects_and_rarely_finds_absent_ones() -> None:
    rng = np.random.default_rng(3)
    player, choice, prior = players_and_choices(rng, 300, 60)
    cell = pl.DataFrame(
        {
            "player": [f"p{p:03}" for p in player],
            "choice": np.array(["e4", "d4", "c4"])[choice],
            "prior_games_with_choice": prior,
            "score": rng.integers(0, 2, len(player)).astype(float),
            "expected": np.full(len(player), 0.5),
        }
    )
    settings = Phase1("", 0, 200, 0.02, 10, [0.0, 0.05], [0.0, 0.03])
    rows = study_cell("node", "band", cell, settings, [0])
    assert len(rows) == 2
    for row in rows:
        for spread in (0, 3):
            assert row[f"mean_s{spread}_e5"] == pytest.approx(0.05, abs=0.005)
            found = row[f"found_s{spread}_e0"]
            assert isinstance(found, float)
            assert found < 0.12
