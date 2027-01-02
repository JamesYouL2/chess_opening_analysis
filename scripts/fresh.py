"""Games that no repertoire was chosen from, to test them on: later months, and masters.

    lichess      rated blitz games of a later month, from the file at database.lichess.org
    broadcasts   over-the-board games between players rated 2200 to 2899, from Lichess broadcasts
    explorer     how masters play and score in the positions of the repertoires (needs `lines`)

The first two write rows like those of `chess_opening_analysis.extract`, for transpositions.py.
"""

import argparse
import json
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from datetime import datetime
from functools import partial
from itertools import batched, islice
from multiprocessing import Pool
from pathlib import Path

import chess
import duckdb
import polars as pl
import zstandard
from huggingface_hub import snapshot_download

from chess_opening_analysis.extract import _PLIES, OPENING_PLIES

MONTHLY = "https://database.lichess.org/standard/lichess_db_standard_rated_{}.pgn.zst"
BROADCASTS = "Lichess/tournament-chess-games"
REVISION = "03e83b60448d1e648f84186c08a2763bac628cdd"  # January 2020 to November 2025
MASTER = 2200
ENGINE = 2900  # above any human; tournaments of engines are broadcast as well
EXPLORER = "https://explorer.lichess.org/masters?"
SHOWN = 0.03  # share of a repertoire's games that reach a position, for the explorer
# A file is a chain of frames, each after a small one that gives its size.
SIZE = b"\x50\x2a\x4d\x18\x04\x00\x00\x00"
FRAME = b"\x28\xb5\x2f\xfd"
GAME = b'\n\n[Event "'
TRIES = 6
SCHEMA = {
    "game_id": pl.String, "player": pl.String, "color": pl.String, "player_elo": pl.Int16,
    "opp_elo": pl.Int16, "score": pl.Float64, "timestamp": pl.Datetime("us"),
    "plies": pl.List(pl.String), "moves": pl.String,
}  # fmt: skip
SCORES = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}
_TOKEN = re.compile(r"\{[^}]*\}|\d+\.+|\$\d+|([^\s{}]+)")
_HEADER = re.compile(r'^\[(\w+) "(.*)"\]$', re.M)


def get(url: str, start: int | None = None, end: int | None = None):
    headers = {"User-Agent": "python-urllib"}
    if start is not None:
        headers["Range"] = f"bytes={start}-{end - 1 if end else ''}"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60)


class Remote:
    """Bytes of a file at a URL, in order. Connects again where it stopped if it breaks."""

    def __init__(self, url: str, at: int, size: int) -> None:
        self.url, self.at, self.size = url, at, size
        self.response = None

    def read(self, n: int) -> bytes:
        n = min(n, self.size - self.at)
        out = bytearray()
        failures = 0
        while len(out) < n:
            try:
                if self.response is None:
                    self.response = get(self.url, self.at, self.size)
                found = self.response.read(n - len(out))
                if not found:
                    raise ConnectionError("closed early")
            except OSError as error:
                self.response = None
                failures += 1
                if failures == TRIES:
                    raise
                print(f"{self.url}: {error}, trying again", flush=True)
                time.sleep(10 * failures)
                continue
            out += found
            self.at += len(found)
        return bytes(out)


def frames(url: str, start: int, end: int, size: int) -> Iterator[bytes]:
    """The compressed frames that begin in a range of bytes of the file."""
    source = Remote(url, start, size)
    window = source.read(1 << 25)
    at = 0
    while (at := window.find(SIZE, at)) >= 0 and window[at + 12 : at + 16] != FRAME:
        at += 1
    if at < 0:
        raise ValueError(f"{url}: no frame after byte {start}")
    begins, rest = start + at, window[at:]
    while begins < end:
        while len(rest) < 12:
            more = source.read(12 - len(rest))
            if not more:
                return
            rest += more
        assert rest[:8] == SIZE, f"{url}: no frame at byte {begins}"
        length = struct.unpack("<I", rest[8:12])[0]
        if len(rest) < 12 + length:
            rest += source.read(12 + length - len(rest))
        yield rest[12 : 12 + length]
        rest = rest[12 + length :]
        begins += 12 + length


def plies(text: str, most: int) -> list[str]:
    """The first moves, by the same rules as in `extract`."""
    tokens = (m[1].rstrip("?!") for m in _TOKEN.finditer(text) if m[1])
    return list(islice((x for x in tokens if x and x not in SCORES and x != "*"), most))


