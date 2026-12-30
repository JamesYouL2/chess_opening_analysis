import hashlib
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis.config import Phase4
from chess_opening_analysis.phase4 import features, find_axes, summarize
from chess_opening_analysis.style import FEATURES, game_features

SETTINGS = Phase4("2025-06", 5, 30, 0.02, 4, 0.6)


def side(moves: str, white: bool, horizon: int = 15) -> dict[str, float | None]:
    return dict(zip(FEATURES, game_features(moves, white, horizon), strict=True))


def test_castling_queens_and_checks() -> None:
    # The Berlin endgame: Black never castles, queens go on move 8.
    moves = "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8"
    white, black = side(moves, True), side(moves, False)
    assert (white["queens_off"], white["castle_move"], white["castled_queenside"]) == (1, 4, 0)
    assert (black["castle_move"], black["castled_queenside"]) == (16, None)
    assert (white["checks"], black["checks"]) == (1, 0)
    assert (white["captures"], black["captures"]) == (3, 3)
    assert white["length"] == 8
    assert side(moves, True, horizon=7)["queens_off"] == 0


def test_material_down_needs_two_moves_running() -> None:
    # A gambit pawn for the rest of the game, against a piece won straight back.
    assert side("e4 e5 d4 exd4 c3 dxc3 Bc4 Nc6 Nf3 d6", True)["material_down"] == 2
    assert side("e4 d5 exd5 Nf6 Nc3 Nxd5 Nxd5 Qxd5", False)["material_down"] == 0


def test_en_passant_promotion_and_pawns() -> None:
    # A knight has stood on f6 before the pawn passes it.
    moves = "e4 Nf6 e5 Ng8 d4 f5 exf6 a6 fxg7 a5 gxh8=Q a4"
    white, black = side(moves, True), side(moves, False)
    assert (white["pawn_moves"], white["pawns_far"], white["captures"]) == (6, 4, 3)
    assert (black["pawn_moves"], black["pawns_far"]) == (4, 1)
    # Two pawns, then a rook and the promotion on the last move, which has not lasted.
    assert black["material_down"] == 2
    assert black["queens_off"] == 0
    traded = "e4 d5 exd5 Qxd5 Nc3 Qxg2 Bxg2 a6 Qf3 a5 Qxf7+ Kxf7"
    assert side(traded, True)["queens_off"] == 1


OPENINGS = [
    "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d3 d6",
    "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6 h3 f6 d4 exd4 Qxd4 Qxd4 Nxd4",
    "d4 d5 c4 dxc4 e3 b5 a4 c6 axb5 cxb5",
    "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O",
    "c4 e5 g3 d5 cxd5 Qxd5 Nf3 e4 Nc3 Qd8",
    "e4 c5",  # too short to count
]


def test_players_are_compared_within_openings(tmp_path: Path) -> None:
    rng = np.random.default_rng(1)
    n, files = 900, []
    for part in range(2):
        games = pl.DataFrame(
            {
                "game_id": [f"{part}-{i}" for i in range(n)],
                "player": [f"p{i}" for i in rng.integers(0, 5, n)],
                "color": rng.choice(["white", "black"], n),
                "player_elo": rng.integers(1000, 2000, n).astype(np.int16),
                "time_control": rng.choice(["180+0", "420+0"], n),
                "timestamp": [
                    datetime(2025, 6, 1) + timedelta(seconds=int(s))
                    for s in rng.permutation(10 * n)[:n]
                ],
                "moves": rng.choice(OPENINGS, n, p=[0.3, 0.25, 0.2, 0.15, 0.01, 0.09]),
            }
        ).with_columns(n_plies=pl.col("moves").str.split(" ").list.len())
        files.append(tmp_path / f"{part}.parquet")
        games.write_parquet(files[-1])
        features([files[-1]], tmp_path / f"split/{part}", 2, 5, 1, "1GB")
    for bucket in range(2):
        summarize(tmp_path / "split", bucket, tmp_path / "summary", SETTINGS, "1GB")
    saved = pl.read_parquet(tmp_path / "summary/*.parquet")

    games = pl.concat([pl.read_parquet(path) for path in files]).filter(pl.col("n_plies") >= 10)
    rows = [side(m, c == "white", 5) for m, c in games.select("moves", "color").iter_rows()]
    games = games.hstack(pl.DataFrame(rows, schema=dict.fromkeys(FEATURES, pl.Float64)))
    # The rare opening is alone under its first two plies, which are too rare as well.
    family = pl.col("moves").str.split(" ").list.head(4).list.join(" ")
    cell = ["color", "time_control", family]
    usual = [(pl.col(f) - pl.col(f).mean().over(cell)).alias(f) for f in FEATURES]
    half = [int(hashlib.md5(g.encode()).hexdigest()[0], 16) % 2 for g in games["game_id"]]
    games = games.with_columns(usual).with_columns(half=pl.Series(half)).sort("timestamp")
    late = pl.int_range(pl.len()).over("player", "color") + 1 > pl.len().over("player", "color") / 2
    direct = games.with_columns(late=late)
    keys = ["player", "color", "half", "late"]
    total = direct.group_by(keys).agg(
        pl.len().alias("games"), pl.col(FEATURES).sum(), pl.col("player_elo").sum().alias("elo")
    )
    both = saved.join(total, on=keys, suffix="_direct", how="full")
    assert both.height == saved.height == total.height == 40
    assert both["games"].to_list() == both["games_direct"].to_list()
    assert both["elo"].to_list() == both["elo_direct"].to_list()
    for f in FEATURES:
        np.testing.assert_allclose(both[f].fill_null(0), both[f"{f}_direct"], atol=1e-4)


