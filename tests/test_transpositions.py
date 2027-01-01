from pathlib import Path

import duckdb
import numpy as np
import polars as pl
import pytest
import transpositions as tr

# Two orders to the same position, where White's third move matters.
QUEEN = "d4 d5 Nf3"
KNIGHT = "Nf3 d5 d4"


def lines(results: dict[str, tuple[float, float]]) -> tr.Lines:
    """Lines with games and points a game, the same in every group. Shorter lines add up."""
    totals: dict[str, np.ndarray] = {}
    for line, (games, points) in results.items():
        moves = line.split()
        for ply in range(len(moves) + 1):
            start = " ".join(moves[:ply])
            totals[start] = totals.get(start, np.zeros(2)) + np.array([games, games * points])
    names = sorted(totals, key=lambda x: (len(x.split()), x))
    before = np.array([names.index(x.rpartition(" ")[0]) if x else -1 for x in names])
    table = np.array([totals[x] for x in names])
    sums = tuple(np.repeat(table[:, [i]], tr.BLOCKS, axis=1) for i in range(2))
    return tr.Lines(names, before, {"all": (sums[0], sums[1])})


def solved(results: dict, start: tuple[str, ...] = (), pawns: dict | None = None):
    found = lines(results)
    t = tr.Tree(found, "white")
    t.pawns = pawns or {}
    halves, _, _ = t.games(found.sums["all"]).views()
    policy = t.solve(halves[0], start)
    return t, policy, t.score(halves[1], policy, start)


def test_orders_are_merged_and_the_best_moves_found() -> None:
    results = {
        f"{QUEEN} Nf6 c4": (30_000, 2.0),
        f"{QUEEN} Nf6 g3": (30_000, -2.0),
        f"{KNIGHT} Nf6 g3": (30_000, -2.0),
        f"{KNIGHT} e6 c4": (10_000, 1.0),
    }
    t, policy, score = solved(results, ("Nf3",))
    node = t.at(tuple(QUEEN.split()))
    assert node == t.at(tuple(KNIGHT.split()))
    assert policy[t.at((*KNIGHT.split(), "Nf6"))] == "c4"  # known only from the other order
    # Opponents answer as they do in both orders together.
    assert score == pytest.approx((9 * 2 + 1 * 1) / 10)


def test_sound_repertoires_leave_out_bad_moves() -> None:
    results = {"e4 e5 f4": (30_000, 5.0), "e4 e5 Nf3": (30_000, 1.0)}
    pawns = {tr.epd(x): 0.0 for x in ("", "e4", "e4 e5", "e4 e5 Nf3")} | {tr.epd("e4 e5 f4"): -0.6}
    assert solved(results)[2] == pytest.approx(5)
    t, _, score = solved(results, pawns=pawns)
    assert score == pytest.approx(1)
    assert t.allows(("e4",))
    t.pawns = pawns | {tr.epd("e4"): -0.6}
    assert not t.allows(("e4",))


def test_random_results_keep_the_games_and_add_up() -> None:
    found = lines({"e4 e5 Nf3": (3000, 1.0), "e4 c5": (2000, 1.0), "d4 d5": (4000, 1.0)})
    games, points = found.scramble(found.sums["all"], np.random.default_rng(1))
    assert (games == found.sums["all"][0]).all()
    at = found.names.index
    assert points[at("e4")] == pytest.approx(points[at("e4 e5")] + points[at("e4 c5")])
    assert abs(points[0].sum()) < 5 * tr.SPREAD * np.sqrt(games[0].sum())


def test_the_error_comes_from_the_spread_between_groups() -> None:
    values = np.random.default_rng(1).normal(0, 2, tr.BLOCKS)
    groups = [tr.Total([v], [], [], []) for v in values]
    halves = [tr.Total([values[half].mean()], [], [], []) for half in tr.HALVES]
    mean, error = tr.tested(lambda games, _: games.count[0], (halves, groups, None))
    assert mean == pytest.approx(values.mean())
    assert error == pytest.approx(values.std(ddof=1) / np.sqrt(tr.BLOCKS), rel=0.1)


