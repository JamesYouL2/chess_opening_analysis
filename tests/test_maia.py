import chess
import maia
import numpy as np
import playability as pb
import polars as pl
import pytest
import transpositions as tr


def epd(*moves: str) -> str:
    board = chess.Board()
    for move in moves:
        board.push_san(move)
    return board.epd()


def test_maia_is_read_from_whites_side() -> None:
    white, black = epd("e4", "e5"), epd("e4")
    table = pl.DataFrame({"epd": [white, black], "ply": [4, 3], "turn": [-1, 1]}).with_columns(
        **{f"n {x}": pl.lit(n) for x, n in zip(pb.LEVELS, (3, 1, 0, 0), strict=True)}
    )
    rows = [(tr.START, i, 0.4, 0.0, 0.6) for i in range(4)] * 2  # every part has the start
    rows += [(white, i, 0.2, 0.0, 0.8) for i in range(4)]
    rows += [(black, i, 0.2, 0.2, 0.6) for i in range(4)]
    values = pl.DataFrame(rows, schema=["epd", "level", "loss", "draw", "win"], orient="row")
    engine = pl.DataFrame(
        [(white, "Nf3", 0.3), (white, "Ke2", -0.7), (black, "e5", -0.3), (black, "f6", -1.3)],
        schema=["epd", "move", "deep"], orient="row",
    )  # fmt: skip
    chances = {"Nf3": 0.5, "Ke2": 0.5, "e5": 0.8, "f6": 0.2}
    moves = engine.select("epd", "move").join(
        pl.DataFrame({"level": range(4)}, schema={"level": pl.Int64}), how="cross"
    )
    moves = moves.with_columns(p=pl.col("move").replace_strict(chances))
    first, second = maia.maia(table, moves, values, engine).to_dicts()
    assert first["maia score"] == pytest.approx(20)  # 80% for White, and 60% at the start
    assert second["maia score"] == pytest.approx(-30)  # 30% for White
    assert first["maia next"] == pytest.approx(-0.5)  # White loses half a pawn
    assert second["maia next"] == pytest.approx(0.2)
    assert second["maia ahead"] == pytest.approx(0.2 - 0.8 * 0.5)  # only 1...e5 is followed


def test_choices_are_scored_for_the_side_to_move() -> None:
    before = {"white": ((), 2), "black": (("e4",), 3)}
    after = {"e4": ("e4",), "d4": ("d4",), "e5": ("e4", "e5"), "c5": ("e4", "c5")}
    names = [epd(*x) for x, _ in before.values()] + [epd(*x) for x in after.values()]
    points = [0.0, 0.0, 4.0, 2.0, 3.0, -1.0]
    table = pl.DataFrame(
        {"epd": names, "ply": [2, 3, 3, 3, 4, 4], "turn": [-1, 1, 1, 1, -1, -1]}
    ).unique("epd", keep="first", maintain_order=True)  # fmt: skip
    points = [0.0, 4.0, 2.0, 3.0, -1.0]
    table = table.with_columns(
        points=pl.Series(points), line=pl.col("epd"), pawns=pl.lit(0.0),
        **{x: pl.lit(1000) for x in ("n0", "n1", "games")},
        **{x: pl.Series(points) * 1000 for x in ("s0", "s1")},
    )  # fmt: skip
    moves = pl.DataFrame(
        {"epd": [names[0]] * 2 + [names[1]] * 2, "ply": [2, 2, 3, 3],
         "move": ["e4", "d4", "e5", "c5"], "n": [300, 100, 100, 100]}
    )  # fmt: skip
    exact = np.array([points] * 2)
    out = {"Stockfish": -exact, "Stockfish, Maia's score": exact}
    places, gains, listed = maia.choices(table, moves, out)
    assert len(places) == 2
    assert gains["Stockfish, Maia's score"] == pytest.approx([4 - 3.5, 1 + 1])
    assert gains["Stockfish"] == pytest.approx([2 - 3.5, -3 + 1])
    assert gains["Results of 2026, other players"] == pytest.approx([0.5, 2])
    assert listed["with Maia"].to_list() == ["e4", "c5"]
    assert listed["Stockfish"].to_list() == ["d4", "e5"]


def test_explained_is_that_of_playability() -> None:
    rng = np.random.default_rng(0)
    n = 2000
    good, games = rng.normal(size=n), np.full(n, 20_000.0)
    table = pl.DataFrame(
        {"good": good, "opening": [f"o{i % 50:02}" for i in range(n)]}
        | {f"n{i}": games for i in range(2)}
        | {f"s{i}": games * (good + rng.normal(size=n)) for i in range(2)}
    )
    shares = maia.explained(table, pb.crossed(table, ["good"])[0], maia.resampled(table))
    assert shares[0] == pytest.approx(pb.predicted(table, ["good"])[1])
    assert len(shares) == maia.DRAWS + 1
    assert 0.005 < shares[1:].std() < 0.05


def test_a_prediction_is_worth_some_games() -> None:
    """Results of n games explain the real share of their own differences."""
    rng = np.random.default_rng(0)
    real = rng.normal(0, 4, 20_000)
    table = pl.DataFrame({f"n{i}": np.full(20_000, 300.0) for i in range(2)}).with_columns(
        **{f"s{i}": pl.Series(300 * real + rng.normal(0, 48 * 300**0.5, 20_000)) for i in range(2)}
    )
    assert maia.spread(table) == pytest.approx(4, abs=0.1)
    assert maia.worth(0.5, 4) == pytest.approx(48**2 / 16)


def test_calibration_leaves_out_the_usual_moves() -> None:
    listed = pl.DataFrame(
        {"usual": ["e4", "e4", "e4"], "with Maia": ["e4", "d4", "c4"], "share": [0.9, 0.05, 0.3],
         "expected": [0.0, 2.5, 1.0], "gain": [0.0, 3.0, -1.0]}
    )  # fmt: skip
    found = maia.calibration(listed)
    assert found["points expected"].to_list() == ["1 to 2", "2 to 4"]
    assert found["gain"].to_list() == [-1.0, 3.0]