def players(rng: np.random.Generator, trait: float, same_with_both: bool) -> pl.DataFrame:
    """Summary rows for players with two traits of size `trait` against game noise of 1."""
    n, games = 3000, 10
    elo = rng.uniform(1000, 2200, n)
    weights = np.zeros((2, len(FEATURES)))
    weights[0, :3], weights[1, 3:6] = 1, 1
    traits = rng.normal(0, trait, (n, 2))
    frames = []
    for color in ("white", "black"):
        if not same_with_both:
            traits = rng.normal(0, trait, (n, 2))
        # Style also drifts with Elo, which has to be taken out.
        level = traits @ weights + 0.001 * (elo[:, None] - 1600)
        for half in (0, 1):
            for late in (False, True):
                noise = rng.normal(0, games**0.5, (n, len(FEATURES)))
                sums = pl.DataFrame(games * level + noise, schema=list(FEATURES))
                counts = sums.with_columns(pl.lit(games).alias(f"n_{f}") for f in FEATURES)
                counts = counts.drop(FEATURES)
                frame = pl.DataFrame({"player": [f"p{i:04}" for i in range(n)]}).with_columns(
                    color=pl.lit(color),
                    half=pl.lit(half),
                    late=pl.lit(late),
                    games=pl.lit(games),
                    elo=pl.Series(elo * games),
                )
                frames.append(pl.concat([frame, sums, counts], how="horizontal"))
    return pl.concat(frames)


@pytest.mark.parametrize("same_with_both", [True, False])
def test_real_traits_are_found_and_their_reliability_is_right(same_with_both: bool) -> None:
    trait = 0.3
    rows = players(np.random.default_rng(2), trait, same_with_both)
    axes, loadings, _, scores = find_axes(rows, SETTINGS)
    assert axes["passes"].to_list() == [True, True, False, False]
    # Three features share the trait, each with noise 1/40 in variance over 40 games.
    truth = 3 * trait**2 / (3 * trait**2 + 1 / 40)
    for color in ("white", "black"):
        assert axes[f"reliability_{color}"][:2].to_list() == pytest.approx([truth] * 2, abs=0.03)
        assert axes[f"elo_before_{color}"].abs().max() > 0.3  # pyright: ignore[reportOptionalOperand, reportOperatorIssue]
        own = scores.filter(color=color)
        assert abs(np.corrcoef(own["elo"], own["axis_1"])[0, 1]) < 0.02
    # Reliable with each color, but only the first case is one style.
    expected = truth if same_with_both else 0
    assert axes["between_colors"][:2].to_list() == pytest.approx([expected] * 2, abs=0.06)
    used = np.abs(loadings.select("axis_1", "axis_2").to_numpy()).sum(axis=1)
    assert used[:6].min() > 5 * used[6:].max()


def test_players_without_a_style_do_not_pass() -> None:
    axes, *_ = find_axes(players(np.random.default_rng(3), 0.0, True), SETTINGS)
    assert not axes["passes"].any()
    assert axes["reliability_white"].abs().max() < 0.15  # pyright: ignore[reportOptionalOperand, reportOperatorIssue]


def test_players_need_enough_games_with_each_color() -> None:
    rows = players(np.random.default_rng(4), 0.3, True)
    short = (pl.col("player") < "p1000") & (pl.col("color") == "black") & pl.col("late")
    scores = find_axes(rows.filter(~short), SETTINGS)[3]
    assert scores["player"].n_unique() == 2000
