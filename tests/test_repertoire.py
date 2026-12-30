from pathlib import Path

import numpy as np
import polars as pl
import pytest
from test_phase2 import BUCKETS, MONTHS, SETTINGS, white_first_moves
from test_phase2 import data as data

from chess_opening_analysis.config import Repertoire
from chess_opening_analysis.effects import Sums, within
from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.repertoire import edges, estimate, posterior
from chess_opening_analysis.summarize import summarize


def settings(model: str = "", **changes: float) -> Repertoire:
    values = {"min_share": 0.002, "common_share": 0.02, "new_below": 3, "specialist_from": 8}
    values |= {"min_players": 5, "beats_usual": 0.95, "beats_common": 0.99, "confirm": 0.95}
    values |= {"draws": 20000, "seed": 1} | changes
    return Repertoire(model=model, confirm_history=[], confirm_month="", **values)  # pyright: ignore[reportArgumentType]


def test_edges_match_the_phase_2_estimate() -> None:
    rng = np.random.default_rng(1)
    games = rng.poisson([8, 2, 0.5, 0.2], (300, 4)).astype(float)
    games = games[games.sum(axis=1) > 0]
    residual = games * 0.01 + rng.normal(0, 0.45, games.shape) * np.sqrt(games)
    none = np.zeros(len(games))
    sums = Sums(games, games * 0, none, residual, residual, none)
    expected = within(sums, practice=False)
    beta, cov = edges(games, residual)
    assert beta == pytest.approx(expected.beta, rel=1e-9)
    assert cov == pytest.approx(expected.cov, rel=1e-9)


def simulate(rng: np.random.Generator, moves: int = 12, bands: int = 6) -> dict[str, np.ndarray]:
    """True edges and noisy estimates. Rare moves are noisier, and unseen in some bands."""
    share = np.geomspace(0.25, 0.002, moves)
    rarity, weight = -np.log2(share), rng.dirichlet(np.full(bands, 5.0))
    centered = rarity - rarity.mean()
    overall = rng.normal(0.01, 0.01) + rng.normal(0, 0.003) * centered
    truth = overall + rng.normal(0, 0.012, moves)
    by_band = truth[:, None] + rng.normal(0, 0.015, bands) + rng.normal(0, 0.006, (moves, bands))
    se = 0.0012 / np.sqrt(share[:, None] * weight)
    move, band = np.nonzero((se < 0.05) & (rng.random((moves, bands)) < 0.8))
    se = se[move, band]
    return {
        "beta": by_band[move, band] + rng.normal(0, se),
        "cov": np.diag(se**2),
        "move": move,
        "band": band,
        "rarity": rarity,
        "weight": weight,
        "truth": by_band @ weight,
    }


def test_probabilities_mean_what_they_say() -> None:
    rng = np.random.default_rng(2)
    covered, said, right, picked = [], [], [], []
    for _ in range(80):
        case = simulate(rng)
        truth = case.pop("truth")
        fit = posterior(**case, draws=4000, rng=rng)  # pyright: ignore[reportArgumentType]
        low, high = np.percentile(fit.draws, [2.5, 97.5], axis=0)
        covered += list((low < truth) & (truth < high))
        pick = fit.mean[:6].argmax()
        beats = (fit.draws[:, 6:] > fit.draws[:, [pick]]).mean(axis=0)
        said += list(beats)
        right += list(truth[6:] > truth[pick])
        picked += list((truth[6:] > truth[pick])[beats > 0.95])
    assert 0.92 < np.mean(covered) < 0.98
    said, right = np.array(said), np.array(right)
    for low, high in ((0, 0.1), (0.1, 0.4), (0.4, 0.8)):
        group = (said >= low) & (said < high)
        assert abs(said[group].mean() - right[group].mean()) < 0.1
    assert not picked or np.mean(picked) > 0.8


def test_the_same_result_counts_for_less_when_a_move_is_rarer() -> None:
    share = np.array([0.2, 0.15, 0.1, 0.05, 0.05, 0.003])
    beta = np.array([0.01, 0.0, 0.005, 0.03, -0.005, 0.03])
    se = 0.0008 / np.sqrt(share)
    fit = posterior(
        beta, np.diag(se**2), np.arange(6), np.zeros(6, int), -np.log2(share), np.ones(1),
        20000, np.random.default_rng(3),
    )  # fmt: skip
    assert fit.mean[5] < fit.mean[3] < 0.03
    assert (fit.draws[:, 5] > 0.01).mean() < (fit.draws[:, 3] > 0.01).mean()


