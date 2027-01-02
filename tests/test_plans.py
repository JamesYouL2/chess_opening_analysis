import chess
import numpy as np
import plans
import polars as pl
import pytest
from boards import COLUMNS, PARTS, follow

LONDON = "d4 d5 Bf4 Nf6 e3 e6 Nf3 c5 c3 Nc6 Nbd2 Bd6 Bg3 O-O Bd3 b6 Ne5 Bb7 f4 Ne7"
DECLINED = "Queen's Gambit Declined: d5 and e6"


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
    beta, error = plans.value(table, "setup", 4, "other")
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
        | {"setup": setup, "key": setup, "other": rng.integers(0, 4, 40_000), "opening2": opening}
    )
    seen = table.select(n=pl.int_range(pl.len()).over("player", "setup"))["n"].to_numpy()
    table = table.with_columns(points=2 * np.log2(seen + 1) + rng.normal(0, 20, 40_000))
    found = plans.experience(table, 4).filter(half="both")
    by = dict(zip(found["a doubling of"], found["points"], strict=True))
    assert by["setups"] == pytest.approx(2, abs=0.4)
    assert by["openings"] == pytest.approx(0, abs=0.4)


def test_a_usual_setup_that_is_only_better_is_not_taken_for_practice() -> None:
    rng = np.random.default_rng(1)
    n = 60_000
    players = np.sort(rng.integers(0, 600, n)).astype(np.uint64)
    usual = rng.random(n) < 0.7  # the setup of most games, which is two points better
    setup = np.where(usual, players % 4, rng.integers(0, 4, n)).astype(np.int64)
    points = 2.0 * (setup == players % 4) + rng.normal(0, 20, n)
    table = pl.DataFrame(
        {"player": players, "half": (players % 2).astype(int), "black": False, "points": points}
        | {"setup": setup, "key": setup, "other": 0, "opening2": 0}
    )
    for same, wanted in ((False, 0.5), (True, 0)):
        found = plans.experience(table, 4, same).filter(pl.col("a doubling of") == "setups")
        both = found.filter(half="both")
        assert (
            (both["points"][0] > wanted)
            if wanted
            else abs(both["points"][0]) < 3 * both["error"][0]
        )


def test_choice_and_coherence_are_zero_by_chance() -> None:
    rng = np.random.default_rng(0)
    setup, by = rng.integers(0, 4, 20_000), rng.integers(0, 1000, 20_000)
    assert plans.matches(setup, by, 4) == pytest.approx(0, abs=0.02)
    assert plans.matches(by % 4, by, 4) == pytest.approx(1)


def test_pairs_of_many_games_are_counted() -> None:
    many = np.repeat([0, 1], 100_000)  # more pairs than fit in 32 bits
    assert plans.matches(many, many, 2) == pytest.approx(1)
    assert plans.several(many, np.zeros(200_000, int), 1) == pytest.approx([2], abs=0.01)


def test_false_discoveries_are_limited() -> None:
    assert plans.discoveries(np.array([0.5, 1.9, 5.0, -4.0])).tolist() == [False, False, True, True]


def test_pawns_are_the_same_setup_wherever_the_pieces_are() -> None:
    other = LONDON.replace("Bg3 O-O Bd3", "Bg3 O-O Be2")
    table = boards([LONDON, other, LONDON], [False, False, True])
    pawns = plans.keys(table, "own pawns")
    assert pawns[0] == pawns[1] != pawns[2]
    assert plans.pawns(int(pawns[0])) == "c3 e3 d4 f4"
    both = plans.keys(table, "own pawns and bishops")
    assert both[0] != both[1]


def test_the_most_common_setups_come_first() -> None:
    key = np.array([7, 7, 9, 9, 9, 5, 5, 5, 5, 3], dtype=np.uint64)
    half = np.array([0, 0, 0, 0, 0, 0, 1, 1, 1, 1])
    top = plans.common(key, half, 2)
    assert top.tolist() == [9, 7]
    assert plans.number(key, top).tolist() == [1, 1, 0, 0, 0, 2, 2, 2, 2, 2]


