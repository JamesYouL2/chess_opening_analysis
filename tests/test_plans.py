import chess
import numpy as np
import plans
import polars as pl
import pytest
from boards import COLUMNS, PARTS, follow

LONDON = "d4 d5 Bf4 Nf6 e3 e6 Nf3 c5 c3 Nc6 Nbd2 Bd6 Bg3 O-O Bd3 b6 Ne5 Bb7 f4 Ne7"
MIRROR = "e3 d5 d4 Bf5 Nf3 e6 c4 Nf6 Nc3 c6"  # Black has what White has in the London


def boards(games: list[str], black: list[bool]) -> pl.DataFrame:
    table = pl.DataFrame(follow(games), schema=dict.fromkeys(COLUMNS, pl.UInt64), orient="row")
    return table.with_columns(black=pl.Series(black))


def test_boards_are_those_of_the_games() -> None:
    games = [LONDON, LONDON.replace("Ne7", "Nb8"), LONDON + " Qf3 Nf5"]
    rows = follow(games)
    for game, row in zip(games, rows, strict=True):
        board = chess.Board()
        for move in game.split()[:20]:
            board.push_san(move)
        found = dict(zip(COLUMNS, row, strict=True))
        assert found["pawns10"] == board.pawns and found["white10"] == board.occupied_co[True]
        assert found["pawns15"] is None and len(row) == 3 * len(PARTS)


def test_both_colors_are_seen_from_their_own_side() -> None:
    table = boards([LONDON, LONDON], [False, True])
    own = plans.bits(table, 10, ("pawns", "bishops"), True)
    other = plans.bits(table, 10, ("pawns", "bishops"), False)
    assert own[0, chess.F4] and own[0, chess.D4]  # White's pawns
    assert own[0, 64 + chess.G3]  # and its bishop
    assert own[1, chess.D4] and own[1, chess.C4]  # Black's pawns on d5 and c5
    assert own[1, 64 + chess.B2] and own[1, 64 + chess.D3]
    assert (own[0] == other[1]).all() and (own[1] == other[0]).all()


def test_material_is_counted_for_the_player() -> None:
    game = "e4 d5 exd5 Nf6 Nc3 h6 Nf3 h5 d4 a6 h3 a5 a3 b6 a4 b5 b3 b4 Ne4 c5"
    table = boards([game, game], [False, True])
    assert plans.material(table).tolist() == [1, -1]


def test_the_comparison_is_within_players_and_finds_what_is_there(monkeypatch) -> None:
    monkeypatch.setattr(plans, "CHUNK", 5000)
    rng = np.random.default_rng(0)
    players = rng.integers(0, 2000, 60_000)
    skill = rng.normal(0, 20, 2000)
    setup = (rng.random(60_000) * 3 + (skill[players] > 0)).astype(int).clip(0, 3)
    other = rng.integers(0, 4, 60_000)
    points = skill[players] + 3.0 * (setup == 2) + rng.normal(0, 40, 60_000)
    table = pl.DataFrame(
        {"player": (players * 2).astype(np.uint64), "black": False, "points": points}
        | {"setup": setup, "other": other}
    )
    beta, error = plans.value(table, 4)
    share = np.bincount(setup) / len(setup)
    assert np.abs(beta - (3.0 * (np.arange(4) == 2) - 3 * share[2])).max() < 4 * error.max()
    assert error.max() < 1
    assert beta[2] == max(beta)


def test_repeated_setups_help_only_if_they_do() -> None:
    rng = np.random.default_rng(0)
    players = np.sort(rng.integers(0, 500, 40_000)).astype(np.uint64)
    setup, opening = rng.integers(0, 4, 40_000), rng.integers(0, 6, 40_000)
    table = pl.DataFrame(
        {"player": players, "half": (players % 2).astype(int), "black": False}
        | {"setup": setup, "other": rng.integers(0, 4, 40_000), "opening": opening}
    )
    seen = table.select(n=pl.int_range(pl.len()).over("player", "setup"))["n"].to_numpy()
    table = table.with_columns(points=2 * np.log2(seen + 1) + rng.normal(0, 20, 40_000))
    found = plans.experience(table, 4).filter(half="both")
    by = dict(zip(found["a doubling of"], found["points"], strict=True))
    assert by["setups"] == pytest.approx(2, abs=0.4)
    assert by["openings"] == pytest.approx(0, abs=0.4)


def test_choice_and_coherence_are_zero_by_chance() -> None:
    rng = np.random.default_rng(0)
    setup, by = rng.integers(0, 4, 20_000), rng.integers(0, 1000, 20_000)
    assert plans.matches(setup, by, 4) == pytest.approx(0, abs=0.02)
    assert plans.matches(by % 4, by, 4) == pytest.approx(1)


def test_false_discoveries_are_limited() -> None:
    assert plans.discoveries(np.array([0.5, 1.9, 5.0, -4.0])).tolist() == [False, False, True, True]
