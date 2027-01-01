import chess
import masters_database as db
import polars as pl
import pytest

# Moves with their games, White's points beyond the ratings, and the ratings of White and Black.
# Weak players choose 1.d4, the better move. 1.e4 is more popular.
FIRST = {"e4": (30_000, 0, 2500, 2400), "d4": (20_000, 6, 2300, 2400), "c4": (400, 0, 2400, 2400)}


def fake(name: str) -> list[dict]:
    def moves(kinds: dict[str, tuple[int, int, int, int]], own: int) -> list[dict]:
        out = []
        for san, (n, better, *ratings) in kinds.items():
            score = (db.WHITE + better + db.RATING * (ratings[0] - ratings[1])) / 100
            white, black = round(n * (score - 0.2)), round(n * (0.8 - score))
            out.append(
                {"san": san, "white": white, "draws": n - white - black, "black": black,
                 "averageRating": ratings[own]}
            )  # fmt: skip
        return out

    if name == db.START:
        return moves(FIRST, 0)
    for san, (n, *rest) in FIRST.items():
        if name == db.after(db.START, san):
            half = (n // 2, rest[0], rest[1], rest[2])
            return moves({"d5": half, "Nf6": half}, 1)
    white = chess.Board(f"{name} 0 1").turn == chess.WHITE
    for san, (n, *rest) in FIRST.items():
        for reply in ("d5", "Nf6"):
            if white and name == db.after(db.after(db.START, san), reply):
                return moves({"h3": (n // 2, rest[0], rest[1], rest[2])}, 0)
    return []


@pytest.fixture
def table(tmp_path, monkeypatch) -> pl.DataFrame:
    asked = []

    def ask(name: str, era: dict[str, int]) -> list[dict]:
        asked.append((name, str(era)))
        return fake(name)

    monkeypatch.setattr(db, "ask", ask)
    monkeypatch.setattr(db, "PLIES", 2)
    db.crawl(tmp_path / "table.parquet", {(db.START, "c4")}, 1, 0)
    assert len(asked) == len(set(asked))
    return pl.read_parquet(tmp_path / "table.parquet")


def test_rare_moves_are_asked_for_only_if_a_repertoire_has_them(table: pl.DataFrame) -> None:
    asked = set(table["before"])
    assert db.after(db.START, "c4") in asked
    assert db.after(db.after(db.START, "c4"), "d5") not in asked
    assert db.after(db.after(db.START, "e4"), "d5") in asked


def test_a_move_gets_no_credit_for_the_ratings_of_those_who_play_it(table: pl.DataFrame) -> None:
    raw = {x["move"]: x["white"] - x["black"] for x in table.filter(ply=0).iter_rows(named=True)}
    assert raw["e4"] > 0
    assert raw["d4"] / 20_000 < raw["e4"] / 30_000
    for color, sign in (("white", 1), ("black", -1)):
        era = db.load(table, "2011-", color)
        assert era.points[db.after(db.START, "e4")] == pytest.approx(0, abs=0.1)
        assert era.points[db.after(db.START, "d4")] == pytest.approx(6 * sign, abs=0.1)
        assert era.points[db.after(db.after(db.START, "d4"), "d5")] == pytest.approx(
            6 * sign, abs=0.1
        )
    moves = db.compare(table, {}, {(db.START, "c4")}).filter(after="")
    edge = dict(moves.select("move", "edge").iter_rows())
    assert edge["d4"] == pytest.approx(6, abs=0.1)
    assert moves.filter(pl.col("blitz"))["move"].to_list() == ["c4"]


def test_the_best_moves_are_told_from_the_popular_ones(table: pl.DataFrame, monkeypatch) -> None:
    monkeypatch.setattr(db, "STARTS", {"white": ["", "e4"], "black": ["e4"]})
    pawns = {db.after(db.START, "e4"): 0.3, db.after(db.START, "d4"): 0.2}
    scores, chosen = db.repertoires(table, pawns, 5)
    free = scores.filter(color="white", start="any").row(0, named=True)
    assert free["tuned"] - free["popular"] == pytest.approx(6, abs=0.2)
    assert free["engine"] == pytest.approx(free["popular"])
    assert free["tuned"] > 3
    first = chosen.filter(color="white", start="any").row(0, named=True)
    assert (first["move"], first["popular"], first["eras"]) == ("d4", "e4", 2)


def test_moves_are_compared_with_the_first_choice(tmp_path) -> None:
    rows = [
        ("", "e4", 0.1, 1.0),
        ("", "d4", 0.05, 2.0),
        ("", "f4", -0.65, -4.0),
        ("e4", "c4", 0, 0),
    ]
    pl.DataFrame(
        [
            {"color": "white", "after": after, "move": move, "games": 2000, "engine": engine}
            | {"edge": edge, "error": 0.1}
            for after, move, engine, edge in rows  # the last has nothing to compare with
        ],
        strict=False,
    ).write_csv(tmp_path / "moves.csv")
    db.behind(tmp_path)
    found = pl.read_csv(tmp_path / "behind.csv").filter(pl.col("moves") > 0).rows(named=True)
    assert [(x["from"], x["moves"], x["points"]) for x in found] == [
        (0, 1, None), (0, 1, pytest.approx(1)), (0.5, 1, pytest.approx(-5)),
    ]  # fmt: skip
