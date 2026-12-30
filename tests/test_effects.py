from collections.abc import Callable
from functools import partial

import numpy as np
import pandas as pd
import pytest
from pyfixest.estimation import feols

from chess_opening_analysis.effects import Estimate, Sums, adjusted, raw, shrink, within


def games(rng: np.random.Generator, players: int = 90) -> pd.DataFrame:
    """Unequal numbers of games, better players preferring choice 1, some with one choice."""
    size = rng.integers(2, 60, players)
    player = np.repeat(np.arange(players), size)
    habit = rng.dirichlet([1, 1, 1], players)
    habit[:15] = [1, 0, 0]
    choice = np.array([rng.choice(3, p=habit[p]) for p in player])
    lp = np.log1p(rng.integers(0, 50, len(player)))
    skill = habit[:, 1] * 0.3 + rng.normal(0, 0.1, players)
    residual = 0.1 * (choice == 1) + 0.02 * lp + skill[player] + rng.normal(0, 0.5, len(player))
    score = residual + rng.normal(0.5, 0.1, len(player))
    frame = pd.DataFrame({"p": player, "c": choice, "lp": lp, "r": residual, "s": score})
    return frame.assign(c1=(choice == 1) * 1.0, c2=(choice == 2) * 1.0)


def sums(frame: pd.DataFrame) -> Sums:
    def by_choice(column: str) -> np.ndarray:
        player = frame["p"].to_numpy()
        out = np.zeros((player.max() + 1, 3))
        np.add.at(out, (player, frame["c"].to_numpy()), frame[column].to_numpy())
        return out

    frame = frame.assign(one=1.0, lp2=frame["lp"] ** 2, rlp=frame["r"] * frame["lp"])
    return Sums(
        games=by_choice("one"),
        prior=by_choice("lp"),
        prior_squared=by_choice("lp2").sum(axis=1),
        score=by_choice("s"),
        residual=by_choice("r"),
        residual_prior=by_choice("rlp").sum(axis=1),
    )


@pytest.mark.parametrize(
    ("estimator", "formula"),
    [
        (raw, "s ~ c1 + c2"),
        (adjusted, "r ~ c1 + c2 + lp"),
        (within, "r ~ c1 + c2 + lp | p"),
        (partial(within, practice=False), "r ~ c1 + c2 | p"),
    ],
)
def test_estimates_from_sums_match_pyfixest(
    estimator: Callable[[Sums], Estimate], formula: str
) -> None:
    frame = games(np.random.default_rng(1))
    used = frame
    by_player = formula.endswith("| p")
    if by_player:
        # pyfixest would also use one-choice players, for the slope on prior games.
        several = (sums(frame).games > 0).sum(axis=1) > 1
        assert not several.all()
        used = frame.loc[several[frame["p"].to_numpy()]]
    reference = feols(formula, used, vcov={"CRV1": "p"})
    estimate = estimator(sums(frame))
    # The others start with an intercept.
    choices = slice(0, 2) if by_player else slice(1, 3)
    assert estimate.beta == pytest.approx(np.asarray(reference.coef())[choices], rel=1e-6)
    assert estimate.se == pytest.approx(np.asarray(reference.se())[choices], rel=1e-6)
    assert np.sqrt(np.diag(estimate.cov)) == pytest.approx(estimate.se)


def simulated_node(
    rng: np.random.Generator, choice_sd: float, band_sd: float, noise: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    bands, choices = 9, 7
    value = rng.normal(0, choice_sd, choices) + rng.normal(0, band_sd, (bands, choices))
    # Noise in each choice's mean, so that effects against choice 0 have correlated errors.
    estimate = value + rng.normal(0, noise, value.shape)
    truth = (value[:, 1:] - value[:, :1]).ravel()
    beta = (estimate[:, 1:] - estimate[:, :1]).ravel()
    band = np.repeat(np.arange(bands), choices - 1)
    choice = np.tile(np.arange(1, choices), bands)
    cov = noise**2 * (band[:, None] == band) * (1.0 + (choice[:, None] == choice))
    return truth, beta, cov, band, choice


def test_shrinkage_recovers_spreads_beats_raw_estimates_and_covers_the_truth() -> None:
    rng = np.random.default_rng(2)
    spreads, errors, covered = [], [], []
    for _ in range(30):
        truth, beta, cov, band, choice = simulated_node(rng, 0.02, 0.005, 0.01)
        fit = shrink(beta, cov, band, choice)
        spreads.append([fit.choice_sd, fit.band_sd])
        errors.append([np.mean((beta - truth) ** 2), np.mean((fit.beta - truth) ** 2)])
        covered.append(np.abs(fit.beta - truth) < 1.96 * np.sqrt(np.diag(fit.cov)))
    assert np.median(spreads, axis=0) == pytest.approx([0.02, 0.005], rel=0.4)
    mean_errors = np.mean(np.array(errors), axis=0)
    assert mean_errors[1] < 0.6 * mean_errors[0]
    assert np.mean(covered) == pytest.approx(0.95, abs=0.03)


def test_shrinkage_finds_nothing_when_there_is_nothing() -> None:
    truth, beta, cov, band, choice = simulated_node(np.random.default_rng(3), 0, 0, 0.01)
    fit = shrink(beta, cov, band, choice)
    assert not truth.any()
    assert np.abs(fit.beta).max() < 0.25 * np.abs(beta).max()
    assert len(fit.overall) == len(fit.overall_se) == 6
