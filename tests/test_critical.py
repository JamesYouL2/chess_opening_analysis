import numpy as np
import polars as pl
import pytest

from chess_opening_analysis.critical import (
    BOARD,
    CLOCK,
    Chances,
    agreement,
    by_move,
    changes,
    critical_positions,
    decided,
    mistake_costs,
    parse,
    pawn_worth,
    turning_points,
    with_features,
)


def test_parsing_moves_and_clocks() -> None:
    text = (
        "1. e4 { [%eval 0.2] [%clk 0:03:00] } 1... e5?! { [%clk 0:02:58] } "
        "2. Nf3 { [%clk 1:00:01] } 2... O-O+ { [%clk 0:02:50] } 1-0"
    )
    assert parse(text) == (["e4", "e5", "Nf3", "O-O+"], [180, 178, 3601, 170])
    assert parse("1. e4 e5 1-0") == ([], [])
    assert parse("1. e4 { [%eval 0.2] } 1-0") == ([], [])


@pytest.fixture(scope="module")
def positions() -> pl.DataFrame:
    """Games of 30 moves where only move 10 changes the position, and only move 20 the clock."""
    rng = np.random.default_rng(1)
    rows = []
    for game in range(4000):
        pawns = rng.choice([-2, 0, 2])
        time = rng.choice([-100, 0, 100])
        chance = 1 / (1 + np.exp(-(pawns / 2 + time / 100)))
        score = float(rng.random() < chance)
        for ply in range(61):
            white = 180 - ply - max(0, -time) * (ply >= 39)
            black = 180 - ply - max(0, time) * (ply >= 40)
            rows.append(
                {
                    "game": f"g{game}",
                    "ply": ply,
                    # White moves at odd plies, so White errs at 19 and Black at 20.
                    "pawns": float(pawns if ply >= (19 if pawns < 0 else 20) else 0),
                    "white_seconds": max(1, white),
                    "black_seconds": max(1, black),
                    "pieces": 32,
                    "rating": 1500.0,
                    "difference": 0.0,
                    "score": score,
                    "termination": "Normal",
                    "base": 180,
                    "plies": 60,
                }
            )
    return with_features(pl.DataFrame(rows))


def test_finds_when_and_how_games_are_decided(positions: pl.DataFrame) -> None:
    board, both = Chances(positions, BOARD, 1), Chances(positions, BOARD + CLOCK, 1)
    known = positions.with_columns(
        board=pl.Series(board.of(positions)), both=pl.Series(both.of(positions))
    )
    curve = decided(known, [5, 9, 12, 18, 25, 31])
    assert curve["still_playing"].to_list() == [1, 1, 1, 1, 1, 0]
    shares = dict(zip(curve["move"], curve["both_all"], strict=True))
    assert abs(shares[5]) < 0.02 and abs(shares[9]) < 0.02
    assert shares[12] == pytest.approx(shares[18], abs=0.02)
    assert 0.08 < shares[12] < shares[25] - 0.05
    assert shares[31] == 1

    change = changes(positions, both)
    lost = by_move(change)
    assert lost.sort("swing_by_board")["move"][-1] == 10
    assert lost.sort("swing_by_clock")["move"][-1] == 20
    # What moves 10 and 20 settle is what is known after them; the result settles the rest.
    settled = dict(zip(lost["move"], lost["all_games"], strict=True))
    assert settled[10] == pytest.approx(shares[12], abs=0.02)
    assert settled[20] == pytest.approx(shares[25] - shares[12], abs=0.02)
    assert lost["all_games"].sum() == pytest.approx(shares[25], abs=0.03)
    at_ten = change.filter(pl.col("ply") == 19, pl.col("lost_pawns") == 2)
    # The two parts add up to the whole change, which matches the results of those games.
    lost_games = positions.filter(pl.col("ply") == 60, pl.col("pawns") == -2)["score"].to_numpy()
    whole = at_ten.select(pl.col("by_board") + pl.col("by_clock")).to_numpy()
    assert -whole.mean() == pytest.approx(50 - 100 * lost_games.mean(), abs=2)
    worth = pawn_worth(positions, [15, 25])["points_per_pawn"].to_list()
    assert worth == pytest.approx([(100 - 2 * 100 * lost_games.mean()) / 4] * 2, abs=1)
    turns = turning_points(change.filter(pl.col("lost_pawns").abs().max().over("game") > 1))
    assert turns["biggest_mistake"].median() == 10

    costs = mistake_costs(change, [1200, 1600])
    assert costs.select("kind", "group").rows() == [
        ("stage", "(5, 10]"),
        ("rating_band", "[1200, 1600)"),
        ("lost", "[2, 3)"),
    ]
    assert costs["cost"].to_list() == pytest.approx(costs["predicted"].to_list(), abs=3)
    assert costs["cost"][0] == pytest.approx(19, abs=4)


def test_agreement_recovers_the_slope_and_allows_for_noise() -> None:
    rng = np.random.default_rng(2)
    pawns = rng.normal(0, 0.4, 5000)
    truth = 2 * pawns + rng.normal(0, 0.8, 5000)
    error = rng.uniform(0.5, 1.5, 5000)
    edge = truth + rng.normal(0, error)
    position = rng.integers(0, 1000, 5000)
    found = agreement(
        pl.DataFrame({"position": position, "pawns": pawns, "edge": edge, "error": error}), 1, 200
    )
    assert found["points_per_pawn"] == pytest.approx(2, abs=0.2)
    low, high = found["points_per_pawn_range"]
    assert low < 2 < high < low + 0.4
    assert found["without_noise"] == pytest.approx(0.8 / (0.8**2 + 0.8**2) ** 0.5, abs=0.05)
    assert found["correlation"] < found["without_noise"]


def test_critical_positions_use_may_for_the_cost() -> None:
    positions = pl.DataFrame(
        {
            "position": ["p", "p", "p", "q", "q"],
            "move": ["a", "b", "c", "a", "b"],
            "plies": 3,
            "position_share": [0.1, 0.1, 0.1, 0.2, 0.2],
            "move_share": [0.5, 0.25, 0.25, 0.8, 0.2],
        }
    )
    edges = pl.DataFrame(
        {
            "position": ["p", "p", "q"],
            "move": ["b", "c", "b"],
            "expected": [3.0, 1.0, -2.0],
            "may": [2.0, 4.0, -1.0],
        }
    )
    scored = pl.DataFrame(
        {
            "position": ["p", "p", "p", "q", "q"],
            "move": ["a", "b", "c", "a", "b"],
            "pawns": [0.4, 0.0, 0.2, 0.1, 0.3],
        }
    )
    # Whatever the order of the other tables.
    scored = scored.reverse()
    p, q = critical_positions(positions, edges, scored).sort("position").to_dicts()
    assert (p["usual"], q["usual"]) == ("a", "a")
    assert (p["best"], p["stockfish_best"]) == ("b", "a")
    assert p["given_up"] == pytest.approx(2 - (0.25 * 2 + 0.25 * 4))
    assert p["pawns_given_up"] == pytest.approx(0.4 - 0.25)
    # The usual move is the best one here.
    assert (q["best"], q["stockfish_best"]) == ("a", "b")
    assert q["given_up"] == pytest.approx(0.2)
