import common
import numpy as np
import polars as pl
import pytest
import swap
import test_common
import transpositions as tr
from test_common import folder  # noqa: F401
from test_masters_switch import table

# As in test_common: 2.Nf3 is best but rare, and only as good as 2.d4 in 2026.


@pytest.fixture
def judged(folder, monkeypatch) -> tuple:  # noqa: F811
    monkeypatch.setattr(common, "ENOUGH", 2.5)
    return swap.judge(folder, "white")


def test_a_rare_move_gives_way_only_if_the_rule_says_so(folder, judged) -> None:  # noqa: F811
    moves, changes = judged
    assert {(x["kind"], x["after"], x["move"], x["common"]) for x in moves} == {
        ("sound", "e4 e5", "Nf3", "d4"), ("best", "e4 e5", "Nf3", "d4"),
    }  # fmt: skip
    assert moves[0]["verdict"] == "common: no real gain"
    assert moves[0]["share"] == pytest.approx(0.04)
    by = {(x["kind"], x["start"]): x for x in changes}
    assert by["sound", "e4"]["2025"] == pytest.approx(-2, abs=0.2)
    assert by["sound", "e4"]["2026"] == pytest.approx(0.2, abs=0.2)
    assert by["sound", "d4"]["2025"] == 0
    assert swap.judge(folder, "white") == judged


def test_a_clearly_better_rare_move_stays(folder) -> None:  # noqa: F811
    path = folder / "later/counts"
    for file in path.iterdir():
        file.unlink()
    test_common.write(folder / "again", test_common.RESULTS, np.random.default_rng(1))
    for file in (folder / "again/counts").iterdir():
        file.rename(path / file.name)
    moves, changes = swap.judge(folder, "white")
    assert not moves
    assert all(x["2025"] == 0 for x in changes)


def test_the_tables_have_the_common_moves(folder, judged) -> None:  # noqa: F811
    case = tr.Case(folder, "white")
    case.lines.sums["level 3"] = case.lines.sums["all"]
    study = swap.Leaning(**vars(swap.prepare(case, table(), 5, "sound")))
    study.lean(swap.located(study.t, pl.DataFrame(judged[0]), "sound"))
    known = {"color": "white", "kind": "sound", "usual_play": 0.0, "repertoire": 4.0}
    published = pl.DataFrame([known | {"start": x, "error": 0.9} for x in ("e4", "d4")])
    found = swap.blitz_tables(study, published)
    score = found["repertoires"][0]
    assert score["repertoire"] == pytest.approx(2, abs=0.2)
    assert (score["published"], score["error"]) == (4.0, 0.9)
    assert found["levels"][0]["level"] == "2200 and up"
    lines = {(x["start"], x["after"]): x for x in found["lines"]}
    assert lines["e4", "e4 e5"]["move"] == "d4"
    assert lines["e4", "e4 e5"]["also"] is None  # 2.Nf3 seemed 2 points better
    assert lines["e4", "e4 e5"]["agree"] == 2


def test_masters_can_still_ask_for_another_move(folder, judged, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setitem(tr.STARTS, "white", [(), ("e4",)])  # the masters played no 1.d4
    case = tr.Case(folder, "white")
    study = swap.Leaning(**vars(swap.prepare(case, table(), 5, "sound")))
    study.lean(swap.located(study.t, pl.DataFrame(judged[0]), "sound"))
    found = swap.hybrid(study)
    row = found["hybrid-moves"][0]
    assert (row["after"], row["move"], row["better"], row["taken"]) == ("e4 e5", "d4", "Nf3", True)
    line = {(x["start"], x["after"]): x for x in found["hybrid-lines"]}["e4", "e4 e5"]
    assert (line["move"], line["instead"]) == ("Nf3", "d4")


def test_all_steps_write_their_tables(folder, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setitem(tr.STARTS, "white", [(), ("e4",)])
    monkeypatch.setattr(common, "ENOUGH", 2.5)
    monkeypatch.setattr(swap, "DRAWS", 3)
    monkeypatch.delitem(swap.PUBLISHED, "levels")  # the games have none here
    table().write_parquet(folder / "database.parquet")
    for name in ("transpositions", "masters"):
        (folder / "reports" / name).mkdir(parents=True)
    known = {"color": "white", "start": "e4", "usual_play": 0.0, "repertoire": 4.0, "error": 0.1}
    published = pl.DataFrame([known | {"kind": x} for x in swap.KINDS])
    for name, where in swap.PUBLISHED.items():
        old = published if name == "repertoires" else published.select("color", "kind", "start")
        if "lines" in name:
            old = old.with_columns(after=pl.lit("e4 e5"), move=pl.lit("Nf3"))
        old.write_csv(folder / "reports" / where / f"{name}.csv")
    rows = [("white", "e4 e5", "d4", 9), ("white", "e4 e5", "f4", 9)]
    masters = pl.DataFrame(rows, schema=["color", "after", "move", "games"], orient="row")
    masters.write_csv(folder / "reports/masters/blitz-moves.csv")
    out = folder / "out"
    common_args = ["--data", folder, "--table", folder / "database.parquet", "--out", out]
    for step in ("judge", "apply"):
        args = ["swap", step, *common_args, "--reports", folder / "reports"]
        monkeypatch.setattr("sys.argv", [str(x) for x in args])
        swap.main()
    for name in ("judged", "changes", "blitz-moves", *swap.PUBLISHED):  # as if Black had the same
        (out / f"{name}-black.csv").write_text((out / f"{name}-white.csv").read_text())
    args = ["swap", "combine", "--data", out, "--reports", folder / "reports"]
    monkeypatch.setattr("sys.argv", [str(x) for x in [*args, "--out", folder / "both"]])
    swap.main()

    def read(name: str) -> pl.DataFrame:
        return pl.read_csv(folder / f"both/{name}.csv")

    lines = read("lines").filter(after="e4 e5")
    assert lines.select("kind", "move").rows() == [("sound", "d4")] * 2 + [("best", "Nf3")]
    assert read("hybrid")["kind"].to_list() == ["sound", "sound", "best"]
    assert read("judged")["common"].to_list() == ["d4", "d4"]
    found = read("blitz-moves").filter(after="e4 e5")
    assert dict(found.select("move", "games").iter_rows()) == {"d4": 9, "f4": 9}  # as published
