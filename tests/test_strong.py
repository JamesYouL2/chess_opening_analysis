import json
from pathlib import Path

import chess
import numpy as np
import polars as pl
import pytest
import strong
import transpositions as tr
from test_transpositions import lines


def test_slim_keeps_their_games_apart(tmp_path) -> None:
    (tmp_path / "counts").mkdir()
    rows = [("", 3, 40, 80.0), ("", 0, 100, -50.0), ("e4", 3, 30, 60.0), ("d4", 1, 90, 9.0)]
    for color in ("white", "black"):
        pl.DataFrame(rows, schema=["line", "level", "n", "s"], orient="row").write_parquet(
            tmp_path / f"counts/main-{color}-00.parquet"
        )
    strong.slim(tmp_path, tmp_path / "now", 10)
    found = tr.read(tmp_path / "now", "main", "white", 10)
    assert found.names == ["", "e4"]  # nobody of them played 1.d4
    assert list(found.sums) == ["all", "others"]
    assert found.sums["all"][0][:, 0].tolist() == [40, 30]
    assert found.sums["others"][1][:, 0].tolist() == [-50, 0]


def test_a_guess_counts_for_some_games() -> None:
    found = lines({"e4 e5": (100, 4.0), "e4 c5": (100, 0.0)})
    t = tr.Tree(found, "white")
    every = t.games(found.sums["all"]).of([0])
    e5, c5 = (t.at(("e4", x)) for x in ("e5", "c5"))
    wanted = np.full(len(t.name), np.nan)
    wanted[e5] = -2.0
    means = strong.informed(t, every, wanted, 300).means[tr.PRIOR]
    assert means[e5] == pytest.approx((400 - 600) / 400)
    assert means[c5] == pytest.approx(t.means(every, tr.PRIOR)[c5])  # as without a guess


def test_the_guess_is_as_good_as_its_parts() -> None:
    rng = np.random.default_rng(0)
    size = 4000
    t = tr.Tree.__new__(tr.Tree)
    t.ply = [4] * size
    good, useless = rng.normal(0, 2, (2, size))
    games = np.full(size, 1000.0)
    points = games * (good + 1 + rng.normal(0, 1, size)) + rng.normal(0, 48 * 1000**0.5, size)
    total = tr.Total(games.tolist(), points.tolist(), [], [])
    known = {"good": good, "useless": useless}
    found, counts = strong.guess(t, total, known, ["good", "useless"])
    assert np.corrcoef(found, good)[0, 1] > 0.999
    assert counts == pytest.approx(48**2, rel=0.25)  # as it is wrong by a point


def grown(depth: int, wide: int, rng: np.random.Generator) -> dict[str, tuple[float, float]]:
    """A tree of random legal moves. Results are good for White after quiet first moves."""
    out = {}

    def grow(board: chess.Board, line: list[str], games: float) -> None:
        if len(line) == depth:
            out[" ".join(line)] = games, float(rng.normal(0, 3))
            return
        moves = sorted(board.san(m) for m in board.legal_moves)
        first = ["e4", "d4"] if not line else list(rng.permutation(moves)[:wide])
        for move in first:
            board.push_san(move)
            grow(board, [*line, move], games / len(first))
            board.pop()

    grow(chess.Board(), [], 200_000)
    return out


def write(folder: Path, color: str, found: tr.Lines, rng: np.random.Generator) -> None:
    (folder / "counts").mkdir(parents=True, exist_ok=True)
    games, points = found.sums["all"]
    for block in range(tr.BLOCKS):
        n = games[:, block].astype(int)
        s = points[:, block] + rng.normal(0, 48 * np.sqrt(n))
        table = {"line": found.names, "level": [None] * len(n), "n": n, "s": s}
        table |= {"n_others": n * 9, "s_others": points[:, block] * 9}
        pl.DataFrame(table, schema_overrides={"level": pl.Int32}).write_parquet(
            folder / f"counts/main-{color}-{block:02}.parquet"
        )


