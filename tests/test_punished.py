from contextlib import nullcontext
from types import SimpleNamespace

import masters_database as db
import polars as pl
import punished as pu
import pytest
import transpositions as tr
from test_masters_switch import BLITZ
from test_masters_switch import table as whole
from test_transpositions import lines


def table() -> pl.DataFrame:
    """With the line before each move, as the crawl has it."""
    return whole().with_columns(pl.col("line").str.replace(r" ?\S+$", ""))


@pytest.fixture
def blitz(monkeypatch) -> pu.Blitz:
    monkeypatch.setattr(pu, "read", lambda *_: lines(BLITZ))
    return pu.Blitz(None, "white")  # pyright: ignore[reportArgumentType]


def test_a_move_is_compared_with_the_others_in_its_position(blitz) -> None:
    n, share, score, edge = blitz.move(tr.epd("e4 e5"), 2, "d4")
    assert (n, share) == (60_000 * tr.BLOCKS, 0.5)
    assert score == pytest.approx(3) and edge == pytest.approx(2)
    assert blitz.move(tr.epd("e4 e5"), 2, "h3")[0] == 0
    pawns = {tr.epd(x): p for x, p in (("e4 e5 d4", -0.1), ("e4 e5 Nf3", 0.3))}
    pawns[tr.epd("e4 e5 d4 exd4")] = -0.1
    moves = db.compare(table(), pawns, set())
    found = pu.punished(moves, table(), pawns, blitz)
    row = next(x for x in found.iter_rows(named=True) if x["move"] == "d4")
    assert row["punished"] and row["edge"] == pytest.approx(-6, abs=0.1)
    assert row["cost"] == pytest.approx(0.4)
    assert row["blitz_edge"] == pytest.approx(2)
    assert (row["reply"], row["masters_find"], row["blitz_find"]) == ("exd4", 1, 1)
    assert not next(x for x in found.iter_rows(named=True) if x["move"] == "Nf3")["punished"]


def test_gambits_are_scored_and_rare_ones_asked_for(blitz, monkeypatch) -> None:
    asked = []

    def ask(name: str, _: dict) -> list[dict]:
        asked.append(name)
        return []

    monkeypatch.setattr(pu, "ask", ask)
    # The last moves of the lines have no games after them in this table.
    wide = pu.extend(table(), ["e4 e5 d4"], 0)
    assert not asked and len(wide) == len(table())
    pu.extend(table(), ["e4 c5 b4"], 0)
    assert asked == [tr.epd("e4 c5 b4")] * 2  # both eras; the rest is known
    monkeypatch.setattr(pu, "look", lambda _: [("exd4", -0.1)])
    monkeypatch.setattr(
        pu, "Pool", lambda _: nullcontext(SimpleNamespace(map=lambda f, x, _: map(f, x)))
    )
    monkeypatch.setattr(pu, "MORE", {"white": {"Rare": "e4 e5 h4"}})
    known = pl.DataFrame({"color": ["white"], "gambit": ["Center"], "line": ["e4 e5 d4"]})
    found = {
        x["gambit"]: x
        for x in pu.gambits(wide, known, {"white": blitz}, "", 1).iter_rows(named=True)
    }
    assert found["Center"]["edge"] == pytest.approx(-6, abs=0.1)
    assert found["Center"]["games"] == 8000 and found["Center"]["blitz_edge"] == pytest.approx(2)
    assert found["Rare"]["edge"] is None and found["Rare"]["games"] == 0
