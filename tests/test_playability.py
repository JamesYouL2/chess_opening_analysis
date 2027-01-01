import chess
import numpy as np
import playability as pb
import polars as pl
import pytest


def test_traits_count_for_each_side() -> None:
    board = chess.Board()
    for move in ("e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "O-O"):
        board.push_san(move)
    white, black = pb.traits(board, chess.WHITE), pb.traits(board, chess.BLACK)
    assert (white["development"], black["development"]) == (2, 2)
    assert (white["castled"], black["castled"]) == (True, False)
    assert white["material"] == black["material"] == 39
    assert white["activity"] > 0


def test_difficulty_counts_for_the_other_side(tmp_path) -> None:
    """Black has one good move that looks bad at a glance, and White has many good moves."""
    names = [chess.Board().epd()]
    board = chess.Board()
    board.push_san("e4")
    names.append(board.epd())
    row = {"n0": 100, "s0": 0.0, "n1": 100, "s1": 0.0}
    row |= {f"{x} {level}": 50.0 for x in "ns" for level in pb.LEVELS}
    pl.DataFrame(
        [
            {"epd": names[0], "ply": 2, "line": "a b"} | row,
            {"epd": names[1], "ply": 3, "line": "a b c"} | row,
        ]
    ).write_parquet(tmp_path / "positions.parquet")
    pl.DataFrame(
        [(names[0], "e4", 0.3, 0.3), (names[0], "d4", 0.3, 0.3), (names[0], "c4", 0.2, 0.3),
         (names[1], "e5", -0.3, -1.0), (names[1], "d5", -2.3, 0.0)],
        schema=["epd", "move", "deep", "glance"], orient="row",
    ).write_parquet(tmp_path / "engine.parquet")  # fmt: skip
    people = {"n": 80, **{f"n {x}": 20 for x in pb.LEVELS}}
    pl.DataFrame(
        [{"epd": names[0], "ply": 2, "move": "e4"} | people]
        + [{"epd": names[1], "ply": 3, "move": move} | people for move in ("e5", "d5")]
    ).write_parquet(tmp_path / "moves.parquet")
    white, black = pb.described(tmp_path).sort("ply").to_dicts()
    assert white["pawns"] == pytest.approx(0.3)
    assert black["pawns"] == pytest.approx(0.3)
    assert black["found"] == pytest.approx(0.5)
    assert black["human"] == pytest.approx(1.0)  # White gains what Black loses
    assert black["ahead"] == pytest.approx(1.0)
    assert white["ahead"] == pytest.approx(1.0)  # all of White's move leads there
    assert black["trap"] > 1.5 > 0 >= white["trap"]
    assert black["hidden"] == pytest.approx(1.0)
    assert black["narrow"] > white["narrow"] - 2 * np.log(3)


def test_what_matters_is_found_on_unseen_openings() -> None:
    rng = np.random.default_rng(0)
    n = 3000
    pawns, trap, useless = rng.normal(size=(3, n))
    points = 2 * pawns + 3 * trap
    games = np.full(n, 10_000.0)
    table = pl.DataFrame(
        {
            "pawns": pawns,
            "trap": trap,
            "useless": useless,
            "opening": [f"o{i % 97}" for i in range(n)],
        }
        | {f"n{i}": games for i in range(2)}
        | {f"s{i}": games * points + rng.normal(0, 48 * 100, n) for i in range(2)}
    )
    little = pb.predicted(table, ["pawns"])[1]
    points, much, weights = pb.predicted(table, ["pawns", "trap", "useless"])
    assert little == pytest.approx(4 / 13, abs=0.05)
    assert much == pytest.approx(1, abs=0.02)
    assert weights == pytest.approx([2, 3, 0], abs=0.05)