def rows(game: str, most: int = OPENING_PLIES) -> list[tuple]:
    """One row per player of a rated blitz game without bots that lasted 5 moves.

    With `most` above the opening, the moves up to there are kept as text, and `n_plies` counts no
    further.
    """
    if not game.startswith(("Rated Blitz ", "Blitz ")):
        return []
    head, _, body = game.partition("\n\n")
    tags = dict(_HEADER.findall(head))
    if tags["Result"] not in SCORES or "BOT" in (tags.get("WhiteTitle"), tags.get("BlackTitle")):
        return []
    found = plies(body, most)
    line = found[:OPENING_PLIES]
    if len(line) < OPENING_PLIES:
        return []
    score = SCORES[tags["Result"]]
    white, black = int(tags["WhiteElo"]), int(tags["BlackElo"])
    name = tags["Site"].rpartition("/")[2]
    at = datetime.strptime(f"{tags['UTCDate']} {tags['UTCTime']}", "%Y.%m.%d %H:%M:%S")
    last = (" ".join(found), len(found)) if most > OPENING_PLIES else (None,)
    return [
        (name, tags["White"], "white", white, black, score, at, line, *last),
        (name, tags["Black"], "black", black, white, 1 - score, at, line, *last),
    ]


def parse(frame: bytes, most: int = OPENING_PLIES) -> tuple[bytes, list[tuple], bytes]:
    """The rows of the whole games in a frame, and the pieces of games at its two ends."""
    text = zstandard.ZstdDecompressor().decompressobj().decompress(frame)
    first, last = text.find(GAME), text.rfind(GAME)
    if first < 0:
        return text, [], b""
    games = text[first + len(GAME) : last].decode().split(GAME.decode()) if last > first else []
    return text[:first], [row for game in games for row in rows(game, most)], text[last:]


def joined(pieces: bytes, most: int = OPENING_PLIES) -> list[tuple]:
    """The rows of the games in pieces that belong together."""
    return [row for game in pieces.decode().split(GAME.decode())[1:] for row in rows(game, most)]


def lichess(
    month: str,
    share: float,
    part: tuple[int, int],
    out: Path,
    processes: int,
    most: int = OPENING_PLIES,
) -> None:
    """Games of the first `share` of a month's file, or part `i` of `n` of that.

    A game that spans two parts is left out.
    """
    url = MONTHLY.format(month)
    with get(url, 0, 1) as response:
        size = int(response.headers["Content-Range"].rpartition("/")[2])
    index, parts = part
    start, end = (int(size * share * i / parts) for i in (index - 1, index))
    out.mkdir(parents=True, exist_ok=True)
    left = b""
    batch: list[tuple] = []
    files = total = 0

    def write() -> None:
        nonlocal batch, files, total
        name = out / f"{month}-{index}-{files:03}.parquet"
        schema = SCHEMA | ({"n_plies": pl.Int16} if most > OPENING_PLIES else {})
        pl.DataFrame(batch, schema=schema, orient="row").write_parquet(name)
        files, total, batch = files + 1, total + len(batch), []

    with Pool(processes) as pool:
        for group in batched(frames(url, start, end, size), 4 * processes, strict=False):
            for first, found, last in pool.map(partial(parse, most=most), group, 1):
                batch += joined(left + first, most) + found if left else found
                left = last if last else left + first
            if len(batch) > 1_000_000:
                write()
    if batch:
        write()
    print(f"{month}, part {index} of {parts}: {total:,} rows", flush=True)


def legal(line: str) -> bool:
    board = chess.Board()
    try:
        for move in line.split():
            if not board.push_san(move):  # "--", a move left out
                return False
    except ValueError:
        return False
    return True