def test_plans_are_told_by_the_setup_only_if_they_depend_on_it(monkeypatch) -> None:
    rng = np.random.default_rng(0)
    n = 20_000
    half, setup = rng.integers(0, 2, n), rng.integers(0, 3, n)
    goes = np.zeros((n, 64 * 6), np.float32)
    goes[np.arange(n), setup] = 1  # to one square, which the setup decides
    monkeypatch.setattr(plans, "moved", lambda *_: iter([(np.arange(n), goes)]))
    table = pl.DataFrame({"half": half})
    found = plans.explained(table, {"it": setup, "chance": rng.integers(0, 3, n)})
    assert found["it"][24] == pytest.approx(1)
    assert found["chance"][24] == pytest.approx(0, abs=0.01)
    like, where = plans.plans(table, setup, 3)
    assert like == pytest.approx([2 / 3] * 3, abs=0.01)
    assert where[1, 1] == 1
    assert plans.several(setup, np.zeros(n, int), 1) == pytest.approx([3], abs=0.05)


def test_openings_are_recognized_by_the_moves_of_their_side(tmp_path) -> None:
    games = {
        "d4 d5 Nc3 Nf6 Bf4 e6 e3 c5 Nf3 Nc6": ("Jobava London: Bf4 and Nc3", DECLINED),
        "d4 Nf6 c4 c5 d5 b5 cxb5 a6 b6 e6": ("Queen's Gambit: c4", "Benko: c5 and b5"),
        "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O": ("Queen's Gambit: c4", "King's Indian: g6 and d6"),
        "d4 Nf6 c4 e6 g3 d5 Bg2 Be7 Nf3 O-O": ("Catalan: c4 and g3", DECLINED),
        "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5": (None, "Caro-Kann"),
    }
    rest = " h3 h6 a3 a6 Kf1 Kf8 Kg1 Kg8 Kh2 Kh7"
    rows = []
    for i, start in enumerate(games):
        for color in ("white", "black"):
            moves = start + rest
            rows.append(
                {"game_id": str(i), "player": color, "color": color, "player_elo": 1500}
                | {"opp_elo": 1500, "score": 0.5, "timestamp": i, "plies": start.split()}
                | {"n_plies": 20, "moves": moves}
            )
    pl.DataFrame(rows).write_parquet(tmp_path / "games.parquet")
    empty = pl.DataFrame({"game_id": [str(i) for i in range(len(games))]}).with_columns(
        pl.lit(0, pl.UInt64).alias(name) for name in COLUMNS
    )
    (tmp_path / "boards").mkdir()
    empty.write_parquet(tmp_path / "boards" / "a.parquet")
    table = plans.load(str(tmp_path / "games.parquet"), tmp_path / "boards", tmp_path)
    found = table.sort("timestamp", "black")["named"].to_list()
    want = [x for pair in games.values() for x in pair]
    assert found == want


def test_players_with_plans_of_their_own_are_told_from_those_without(monkeypatch) -> None:
    rng = np.random.default_rng(0)
    n, players = 30_000, 1000
    player, setup = rng.integers(0, players, n), rng.integers(0, 2, n)
    rating = player % 4
    habit = rng.integers(0, 8, players)[player]  # where the player's queen goes, if they have one
    queen = np.where(rng.random(n) < 0.5, habit, rng.integers(0, 8, n)) + 24
    rook = np.where(rng.random(n) < rating / 4, 32 + setup, rng.integers(40, 48, n))
    one = np.uint64(1)
    table = pl.DataFrame(
        {"player": player.astype(np.uint64) * 2, "half": player // 4 % 2, "black": False}
        | {"setup": setup, "rating": rating, "level": rating, "ahead": 0, "exact": setup}
        | {f"{kind}{time}": np.zeros(n, np.uint64) for time in (10, 20) for kind in plans.MOVED}
    ).with_columns(
        queens20=pl.Series(one << queen.astype(np.uint64)),
        rooks20=pl.Series(one << rook.astype(np.uint64)),
    )
    table = table.with_columns(
        white10=pl.lit(0, pl.UInt64), black10=pl.lit(0, pl.UInt64), black20=pl.lit(0, pl.UInt64),
        white20=pl.col("queens20") | pl.col("rooks20"),
        points=5.0 * pl.Series(rook < 40) + pl.Series(rng.normal(0, 20, n)),
    )  # fmt: skip
    monkeypatch.setattr(plans, "material", lambda table, _: np.zeros(len(table)))
    found = plans.claims(table, 2).filter(half="both")
    by = dict(zip(found["what"], found["value"], strict=True))
    assert by["the difference, same setup"] == pytest.approx(0.5 * 0.25 * 7 / 8, abs=0.01)
    assert by["2200 and above"] > by["1800 to 2200"] > by["below 1400"]
    assert by["below 1400"] == pytest.approx(0, abs=0.01)
    assert by["points for a standard deviation closer"] == pytest.approx(5 * 0.48, abs=0.5)
