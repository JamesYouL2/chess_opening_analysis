import numpy as np
import pytest
import setups
import swap
import transpositions as tr
from test_common import folder  # noqa: F401
from test_masters_switch import table

# As in test_common: after 1.e4 e5, 2.Nf3 scores 4 (1.8 in 2026), 2.d4 2 and 2.Nc3 1.


@pytest.fixture
def study(folder, monkeypatch) -> swap.Leaning:  # noqa: F811
    monkeypatch.setitem(tr.STARTS, "white", [(), ("e4",)])
    case = tr.Case(folder, "white")
    found = swap.Leaning(**vars(swap.prepare(case, table(), 5, "sound")))
    return found.lean({})


def test_a_setup_is_scored_with_its_own_moves(study, folder, monkeypatch) -> None:  # noqa: F811
    named = [("best", "e4", {}), ("2.d4", "e4", {"e4 e5": "d4"})]
    monkeypatch.setitem(setups.SETUPS, "white", {"with 1.e4": named})
    best, other = setups.measure(study, swap.sets(folder, study.case), "white")
    assert best["2025"] == pytest.approx(4, abs=0.2)
    assert best["2025 behind"] == 0
    assert other["2025"] == pytest.approx(2, abs=0.2)
    assert other["2025 behind"] == pytest.approx(2, abs=0.2)
    assert other["2026 behind"] == pytest.approx(-0.2, abs=0.2)
    assert other["learn 5"] == pytest.approx(other["2025"])  # there is one move to learn
    assert best["usual"] < other["2025"]
    assert np.isfinite(best["masters"])


def test_the_most_frequent_moves_are_learned_first(study) -> None:
    t, every = study.t, study.views[2]
    policy, _ = study.solve((), {})
    assert setups.first(t, every, (), policy, 1) == {0}
    assert len(setups.first(t, every, (), policy, 2)) == 2
    assert 0 not in setups.first(t, every, ("e4",), policy, 5)


def test_moves_that_are_not_sound_are_left_out(study) -> None:
    every = study.views[2]
    moves, bad = setups.given(study.t, every, {"e4 e5": "a4", "": "e4"})
    assert (moves, bad) == ({0: "e4"}, "e4 e5 a4")


def test_every_setup_is_legal() -> None:
    for groups in setups.SETUPS.values():
        for _, start, moves in (x for group in groups.values() for x in group):
            tr.epd(start)
            for line, move in moves.items():
                tr.epd(f"{line} {move}")
