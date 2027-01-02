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
import numpy as np
import plans
import polars as pl
from scipy.sparse import csr_matrix, hstack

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
MOST = (24, 500)  # most common starts told apart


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


def load(folder: Path, recorded: Path) -> pl.DataFrame:
    """The table of `plans.py define` with the motifs of both sides, for games of 20 moves."""
    boards = [f"{x}{time}" for time in (10, 20) for x in (*plans.VALUE, "white", "black")]
    table = pl.scan_parquet(folder / "table.parquet").select(
        "game_id", "player", "black", "half", "points", "opening2", "named", "first", "level",
        "rating", "exact", "ahead", *boards,
    )  # fmt: skip
    table = table.join(pl.scan_parquet(recorded / "*.parquet"), on="game_id").collect()
    return table.with_columns(ahead20=pl.Series(plans.material(table, 20))).drop("game_id")


def setups(table: pl.DataFrame) -> dict[str, np.ndarray]:
    """What could suggest the motifs: how each game began, as the place among the most common."""
    half = table["half"].to_numpy()
    out = {"first two moves": plans.keys(table, "opening, 2 moves")}
    out["own pawns"] = plans.keys(table, "own pawns")
    out["both sides' pawns"] = plans.keys(table, plans.BOTH)
    places = {}
    for what, key in out.items():
        for most in MOST:
            top = plans.common(key, half, most)
            places[f"{what}, {most}"] = plans.number(key, top)
    return places


def rates(y: np.ndarray, cell: np.ndarray) -> np.ndarray:
    """The average of each column for the games in the same cell."""
    n = np.maximum(np.bincount(cell), 1)
    means = np.stack([np.bincount(cell, column) / n for column in y.T], axis=1)
    return means.astype(np.float32)[cell]


def told(y: np.ndarray, cell: np.ndarray, half: np.ndarray) -> np.ndarray:
    """How much of the variance in half B the averages of half A explain, for each motif."""
    a, b = half == 0, half == 1
    size = int(cell.max()) + 1
    n = np.maximum(np.bincount(cell[a], minlength=size), 1)
    out = []
    for column in y.T:
        mean = np.bincount(cell[a], column[a], minlength=size) / n
        left = ((column[b] - mean[cell[b]]) ** 2).sum()
        out.append(1 - left / ((column[b] - column[a].mean()) ** 2).sum())
    return np.array(out)


def own(rest: np.ndarray, player: np.ndarray) -> np.ndarray:
    """The correlation between two games of one player, in what is left of each motif."""
    _, who = np.unique(player, return_inverse=True)
    n = np.bincount(who).astype(float)
    out = []
    for column in rest.T:
        sums, squares = np.bincount(who, column), np.bincount(who, column**2)
        # Each player counts by their games, not by their pairs, or a few would decide.
        some = n > 1
        pairs = (sums[some] ** 2 - squares[some]) / (n[some] - 1)
        out.append(pairs.sum() / n[some].sum() / column.var())
    return np.array(out)


def flags(masks: np.ndarray) -> np.ndarray:
    """A column for each motif."""
    return (masks[:, None] >> np.arange(len(NAMES)) & 1).astype(np.float32)


def agree(a: np.ndarray, b: np.ndarray, both: np.ndarray, error: np.ndarray) -> np.ndarray:
    return (np.sign(a) == np.sign(b)) & plans.discoveries(both / error)


def proxy(table: pl.DataFrame, parts: dict[str, np.ndarray], motifs: np.ndarray) -> pl.DataFrame:
    """How well results in half B are predicted from half A by openings, pawns and motifs.

    `parts` are numbered groups, as for the openings, and `motifs` has a column for each.
    """
    n, half = len(table), table["half"].to_numpy()
    y = table["points"].to_numpy().astype(float)
    black = table["black"].to_numpy()
    blocks = {"color": csr_matrix(np.stack([np.ones(n), black], axis=1))}
    for name, place in parts.items():
        one = np.ones(n, np.float32)
        blocks[name] = csr_matrix((one, (np.arange(n), place.astype(np.int64) * 2 + black)))
    blocks["motifs"] = csr_matrix(motifs)
    names = [x for x in blocks if x != "color"]
    a, b = np.flatnonzero(half == 0), np.flatnonzero(half == 1)
    people = table["player"].to_numpy()[b] // 2 % 50

    def losses(use: list[str]) -> np.ndarray:
        """Squared errors in half B, for each group of players."""
        x = csr_matrix(hstack([blocks[name] for name in ["color", *use]]))
        fit = x[a]
        inner = (fit.T @ fit).toarray()
        np.fill_diagonal(inner, inner.diagonal() + 100)  # shrinks rare groups
        beta = np.linalg.solve(inner, fit.T @ y[a])
        return np.bincount(people, (y[b] - x[b] @ beta) ** 2, minlength=50)

    total = np.bincount(people, (y[b] - y[a].mean()) ** 2, minlength=50)
    none, every = losses([]), losses(names)
    rows = []

    def add(what: str, kind: str, gain: np.ndarray) -> None:
        share = gain.sum() / total.sum()
        error = np.sqrt(((gain - share * total) ** 2).sum()) / total.sum()
        rows.append({"what": what, "kind": kind, "explained": share, "error": error})

    for name in names:
        add(name, "alone", none - losses([name]))
    add("all", "together", none - every)
    for name in names:
        add(name, "adds to the others", losses([x for x in names if x != name]) - every)
    first, *later = names
    beyond = losses([first]) - every
    add(" and ".join(later), f"adds to the {first}", beyond)
    add("the difference", "", beyond - (losses(later) - every))
    return pl.DataFrame(rows)


