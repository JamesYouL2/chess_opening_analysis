import math
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pyfixest.estimation import feols
from test_familiarity import BUCKETS, write_games

from chess_opening_analysis.familiarity import split
from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.surprise import (
    BY_AMOUNT,
    MEASURES,
    PRODUCTS,
    VARIABLES,
    contrast,
    estimate,
    face,
    summarize,
)


def games_with_types(rng: np.random.Generator, players: int, surprise: float) -> pl.DataFrame:
    """Opponents who often face the choice are also harder to beat, whatever is played."""
    size = rng.integers(10, 80, players)
    player = np.repeat(np.arange(players), size)
    played = rng.random(len(player)) < 0.3
    circle = rng.beta(2, 6, len(player))  # how often this opponent faces the choice
    seen = rng.exponential(40, len(player)).astype(int)
    faced = rng.binomial(seen, circle)
    x, z = np.log1p(faced), np.log1p(seen)
    p = np.log1p(rng.integers(0, 60, len(player)))
    skill = rng.normal(0, 0.1, players)[player]
    r = 0.05 * played - surprise * x * played + 0.03 * x - 0.02 * z + 0.02 * p + skill
    return pl.DataFrame(
        {"player": player, "played": played, "x": x, "n": (faced == 0).astype(float), "z": z}
        | {"w": z**2, "p": p, "r": r + rng.normal(0, 0.4, len(player)), "one": 1.0}
        | {"own": np.log1p(seen - faced)}
    )


def sums(games: pl.DataFrame) -> pl.DataFrame:
    return (
        games.group_by("player", "played")
        .agg(
            pl.col("own").sum(),
            *((pl.col(a) * pl.col(b)).sum().alias(f"{a}_{b}") for a, b in PRODUCTS),
        )
        .filter(pl.len().over("player") == 2)
    )


def test_matches_pyfixest() -> None:
    games = games_with_types(np.random.default_rng(1), 100, 0.03)
    games = games.filter(pl.col("played").n_unique().over("player") == 2)
    value, error, _, averages = contrast(sums(games))
    frame = {"r": games["r"].to_numpy(), "player": games["player"].to_numpy()}
    names = []
    for name, only in BY_AMOUNT:
        names.append(f"{name}_{'choice' if only else 'any'}")
        frame[names[-1]] = (games[name] * (games["played"] if only else 1)).to_numpy()
    formula = f"r ~ {' + '.join(names)} | player"
    reference = feols(formula, pd.DataFrame(frame), vcov={"CRV1": "player"})
    se = np.sqrt(np.square(error).sum(axis=0))
    for measure, name in (("slope", "x_choice"), ("placebo", "x_any")):
        i = MEASURES.index(measure)
        assert value[i] == pytest.approx(reference.coef()[name], rel=1e-6)
        assert se[i] == pytest.approx(reference.se()[name], rel=1e-6)
    assert averages["games"] == games["played"].sum()


