import random

import chess
import chess.engine
import motifs
import numpy as np
import polars as pl
import pytest
import worth
from test_motifs import CASES


@pytest.mark.parametrize("name", worth.NAMES)
def test_a_motif_is_possible_before_it_is_played(name: str) -> None:
    fen, line = CASES[name]
    board = chess.Board(fen)
    move = board.parse_san(line.split()[0])
    assert worth.gains(board, [move])[0] & motifs.BIT[name]
    assert worth.possible(board) & motifs.BIT[name]
    assert board.fen() == chess.Board(fen).fen()
    board.turn = not board.turn  # now the other side is to move, and could prevent it
    if not board.is_check():
        assert worth.threatened(board) & motifs.BIT[name]


def test_single_moves_make_the_motifs_of_whole_games() -> None:
    chance = random.Random(1)
    some = sum(motifs.BIT[x] for x in worth.NAMES if x != "three pieces at the king")
    seen = 0
    for _ in range(60):
        board, line = chess.Board(), []
        for _ in range(motifs.END):
            moves = list(board.legal_moves)
            if not moves:
                break
            line.append(board.san(move := chance.choice(moves)))
            board.push(move)
        if len(line) < motifs.END:
            continue
        board = chess.Board()
        for san in line[: motifs.START]:
            board.push_san(san)
        whole = motifs.motifs(board.copy(), line[motifs.START :])
        found = [0, 0, 0, 0]
        for ply, san in enumerate(line[motifs.START :], motifs.START):
            move = board.parse_san(san)
            found[ply % 2 * 2 + (ply >= motifs.MIDDLE)] |= worth.gains(board, [move])[0]
            board.push(move)
        assert [x & some for x in found] == [x & some for x in whole]
        seen |= sum(found)
    assert seen


class Engine:
    """Says that White is ahead by as many pawns as moves were made."""

    def analyse(self, board: chess.Board, limit: object, game: object) -> dict:
        score = chess.engine.PovScore(chess.engine.Cp(100 * board.ply()), chess.WHITE)
        return {"score": score}


def test_rows_of_a_game_have_the_clocks_of_both_sides() -> None:
    board, text, clock = chess.Board(), [], [300, 300]
    chance = random.Random(3)
    for ply in range(30):
        move = chance.choice(list(board.legal_moves))
        clock[ply % 2] -= 1 + ply % 2  # Black takes twice as long
        left = clock[ply % 2]
        text.append(f"{board.san(move)} {{ [%clk 0:{left // 60:02}:{left % 60:02}] }}")
        board.push(move)
    game = {"game": "a", "movetext": " ".join(text), "time_control": "300+0", "rating": 1500.0}
    rows = worth.score_game(Engine(), 1, game | {"difference": 20.0, "score": 1.0})  # pyright: ignore[reportArgumentType]
    assert [row["ply"] for row in rows] == list(range(20, 31))
    assert [row["white_seconds"] for row in rows[:3]] == [290, 289, 289]
    assert [row["black_seconds"] for row in rows[:3]] == [280, 280, 278]
    assert rows[0]["pawns"] == 20 and rows[-1]["did"] is None
    assert not worth.score_game(Engine(), 1, game | {"difference": 500.0, "score": 1.0})  # pyright: ignore[reportArgumentType]
    no_time = game | {"difference": 20.0, "score": 1.0, "time_control": "0+5"}
    assert not worth.score_game(Engine(), 1, no_time)  # pyright: ignore[reportArgumentType]


SIGN, GOOD, HUMAN = worth.NAMES[:3]  # only follows a good position; a good move; good for people


def make_up(seed: int, noise: float = 0, n: int = 12_000) -> pl.DataFrame:
    """Games where motifs are known to do nothing, to be good moves or to help only people.

    `noise` is how far Stockfish is off, in pawns.
    """
    chance = np.random.default_rng(seed)
    bits = [motifs.BIT[x] for x in (SIGN, GOOD, HUMAN)]
    plies = range(motifs.START, motifs.END + 1)
    pawns, hidden = chance.normal(0, 1, n), np.zeros(n)
    could = np.array([chance.random(n) < 0.4 for _ in bits])
    parts = []
    for ply in plies:
        side = 1 if ply % 2 == 0 else -1
        likes = np.stack([1 / (1 + np.exp(-2 * side * pawns)), *(np.full(n, 0.4),) * 2])
        did = could & (chance.random((3, n)) < likes)
        threat, seen = chance.random((3, n)) < 0.5, noise * chance.normal(0, 1, n)
        parts.append(
            pl.DataFrame(
                {
                    "game": np.arange(n), "ply": ply, "pawns": pawns + seen, "deep": pawns,
                    "could": sum(c * b for c, b in zip(could, bits, strict=True)),
                    "did": sum(d * b for d, b in zip(did, bits, strict=True)),
                    "threat": sum(x * b for x, b in zip(threat, bits, strict=True)),
                    "takes": chance.random(n) < 0.2, "checks": chance.random(n) < 0.1,
                }
            )
        )  # fmt: skip
        pawns = pawns + chance.normal(0, 0.3, n) + 0.5 * side * did[1]
        hidden += 0.5 * side * did[2]
        # A threat is prevented half of the time; preventing the third one helps people.
        could = np.where(threat, chance.random((3, n)) < 0.5, chance.random((3, n)) < 0.4)
        hidden += 0.3 * side * (threat[2] & ~could[2])
    won = chance.random(n) < 1 / (1 + np.exp(-0.7 * (pawns + hidden)))
    games = {"difference": 0.0, "base": 180, "white_seconds": 90}
    sets = {name: pl.lit(0) for name in motifs.COLUMNS}
    table = pl.concat(parts).with_columns(
        black_seconds=pl.lit(90), **{k: pl.lit(v) for k, v in games.items()}, **sets
    )
    score = pl.DataFrame(
        {"game": np.arange(n), "score": won.astype(float), "rating": chance.uniform(1200, 2000, n)}
    )
    return table.join(score, on="game").sort("game", "ply")