def test_games_are_divided_and_counted(tmp_path: Path) -> None:
    """Results count beyond the average of equal games, and of the player's other color."""
    con = duckdb.connect()
    con.execute(f"""COPY (
        SELECT 'game' || i // 2 AS game_id, 'player' || i % 50 AS player,
            CASE WHEN i // 50 % 2 = 0 THEN 'white' ELSE 'black' END AS color,
            1500 AS player_elo, 1500 AS opp_elo,
            CASE WHEN i % 50 < 25 THEN 1.0 ELSE 0.0 END AS score,
            TIMESTAMP '2025-06-01' + INTERVAL (i) MINUTE AS timestamp,
            string_split('e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7', ' ') AS plies,
            CASE WHEN i < 5000 THEN 'e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5' END AS moves
        FROM range(10000) t(i)) TO '{tmp_path}/games.parquet'""")
    tr.split(tmp_path, f"{tmp_path}/games.parquet", "june", "1GB")
    for block in range(tr.BLOCKS):
        if list(tmp_path.glob(f"split/june/block={block}/*")):
            tr.collect(tmp_path, block, "1GB")
    main, deep = (tr.read(tmp_path, scope, "white") for scope in ("main", "deep"))
    assert main.sums["all"][0][0].sum() == 5000
    assert deep.sums["all"][0][0].sum() == 2500
    assert max(len(x.split()) for x in main.names) == 10
    assert max(len(x.split()) for x in deep.names) == 12
    assert main.sums["new"][0][-1].sum() == 50 * tr.NEW
    assert main.sums["level 1"][0][0].sum() == 5000
    # Every player always scores the same, so nothing is left beyond their other color.
    games, points = main.sums["other"]
    assert games[0].sum() == 5000
    assert np.abs(points).max() < 1e-6


def test_newcomers_get_moves_that_suit_them(tmp_path: Path, monkeypatch) -> None:
    """Regulars do well with one move, and players new to the line with the other."""
    found = lines({"e4 e5 Nf3": (100_000, 5.0), "e4 e5 Nc3": (100_000, 1.0)})
    games, _ = found.sums["all"]
    wins = {"e4 e5 Nf3": -2.0, "e4 e5 Nc3": 3.0}
    totals = np.array(
        [sum(v * games[0] / 2 for k, v in wins.items() if k.startswith(x)) for x in found.names]
    )
    found.sums["new"] = (games / 2, totals / 2)
    pawns = {tr.epd(x): 0.0 for x in found.names}
    monkeypatch.setattr(tr, "read", lambda *_: found)
    monkeypatch.setattr(tr, "stockfish", lambda *_: pawns)
    monkeypatch.setattr(tr, "STARTS", {"white": [("e4",)]})
    tr.newcomers(tmp_path, tmp_path, "white", draws=2, processes=1)
    table = pl.read_csv(tmp_path / "newcomers-white.csv")
    assert table["same"].to_list() == pytest.approx([-2, -2])
    assert table["chosen"].to_list() == pytest.approx([3, 3])
    assert table["gain"].to_list() == pytest.approx([5, 5])
    moves = pl.read_csv(tmp_path / "newcomer-lines-white.csv").filter(after="e4 e5", kind="best")
    assert dict(moves.select("moves", "move").iter_rows()) == {"same": "Nf3", "chosen": "Nc3"}


def test_no_repertoire_walks_into_mate(monkeypatch) -> None:
    """The games where the opponent saw the mate are missing, so the move seems to do well."""
    found = lines({"e4 e5 Nf3": (30_000, 1.0), "e4 e5 Ke2": (30_000, 9.0)})
    pawns = {tr.epd(x): 0.0 for x in found.names} | {tr.epd("e4 e5 Ke2"): -29.99}
    monkeypatch.setattr(tr, "read", lambda *_: found)
    monkeypatch.setattr(tr, "stockfish", lambda *_: pawns)
    case = tr.Case(Path(), "white")
    assert set(case.trees) == set(tr.KINDS)
    for t in case.trees.values():
        policy = t.solve(t.games(found.sums["all"]).of(tr.EVERYONE), ("e4",))
        assert policy[t.at(("e4", "e5"))] == "Nf3"


