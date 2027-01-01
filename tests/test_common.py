from pathlib import Path

import common
import numpy as np
import polars as pl
import pytest
import transpositions as tr
from test_transpositions import lines

# 2.Nf3 is best but rare, and 2.d4 is better than the usual 2.Nc3.
RESULTS: dict[str, tuple[float, float]] = {
    "e4 e5 Nf3 d6": (4000, 4.0),
    "e4 e5 d4 d6": (26_000, 2.0),
    "e4 e5 Nc3 d6": (70_000, 1.0),
    "d4 d5 c4 e6": (50_000, 0.5),
}


def write(folder: Path, results: dict, rng: np.random.Generator) -> None:
    (folder / "counts").mkdir(parents=True)
    found = lines(results)
    games, points = found.sums["all"]
    for block in range(tr.BLOCKS):
        n = games[:, block].astype(int)
        s = points[:, block] + rng.normal(0, 3 * np.sqrt(n))
        table = {"line": found.names, "level": [None] * len(n), "n": n, "s": s}
        table |= {"n_new": n // 2, "s_new": s / 2, "n_other": n, "s_other": s}
        pl.DataFrame(table, schema_overrides={"level": pl.Int32}).write_parquet(
            folder / f"counts/main-white-{block:02}.parquet"
        )


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    rng = np.random.default_rng(0)
    write(tmp_path, RESULTS, rng)
    write(tmp_path / "later", RESULTS | {"e4 e5 Nf3 d6": (4000, 1.8)}, rng)
    (tmp_path / "pawns").mkdir()
    names = sorted({tr.epd(x) for x in lines(RESULTS).names})
    pl.DataFrame({"epd": names, "pawns": 0.0}).write_parquet(tmp_path / "pawns/a.parquet")
    monkeypatch.setitem(tr.STARTS, "white", [(), ("e4",), ("d4",)])
    return tmp_path


def test_rare_moves_are_compared_with_the_best_common_one(folder) -> None:
    published = pl.DataFrame(
        [("e4", "", "e4", 1.0), ("e4", "e4 e5", "Nf3", 1.0), ("d4", "d4 d5", "c4", 1.0)],
        schema=["start", "after", "move", "reached"], orient="row",
    )  # fmt: skip
    limits, moves = common.study(folder, "white", published)
    found = {x["after"]: x for x in moves}
    assert found["d4 d5"]["common"] is None  # there is no other
    row = found["e4 e5"]
    assert (row["published"], row["common"]) == ("Nf3", "d4")  # 2.Nc3 is more common, but worse
    assert row["share"] == pytest.approx(0.04)
    assert row["2025"] == pytest.approx(2, abs=0.2)
    assert row["2026"] == pytest.approx(-0.2, abs=0.2)
    assert row["2025 new"] == pytest.approx(row["2025"])
    assert row["2026"] < row["gain"] < row["2025"]
    by = {x["least share"]: x for x in limits}
    assert by[0]["2025"] == pytest.approx((4 + 0.5) / 2, abs=0.1)
    assert by[0.1]["2025 change"] == pytest.approx(-1, abs=0.1)  # 2.d4 instead
    assert by[1]["2025 change"] == pytest.approx(-1.5, abs=0.1)  # 2.Nc3 is played most
    assert by[0.1]["2026 change"] == pytest.approx(0.1, abs=0.1)


@pytest.mark.parametrize(
    ("gain", "error", "new", "expected"),
    [(2, 0.5, 1, "rare"), (0.4, 0.1, 1, "common: no real gain"),
     (2, 1.5, 1, "common: not sure"), (2, 0.5, -1, "common: not for new players"),
     (float("nan"), float("nan"), 1, "common: no real gain")],
)  # fmt: skip
def test_the_rule(gain, error, new, expected) -> None:
    assert common.verdict({"gain": gain, "error": error, "new gain": new}) == expected


def test_sizes_show_what_is_left_of_a_gain() -> None:
    moves = pl.DataFrame(
        {"games": [5000, 8000, 50_000], "share": [0.01, 0.03, 0.5], "common": ["a", "b", None],
         "promised": [3.0, 1.0, None], "verdict": ["rare", "common: not sure", None]}
        | {x: [2.0, 0.0, None] for x in common.SETS}
        | {f"{x} error": [0.3, 0.4, None] for x in common.SETS}
    )  # fmt: skip
    row = common.sizes(moves).row(0, named=True)
    assert (row["moves"], row["promised"], row["2026"], row["lean to common"]) == (2, 2, 1, 0.5)
    assert row["2026 error"] == pytest.approx(0.25)


def test_costs_count_moves_by_how_often_they_come_up() -> None:
    moves = pl.DataFrame(
        {"color": ["white"] * 3, "after": ["e4 e5", "e4 c5", "e4 e6"], "published": ["a", "b", "c"],
         "common": ["x", "y", None], "gain": [0.4, 3.0, None],
         "verdict": ["common: no real gain", "rare", None]}
    )  # fmt: skip
    lines = moves.select(
        "color", "after", kind=pl.lit("sound"), start=pl.lit("e4"), move="published",
        reached=pl.Series([0.5, 0.2, 0.1]),
    )  # fmt: skip
    row = common.costs(moves, lines).row(0, named=True)
    assert (row["moves to change"], row["rare moves to keep"]) == (1, 1)
    assert row["cost"] == pytest.approx(0.2)
    assert row["worth"] == pytest.approx(0.6)