@pytest.fixture(scope="module")
def found() -> dict[str, pl.DataFrame]:
    return worth.estimate(make_up(5, 0.2), [(SIGN, GOOD)])


def test_only_motifs_that_help_are_found_to(found: dict[str, pl.DataFrame]) -> None:
    rows = {row["motif"]: row for row in found["played"].rows(named=True)}
    assert abs(rows[SIGN]["points"]) < 2 and abs(rows[SIGN][worth.BEYOND]) < 2
    assert rows[GOOD]["points clear"] and rows[GOOD][worth.ENGINE] > 4
    assert abs(rows[GOOD][worth.BEYOND]) < 2
    assert rows[HUMAN][f"{worth.BEYOND} clear"] and rows[HUMAN][worth.BEYOND] > 4
    assert abs(rows[HUMAN][worth.ENGINE]) < 1


def test_only_preventing_what_hurts_is_found_to_help(found: dict[str, pl.DataFrame]) -> None:
    rows = {row["motif"]: row for row in found["allowed"].rows(named=True)}
    assert rows[HUMAN]["points clear"] and rows[HUMAN]["points"] > 3
    assert abs(rows[SIGN]["points"]) < 2


def test_a_motif_that_follows_another_is_part_of_a_plan() -> None:
    a, b, c = (motifs.BIT[x] for x in worth.NAMES[:3])
    early, late = np.array([a, c, 0]), np.array([b | c, b, b])
    pairs = [(worth.NAMES[0], worth.NAMES[1])]
    assert worth.linked(early, late, pairs).tolist() == [b, 0, 0]


def test_plans_are_worth_what_was_put_in() -> None:
    chance = np.random.default_rng(7)
    n, (a, b) = 40_000, (motifs.BIT[x] for x in worth.NAMES[:2])
    sets = {f"{s} early": a * (chance.random(n) < 0.5) for s in ("white", "black")}
    sets |= {f"{s} late": b * (chance.random(n) < 0.5) for s in ("white", "black")}
    plan = {s: (sets[f"{s} early"] > 0) & (sets[f"{s} late"] > 0) for s in ("white", "black")}
    same = {"pawns": 0.0, "difference": 0.0, "white_left": 1.0, "black_left": 1.0}
    won = chance.random(n) < 0.5 + 0.1 * plan["white"] - 0.1 * plan["black"]
    games = pl.DataFrame(
        {"game": np.arange(n), "half": np.arange(n) % 2, "chance": 0.5, **sets, **same}
    )
    games = games.with_columns(score=pl.Series(won.astype(float)))
    table = pl.concat([games.with_columns(ply=pl.lit(x)) for x in (motifs.MIDDLE, motifs.END)])
    found = worth.contest(table, [(worth.NAMES[0], worth.NAMES[1])])
    points = dict(found.select("what", "points").rows())
    assert points["a motif that is part of a plan"] == pytest.approx(10, abs=2)
    assert points["a motif on its own"] == pytest.approx(0, abs=2)
    assert points["a plan against none"] == pytest.approx(10, abs=2)


def test_moves_are_compared_with_others_that_cost_as_much(found: dict[str, pl.DataFrame]) -> None:
    table = found["supported"]
    assert len(table) == 9 and table["positions"].to_numpy().min() > 0
    everyone = table.filter(players="everyone")[:2]
    assert (everyone[worth.BEYOND].to_numpy() > 1).all()  # from the one that helps people


def test_quiet_moves_only() -> None:
    table = make_up(5, 0.2, n=1500)
    found = worth.played(worth.expected(table))
    loud = table.with_columns(takes=pl.col("ply") < 25)
    quiet = worth.estimate(loud, [(SIGN, GOOD)], quiet=True)
    assert set(quiet) == {"played", "allowed"}
    assert (quiet["played"]["positions"] < found["positions"]).all()