def test_it_runs_from_counts_to_tables(tmp_path, monkeypatch) -> None:
    rng = np.random.default_rng(1)
    found = lines(grown(6, 4, rng))
    names = sorted({tr.epd(x) for x in found.names})
    for color in ("white", "black"):
        for games in ("now", "later"):
            write(tmp_path / games, color, found, rng)
    strong.positions(tmp_path)
    assert set(pl.read_parquet(tmp_path / "positions.parquet")["epd"]) == set(names) - {tr.START}
    for folder in ("pawns", "maia", "saved", "reports/transpositions", "out"):
        (tmp_path / folder).mkdir(parents=True)
    pl.DataFrame({"epd": names, "pawns": rng.normal(0, 0.1, len(names))}).write_parquet(
        tmp_path / "pawns/a.parquet"
    )
    win = rng.uniform(0.4, 0.6, len(names))
    pl.DataFrame(
        {"epd": names, "level": 0, "loss": 1 - win, "draw": 0.0, "win": win}
    ).write_parquet(tmp_path / "maia/values-1.parquet")
    monkeypatch.setattr(
        tr, "STARTS",
        {"white": [(), ("e4",), ("d4",)], "black": [("e4",), ("d4",)]},
    )  # fmt: skip
    rows = []
    for color in ("white", "black"):
        policies = []
        for start in tr.STARTS[color]:
            if not start:
                continue
            first = {}
            for line in found.names:
                head, _, move = line.rpartition(" ")
                ply = len(head.split())
                if line and ply % 2 == (color == "black") and ply >= len(start):
                    first.setdefault(f"{ply} {tr.epd(head)}", move)
                    if head.startswith(start[0]) and first[f"{ply} {tr.epd(head)}"] == move:
                        rows.append((color, "sound", start[0], head, move))
            policies += [{"kind": kind, "start": start[0], "moves": [first, first]}
                         for kind in ("best", "sound")]  # fmt: skip
        (tmp_path / f"saved/policies-deeper-{color}.json").write_text(json.dumps(policies))
    pl.DataFrame(rows, schema=["color", "kind", "start", "after", "move"], orient="row").write_csv(
        tmp_path / "reports/transpositions/lines.csv"
    )
    replies = [x for x in found.names if x.startswith("e4 ") and len(x.split()) == 3]
    one, other = [x.split()[2] for x in replies if x.split()[1] == replies[0].split()[1]][:2]
    line = " ".join(replies[0].split()[:2])
    monkeypatch.setattr(strong, "CALLS", {"white": [(line, one, other)], "black": []})
    out = tmp_path / "out"
    strong.analyse(tmp_path, tmp_path / "saved", tmp_path / "reports", out)
    ways = pl.read_csv(out / "ways.csv")
    assert set(ways["way"]) == {strong.OLD, strong.ALONE, *strong.GUESSES}
    gains = pl.read_csv(out / "gains.csv").filter(kind="sound", over=strong.OLD)
    assert set(gains["least games"]) == {strong.FEW, *strong.STRICTER}
    gains = gains.filter(pl.col("least games") == strong.FEW)
    full = gains.filter(pl.col("chosen from") == strong.FULL).row(0, named=True)
    assert full["gain"] > 3 * full["error"] > 0  # others' results say what is good here
    call = pl.read_csv(out / "calls.csv").row(0, named=True)
    assert call["least games"] == strong.FEW
    assert call["after"] == line
    assert call["2026"] == pytest.approx(call["with all"], abs=6 * call["2026 error"] + 1)
    changed = pl.read_csv(out / "changed.csv")
    assert (changed["published"] != changed["other"]).all()
    assert changed["2026"].mean() > 0  # pyright: ignore[reportOperatorIssue]
    assert pl.read_csv(out / "explained.csv")["explained"].max() < 1.05  # pyright: ignore[reportOptionalOperand, reportOperatorIssue]
