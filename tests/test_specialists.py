from pathlib import Path

import duckdb
import numpy as np
import polars as pl
import pytest
import specialists as sp
import transpositions as tr


def games(path: Path, start: str, count: int) -> None:
    """50 players with as many games of each color in turn, a day of them by one pair at a time."""
    duckdb.connect().execute(f"""COPY (
        SELECT '{start}' || i AS game_id, 'player' || i % 50 AS player,
            CASE WHEN i // 50 % 2 = 0 THEN 'white' ELSE 'black' END AS color,
            1500 AS player_elo, 1500 AS opp_elo,
            CASE WHEN i % 50 < 25 THEN 1.0 ELSE 0.0 END AS score,
            TIMESTAMP '{start}' + INTERVAL (i) MINUTE AS timestamp,
            string_split('e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7', ' ') AS plies,
            NULL::VARCHAR AS moves
        FROM range({count}) t(i)) TO '{path}'""")


def test_experience_counts_earlier_games_of_both_years(tmp_path: Path) -> None:
    for name, start, count in (("part-0", "2025-06-01", 5000), ("later-0", "2026-02-01", 2000)):
        games(tmp_path / f"{name}.parquet", start, count)
        tr.split(tmp_path, f"{tmp_path}/{name}.parquet", name, "1GB")
    for block in range(tr.BLOCKS):
        if list(tmp_path.glob(f"split/*/block={block}/*")):
            sp.collect(tmp_path, block, "1GB")
    # Each player has 50 games with White in 2025 and 20 in 2026.
    found = tr.read(tmp_path, "main", "white", 1)
    assert set(found.sums) == {"all", "known", "known_other", "rest"}
    assert found.sums["all"][0][0].sum() == 50 * 50
    assert found.sums["known"][0][0].sum() == 50 * 20
    assert found.sums["rest"][0][0].sum() == 50 * sp.KNOWN
    later = tr.read(tmp_path / "later", "main", "white", 1)
    assert later.sums["all"][0][0].sum() == later.sums["known"][0][0].sum() == 50 * 20
    table = sp.read(tmp_path, "black")
    assert set(table) == {"e4 e5", "e4 e5 Nf3 Nc6"}
    assert table["e4 e5"][0].sum(axis=1).tolist() == [500, 1000, 1000, 0]
    # Everyone always scores the same, so nothing is left beyond their other color.
    assert np.abs(table["e4 e5"][3]).max() < 1e-6
    assert sp.read(tmp_path / "later", "black")["e4 e5"][0].sum(axis=1).tolist() == [0, 0, 1000, 0]


def test_the_best_move_depends_on_experience(tmp_path: Path, monkeypatch) -> None:
    """1.b4 does badly at first and well with practice."""

    def results(*points: float) -> np.ndarray:
        n = np.full((4, tr.BLOCKS), 1000.0)
        s = n * np.array(points)[:, None]
        return np.stack([n, s, n, s])

    table = {"e4": results(0, 0, 0, 0), "d4": results(1, 1, 1, 1), "b4": results(-6, -2, 3, 5)}
    monkeypatch.setattr(sp, "read", lambda *_: table)
    monkeypatch.setattr(tr, "stockfish", lambda *_: {tr.epd("b4"): -0.2})
    sp.moves(tmp_path, tmp_path, "white")
    best = {row["group"]: row for row in pl.read_csv(tmp_path / "best-moves-white.csv").to_dicts()}
    assert {group: row["own move"] for group, row in best.items()} == {
        "everyone": "d4", "new": "d4", "specialists": "b4",
    }  # fmt: skip
    assert best["specialists"]["own"] == pytest.approx(4)
    assert best["specialists"]["general"] == pytest.approx(1)
    assert best["specialists"]["own error"] == pytest.approx(0)
    rows = pl.read_csv(tmp_path / "moves-white.csv").filter(move="b4").to_dicts()
    assert rows[0]["pawns"] == pytest.approx(-0.2)
    assert rows[0]["new"] == pytest.approx(-6)
    assert rows[0]["100 and up: points"] == pytest.approx(5)
