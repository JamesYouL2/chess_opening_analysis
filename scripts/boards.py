"""Where the pieces stand after moves 10, 15 and 20, for every game with full move lists.

One row per game: for each of those moves, the squares of each kind of piece and of each side as
64-bit sets, with a1 as the lowest bit. They are empty if the game was over. `setups.py` tells from
them which setup each side chose, which pawn structure came of it, and what was done next.
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import polars as pl

TIMES = (10, 15, 20)  # moves of each side
PARTS = ("pawns", "knights", "bishops", "rooks", "queens", "kings", "white", "black")
CHUNK = 50_000
COLUMNS = [f"{part}{time}" for time in TIMES for part in PARTS]


def squares(board: chess.Board) -> list[int]:
    kinds = [board.pawns, board.knights, board.bishops, board.rooks, board.queens, board.kings]
    return [*kinds, board.occupied_co[chess.WHITE], board.occupied_co[chess.BLACK]]


def follow(games: list[str]) -> list[list[int | None]]:
    """The boards of games in the order of their moves, so that shared starts are played once."""
    board, played = chess.Board(), []
    found: dict[int, list[int]] = {}
    out = []
    for game in games:
        moves = game.split(" ")[: 2 * TIMES[-1]]
        same = 0
        while same < min(len(played), len(moves)) and played[same] == moves[same]:
            same += 1
        for _ in range(len(played) - same):
            board.pop()
        for ply, move in enumerate(moves[same:], same + 1):
            board.push_san(move)
            if ply in [2 * time for time in TIMES]:
                found[ply] = squares(board)
        played = moves
        row: list[int | None] = []
        for time in TIMES:
            row += found[2 * time] if len(moves) >= 2 * time else [None] * len(PARTS)
        out.append(row)
    return out


def convert(out: Path, path: Path) -> int:
    to = out / path.name
    if to.exists():
        return 0
    table = (
        pl.scan_parquet(path)
        .filter(pl.col("moves").is_not_null(), pl.col("n_plies") >= 2 * TIMES[0])
        .select("game_id", "moves")
        .unique("game_id")
        .sort("moves")
        .collect()
    )
    parts = []
    for part in table.iter_slices(CHUNK):
        rows = follow(part["moves"].to_list())
        schema = dict.fromkeys(COLUMNS, pl.UInt64)
        boards = pl.DataFrame(rows, schema=schema, orient="row")
        parts.append(pl.concat([part.select("game_id"), boards], how="horizontal"))
    pl.concat(parts).write_parquet(to, compression="zstd")
    return len(table)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", default="data/games/month=2025-06/*.parquet")
    parser.add_argument("--out", type=Path, default=Path("data/boards"))
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--files", type=int)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    files = sorted(Path().glob(args.games))[: args.files]
    with Pool(args.processes, maxtasksperchild=4) as pool:
        for i, n in enumerate(pool.imap_unordered(partial(convert, args.out), files), 1):
            print(f"{i} of {len(files)}: {n} games", flush=True)


if __name__ == "__main__":
    main()
