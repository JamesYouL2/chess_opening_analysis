"""Which strategic motifs each side plays in moves 11 to 20, for every game with full move lists.

`record` writes one row per game: for each side a set of motifs as bits, for moves 11 to 15 and for
16 to 20. `measure` tells what suggests them, who plays them and what they are worth. The method is
in reports/setups.md, and was written before any motif was counted.
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import polars as pl

START, MIDDLE, END = 20, 30, 40  # half-moves
NAMES = [
    "central break", "queenside break", "kingside break", "minority attack",
    "queenside expansion", "pawn storm", "advance in front of the king", "passed pawn",
    "knight outpost", "knight rerouted", "rook to an open file", "rook to a half-open file",
    "rook to the 7th", "rook lift", "heavy pieces doubled", "fianchetto", "battery at the king",
    "three pieces at the king", "castling", "queens traded", "bishop for knight",
    "knight for bishop", "pawns doubled",
]  # fmt: skip
BIT = {name: 1 << i for i, name in enumerate(NAMES)}
COLUMNS = ["white early", "white late", "black early", "black late"]
WINGS = (chess.BB_FILES[0] | chess.BB_FILES[1] | chess.BB_FILES[2],
         chess.BB_FILES[5] | chess.BB_FILES[6] | chess.BB_FILES[7])  # fmt: skip
CENTER = chess.BB_FILES[3] | chess.BB_FILES[4]
NEAR = [
    sum(chess.BB_FILES[x] for x in (f - 1, f + 1) if 0 <= x < 8) for f in range(8)
]  # the files next to each
CHUNK = 20_000


def ahead(square: int, white: bool) -> int:
    """All ranks beyond a square, as its side sees it."""
    rank = square >> 3
    return (chess.BB_ALL << 8 * (rank + 1)) & chess.BB_ALL if white else (1 << 8 * rank) - 1


def passed(own: int, other: int, white: bool) -> int:
    """How many of the pawns have no pawn of the other side before them or next to that way."""
    return sum(
        not other & ahead(square, white) & (NEAR[square & 7] | chess.BB_FILES[square & 7])
        for square in chess.scan_forward(own)
    )


def wing(square: int) -> int | None:
    """The queenside is 0, the kingside 1."""
    file = square & 7
    return 0 if file < 3 else 1 if file > 4 else None


def attackers(board: chess.Board, white: bool) -> int:
    """How many pieces attack the king or a square next to it."""
    king = board.king(not white)
    assert king is not None
    ring = chess.BB_KING_ATTACKS[king] | chess.BB_SQUARES[king]
    pieces = board.occupied_co[white] & ~board.pawns & ~board.kings
    return sum(bool(board.attacks_mask(x) & ring) for x in chess.scan_forward(pieces))


def by_pawn(board: chess.Board, move: chess.Move, white: bool) -> int:
    """The motifs of a pawn that moved without taking."""
    found = 0
    to, own = move.to_square, board.pawns & board.occupied_co[white]
    other = board.pawns & board.occupied_co[not white]
    hits = chess.BB_PAWN_ATTACKS[white][to] & other
    file, side = to & 7, wing(to)
    if 2 <= file <= 5 and hits & CENTER:
        found |= BIT["central break"]
    if side is not None and hits & WINGS[side]:
        found |= BIT["kingside break" if side else "queenside break"]
    rank = to >> 3 if white else 7 - (to >> 3)
    if side is None or rank < 3:
        return found
    king, theirs = board.king(white), board.king(not white)
    assert king is not None and theirs is not None
    if wing(theirs) == side and wing(king) != side:
        return found | BIT["pawn storm"]
    if wing(king) == side:
        return found | BIT["advance in front of the king"]
    if side == 0 and file < 2:
        fewer = (own & WINGS[0]).bit_count() < (other & WINGS[0]).bit_count()
        found |= BIT["minority attack" if fewer and file == 1 else "queenside expansion"]
    return found


def by_piece(board: chess.Board, move: chess.Move, piece: int, white: bool) -> int:
    """The motifs of a piece that moved, from where it stands now."""
    found, to = 0, move.to_square
    mine = board.occupied_co[white]
    own, other = board.pawns & mine, board.pawns & board.occupied_co[not white]
    file, rank = to & 7, to >> 3 if white else 7 - (to >> 3)
    before = move.from_square
    if piece == chess.KNIGHT:
        held = chess.BB_PAWN_ATTACKS[not white][to] & own
        if 3 <= rank <= 5 and held and not other & NEAR[file] & ahead(to, white):
            found |= BIT["knight outpost"]
    home = (chess.B2, chess.G2) if white else (chess.B7, chess.G7)
    if piece == chess.BISHOP and to in home:
        step = 8 if white else -8
        if own & (chess.BB_SQUARES[to + step] | chess.BB_SQUARES[to + 2 * step]):
            found |= BIT["fianchetto"]
    if piece == chess.ROOK:
        line, old = chess.BB_FILES[file], chess.BB_FILES[before & 7]
        if not line & own and file != before & 7:
            if line & other:
                found |= BIT["rook to a half-open file"]
            elif old & board.pawns:
                found |= BIT["rook to an open file"]
        started = before >> 3 if white else 7 - (before >> 3)
        if rank == 6 and started < 6:
            found |= BIT["rook to the 7th"]
        if 2 <= rank <= 3 and started < 2:
            found |= BIT["rook lift"]
    if piece in (chess.ROOK, chess.QUEEN):
        line = chess.BB_FILES[file]
        if not line & own and line & mine & (board.rooks | board.queens) & ~chess.BB_SQUARES[to]:
            found |= BIT["heavy pieces doubled"]
    if piece in (chess.BISHOP, chess.QUEEN):
        king = board.king(not white)
        assert king is not None
        ring = chess.BB_KING_ATTACKS[king] | chess.BB_SQUARES[king]
        partner = mine & (board.queens if piece == chess.BISHOP else board.bishops)
        for square in chess.scan_forward(partner & board.attacks_mask(to)):
            line = chess.ray(to, square)
            if line & (chess.BB_RANKS[to >> 3] | chess.BB_FILES[file]) == line:
                continue  # not a diagonal
            reach = board.attacks_mask(to) | board.attacks_mask(square)
            if line & ring & reach:
                found |= BIT["battery at the king"]
    return found


def motifs(board: chess.Board, moves: list[str]) -> tuple[int, int, int, int]:
    """The motifs of both sides, from the board after move 10. Changes the board."""
    out = [0, 0, 0, 0]
    knights: dict[tuple[bool, int], int] = {}  # quiet moves of each knight, by where it stands
    taken = None  # by whom, with what, which piece and where, one half-move ago
    close = {white: attackers(board, white) >= 3 for white in (True, False)}
    for ply, san in enumerate(moves, START):
        move = board.parse_san(san)
        white, to = board.turn, move.to_square
        piece = board.piece_type_at(move.from_square)
        assert piece is not None
        target = board.piece_type_at(to)
        takes = board.is_capture(move)
        castles = board.is_castling(move)
        own = board.pawns & board.occupied_co[white]
        other = board.pawns & board.occupied_co[not white]
        free = passed(own, other, white) if takes or piece == chess.PAWN else None
        board.push(move)
        found = BIT["castling"] if castles else 0
        if piece == chess.PAWN:
            if not takes:
                found |= by_pawn(board, move, white)
        elif not castles:
            found |= by_piece(board, move, piece, white)
        if free is not None:
            own = board.pawns & board.occupied_co[white]
            other = board.pawns & board.occupied_co[not white]
            if passed(own, other, white) > free:
                found |= BIT["passed pawn"]
        now = attackers(board, white) >= 3
        if now and not close[white] and piece not in (chess.PAWN, chess.KING):
            found |= BIT["three pieces at the king"]
        close[white] = now
        if piece == chess.KNIGHT:
            times = knights.pop((white, move.from_square), 0)
            times = 0 if takes else times + 1
            knights[white, to] = times
            if times == 2:
                found |= BIT["knight rerouted"]
        where = (0 if white else 2) + (ply >= MIDDLE)
        out[where] |= found
        if takes and taken is not None and taken[2] == to:  # taken back
            by, with_, _, what, at = taken
            trade = 0
            if (what, with_) == (chess.QUEEN, chess.QUEEN):
                trade = BIT["queens traded"]
            elif (with_, what) == (chess.BISHOP, chess.KNIGHT):
                trade = BIT["bishop for knight"]
            elif (with_, what) == (chess.KNIGHT, chess.BISHOP):
                trade = BIT["knight for bishop"]
            line = board.pawns & board.occupied_co[white] & chess.BB_FILES[to & 7]
            if piece == chess.PAWN and line.bit_count() > 1:
                trade |= BIT["pawns doubled"]
            out[at] |= trade  # of the side that took first
            assert by != white
        taken = (white, piece, to, target, where) if takes else None
    return out[0], out[1], out[2], out[3]


def follow(games: list[str]) -> list[tuple[int, int, int, int]]:
    """The motifs of games in the order of their moves, so that shared starts are played once."""
    board, played, out = chess.Board(), [], []
    for game in games:
        moves = game.split(" ")[:END]
        start = moves[:START]
        same = 0
        while same < min(len(played), START) and played[same] == start[same]:
            same += 1
        for _ in range(len(played) - same):
            board.pop()
        for move in start[same:]:
            board.push_san(move)
        played = start
        out.append(motifs(board.copy(stack=False), moves[START:]))
    return out


def convert(out: Path, path: Path) -> int:
    to = out / path.name
    if to.exists():
        return 0
    table = (
        pl.scan_parquet(path)
        .filter(pl.col("moves").is_not_null(), pl.col("n_plies") >= END)
        .select("game_id", "moves")
        .unique("game_id")
        .sort("moves")
        .collect()
    )
    parts = []
    for part in table.iter_slices(CHUNK):
        rows = follow(part["moves"].to_list())
        found = pl.DataFrame(rows, schema=dict.fromkeys(COLUMNS, pl.UInt32), orient="row")
        parts.append(pl.concat([part.select("game_id"), found], how="horizontal"))
    pl.concat(parts).write_parquet(to, compression="zstd")
    return len(table)


def record(games: str, out: Path, processes: int, files: int | None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    folder, pattern = games.rsplit("/", 1)
    paths = sorted(Path(folder).glob(pattern))[:files]
    with Pool(processes, maxtasksperchild=4) as pool:
        for i, n in enumerate(pool.imap(partial(convert, out), paths), 1):
            print(f"{i} of {len(paths)}: {n} games", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["record"])
    parser.add_argument("--games", default="data/games/month=2025-06/*.parquet")
    parser.add_argument("--motifs", type=Path, default=Path("data/motifs"))
    parser.add_argument("--processes", type=int, default=5)
    parser.add_argument("--files", type=int)
    args = parser.parse_args()
    record(args.games, args.motifs, args.processes, args.files)


if __name__ == "__main__":
    main()
