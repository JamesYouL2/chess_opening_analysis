import masters_database as db
import masters_switch as ms
import numpy as np
import polars as pl
import pytest
import transpositions as tr
from test_transpositions import lines

# Blitz players do better with 2.d4, and masters with 2.Nf3.
BLITZ: dict[str, tuple[float, float]] = {
    "e4 e5 d4 exd4": (60_000, 3.0), "e4 e5 Nf3 Nc6": (60_000, 1.0), "e4 c5 Nf3 d6": (40_000, 0.0),
}  # fmt: skip
MASTERS = {
    "e4 e5 d4 exd4": (4000, -4.0), "e4 e5 Nf3 Nc6": (40_000, 2.0), "e4 c5 Nf3 d6": (40_000, 0.0),
}  # fmt: skip


def table() -> pl.DataFrame:
    """The games of masters, with equal ratings and the same results in both eras."""
    rows = []
    for era in db.ERAS:
        totals: dict[str, np.ndarray] = {}
        for line, (games, points) in MASTERS.items():
            moves = line.split()
            for ply in range(1, len(moves) + 1):
                start = " ".join(moves[:ply])
                new = np.array([games, games * points / 100])
                totals[start] = totals.get(start, np.zeros(2)) + new
        for line, (games, ahead) in totals.items():
            before, _, move = line.rpartition(" ")
            score = games * db.WHITE / 100 + ahead
            white = round(score - 0.2 * games)
            black = round(0.8 * games - score)
            rows.append(
                {"era": era, "before": tr.epd(before), "after": tr.epd(line),
                 "ply": len(before.split()), "move": move, "line": line, "white": white,
                 "draws": round(games) - white - black, "black": black, "rating": 2400.0}
            )  # fmt: skip
    return pl.DataFrame(rows)


@pytest.fixture
def case(monkeypatch) -> tr.Case:
    found = tr.Case.__new__(tr.Case)
    found.color, found.lines = "white", lines(BLITZ)
    found.lines.sums["level 3"] = found.lines.sums["all"]
    found.trees = {"sound": tr.Tree(found.lines, "white")}
    found.pawns = {}
    monkeypatch.setitem(tr.STARTS, "white", [(), ("e4",)])
    return found


def test_the_masters_move_replaces_that_of_blitz_where_it_is_clearly_better(case) -> None:
    found = ms.switch(ms.prepare(case, table(), 5, "sound"))
    (score,), (move,) = found["switch"], found["switch-moves"]
    assert (move["after"], move["move"], move["better"]) == ("e4 e5", "d4", "Nf3")
    assert move["reached"] == pytest.approx(0.75)
    assert move["by"] == pytest.approx(6, abs=0.1)
    assert move["change"] == pytest.approx(-2)  # in the games where it comes up
    assert move["change 3"] == move["change"] and "change 0" not in move
    assert score["switched"] == 1
    assert score["blitz"] == pytest.approx(0.75 * 3)
    assert score["change"] == pytest.approx(0.75 * -2)
    assert score["masters_change"] > 0


@pytest.mark.parametrize(("blitz", "chosen"), [(3.0, "Nf3"), (9.0, "d4")])
def test_the_hybrid_takes_what_gains_masters_more_than_it_costs(case, blitz, chosen) -> None:
    case.lines = lines(BLITZ | {"e4 e5 d4 exd4": (60_000, blitz)})
    case.trees = {"sound": tr.Tree(case.lines, "white")}
    found = ms.hybrid(ms.prepare(case, table(), 5, "sound"))  # masters gain 6
    (score,), (row,) = found["hybrid"], found["hybrid-moves"]
    assert (row["after"], row["move"], row["better"]) == ("e4 e5", "d4", "Nf3")
    taken = chosen == "Nf3"
    assert row["taken"] == taken == (score["switched"] == 1)
    assert row["change"] == pytest.approx(1 - blitz)
    assert score["change"] == pytest.approx(0.75 * (1 - blitz) if taken else 0)
    assert score["blitz"] == pytest.approx(0.75 * (1 if taken else blitz))
    assert score["masters"] == pytest.approx(score["plain"] + score["masters_change"])
    assert (score["masters_change"] > 0) == taken
    line = {x["after"]: x for x in found["hybrid-lines"]}["e4 e5"]
    assert line["move"] == chosen and line["instead"] == ("d4" if taken else None)
    assert line.get("masters_better") == (None if taken else "Nf3")
    assert line["masters_games"] == (80_000 if taken else 8000)


def test_moves_that_are_not_sound_are_left_alone(case) -> None:
    t = case.trees["sound"]
    t.pawns = {name: 0.0 for name in t.name} | {tr.epd("e4 e5 Nf3"): -0.6}
    found = ms.switch(ms.prepare(case, table(), 5, "sound"))
    (score,), moves = found["switch"], found["switch-moves"]
    assert score["switched"] == 0 and not moves
    assert score["change"] == score["masters_change"] == 0


def test_moves_of_blitz_are_scored_among_masters() -> None:
    rows = [("e4 e5", "d4"), ("e4 c5", "h3"), (None, "e4"), ("e4 e5", None), ("e4 e5", "d4")]
    lines = pl.DataFrame([{"color": "white", "after": a, "move": m} for a, m in rows])
    found = {x["move"]: x for x in db.blitz(table(), lines).iter_rows(named=True)}
    assert found.keys() == {"d4", "e4"}  # nobody played 2.h3
    assert found["d4"]["better"] == "Nf3" and found["e4"]["better"] is None
    assert found["d4"]["points"] < found["e4"]["points"]