@pytest.mark.parametrize("surprise", [0.0, 0.03])
def test_finds_surprise_but_not_differences_between_opponents(surprise: float) -> None:
    games = games_with_types(np.random.default_rng(2), 6000, surprise)
    value, error, _, _ = contrast(sums(games))
    result = dict(zip(MEASURES, value, strict=True))
    se = dict(zip(MEASURES, np.sqrt(np.square(error).sum(axis=0)), strict=True))
    chosen = games.filter("played")
    usual = games.filter(~pl.col("played"))["own"].to_numpy().mean()
    gap = float(usual - chosen["x"].to_numpy().mean())
    truth = {"slope": -surprise, "placebo": 0.03, "surprise": surprise * gap}
    truth["now"] = 0.05 - surprise * float(chosen["x"].to_numpy().mean())
    truth["known"] = truth["now"] - truth["surprise"]
    for name, expected in truth.items():
        assert abs(result[name] - expected) < 3.5 * se[name], name
    assert (result["surprise"] > 1.96 * se["surprise"]) == (surprise > 0)
    assert (result["first"] > 1.96 * se["first"]) == (surprise > 0)


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("surprise")
    rng = np.random.default_rng(4)
    model = folder / "model"
    model.mkdir()
    grid = [
        {"color": color, "control": control, "diff": diff, "expected": 0.5 + diff / 2000}
        for color in ("white", "black")
        for control in ("180+0", "other")
        for diff in range(-600, 601)
    ]
    pl.DataFrame(grid).write_parquet(model / "expected.parquet")
    row = {"band": BANDS[4], "share": 0.2, "enough_data": True}
    choices = [("white_move_1", "e4", "d4"), ("white_move_1", "e4", "c4")]
    choices += [("black_vs_e4", "e5", "c5")]
    pl.DataFrame([row | {"node": n, "reference": r, "choice": c} for n, r, c in choices]).write_csv(
        model / "estimates.csv"
    )
    for month, count in ((6, 60), (7, 1200), (8, 1200)):  # some have never faced a move
        write_games(folder / f"games/{month}", rng, month, count)
        files = [folder / f"games/{month}/games.parquet"]
        split(files, folder / f"split/{month}", BUCKETS, month > 6, model, "1GB")
    for bucket in range(BUCKETS):
        face(folder / "split", bucket, folder / "faced", BUCKETS, model, "1GB")
    for bucket in range(BUCKETS):
        summarize(folder / "faced", bucket, folder / "summary", model, "1GB")
    estimate(folder / "summary", folder / "results", model, BUCKETS)
    return folder


def test_sums_match_a_direct_count(pipeline: Path) -> None:
    games = pl.read_parquet([pipeline / f"games/{m}/games.parquet" for m in (6, 7, 8)])
    white = games.filter(color="white").rename({"player": "white"})
    black = games.filter(color="black").select("game_id", pl.col("player").alias("black"))
    rows = [
        (g["timestamp"], g["white"], g["black"], g["plies"][0], g)
        for g in white.join(black, on="game_id").iter_rows(named=True)
    ]
    direct: dict[tuple[str, str, bool], np.ndarray] = {}
    for when, player, opponent, move, game in rows:
        if when.month == 6:
            continue
        before = [row for row in rows if row[0] < when]
        met = [row[3] for row in before if row[2] == opponent]
        p = math.log1p(sum(row[1] == player and row[3] == move for row in before))
        r = game["score"] - 0.5 - (game["player_elo"] - game["opp_elo"]) / 2000
        z = math.log1p(len(met))
        for choice in ("d4", "c4") if move == "e4" else (move,):
            faced = met.count(choice)
            numbers = (1, math.log1p(faced), faced == 0, z, z * z, p, r)
            values = dict(zip(VARIABLES, numbers, strict=True))
            total = [math.log1p(met.count(move))] + [values[a] * values[b] for a, b in PRODUCTS]
            key = (player, choice, move != "e4")
            direct[key] = direct.get(key, np.zeros(len(total))) + np.array(total, float)
    direct = {key: v for key, v in direct.items() if (*key[:2], not key[2]) in direct}
    saved = pl.read_parquet(pipeline / "summary/*.parquet").filter(node="white_move_1")
    columns = ["own", *(f"{a}_{b}" for a, b in PRODUCTS)]
    found = {
        (row["player"], row["choice"], row["played"]): [row[c] for c in columns]
        for row in saved.iter_rows(named=True)
    }
    assert found.keys() == direct.keys()
    for key, values in direct.items():
        assert found[key] == pytest.approx(values, abs=1e-8)


def test_results_cover_the_frozen_choices(pipeline: Path) -> None:
    choices = pl.read_csv(pipeline / "results/choices.csv")
    assert choices["choice"].to_list() == ["d4", "c4", "c5"]
    pooled = pl.read_csv(pipeline / "results/pooled.csv")
    weights = choices["games"] / choices["games"].sum()
    everything = pooled.row(0, named=True)
    for measure in MEASURES:
        average = (weights * choices[measure]).sum()
        assert everything[measure] == pytest.approx(average, abs=1e-5)