def broadcasts(raw: Path, out: Path, processes: int) -> None:
    """Standard games between masters. A game that was broadcast twice counts once.

    Some are called standard but start from another position, or have broken moves.
    """
    snapshot_download(
        BROADCASTS,
        repo_type="dataset",
        revision=REVISION,
        local_dir=raw,
        allow_patterns="*.parquet",
    )
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"""CREATE TEMP TABLE games AS
        SELECT * EXCLUDE (movetext), {_PLIES} AS all_plies FROM read_parquet('{raw}/**/*.parquet')
        WHERE Variant = 'Standard' AND movetext LIKE '1. %'
            AND least(WhiteElo, BlackElo) >= {MASTER} AND WhiteElo + BlackElo IS NOT NULL
            AND greatest(WhiteElo, BlackElo) < {ENGINE}
            AND Result IN ('1-0', '0-1', '1/2-1/2')
        QUALIFY row_number() OVER (PARTITION BY White, Black, UTCDate, all_plies
            ORDER BY GameURL) = 1""")
    opening = f"array_to_string(all_plies[1:{OPENING_PLIES}], ' ')"
    lines = [x for (x,) in con.execute(f"SELECT DISTINCT {opening} FROM games").fetchall()]
    with Pool(processes) as pool:
        found = pool.map(legal, lines, 1000)
    wrong = [x for x, good in zip(lines, found, strict=True) if not good]
    con.execute(f"DELETE FROM games WHERE {opening} IN (SELECT unnest(?))", [wrong])
    print(f"{len(wrong):,} of {len(lines):,} openings are not legal moves")
    con.execute(f"""COPY (
        SELECT GameURL AS game_id, color,
            CASE color WHEN 'white' THEN coalesce(WhiteFideId, White)
                ELSE coalesce(BlackFideId, Black) END AS player,
            CASE color WHEN 'white' THEN WhiteElo ELSE BlackElo END::SMALLINT AS player_elo,
            CASE color WHEN 'white' THEN BlackElo ELSE WhiteElo END::SMALLINT AS opp_elo,
            CASE Result WHEN '1/2-1/2' THEN 0.5 WHEN '1-0' THEN (color = 'white')::INT
                ELSE (color = 'black')::INT END::DOUBLE AS score,
            UTCDate::TIMESTAMP AS timestamp, all_plies[1:{OPENING_PLIES}] AS plies,
            NULL::VARCHAR AS moves
        FROM (SELECT *, unnest(['white', 'black']) AS color FROM games
            WHERE len(all_plies) >= {OPENING_PLIES})
        ) TO '{out}/masters.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    print(con.execute(f"SELECT count(*) FROM '{out}/masters.parquet'").fetchall())


def ask(line: str) -> dict:
    """What masters played after a line, whatever the order that led there."""
    board = chess.Board()
    for move in line.split():
        board.push_san(move)
    query = urllib.parse.urlencode({"fen": board.fen(), "moves": 30, "topGames": 0})
    for attempt in range(1, TRIES + 1):
        try:
            with get(EXPLORER + query) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if attempt == TRIES or error.code not in (429, 502, 503):
                raise
            time.sleep(65)  # what Lichess asks for after too many requests
        except OSError:
            if attempt == TRIES:
                raise
            time.sleep(10 * attempt)
    raise AssertionError


def explorer(lines: Path, out: Path) -> None:
    """Every move of the masters in the common positions of the repertoires."""
    found = []
    for color in ("white", "black"):
        table = pl.read_csv(next(lines.rglob(f"lines-{color}.csv")), infer_schema_length=None)
        table = table.filter(pl.col("reached") >= SHOWN, pl.col("move").is_not_null())
        for line in table["after"].fill_null("").unique().sort():
            for move in ask(line)["moves"]:
                record = {"color": color, "after": line, "move": move["san"]}
                found.append(record | {k: move[k] for k in ("white", "draws", "black")})
                found[-1]["rating"] = move["averageRating"]
            time.sleep(1)
    pl.DataFrame(found).write_csv(out / "masters.csv")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["lichess", "broadcasts", "explorer"])
    parser.add_argument("--month", help="e.g. 2026-11")
    parser.add_argument("--share", type=float, default=0.25, help="of the month's file")
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--moves", type=int, default=OPENING_PLIES, help="half-moves to keep")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--raw", type=Path, default=Path("data/raw/broadcasts"))
    parser.add_argument("--lines", type=Path, help="folder with the results of `lines`")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    match args.step:
        case "lichess":
            index, parts = map(int, args.part.split("/"))
            part = index, parts
            lichess(args.month, args.share, part, args.out, args.processes, args.moves)
        case "broadcasts":
            broadcasts(args.raw, args.out, args.processes)
        case "explorer":
            explorer(args.lines, args.out)


if __name__ == "__main__":
    main()
