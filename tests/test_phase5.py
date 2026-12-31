import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis import phase5
from chess_opening_analysis.config import Phase5
from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.phase5 import (
    GAME_VARIANCE,
    Panel,
    cross_products,
    cross_validate,
    factors,
    fit,
    holdout_step,
    moments,
    picks,
    ready,
    train_step,
)

AXES, PLAYERS = 2, 4000
SETTINGS = Phase5("", 4, [0.0, 0.004, 0.02], [0.0, 0.03], 3, 0.01, 0.8, 0.005, 0.2, 20, 100, 1)


def world(rng: np.random.Generator, spread: float) -> tuple[list[Panel], list[Panel], dict, dict]:
    """Two nodes in a training and a later month, with style effects of a given spread."""
    style = {color: rng.normal(size=(PLAYERS, AXES)) for color in ("white", "black")}
    band = rng.integers(3, 6, PLAYERS)
    fold = rng.integers(0, SETTINGS.folds, PLAYERS)
    months: tuple[list[Panel], list[Panel]] = ([], [])
    truth = {}
    for node in ("black_vs_e4", "white_move_1"):
        effects = np.zeros((len(BANDS) + AXES, 3))
        effects[: len(BANDS), 1] = 0.01
        effects[len(BANDS) :] = rng.normal(0, spread, (AXES, 3))
        truth[node] = effects
        for month in months:
            games = rng.poisson([40, 25, 15], (PLAYERS, 3)).astype(float)
            panel = Panel(
                node, ["a", "b", "c"], np.ones((len(BANDS), 3), bool), effects[: len(BANDS)],
                np.arange(PLAYERS), band, fold, games, games,
            )  # fmt: skip
            value = factors(panel, style[phase5.other_color(node)]) @ effects
            value += rng.normal(0, 0.1, (PLAYERS, 1))
            noise = rng.normal(size=games.shape) * np.sqrt(GAME_VARIANCE * games)
            month.append(replace(panel, residual=games * value + noise))
    return *months, style, truth


def test_products_match_a_regression_with_player_columns() -> None:
    rng = np.random.default_rng(1)
    train, _, style, _ = world(rng, 0.02)
    panel = train[0]
    few = slice(0, 40)
    games, factor = panel.games[few], factors(panel, style["white"])[few]
    residual = panel.residual[few]
    rows, weights, y, who = [], [], [], []
    for i in range(40):
        for k in range(3):
            rows.append(np.outer(factor[i], np.eye(3)[k]).ravel())
            weights.append(games[i, k])
            y.append(residual[i, k] / games[i, k])
            who.append(np.eye(40)[i])
    x, w, y, d = np.array(rows), np.array(weights), np.array(y), np.array(who)
    # Remove the players by weighted regression on one column for each.
    clean = np.eye(len(w)) - d @ np.linalg.solve((d.T * w) @ d, d.T * w)
    assert cross_products(games, factor) == pytest.approx(x.T @ (w[:, None] * (clean @ x)))
    assert moments(games, residual, factor) == pytest.approx(x.T @ (w * (clean @ y)), abs=1e-9)


def test_recovers_style_effects() -> None:
    train, _, style, truth = world(np.random.default_rng(2), 0.03)
    prepared = ready(train, style, SETTINGS.folds)
    gains, totals = cross_validate(train, prepared, SETTINGS.spreads)
    assert gains.argmax() == 2
    for panel, effects in zip(train, fit(train, prepared, totals, 0.02), strict=True):
        found, true = (e[len(BANDS) :] for e in (effects, truth[panel.node]))
        difference = (found - found[:, :1]) - (true - true[:, :1])
        assert np.abs(difference).max() < 0.012


