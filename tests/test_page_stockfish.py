from pathlib import Path

import page_stockfish as ps
import polars as pl


def test_every_position_of_the_tables_is_wanted(tmp_path: Path) -> None:
    for folder in ("transpositions", "masters"):
        (tmp_path / folder).mkdir()
    line = {"kind": "sound", "after": None, "move": "e4", "also": "d4 c4", "instead": None}
    rows = [
        line,
        line | {"after": "e4 e5 Nc3", "move": None, "also": None},  # runs into another line
        line | {"kind": "by order", "move": "b4", "also": None},
    ]
    pl.DataFrame(rows, infer_schema_length=None).write_csv(tmp_path / ps.LINES[0])
    hybrid = line | {"after": "e4 e5", "move": "Nf3", "also": None, "instead": "Nc3"}
    pl.DataFrame([hybrid | {"masters_better": "Bc4"}]).write_csv(tmp_path / ps.LINES[1])
    pl.DataFrame({"line": ["e4 e5 f4"]}).write_csv(tmp_path / "transpositions/gambits.csv")
    masters = {"after": ["d4 d5", ""], "better": ["c4", None]}
    pl.DataFrame(masters).write_csv(tmp_path / "masters/blitz-moves.csv")
    lines = ["", "e4", "d4", "c4", "e4 e5 Nc3", "e4 e5 Nf3", "e4 e5 Bc4", "e4 e5 f4", "d4 d5 c4"]
    assert ps.shown(tmp_path) == {ps.after(x) for x in lines}