def test_no_repertoire_has_a_blunder(monkeypatch) -> None:
    found = lines(
        {"e4 e5 Nf3": (30_000, 1.0), "e4 e5 f4": (30_000, 5.0), "e4 e5 b4": (30_000, 9.0)}
    )
    pawns = {tr.epd(x): 0.0 for x in found.names}
    pawns |= {tr.epd("e4 e5 f4"): -1.4, tr.epd("e4 e5 b4"): -1.5}
    monkeypatch.setattr(tr, "read", lambda *_: found)
    monkeypatch.setattr(tr, "stockfish", lambda *_: pawns)
    chosen = {}
    for kind, t in tr.Case(Path(), "white").trees.items():
        policy = t.solve(t.games(found.sums["all"]).of(tr.EVERYONE), ("e4",))
        chosen[kind] = policy[t.at(("e4", "e5"))]
    assert chosen == {"best": "f4", "sound": "Nf3", "by order": "f4"}


def test_a_gambit_is_measured_from_the_starting_position(tmp_path: Path, monkeypatch) -> None:
    named = {"white": {"Queen's": "d4 d5 c4"}, "black": {"Englund": "d4 e5"}}
    found = lines({"d4 d5 c4": (3000, 1.0), "d4 e5": (3000, 1.0)})
    white = {tr.epd("d4 d5 c4"): 0.2, tr.epd("d4 e5"): 1.5, tr.START: 0.3}
    monkeypatch.setattr(tr, "GAMBITS", named)
    monkeypatch.setattr(tr, "read", lambda *_: found)
    monkeypatch.setattr(
        tr, "stockfish", lambda _, c: {k: v if c == "white" else -v for k, v in white.items()}
    )
    tr.gambits(tmp_path, tmp_path)
    table = pl.read_csv(tmp_path / "gambits.csv")
    drops = dict(table.select("gambit", "drop").iter_rows())
    assert drops == {"Queen's": pytest.approx(0.1), "Englund": pytest.approx(1.2)}


def test_saved_repertoires_are_scored_on_other_games(tmp_path: Path, monkeypatch) -> None:
    """The moves come from one set of games, and the scores and answers from another."""
    before = lines(
        {
            "e4 e5 Nf3": (100_000, 5.0),
            "e4 e5 Nc3": (100_000, 1.0),
            "e4 c5 c3": (100_000, 2.0),
            "e4 c5 Nf3": (100_000, 0.0),
        }
    )
    pawns = {tr.epd(x): 0.0 for x in before.names}
    monkeypatch.setattr(tr, "STARTS", {"white": [("e4",)]})
    monkeypatch.setattr(tr, "RIVALS", {"white": []})
    monkeypatch.setattr(tr, "stockfish", lambda *_: pawns)
    monkeypatch.setattr(tr, "read", lambda *_: before)
    for name in ("published", "more"):
        tr.save_policies(tmp_path, tmp_path, "white", name)
    after = lines(
        {"e4 e5 Nf3": (3000, 2.0), "e4 e5 Nc3": (3000, 4.0), "e4 c5 Nf3": (2000, 1.0)}
    )  # nobody plays 2.c3
    monkeypatch.setattr(tr, "read", lambda *_: after)
    tr.check(tmp_path, tmp_path, tmp_path, "white", "fresh", 1)
    for row in pl.read_csv(tmp_path / "check-fresh-white.csv").iter_rows(named=True):
        assert row["count"] == 8000 * tr.BLOCKS
        assert row["usual"] == pytest.approx((3 * 2 + 3 * 4 + 2 * 1) / 8)
        assert row["more"] == pytest.approx((6 * 2 + 2 * 1) / 8)
        assert row["more_gain"] == pytest.approx(row["more"] - row["usual"])
        assert row["more_untested"] == pytest.approx(2 / 8)
        assert row["difference"] == pytest.approx(0)
    # Specialists may have no games in some of the positions.
    games, points = (x.copy() for x in after.sums["all"])
    for i, line in enumerate(after.names):
        if line.startswith("e4 c5"):
            games[i] = points[i] = 0
    after.sums["known"] = (games, points)
    sources = ("published", "more")
    tr.check(tmp_path, tmp_path, tmp_path, "white", "known", 1, "known", sources)
    table = pl.read_csv(tmp_path / "check-known-white.csv")
    assert table["more_untested"].to_list() == pytest.approx([0, 0])