def test_a_players_own_style_can_change_their_pick() -> None:
    train, _, style, _ = world(np.random.default_rng(3), 0.0)
    panel = train[1]
    elo = np.zeros((len(BANDS) + AXES, 3))
    elo[: len(BANDS), 1] = 0.01
    full = elo.copy()
    full[len(BANDS), 2] = 0.02  # c is better for players high on the first axis
    gain, differ = picks([panel], style, [full], [elo])
    x, weight = style["black"][:, 0], panel.games.sum(axis=1)
    best = np.maximum(np.maximum(0.02 * x, 0.01), 0) - 0.01
    assert gain == pytest.approx((weight @ best) / weight.sum())
    assert differ == pytest.approx((weight @ (x > 0.5)) / weight.sum())
    barred = replace(panel, offered=np.tile([True, True, False], (len(BANDS), 1)))
    assert picks([barred], style, [full], [elo]) == (0, 0)


@pytest.mark.parametrize("spread", [0.0, 0.03])
def test_style_passes_only_when_it_matters(spread: float) -> None:
    train, test, style, _ = world(np.random.default_rng(4), spread)
    band = train[0].band
    verdict, nodes, effects = holdout_step(train, test, style, band, 0.02, SETTINGS)
    assert json.loads(json.dumps(verdict)) == verdict
    assert verdict["passes"] == (spread > 0)
    assert verdict["tests"]["lower_error"] == (spread > 0)
    assert verdict["tests"]["beats_placebo"] == (spread > 0)
    assert abs(verdict["placebo_mean"]) < 0.5 or spread == 0
    assert len(nodes) == 2 and len(effects) == 6
    if spread:
        assert verdict["style_slope"] == pytest.approx(1, abs=0.15)


def test_power_and_the_choice_of_spread_never_use_later_scores() -> None:
    train, test, style, _ = world(np.random.default_rng(5), 0.03)
    hidden = [replace(panel, residual=np.full_like(panel.residual, np.nan)) for panel in test]
    verdict, simulations = train_step(train, hidden, style, SETTINGS)
    assert verdict["read_holdout"] and verdict["chosen_spread"] == 0.02
    assert simulations["found"].to_list() == [pytest.approx(0, abs=0.34), 1.0]
    assert simulations["possible_gain"][0] == 0
    # Without an effect of style, the holdout month stays closed.
    train, _, style, _ = world(np.random.default_rng(6), 0.0)
    assert not train_step(train, hidden, style, SETTINGS)[0]["read_holdout"]


def test_the_holdout_step_stops_when_training_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "phase_5/results"
    out.mkdir(parents=True)
    (out / "train.json").write_text(json.dumps({"read_holdout": False}))
    monkeypatch.setattr("sys.argv", ["phase5", "holdout", "--data-dir", str(tmp_path)])
    phase5.main()  # would fail on missing files if it went on
    assert "unread" in capsys.readouterr().out


def test_loading_uses_the_choices_of_the_model(tmp_path: Path) -> None:
    model = pl.DataFrame(
        {"node": "black_vs_e4", "band": BANDS[4], "choice": ["c5", "e6"], "reference": "e5"}
        | {"shrunk": [0.02, 0.01], "one_effect": 0.0, "practice": 0.5}
        | {"enough_data": [True, False]}
    )
    rows = [("p1", "e5", 4, 1.0, 1.0), ("p1", "c5", 2, 0.5, 0.0), ("p1", "h5", 9, 9.0, 0.0)]
    rows += [("p2", "e5", 3, 1.0, 0.0), ("p3", "e5", 3, 1.0, 0.0), ("p3", "c5", 1, 1.0, 0.0)]
    names = ["player", "choice", "games", "residual", "prior"]
    pl.DataFrame(rows, schema=names, orient="row").with_columns(
        node=pl.lit("black_vs_e4"), band=4, seen_before=True
    ).write_parquet(tmp_path / "0.parquet")
    panels = phase5.load_panels(tmp_path, model, pl.Series(["p0", "p1", "p2"]), SETTINGS)
    # p2 made one choice, p3 has no style, and h5 is not in the model.
    assert panels[0].player.tolist() == [1] and panels[0].names == ["e5", "c5", "e6"]
    assert panels[0].games.tolist() == [[4, 2, 0]]
    assert panels[0].residual.tolist() == [[0.5, 0.5, 0]]
    assert panels[0].offered[4].tolist() == [True, True, False]
