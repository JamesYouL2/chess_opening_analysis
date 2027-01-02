import struct

import fresh
import polars as pl
import pytest
import zstandard

GAME = """[Event "{event}"]
[Site "https://lichess.org/{name}"]
[White "Ann"]
[Black "Bob"]
[Result "{result}"]
[UTCDate "2026.11.01"]
[UTCTime "00:00:05"]
[WhiteElo "1500"]
[BlackElo "1600"]

{moves} {result}"""
MOVES = (
    "1. e4 { [%eval 0.1] [%clk 0:03:00] } 1... e5?! { [%clk 0:03:00] } 2. Nf3 $1 Nc6 3. Bb5 a6 "
    "4. Ba4 Nf6 5. O-O Be7 6. Re1"
)


def games(n: int) -> str:
    kinds = ["Rated Blitz game", "Rated Bullet game", "Blitz swiss https://x"]
    return "\n\n".join(
        GAME.format(event=kinds[i % 3], name=f"game{i:04}", result="1-0", moves=MOVES)
        for i in range(n)
    )


def test_a_game_gives_a_row_for_each_player() -> None:
    game = games(1).removeprefix('[Event "')
    white, black = (dict(zip(fresh.SCHEMA, row, strict=True)) for row in fresh.rows(game))
    assert white["plies"] == ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4", "Nf6", "O-O", "Be7"]
    assert (white["player"], white["player_elo"], white["score"]) == ("Ann", 1500, 1)
    assert (black["player"], black["opp_elo"], black["score"]) == ("Bob", 1500, 0)
    assert white["game_id"] == "game0000"
    assert not fresh.rows(game.replace('[White "Ann"]', '[White "Ann"]\n[WhiteTitle "BOT"]'))
    assert not fresh.rows(game.replace(" Be7 6. Re1", ""))  # under 5 moves


def test_more_moves_are_kept_if_asked() -> None:
    game = games(1).removeprefix('[Event "')
    *same, moves, number = fresh.rows(game, 40)[0]
    assert same == list(fresh.rows(game)[0][:-1])
    assert moves == "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1" and number == 11


@pytest.mark.parametrize("parts", [1, 3])
def test_every_game_is_read_once(tmp_path, monkeypatch, parts: int) -> None:
    """Frames end anywhere, even within a tag, and each part finds its first one."""
    text = games(300).encode()
    file = b""
    for i in range(0, len(text), 9_973):
        frame = zstandard.compress(text[i : i + 9_973])
        file += fresh.SIZE + struct.pack("<I", len(frame)) + frame

    class Local(fresh.Remote):
        def read(self, n: int) -> bytes:
            out = file[self.at : self.at + n]
            self.at += len(out)
            return out

    class Head:
        headers = {"Content-Range": f"bytes 0-0/{len(file)}"}  # noqa: RUF012

        def __enter__(self):
            return self

        def __exit__(self, *_) -> None: ...

    monkeypatch.setattr(fresh, "Remote", Local)
    monkeypatch.setattr(fresh, "get", lambda *_: Head())
    for part in range(1, parts + 1):
        fresh.lichess("2026-11", 1.0, (part, parts), tmp_path, 1)
    found = pl.read_parquet(tmp_path / "*.parquet")
    assert found.filter(color="white")["game_id"].is_unique().all()
    # The first and last of the file have only one end, and those between parts are left out.
    wanted = 200
    assert wanted - 2 * (parts + 1) <= found.height / 2 <= wanted


def test_openings_must_be_legal() -> None:
    assert fresh.legal("e4 e5 Nf3 Nc6")
    assert not fresh.legal("Nab3 d5")  # from another starting position
    assert not fresh.legal("e4 e5 --")