def measure(table: pl.DataFrame, out: Path) -> None:
    half, black = table["half"].to_numpy(), table["black"].to_numpy()
    halves = {"A": half == 0, "B": half == 1, "both": np.ones(len(half), bool)}
    masks = {}
    for when in ("early", "late"):
        white, other = (table[f"{x} {when}"].to_numpy() for x in ("white", "black"))
        masks[when] = np.where(black, other, white)
        masks[f"their {when}"] = np.where(black, white, other)
    mine = flags(masks["early"] | masks["late"])
    theirs = flags(masks["their early"] | masks["their late"])
    rows = pl.DataFrame({"motif": NAMES, "how often": mine.mean(axis=0)})
    places = setups(table)
    for what, place in places.items():  # claim 1
        cell = place.astype(np.int64) * 2 + black
        rows = rows.with_columns(pl.Series(what, told(mine, cell, half)))

    pawns = places[f"both sides' pawns, {MOST[1]}"].astype(np.int64)
    level = table["level"].to_numpy().astype(np.int64)
    _, cell = np.unique(pawns * 100 + level * 2 + black, return_inverse=True)
    rest = mine - rates(mine, cell)
    player = table["player"].to_numpy()
    _, same = np.unique(table["exact"].to_numpy(), return_inverse=True)
    _, strict = np.unique(same.astype(np.int64) * 100 + level * 2 + black, return_inverse=True)
    many = np.bincount(strict)[strict] >= 20  # or the average is mostly the game itself
    less = mine[many] - rates(mine[many], strict[many])
    for name, rows_ in halves.items():  # claim 2
        rows = rows.with_columns(
            pl.Series(f"own {name}", own(rest[rows_], player[rows_])),
            pl.Series(
                f"own, same squares {name}", own(less[rows_[many]], player[many][rows_[many]])
            ),
        )

    rating = table["rating"].to_numpy()
    _, alike = np.unique(pawns * 2 + black, return_inverse=True)
    left = mine - rates(mine, alike)
    for i in range(4):  # claim 3, with the same pawns
        rows = rows.with_columns(
            pl.Series(f"rating {i}", mine.mean(axis=0) + left[rating == i].mean(axis=0))
        )
    gaps = {}
    for name, rows_ in halves.items():
        high, low = rows_ & (rating == 3), rows_ & (rating == 0)
        gaps[name] = left[high].mean(axis=0) - left[low].mean(axis=0)
        gaps[f"{name} error"] = np.sqrt(
            spread(left[high], player[high]) + spread(left[low], player[low])
        )
        rows = rows.with_columns(pl.Series(f"better {name}", gaps[name]))
    clear = agree(gaps["A"], gaps["B"], gaps["both"], gaps["both error"])
    rows = rows.with_columns(
        pl.Series("better error", gaps["both error"]), pl.Series("better clear", clear)
    )

    fair = (table["ahead"].to_numpy() == 0) & (table["ahead20"].to_numpy() == 0)
    who = plans.person(table)
    points = table["points"].to_numpy().astype(float)
    setup = places[f"own pawns, {MOST[0]}"]
    faced = plans.keys(table, "own pawns", own=False)
    other = plans.number(faced, plans.common(faced, half, MOST[0]))

    def value(use: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        use = np.flatnonzero(use)

        def x(at: np.ndarray) -> np.ndarray:
            at = use[at]
            held = [plans.dummies(z[at], MOST[0] + 1) for z in (setup, other)]
            return np.hstack([mine[at], theirs[at], *held])

        beta, cov = plans.regress(points[use], x, who[use])
        return beta[: len(NAMES)], np.sqrt(np.diag(cov))[: len(NAMES)]

    worth = {}
    groups = halves | {"below 1800": rating < 2, "1800 and above": rating > 1}
    for name, rows_ in groups.items():  # claim 4
        worth[name], worth[f"{name} error"] = value(rows_ & fair)
    clear = agree(worth["A"], worth["B"], worth["both"], worth["both error"])
    rows = rows.with_columns(
        *(pl.Series(f"worth {name}", column) for name, column in worth.items()),
        pl.Series("worth clear", clear),
    )
    rows.write_csv(out / "motifs.csv", float_precision=5)

    even = pl.Series(fair)
    found = proxy(
        table.filter(even),
        {"opening": places[f"first two moves, {MOST[1]}"][fair], "pawns": pawns[fair]},
        np.hstack([mine[fair], theirs[fair]]),
    )
    found.write_csv(out / "proxy.csv", float_precision=7)
    # A harder test: few groups, which cost the opening less, and only what came early.
    found = proxy(
        table.filter(even),
        {"opening": places[f"first two moves, {MOST[0]}"][fair], "pawns": setup[fair]},
        np.hstack([flags(masks["early"][fair]), flags(masks["their early"][fair])]),
    )
    found.write_csv(out / "proxy-early.csv", float_precision=7)

    early, late = flags(masks["early"]), flags(masks["late"])  # claim 5
    usual = rates(late, cell)
    found = []
    for i, first in enumerate(NAMES):
        for name, rows_ in halves.items():
            did = rows_ & (early[:, i] > 0)
            came, due = late[did].mean(axis=0), usual[did].mean(axis=0)
            found += [
                {"first": first, "then": then, "half": name, "games": int(did.sum())}
                | {"came": float(came[j]), "expected": float(due[j])}
                for j, then in enumerate(NAMES)
            ]
    follow_ = pl.DataFrame(found).with_columns(times=pl.col("came") / pl.col("expected"))
    follow_ = follow_.pivot(
        "half", index=["first", "then"], values=["games", "came", "expected", "times"]
    )
    follow_ = follow_.with_columns(holds=(pl.min_horizontal("times_A", "times_B") >= 1.25)).select(
        "first",
        "then",
        "games_both",
        "came_both",
        "expected_both",
        "times_A",
        "times_B",
        "times_both",
        "holds",
    )
    follow_.sort("times_both", descending=True).write_csv(out / "follow.csv", float_precision=4)

    found = []
    for part, (which, column) in plans.PARTS.items():  # claim 6
        use = table.select(which.fill_null(value=False)).to_series().to_numpy()
        names = table[column].fill_null("other").to_numpy()[use]
        some, base = mine[use], mine[use].mean(axis=0)
        for opening in np.unique(names):
            here = some[names == opening].mean(axis=0)
            found += [
                {"part": part, "opening": opening, "games": int((names == opening).sum())}
                | {"motif": motif, "how often": float(here[j]), "times": float(here[j] / base[j])}
                for j, motif in enumerate(NAMES)
            ]
    pl.DataFrame(found).write_csv(out / "openings-motifs.csv", float_precision=4)


def combine(parts: list[Path], out: Path, names: dict[str, list[str]]) -> None:
    """The average of each table over separate blocks of players, and its standard error.

    `names` are the columns of each table that say what a row is.
    """
    for name, by in names.items():
        tables = [pl.read_csv(part / name, infer_schema_length=None) for part in parts]
        every = pl.concat(tables, how="vertical_relaxed")
        numbers = [x for x in every.columns if every[x].dtype.is_numeric() and x not in by]
        found = every.group_by(by, maintain_order=True).agg(
            *(pl.col(x).mean() for x in numbers),
            *((pl.col(x).std() / pl.len() ** 0.5).alias(f"{x} spread") for x in numbers),
            blocks=pl.len(),
        )
        found.write_csv(out / name, float_precision=5)


COMBINED = {
    "motifs.csv": ["motif"],
    "follow.csv": ["first", "then"],
    "proxy.csv": ["what", "kind"],
    "proxy-early.csv": ["what", "kind"],
    "openings-motifs.csv": ["part", "opening", "motif"],
    "own-pawns/claims.csv": ["claim", "what", "half"],
    "own-pawns/named.csv": ["part", "opening"],
    "own-pawns/experience.csv": ["half", "a doubling of"],
    "own-pawns/experience-same-setup.csv": ["half", "a doubling of"],
}


def spread(rest: np.ndarray, player: np.ndarray) -> np.ndarray:
    """The variance of the averages, as several games of one player are not independent."""
    _, who = np.unique(player, return_inverse=True)
    less = rest - rest.mean(axis=0)
    return np.array([(np.bincount(who, x) ** 2).sum() for x in less.T]) / len(rest) ** 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["record", "measure", "combine"])
    parser.add_argument("--games", default="data/games/month=2025-06/*.parquet")
    parser.add_argument("--motifs", type=Path, default=Path("data/motifs"))
    parser.add_argument("--processes", type=int, default=5)
    parser.add_argument("--files", type=int)
    parser.add_argument("--folder", type=Path, default=Path("data/setups"))
    parser.add_argument("--parts", type=Path, help="folder with a folder for each block")
    parser.add_argument("--out", type=Path, default=Path("reports/setups"))
    args = parser.parse_args()
    if args.step == "record":
        record(args.games, args.motifs, args.processes, args.files)
    elif args.step == "combine":
        (args.out / "own-pawns").mkdir(parents=True, exist_ok=True)
        combine(sorted(x for x in args.parts.iterdir() if x.is_dir()), args.out, COMBINED)
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        measure(load(args.folder, args.motifs), args.out)


if __name__ == "__main__":
    main()