def test_a_move_of_weak_players_is_compared_as_if_all_played_it() -> None:
    # Both moves are equally good, but edges are 4 points larger in the first band.
    move, band = np.array([0, 0, 1]), np.array([0, 1, 0])
    beta = np.array([0.05, 0.01, 0.05])
    fit = posterior(
        beta, np.eye(3) * 1e-6, move, band, np.array([3.0, 3.0]), np.ones(2),
        20000, np.random.default_rng(4),
    )  # fmt: skip
    assert fit.mean[0] == pytest.approx(0.03, abs=0.002)
    assert fit.mean[1] == pytest.approx(0.03, abs=0.01)
    assert np.ptp(np.percentile(fit.draws[:, 1], [2.5, 97.5])) > 0.01


def test_experience_matches_a_direct_count(data: tuple[Path, pl.DataFrame], tmp_path: Path) -> None:
    for bucket in range(BUCKETS):
        summarize(data[0] / "split", bucket, tmp_path, SETTINGS, MONTHS, "1GB", experience=(3, 8))
    direct: dict[tuple[str, str, int], list[float]] = {}
    for player, own in white_first_moves(data).items():
        for game in own:
            if game["timestamp"].month == 6:
                continue
            prior = sum(
                g["choice"] == game["choice"] and g["timestamp"] < game["timestamp"] for g in own
            )
            total = direct.setdefault(
                (player, game["choice"], (prior >= 3) + (prior >= 8)), [0, 0.0]
            )
            total[0] += 1
            total[1] += game["residual"]
    saved = pl.read_parquet(tmp_path / "sums/*.parquet").filter(node="white_move_1")
    found = {
        (r["player"], r["choice"], r["level"]): [r["games"], r["residual"]]
        for r in saved.iter_rows(named=True)
    }
    assert found.keys() == direct.keys()
    for key, values in direct.items():
        assert found[key] == pytest.approx(values, abs=1e-6)


def write_sums(folder: Path, rng: np.random.Generator, rare: float) -> None:
    """Players' sums where d4 is worth 1 point and the rare b3 is worth `rare`."""
    truth = {"e4": 0.0, "d4": 0.01, "c4": 0.0, "b3": rare}
    rows = []
    for player in range(6000):
        skill, band = rng.normal(0, 0.05), int(rng.integers(3, 6))
        for choice, share in {"e4": 0.6, "d4": 0.3, "c4": 0.09, "b3": 0.01}.items():
            for level in (0, 1, 2):
                n = rng.poisson(200 * share)
                if n:
                    residual = n * (skill + truth[choice]) + rng.normal(0, 0.45) * n**0.5
                    rows.append(("white_move_1", band, f"p{player}", choice, level, n, residual))
    names = ["node", "band", "player", "choice", "level", "games", "residual"]
    folder.mkdir()
    pl.DataFrame(rows, schema=names, orient="row").write_parquet(folder / "000.parquet")


@pytest.mark.parametrize("rare", [0.01, 0.05])
def test_only_a_clearly_better_rare_move_is_confirmed(tmp_path: Path, rare: float) -> None:
    row = {"node": "white_move_1", "band": BANDS[4], "reference": "e4", "enough_data": True}
    pl.DataFrame([row | {"choice": "d4"}]).write_csv(tmp_path / "estimates.csv")
    rules = settings(str(tmp_path), min_players=50)
    rng = np.random.default_rng(5)
    write_sums(tmp_path / "search", rng, rare)
    estimate(tmp_path / "search", tmp_path / "found", rules, 1)
    found = pl.read_csv(tmp_path / "found/moves.csv")
    assert found["list"].unique().sort().to_list() == ["new", "specialist"]
    assert found.filter("pick")["choice"].to_list() == ["d4", "d4"]
    assert found.filter("candidate")["choice"].to_list() == (["b3", "b3"] if rare > 0.01 else [])
    write_sums(tmp_path / "later", rng, 0.05)
    estimate(tmp_path / "later", tmp_path / "confirmed", rules, 1, tmp_path / "found")
    later = pl.read_csv(tmp_path / "confirmed/moves.csv")
    # A move that was no candidate is not confirmed, however well it does later.
    assert later.filter("confirmed")["choice"].to_list() == (["b3", "b3"] if rare > 0.01 else [])
