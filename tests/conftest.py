import sys
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from chess_opening_analysis.config import Sample
from chess_opening_analysis.db import connect
from chess_opening_analysis.extract import is_sampled

# Last, because scripts/within.py would otherwise hide the package that pyfixest uses.
sys.path.append(str(Path(__file__).parent.parent / "scripts"))

SAMPLE = Sample()
START = datetime(2025, 9, 1, 12, 0, 0)
RUY = "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5"

Game = dict[str, Any]


def names(sampled: bool, count: int) -> list[str]:
    candidates = (f"Player{i}" for i in range(10_000))
    return [name for name in candidates if is_sampled(name, SAMPLE) is sampled][:count]


SAMPLED = names(True, 3)
OTHERS = names(False, 3)


def movetext(moves: str, result: str) -> str:
    """Format moves as Lichess does, with clock and eval comments and move glyphs."""
    parts = []
    for ply, san in enumerate(moves.split()):
        number = f"{ply // 2 + 1}." if ply % 2 == 0 else f"{ply // 2 + 1}..."
        parts.append(f"{number} {san}?! {{ [%eval 0.17] [%clk 0:02:59] }}")
    return " ".join([*parts, result])


def game(game_id: str, white: str, black: str, **overrides: Any) -> Game:
    """One raw row. `seconds` offsets the start time; `moves` is a SAN string."""
    seconds = overrides.pop("seconds", 0)
    moves = overrides.pop("moves", RUY)
    when = START + timedelta(seconds=seconds)
    result = overrides.get("Result", "1-0")
    return {
        "Event": "Rated Blitz game",
        "Site": f"https://lichess.org/{game_id}",
        "White": white,
        "Black": black,
        "Result": result,
        "WhiteTitle": None,
        "BlackTitle": None,
        "WhiteElo": 1500,
        "BlackElo": 1600,
        "TimeControl": "180+0",
        "UTCDate": when.date(),
        "UTCTime": when.time(),
        "movetext": movetext(moves, result),
    } | overrides


@pytest.fixture
def write_raw(tmp_path: Path) -> Callable[..., Path]:
    def write(games: list[Game], name: str = "raw.parquet") -> Path:
        path = tmp_path / name
        plain = path.with_suffix(".plain")
        schema = {"WhiteElo": pl.Int16, "BlackElo": pl.Int16}
        titles = {"WhiteTitle": pl.String, "BlackTitle": pl.String}
        pl.DataFrame(games, schema_overrides=schema | titles).write_parquet(plain)
        # Lichess stores UTCTime as TIME WITH TIME ZONE, which Polars cannot write.
        with connect() as con:
            con.execute(
                "COPY (SELECT * REPLACE ((UTCTime::VARCHAR || '+00')::TIMETZ AS UTCTime) "
                f"FROM read_parquet('{plain}')) TO '{path}' (FORMAT parquet)"
            )
        return path

    return write
