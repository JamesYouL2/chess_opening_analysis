import json
import math
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis.config import Phase2
from chess_opening_analysis.effects import within
from chess_opening_analysis.phase2 import cell_sums, common_reference, estimate, switch_results
from chess_opening_analysis.summarize import expected_scores, split, summarize

SETTINGS = Phase2("2025-06", ["2025-07", "2025-08"], 0.02, 0.8, 0.02, 0.01, 6, 6, 3)
MONTHS = ["2025-06", "2025-07", "2025-08"]
BUCKETS = 3


def month_of_games(rng: np.random.Generator, month: int, n: int) -> pl.DataFrame:
    start = datetime(2025, month, 1)
    first = rng.choice(["e4", "d4", "c4"], n, p=[0.6, 0.3, 0.1])
    reply = rng.choice(["e5", "c5", "d5", "Nf6"], n)
    third = rng.choice(["Nf3", "c4"], n)
    return pl.DataFrame(
        {
            "game_id": [f"{month}{i}" for i in range(n)],
            "player": [f"p{i:02}" for i in rng.integers(0, 40, n)],
            "color": rng.choice(["white", "black"], n),
            "player_elo": rng.integers(1410, 1590, n).astype(np.int16),
            "opp_elo": rng.integers(1300, 1700, n).astype(np.int16),
            "time_control": rng.choice(["180+0", "300+3", "420+0"], n),
            "score": rng.choice([0.0, 0.5, 1.0], n),
            # Few distinct times, so that many games are simultaneous.
            "timestamp": [start + timedelta(seconds=int(s)) for s in rng.integers(0, n // 2, n)],
            "plies": [list(p) for p in zip(first, reply, third, strict=True)],
        }
    ).sort("player", "timestamp")


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, pl.DataFrame]:
    """Three months, two files each, split and summarized. Returns the folder and the games."""
    folder = tmp_path_factory.mktemp("phase2")
    rng = np.random.default_rng(7)
    months = []
    for month in (6, 7, 8):
        name = f"2025-{month:02}"
        for part in (1, 2):
            games = month_of_games(rng, month, 1500)
            path = folder / f"games/{name}-{part}.parquet"
            path.parent.mkdir(exist_ok=True)
            games.write_parquet(path)
            record = {"counts": {"player_game_rows": games.height}}
            path.with_suffix(".json").write_text(json.dumps(record))
            split([path], folder / f"split/{name}-{part}", BUCKETS, month > 6, "1GB")
            months.append(games)
    for bucket in range(BUCKETS):
        summarize(folder / "split", bucket, folder / "summary", SETTINGS, MONTHS, "1GB")
    return folder, pl.concat(months)


def white_first_moves(data: tuple[Path, pl.DataFrame]) -> dict[str, list[dict[str, Any]]]:
    """Each player's games as White in the order used, with the residual."""
    folder, games = data
    curves = expected_scores(sorted(folder.glob("split/*/counts.parquet")))
    expected = {row[:3]: row[3] for row in curves.iter_rows()}
    players: dict[str, list[dict[str, Any]]] = {}
    for game in games.filter(color="white").iter_rows(named=True):
        control = game["time_control"] if game["time_control"] != "420+0" else "other"
        diff = game["player_elo"] - game["opp_elo"]
        game["residual"] = game["score"] - expected["white", control, diff]
        game["choice"] = game["plies"][0]
        players.setdefault(game["player"], []).append(game)
    for own in players.values():
        own.sort(key=lambda g: (g["timestamp"], g["choice"]))
    return players


def test_sums_match_a_direct_calculation(data: tuple[Path, pl.DataFrame]) -> None:
    sums = pl.read_parquet(data[0] / "summary/sums/*.parquet")
    saved = {
        (row["player"], row["choice"]): row
        for row in sums.filter(node="white_move_1").iter_rows(named=True)
    }
    direct: dict[tuple[str, str], Counter[str]] = {}
    for player, own in white_first_moves(data).items():
        for game in own:
            if game["timestamp"] < datetime(2025, 7, 1):
                continue
            earlier = sum(
                g["choice"] == game["choice"] and g["timestamp"] < game["timestamp"] for g in own
            )
            lp = math.log1p(earlier)
            total = direct.setdefault((player, game["choice"]), Counter())
            total.update(
                {
                    "games": 1,
                    "prior": lp,
                    "prior_squared": lp**2,
                    "score": game["score"],
                    "residual": game["residual"],
                    "residual_prior": game["residual"] * lp,
                }  # pyright: ignore[reportArgumentType]
            )
    assert saved.keys() == direct.keys()
    for key, total in direct.items():
        for column, value in total.items():
            assert saved[key][column] == pytest.approx(value, abs=1e-9)
    # Seven nodes, and White's second moves only after White's first.
    games = dict(sums.group_by("node").agg(pl.col("games").sum()).iter_rows())
    assert len(games) == 7
    assert games["white_vs_e4_e5"] + games["white_vs_e4_c5"] < games["white_move_1"]


def test_switches_match_a_direct_calculation(data: tuple[Path, pl.DataFrame]) -> None:
    # Random players try every move at once, so only shorten the wait to get some switches.
    folder, _ = data
    settings = Phase2(SETTINGS.history, SETTINGS.train, 0.02, 0.8, 0.02, 0.01, 0, 6, 3)
    direct = {}
    summarize(folder / "split", 0, folder / "other", settings, MONTHS, "1GB")
    saved = pl.read_parquet(folder / "other/switches/*.parquet").filter(node="white_move_1")
    players = set(pl.read_parquet(folder / "other/sums/*.parquet")["player"])
    for player, own in white_first_moves(data).items():
        for choice in ("e4", "d4", "c4"):
            at = next((i for i, g in enumerate(own) if g["choice"] == choice), None)
            if player in players and at is not None and own[at]["timestamp"].month > 6:
                new = [g["residual"] for g in own if g["choice"] == choice]
                direct[player, choice] = (len(new), np.mean(new[:3]))
    assert {(r["player"], r["choice"]) for r in saved.iter_rows(named=True)} == direct.keys()
    for row in saved.iter_rows(named=True):
        games, first = direct[row["player"], row["choice"]]
        assert row["new_games"] == games
        assert row["first"] == pytest.approx(first)


def test_a_switch_compares_the_right_games(tmp_path: Path) -> None:
    """One player: 8 games with e4, then 7 with d4, each won or lost in known windows."""
    wins = [0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 1, 1, 1]
    rng = np.random.default_rng(8)
    others = month_of_games(rng, 7, 3000)
    start = datetime(2025, 7, 1)
    mine = others[: len(wins)].with_columns(
        player=pl.lit("me"),
        color=pl.lit("white"),
        opp_elo=pl.col("player_elo"),
        time_control=pl.lit("180+0"),
        score=pl.Series(wins, dtype=pl.Float64),
        timestamp=pl.Series([start + timedelta(seconds=i) for i in range(len(wins))]),
        plies=pl.Series([["e4", "e5", "Nf3"]] * 8 + [["d4", "d5", "c4"]] * 7),
    )
    for month, games in ((6, month_of_games(rng, 6, 100)), (7, pl.concat([others, mine]))):
        path = tmp_path / f"{month}.parquet"
        games.write_parquet(path)
        record = {"counts": {"player_game_rows": games.height}}
        path.with_suffix(".json").write_text(json.dumps(record))
        split([path], tmp_path / f"split/{month}", 1, month == 7, "1GB")
    settings = Phase2("2025-06", ["2025-07"], 0.02, 0.8, 0.02, 0.01, 6, 6, 3)
    summarize(tmp_path / "split", 0, tmp_path / "summary", settings, MONTHS[:2], "1GB")
    switches = pl.read_parquet(tmp_path / "summary/switches/*.parquet")
    row = switches.filter(player="me", node="white_move_1").row(0, named=True)
    assert (row["choice"], row["new_games"]) == ("d4", 7)
    # The same expected score every game, so differences between windows are exact.
    assert row["just_before"] - row["earlier"] == pytest.approx(1)
    assert row["first"] - row["just_before"] == pytest.approx(-1)
    assert row["later"] - row["first"] == pytest.approx(1)


def test_a_month_outside_history_and_training_is_refused(
    data: tuple[Path, pl.DataFrame], tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match="2025-08"):
        summarize(data[0] / "split", 0, tmp_path, SETTINGS, MONTHS[:2], "1GB")


def test_estimates_use_one_reference_and_match_the_estimator(
    data: tuple[Path, pl.DataFrame], tmp_path: Path
) -> None:
    summary = data[0] / "summary"
    with pytest.raises(ValueError, match="3 of 4 buckets"):
        estimate(summary, tmp_path, SETTINGS, BUCKETS + 1)
    estimate(summary, tmp_path, SETTINGS, BUCKETS)
    table = pl.read_csv(tmp_path / "estimates.csv").filter(node="white_move_1")
    assert table["reference"].unique().to_list() == ["e4"]
    assert table["choice"].to_list() == ["d4", "c4"]
    node = pl.read_parquet(summary / "sums/*.parquet").filter(node="white_move_1")
    fit = within(cell_sums(node, ["e4", "d4", "c4"]))
    assert table["within"].to_list() == pytest.approx(fit.beta.tolist(), abs=1e-5)
    assert table["within_se"].to_list() == pytest.approx(fit.se.tolist(), abs=1e-5)
    # Results are random here, so shrinking pulls every estimate towards zero.
    assert (table["shrunk"].abs() < table["within"].abs() + 0.01).all()


def test_reference_must_be_common_in_every_band() -> None:
    shares = pl.DataFrame(
        {"band": [1, 1, 2, 2], "choice": ["a", "b", "b", "c"], "games": [90, 10, 20, 80]}
    )
    assert common_reference(shares) == "b"
    with pytest.raises(ValueError, match="no choice"):
        common_reference(shares.filter(pl.col("choice") != "b"))


def test_switch_standard_errors_count_each_player_once() -> None:
    rng = np.random.default_rng(9)
    value = rng.normal(size=50)
    # Two identical switches per player hold no more information than one.
    once = pl.DataFrame({"player": [f"p{i}" for i in range(50)], "first": value})
    once = once.with_columns(
        node=pl.lit("white_move_1"),
        new_games=pl.lit(6),
        **{name: pl.lit(0.0) for name in ("earlier", "just_before", "later")},
    )
    for frame in (once, pl.concat([once, once])):
        result = switch_results(frame, SETTINGS).row(0, named=True)
        assert result["change_first"] == pytest.approx(value.mean())
        assert result["change_first_se"] == pytest.approx(value.std() / 50**0.5)
