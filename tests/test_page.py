import json
import shutil
import subprocess
from pathlib import Path

import chess
import polars as pl
import pytest

from chess_opening_analysis.page import among_masters, in_order, main, pool

ROOT = Path(__file__).parent.parent


def test_pooling_weighs_by_precision_and_widens_when_periods_disagree() -> None:
    assert pool([(1.0, 0.0, 2.0)]) == pytest.approx((1, 0, 2))
    mean, low, high = pool([(1.0, 0.0, 2.0), (1.0, 0.0, 2.0)])
    assert (mean, high - low) == pytest.approx((1, 2 / 2**0.5))
    mean, low, high = pool([(1.0, 0.9, 1.1), (3.0, 2.8, 3.2)])
    assert mean == pytest.approx(1.4)
    assert high - low > 1


def test_data_is_up_to_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr("sys.argv", ["page", "--out", str(tmp_path / "data.json")])
    main()
    fresh = json.loads((tmp_path / "data.json").read_text())
    assert fresh == json.loads((ROOT / "docs/data.json").read_text())
    whole = (tmp_path / "repertoires.json").read_text()
    assert json.loads(whole) == json.loads((ROOT / "docs/repertoires.json").read_text())
    first = fresh["positions"][0]["moves"]
    # The one rare move that May confirmed, and only for specialists.
    assert first["b4"]["specialist"]["listed"] and not first["b4"]["new"]["listed"]
    assert first["e4"]["new"]["edge"] == [0, 0, 0]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_report_logic() -> None:
    result = subprocess.run(
        ["node", "--test", str(ROOT / "tests/report.test.mjs")], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout


def test_lines_follow_the_ones_they_continue() -> None:
    def line(after: str, move: str | None, share: float) -> dict:
        return {"after": after, "move": move, "share": share}

    lines = [
        line("e4", "c5", 1),
        line("e4 c5 d4", "cxd4", 0.1),
        line("e4 c5 Nf3", "d6", 0.5),
        line("e4 c5 Nf3 d6 d4", "cxd4", 0.4),
        line("e4 c5 d4 cxd4 Nf3", None, 0.05),  # runs into another line
        line("e4 c5 d4 cxd4 c3", "dxc3", 0.03),
    ]
    assert [x["after"] for x in in_order(lines[::-1])] == [
        "e4",
        "e4 c5 Nf3",
        "e4 c5 Nf3 d6 d4",
        "e4 c5 d4",
        "e4 c5 d4 cxd4 Nf3",
        "e4 c5 d4 cxd4 c3",
    ]


def after(line: str) -> chess.Board:
    board = chess.Board()
    for move in line.split():
        board.push_san(move)
    return board


def test_repertoires_can_be_followed() -> None:
    """Every move is legal, and answers a position where it is the player's turn."""
    data = json.loads((ROOT / "docs/repertoires.json").read_text())
    assert [len(group["starts"]) for group in data["groups"]] == [4, 10, 10]
    for group in data["groups"]:
        kinds = [start[kind] for start in group["starts"] for kind in ("sound", "any")]
        found = [kind[players] for kind in kinds if kind for players in ("blitz", "both")]
        for line in (line for repertoire in found for line in repertoire["lines"]):
            board = after(line["after"])
            if line["move"]:
                assert board.turn == (group["id"] == "white")
                for move in [*(x for x, _ in line["also"]), *filter(None, [line["instead"]])]:
                    board.parse_san(move)
                if line["masters"] and "better" in line["masters"]:
                    assert board.parse_san(line["masters"]["better"])
                board.push_san(line["move"])
            if line["joins"]:
                assert board.epd() == after(line["joins"]).epd()


def test_masters_results_need_enough_games() -> None:
    table = (
        "color,after,move,games,points,error,better,better_points\n"
        "white,,e4,5000,0.5,0.5,,\n"
        "white,e4 e5,d4,2000,-4.3,0.8,Nf3,-0.2\n"
        "white,e4 c5,h3,120,3,3.2,,\n"
        "white,e4 c5,a3,9000,,,,\n"
        "black,e4,c5,9000,0.7,0.1,,\n"
    )
    assert among_masters(pl.read_csv(table.encode()), "white") == {
        ("", "e4"): {"score": [0.5, 0.98]},
        ("e4 e5", "d4"): {"score": [-4.3, 1.568], "better": "Nf3", "betterScore": -0.2},
    }
