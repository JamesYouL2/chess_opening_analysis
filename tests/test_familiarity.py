import math
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pyfixest.estimation import feols

from chess_opening_analysis.config import Familiarity
from chess_opening_analysis.familiarity import (
    PAIRS,
    Pool,
    edges,
    estimate,
    face,
    least_squares,
    split,
    summarize,
)
from chess_opening_analysis.feasibility import BANDS

BUCKETS = 3
LEVELS = [16, 24]


def decisions(
    rng: np.random.Generator, players: int, slopes: tuple[float, float, float]
) -> pl.DataFrame:
    """Games with three choices, whose value changes by `slopes` with opponents' experience."""
    size = rng.integers(5, 80, players)
    player = np.repeat(np.arange(players), size)
    code = rng.choice(3, len(player), p=[0.6, 0.25, 0.15])
    seen = rng.exponential(40, len(player)).astype(int)
    faced = rng.binomial(seen, np.array([0.6, 0.25, 0.15])[code])
    x, z = np.log1p(faced), np.log1p(seen)
    p = np.log1p(rng.integers(0, 60, len(player)))
    effect = np.array([0.0, 0.10, -0.05])[code] + np.array(slopes)[code] * x
    skill = rng.normal(0, 0.1, players)[player]
    r = effect - 0.01 * z + 0.02 * p + skill + rng.normal(0, 0.4, len(player))
    return pl.DataFrame(
        {"player": player, "code": code, "faced": faced, "x": x, "z": z, "p": p, "r": r}
    )


def sums(games: pl.DataFrame, *keys: str) -> pl.DataFrame:
    return games.group_by("player", "code", *keys).agg(
        pl.len().alias("games"),
        pl.col("x", "z", "p", "r").sum(),
        *((pl.col(a) * pl.col(b)).sum().alias(a + b) for a, b in PAIRS),
    )


@pytest.mark.parametrize("slopes", [True, False])
def test_estimates_from_sums_match_pyfixest(slopes: bool) -> None:
    games = decisions(np.random.default_rng(1), 80, (0.0, -0.03, 0.02))
    games = games.filter(pl.col("code").n_unique().over("player") > 1)
    beta, influence, _, _ = least_squares(sums(games), 3, slopes)
    columns = {f"c{k}": (pl.col("code") == k).cast(pl.Float64) for k in range(3)}
    frame = games.with_columns(**columns).with_columns(
        (pl.col(f"c{k}") * pl.col("x")).alias(f"x{k}") for k in range(3)
    )
    terms = ["c1", "c2", *(["x0", "x1", "x2"] if slopes else []), "z", "p"]
    data = {name: frame[name].to_numpy() for name in ["r", "player", *terms]}
    reference = feols(
        f"r ~ {' + '.join(terms)} | player", pd.DataFrame(data), vcov={"CRV1": "player"}
    )
    assert beta == pytest.approx(np.asarray(reference.coef()), rel=1e-6)
    se = np.sqrt(np.square(influence).sum(axis=0))
    assert se == pytest.approx(np.asarray(reference.se()), rel=1e-6)


def test_surprise_is_found_only_when_it_is_there() -> None:
    for slope in (-0.04, 0.0):
        games = decisions(np.random.default_rng(2), 3000, (0.0, slope, slope))
        value, error, _ = edges(sums(games), 3)
        se = np.sqrt(np.square(error).sum(axis=0))
        means = games.group_by("code").agg(pl.col("x").mean()).sort("code")["x"].to_numpy()
        for k, effect in ((1, 0.10), (2, -0.05)):
            truth = [
                effect + slope * means[k],
                effect + slope * means[0],
                slope * (means[k] - means[0]),
                slope,
            ]
            assert (np.abs(value[k - 1] - truth) < 3.5 * se[k - 1]).all()
        found = value[0, 2] > 1.96 * se[0, 2]
        assert found == (slope < 0)


@pytest.mark.parametrize("faced", [0, 7])
def test_a_choice_without_variation_leaves_the_others_alone(faced: int) -> None:
    games = decisions(np.random.default_rng(3), 300, (0.0, -0.03, 0.02))
    constant = pl.when(pl.col("code") == 2).then(math.log1p(faced)).otherwise("x")
    games = games.with_columns(x=constant)
    value, error, _ = edges(sums(games), 3)
    assert np.isnan(value[1]).all()
    # The same as with one shared effect for that choice, and no slope for it.
    data = games.filter(pl.col("code").n_unique().over("player") > 1).with_columns(
        c1=(pl.col("code") == 1).cast(pl.Float64),
        c2=(pl.col("code") == 2).cast(pl.Float64),
        x0=pl.when(code=0).then("x").otherwise(0.0),
        x1=pl.when(code=1).then("x").otherwise(0.0),
    )
    names = ["r", "player", "c1", "c2", "x0", "x1", "z", "p"]
    frame = pd.DataFrame({name: data[name].to_numpy() for name in names})
    reference = feols("r ~ c1 + c2 + x0 + x1 + z + p | player", frame, vcov={"CRV1": "player"})
    assert value[0, 3] == pytest.approx(reference.coef()["x1"], rel=1e-6)
    se = np.sqrt(np.square(error[:, 0, 3]).sum())
    assert se == pytest.approx(reference.se()["x1"], rel=2e-3)


def test_pool_adds_a_players_errors_before_squaring() -> None:
    pool = Pool()
    who = pl.Series("player", ["a", "b"])
    for sign in (1, -1):
        error = np.array([[[0.3 * sign]], [[0.4]]])
        pool.add("all", np.array([10.0]), np.array([[0.5 + 0.1 * sign]]), error, who)
    row = pool.result(["value"]).row(0, named=True)
    # The errors of "a" cancel, those of "b" add up.
    assert (row["value"], row["value_se"]) == pytest.approx((0.5, 0.4))