def half_a_pawn(_: str, positions: list[str]) -> list[tuple[str, float]]:
    return [(x, 0.5) for x in positions]


def test_positions_are_evaluated_once(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(tr, "read", lambda *_: lines({"e4 e5 Nf3": (30_000, 1.0)}))
    monkeypatch.setattr(tr, "score_positions", half_a_pawn)
    (tmp_path / "pawns").mkdir()
    old = pl.DataFrame({"epd": [tr.START, tr.epd("e4")], "pawns": [0.3, 0.4]})
    old.write_parquet(tmp_path / "pawns/1.parquet")
    tr.evaluate(tmp_path, "", 1, "1/1", "more")
    found = tr.stockfish(tmp_path, "white")
    assert found[tr.epd("e4")] == 0.4
    assert found[tr.epd("e4 e5")] == 0.5
    new = pl.read_parquet(tmp_path / "pawns/more-1.parquet")["epd"]
    assert tr.START not in new


def a_longer_look(_: str, nodes: int, names: list[str]) -> list[tuple[str, float, int, int]]:
    return [(x, -0.1, 30, nodes) for x in names]


def test_a_longer_look_goes_where_it_decides_and_counts(tmp_path: Path, monkeypatch) -> None:
    games: dict[str, tuple[float, float]] = {}
    games |= {"e4 e5 Nf3": (30_000, 1.0), "e4 e5 f4": (30_000, 1.0), "e4 c5 b4": (30_000, 1.0)}
    games |= {"e4 e5 h4": (900 / tr.BLOCKS, 1.0), "e4 e5 d4": (30_000, 1.0)}
    quick = {"": 0.3, "e4": 0.4, "e4 e5": 0.2, "e4 c5": 0.9}  # for White
    quick |= {"e4 e5 Nf3": 0.35, "e4 e5 f4": -0.3, "e4 c5 b4": -1.8}
    monkeypatch.setattr(tr, "GAMBITS", {})
    monkeypatch.setattr(tr, "SIDESTEPS", {})
    monkeypatch.setattr(tr, "read", lambda *_: lines(games))
    monkeypatch.setattr(tr, "look", a_longer_look)
    (tmp_path / "pawns").mkdir()
    table = pl.DataFrame({"epd": [tr.epd(x) for x in quick], "pawns": list(quick.values())})
    table.write_parquet(tmp_path / "pawns/1.parquet")
    tr.near(tmp_path)
    found = set(pl.read_parquet(tmp_path / "near.parquet")["epd"])
    # White may go down to -0.2 and Black to -0.8, and neither to -1.5. 2.d4 has no score yet.
    assert found == {tr.epd(x) for x in ("", "e4 c5", "e4 e5 f4", "e4 c5 b4", "e4 e5 d4")}
    known = pl.DataFrame(
        [(tr.START, 0.27, 30, tr.LONG), ("mate", 999.9, 9, tr.LONG)], schema=tr.SCHEMA, orient="row"
    )
    known.write_csv(tmp_path / "known.csv")
    for part in ("1/2", "2/2"):
        tr.deepen(tmp_path, "", 1, part, tmp_path / "known.csv")
    scores = tr.stockfish(tmp_path, "black")
    assert scores[tr.START] == -0.27
    assert scores["mate"] == -tr.MATE
    assert scores[tr.epd("e4 e5 f4")] == 0.1
    assert scores[tr.epd("e4")] == -0.4
