import json
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis.config import Phase3
from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.phase3 import (
    PRODUCTS,
    advice,
    compare,
    differences,
    evaluate,
    product_sums,
    statistics,
    with_predictions,
)

SETTINGS = Phase3("2025-09", "", 1, 200, [-0.02, 0.0, 0.02])
ELO = {(2, "d4"): 0.06, (2, "c4"): -0.04, (6, "d4"): -0.02, (6, "c4"): 0.05}
ONE = {"d4": 0.02, "c4": 0.01}
PRACTICE = 0.01


def model() -> pl.DataFrame:
    rows = [
        {
            "node": "white_move_1",
            "band": BANDS[band],
            "choice": choice,
            "reference": "e4",
            "shrunk": effect,
            "one_effect": ONE[choice],
            "practice": PRACTICE,
            "enough_data": True,
        }
        for (band, choice), effect in ELO.items()
    ]
    return pl.DataFrame(rows)


def holdout(truth: str, players: int = 1500, seed: int = 1) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Games whose real effects are Elo-specific, the same at every Elo, or absent, and sums."""
    rng = np.random.default_rng(seed)
    size = rng.integers(20, 60, players)
    player = np.repeat(np.arange(players), size)
    band = np.where(player % 2 == 0, 2, 6)
    choice = rng.choice(["e4", "d4", "c4", "a4"], len(player), p=[0.5, 0.25, 0.2, 0.05])
    lp = np.log1p(rng.integers(0, 60, len(player)))
    pairs = list(zip(band.tolist(), choice.tolist(), strict=True))
    effect = {
        "elo": np.array([ELO.get(pair, 0.0) for pair in pairs]),
        "one": np.array([ONE.get(c, 0.0) for _, c in pairs]),
        "none": np.zeros(len(player)),
    }[truth]
    skill = rng.normal(0, 0.1, players)[player]
    residual = effect + PRACTICE * lp + skill + rng.normal(0, 0.3, len(player))
    games = pl.DataFrame(
        {
            "player": [f"p{p:04}" for p in player],
            "node": "white_move_1",
            "band": band,
            "seen_before": player % 3 > 0,
            "choice": choice,
            "lp": lp,
            "residual": residual,
        }
    )
    sums = games.group_by("node", "band", "player", "seen_before", "choice").agg(
        pl.len().alias("games"),
        pl.col("lp").sum().alias("prior"),
        pl.col("lp").pow(2).sum().alias("prior_squared"),
        pl.col("residual").sum().alias("score"),
        pl.col("residual").sum(),
        (pl.col("residual") * pl.col("lp")).sum().alias("residual_prior"),
    )
    return games, sums


def test_gains_match_squared_errors_of_single_games() -> None:
    games, sums = holdout("elo", players=100)
    total = product_sums(differences(with_predictions(sums, model())))
    values = statistics(total.select("games", *PRODUCTS).sum().to_numpy()[0])

    games = games.filter(pl.col("choice") != "a4")  # not in the model
    games = games.filter(pl.col("choice").n_unique().over("player") > 1)
    elo = [ELO.get(pair, 0.0) for pair in games.select("band", "choice").iter_rows()]
    one = [ONE.get(choice, 0.0) for choice in games["choice"]]
    games = games.with_columns(
        y=pl.col("residual") - PRACTICE * pl.col("lp"), e=pl.Series(elo), g=pl.Series(one)
    ).with_columns(pl.col(c) - pl.col(c).mean().over("player") for c in ("y", "e", "g"))
    y, e, g = (games[c].to_numpy() for c in ("y", "e", "g"))
    assert values["elo_gain"] == pytest.approx(1e4 * np.mean(y**2 - (y - e) ** 2))
    assert values["one_effect_gain"] == pytest.approx(1e4 * np.mean(y**2 - (y - g) ** 2))
    slopes = np.linalg.lstsq(np.column_stack([g, e - g]), y)[0]
    assert values["elo_part_slope"] == pytest.approx(slopes[1])
    assert values["elo_slope"] == pytest.approx(e @ y / (e @ e))


@pytest.mark.parametrize(("truth", "beats"), [("elo", True), ("one", False), ("none", False)])
def test_verdict_follows_the_truth(truth: str, beats: bool, tmp_path: Path) -> None:
    _, sums = holdout(truth)
    (tmp_path / "sums").mkdir()
    sums.write_parquet(tmp_path / "sums/000.parquet")
    model().write_csv(tmp_path / "estimates.csv")
    settings = Phase3("2025-09", str(tmp_path), 1, 200, [-0.02, 0.0, 0.02])
    evaluate(tmp_path, tmp_path / "out", settings, 1)
    assert json.loads((tmp_path / "out/summary.json").read_text())["elo_beats_one_effect"] is beats

    row = pl.read_csv(tmp_path / "out/comparison.csv").filter(group="all nodes").to_dicts()[0]
    for name, right in {
        "elo_part_slope": {"elo": 1, "one": 0, "none": 0},
        "one_effect_slope": {"one": 1, "none": 0},
    }.items():
        if truth in right:
            error = (row[f"{name}_high"] - row[f"{name}_low"]) / 3.92
            assert abs(row[name] - right[truth]) < 3.5 * error
    bins = pl.read_csv(tmp_path / "out/calibration.csv")
    if truth == "elo":
        error = (bins["actual_high"] - bins["actual_low"]) / 3.92
        assert ((bins["actual"] - bins["predicted"]).abs() < 3.5 * error).all()
        assert bins["predicted"].is_sorted()


def test_intervals_have_the_right_width() -> None:
    """Against the spread of the statistic over independent holdouts."""
    values, widths = [], []
    for seed in range(40):
        games = with_predictions(holdout("elo", players=300, seed=seed)[1], model())
        row = compare(games, SETTINGS)[0].filter(group="all nodes").to_dicts()[0]
        values.append(row["elo_over_one_effect"])
        widths.append(row["elo_over_one_effect_high"] - row["elo_over_one_effect_low"])
    assert np.mean(widths) / 3.92 == pytest.approx(np.std(values), rel=0.35)


def test_advice_reports_what_each_pick_really_did() -> None:
    table, summary = advice(holdout("elo", players=3000)[1], model())
    assert table["elo_pick"].to_list() == ["d4", "c4"]
    assert table["one_effect_pick"].to_list() == ["d4", "d4"]
    truth = [0.06 - 0.06, 0.05 + 0.02]
    for row, right in zip(table.iter_rows(named=True), truth, strict=True):
        assert abs(row["difference"] - right) < 3.5 * row["difference_se"] + 1e-12
    assert abs(summary["elo_pick"] - summary["predicted"]) < 3.5 * summary["elo_pick_se"]