def write_games(folder: Path, rng: np.random.Generator, month: int, n: int) -> None:
    """Both players' rows of each game, as extracted, with many games in the same second."""
    pairs = np.array([rng.choice(30, 2, replace=False) for _ in range(n)])
    elo = rng.integers(1420, 1580, (n, 2)).astype(np.int16)
    result = rng.choice([0.0, 0.5, 1.0], n)
    start = datetime(2025, month, 1)
    common = {
        "game_id": [f"{month}-{i}" for i in range(n)],
        "time_control": rng.choice(["180+0", "420+0"], n),
        "timestamp": [start + timedelta(seconds=int(s)) for s in rng.integers(0, n // 2, n)],
        "plies": [
            [str(rng.choice(["e4", "d4", "c4"], p=[0.5, 0.3, 0.2])), str(reply), "Nf3", "a6"]
            for reply in rng.choice(["e5", "c5", "d5"], n)
        ],
    }
    sides = [
        pl.DataFrame(common).with_columns(
            player=pl.Series([f"p{i}" for i in pairs[:, me]]),
            color=pl.lit(color),
            player_elo=pl.Series(elo[:, me]),
            opp_elo=pl.Series(elo[:, 1 - me]),
            score=pl.Series(result if me == 0 else 1 - result),
        )
        for me, color in enumerate(("white", "black"))
    ]
    folder.mkdir(parents=True)
    pl.concat(sides).write_parquet(folder / "games.parquet")


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("familiarity")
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
    frozen = {"node": "white_move_1", "band": BANDS[4], "reference": "e4", "enough_data": True}
    pl.DataFrame([frozen | {"choice": c, "share": 0.2} for c in ("d4", "c4")]).write_csv(
        model / "estimates.csv"
    )
    for month in (6, 7, 8):
        write_games(folder / f"games/{month}", rng, month, 1200)
        files = [folder / f"games/{month}/games.parquet"]
        split(files, folder / f"split/{month}", BUCKETS, month > 6, model, "1GB")
    settings = Familiarity(str(model), LEVELS, 20)
    for bucket in range(BUCKETS):
        face(folder / "split", bucket, folder / "faced", BUCKETS, "1GB")
    for bucket in range(BUCKETS):
        summarize(folder / "faced", bucket, folder / "summary", settings, "1GB")
    estimate(folder / "summary", folder / "results", settings, model, BUCKETS)
    return folder


def test_experience_matches_a_direct_count(pipeline: Path) -> None:
    games = pl.read_parquet([pipeline / f"games/{m}/games.parquet" for m in (6, 7, 8)])
    white = games.filter(color="white").rename({"player": "white"})
    black = games.filter(color="black").select("game_id", pl.col("player").alias("black"))
    rows = [
        (g["timestamp"], g["white"], g["black"], g["plies"][0], g)
        for g in white.join(black, on="game_id").iter_rows(named=True)
    ]
    direct: dict[tuple[str, str, int], list[float]] = {}
    for when, player, opponent, choice, game in rows:
        if when.month == 6:
            continue
        before = [row for row in rows if row[0] < when]
        faced = sum(row[2] == opponent and row[3] == choice for row in before)
        seen = sum(row[2] == opponent for row in before)
        own = sum(row[1] == player and row[3] == choice for row in before)
        level = sum(faced >= edge for edge in LEVELS)
        x, z, p = math.log1p(faced), math.log1p(seen), math.log1p(own)
        r = game["score"] - 0.5 - (game["player_elo"] - game["opp_elo"]) / 2000
        values = [1, x, z, p, r, x * z, r * x, p * p]
        total = direct.setdefault((player, choice, level), [0.0] * len(values))
        for i, value in enumerate(values):
            total[i] += value
    saved = pl.read_parquet(pipeline / "summary/*.parquet").filter(node="white_move_1")
    columns = ["games", "x", "z", "p", "r", "xz", "rx", "pp"]
    found = {
        (row["player"], row["choice"], row["level"]): [row[c] for c in columns]
        for row in saved.iter_rows(named=True)
    }
    assert found.keys() == direct.keys()
    for key, values in direct.items():
        assert found[key] == pytest.approx(values, abs=1e-9)


def test_results_cover_the_frozen_choices(pipeline: Path) -> None:
    choices = pl.read_csv(pipeline / "results/choices.csv")
    assert choices["choice"].to_list() == ["d4", "c4"]
    pooled = pl.read_csv(pipeline / "results/pooled.csv")
    weights = choices["games"] / choices["games"].sum()
    for measure in ("now", "known", "surprise"):
        average = (weights * choices[measure]).sum()
        assert pooled[measure].to_list() == pytest.approx([average] * 4, abs=1e-5)
    assert (choices["now"] - choices["known"] - choices["surprise"]).abs().max() < 1e-5  # pyright: ignore[reportOptionalOperand, reportOperatorIssue]
    levels = pl.read_csv(pipeline / "results/levels.csv")
    assert levels["group"].to_list() == ["all nodes", "white_move_1"]


def test_a_missing_opponent_is_an_error(pipeline: Path, tmp_path: Path) -> None:
    half = pl.read_parquet(pipeline / "games/7/games.parquet").slice(1)
    half.write_parquet(tmp_path / "half.parquet")
    with pytest.raises(ValueError, match="lack an opponent"):
        split([tmp_path / "half.parquet"], tmp_path / "out", 2, True, pipeline / "model", "1GB")
