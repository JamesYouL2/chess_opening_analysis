from pathlib import Path

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis.theory import named_lines, slopes, with_theory


def test_counts_named_lines_and_adds_the_usual_move(tmp_path: Path) -> None:
    (tmp_path / "a.tsv").write_text(
        "eco\tname\tpgn\nA\tone\t1. e4 e5 2. Nf3\nB\ttwo\t1. e4 c6\nC\tthree\t1. d4 d5\n"
    )
    lines = named_lines(tmp_path)
    assert lines[0] == ["e4", "e5", "Nf3"]
    moves = pl.DataFrame(
        {
            "node": "white_move_1",
            "list": "new",
            "usual": "e4",
            "choice": ["d4", "a3"],
            "share": [0.3, 0.01],
            "edge": [0.01, 0.02],
        }
    )
    table = with_theory(moves, lines)
    assert table.select("choice", "named_lines", "edge").rows() == [("d4", 1, 0.01), ("e4", 2, 0)]
    assert table["share"].to_list() == pytest.approx([0.3, 0.69])


def test_slopes_compare_within_positions() -> None:
    rng = np.random.default_rng(1)
    node, x, z = np.repeat([0, 1, 2], 40), rng.normal(size=120), rng.normal(size=120)
    # Positions differ a lot, which must not matter.
    edge = 0.003 * x - 0.001 * z + node + rng.normal(0, 0.001, 120)
    table = pl.DataFrame({"node": node, "x": x + 5 * node, "z": z, "edge": edge})
    value, error = slopes(table, [pl.col("x"), pl.col("z")])
    assert value == pytest.approx([0.3, -0.1], abs=0.04)
    assert np.all((error > 0.01) & (error < 0.03))
