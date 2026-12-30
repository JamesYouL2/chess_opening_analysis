from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pyfixest.estimation import feols

from chess_opening_analysis.config import Phase1
from chess_opening_analysis.expected import fit_expected
from chess_opening_analysis.feasibility import BANDS, prepare, simulate_scores, study_cell
from chess_opening_analysis.panel import Design


def players_and_choices(
    rng: np.random.Generator, players: int, games: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sorted by player, then choice."""
    player = np.repeat(np.arange(players), games)
    habit = rng.dirichlet([1, 1, 1], players)
    choice = np.array([rng.choice(3, p=habit[p]) for p in player])
    choice = choice[np.lexsort([choice, player])]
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


def test_blocks_of_players_add_up_to_the_whole() -> None:
    rng = np.random.default_rng(5)
    player, choice, prior = players_and_choices(rng, 40, 25)
    design = Design.build(player, choice, prior, 3)
    y = rng.normal(size=(len(player), 2))
    blocks = design.blocks(130)
    assert len(blocks) > 3
    parts = [design.moments(y[design.starts[a] : design.starts[b]], a, b) for a, b in blocks]
    np.testing.assert_allclose(np.concatenate(parts), design.moments(y))
    assert design.blocks(10**9) == [(0, 40)]


def test_unsorted_games_are_rejected() -> None:
    for player, choice in ([0, 0, 0], [1, 0, 1]), ([0, 1, 0], [0, 0, 1]):
        with pytest.raises(ValueError, match="not sorted"):
            Design.build(np.array(player), np.array(choice), np.zeros(3), 2)


def test_expected_score_recovers_a_known_curve() -> None:
    rng = np.random.default_rng(2)
    n = 200_000
    diff = rng.normal(0, 150, n).round().clip(-600, 600)
    color = rng.choice(["white", "black"], n)
    truth = 1 / (1 + 10 ** (-diff / 500)) + np.where(color == "white", 0.02, -0.02)
    games = pl.DataFrame(
        {
            "color": color,
            "control": rng.choice(["180+0", "300+3", "other"], n),
            "diff": diff.astype(int),
            "score": (rng.random(n) < truth).astype(float),
            "truth": truth,
        }
    )
    counts = games.group_by("color", "control", "diff").agg(
        pl.len().alias("games"), pl.col("score", "truth").mean()
    )
    fitted = fit_expected(counts).filter(pl.col("diff").abs() < 300)
    assert (fitted["expected"] - fitted["truth"]).abs().max() < 0.03  # pyright: ignore[reportOptionalOperand, reportOperatorIssue]
    # The same as fitting every game, each counted once.
    singles = games.select("color", "control", "diff", "score", games=pl.lit(1))
    points = fit_expected(singles).group_by("color", "control", "diff").agg(pl.first("expected"))
    both = fitted.join(points, on=["color", "control", "diff"])
    assert both.height == fitted.height
    np.testing.assert_allclose(both["expected"], both["expected_right"], atol=1e-9)


def test_prepare_matches_a_direct_calculation(tmp_path: Path) -> None:
    """Bands, choice codes and kept games, against plain Polars on a small month."""
    rng = np.random.default_rng(6)
    n, month = 6000, "2025-07"
    games = pl.DataFrame(
        {
            "game_id": [f"g{i}" for i in range(n)],
            "player": [f"p{i:02}" for i in rng.integers(0, 60, n)],
            "color": "white",
            "opp_elo": rng.integers(1000, 2000, n),
            "time_control": rng.choice(["180+0", "420+0"], n),
            "score": rng.integers(0, 2, n).astype(float),
            "timestamp": [datetime(2025, 7, 1) + timedelta(seconds=int(i)) for i in range(n)],
            "choice": rng.choice(["e4", "d4", "c4", "a4"], n, p=[0.6, 0.29, 0.1, 0.01]),
            "prior_games_with_choice": rng.integers(0, 9, n),
        }
    ).with_columns(
        # Medians on and next to band edges, and one player who only ever plays e4.
        player_elo=790 + 10 * pl.col("player").str.slice(1).cast(pl.Int64) % 1500,
        choice=pl.when(player="p07").then(pl.lit("e4")).otherwise("choice"),
        node=pl.lit("white_move_1"),
    )
    (tmp_path / f"games/month={month}").mkdir(parents=True)
    (tmp_path / f"decisions/month={month}").mkdir(parents=True)
    games.write_parquet(tmp_path / f"games/month={month}/a.parquet")
    for i, part in enumerate((pl.col("player") < "p31", pl.col("player") >= "p31")):
        path = tmp_path / f"decisions/month={month}/bucket_{i}.parquet"
        games.filter(part).write_parquet(path)

    settings = Phase1(month, 0, 10, 0.02, 10, [0.0], [0.0])
    cells = prepare(tmp_path, settings, tmp_path / "prepared", "1GB")
    prepared = pl.concat(
        [pl.read_parquet(path) for path in sorted((tmp_path / "prepared").glob("*.parquet"))]
    )

    edges = list(range(800, 2201, 200))
    median = pl.col("player_elo").median().over("player")
    direct = games.with_columns(band=pl.sum_horizontal(median >= edge for edge in edges))
    assert (BANDS[0], BANDS[1], BANDS[-1]) == ("under 800", "800-999", "2200+")
    assert cells["band"].to_list() == sorted(direct["band"].unique())
    for info in cells.iter_rows(named=True):
        cell = direct.filter(band=info["band"])
        shares = cell["choice"].value_counts(normalize=True, sort=True, name="share")
        kept = shares.filter(pl.col("share") >= 0.02)
        assert info["names"] == kept["choice"].to_list()
        assert info["shares"] == pytest.approx(kept["share"].to_list())
        assert info["has_other"] == (len(kept) < len(shares))
        assert (info["games"], info["players"]) == (cell.height, cell["player"].n_unique())
        codes = {name: i for i, name in enumerate(info["names"])}
        code = pl.col("choice").replace_strict(codes, default=len(codes), return_dtype=pl.Int8)
        cell = cell.with_columns(code=code).filter(pl.col("code").n_unique().over("player") > 1)
        cell = cell.sort("player", "code", "timestamp")
        saved = prepared.filter(band=info["band"])
        assert "p07" not in cell["player"]
        assert saved["code"].to_list() == cell["code"].to_list()
        assert saved["prior"].to_list() == cell["prior_games_with_choice"].to_list()
        assert saved["score"].to_list() == cell["score"].to_list()
        assert (saved["player_id"].rank("dense") == cell["player"].rank("dense")).all()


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
            "player_id": player,
            "code": choice,
            "prior": prior,
            "score": rng.integers(0, 2, len(player)).astype(float),
            "expected": np.full(len(player), 0.5),
        }
    )
    info = {"node": "node", "band": 0, "players": 300, "games": cell.height}
    info |= {"names": ["e4", "d4", "c4"], "shares": [0.4, 0.3, 0.3], "has_other": False}
    settings = Phase1("", 0, 200, 0.02, 10, [0.0, 0.05], [0.0, 0.03])
    rows = study_cell(info, cell, settings, [0])
    assert len(rows) == 2
    for row in rows:
        for spread in (0, 3):
            assert row[f"mean_s{spread}_e5"] == pytest.approx(0.05, abs=0.005)
            found = row[f"found_s{spread}_e0"]
            assert isinstance(found, float)
            assert found < 0.12
