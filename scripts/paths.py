"""How openings and plans lead to motifs: are they offered more often, or taken more often?

    record     which motifs each side could make and made in moves 11 to 20 of a sample of games,
               and which its moves prepared
    measure    what openings, earlier motifs and the other side have to do with them

The method is in reports/paths.md, and was written before any result was seen.
"""

import argparse
from collections.abc import Callable
from multiprocessing import Pool
from pathlib import Path
from zlib import crc32

import chess
import duckdb
import motifs
import numpy as np
import plans
import polars as pl
from worth import NAMES, gains, possible, threatened

SPAN = motifs.END - motifs.START  # half-moves, and half as many turns for each side
TURNS, LATE = SPAN // 2, (motifs.MIDDLE - motifs.START) // 2
BLOCKS = 20  # of games, to leave out one at a time
AIM = 3  # the other moves are looked at in every third game
STRUCTURES = 200  # most common ones of a side's own pawns told apart
LEAST = 50  # times that a motif is played in half of the games, to compare openings
START, OWN, OTHER, UNKNOWN = 1, 2, 3, 4  # where a chance came from
ORIGINS = {START: "since move 10", OWN: "own move", OTHER: "other side's move"}
BITS = np.array([motifs.BIT[name] for name in NAMES], np.uint32)
PIECES = [chess.piece_name(piece) for piece in chess.PIECE_TYPES]


def prepares(board: chess.Board, move: chess.Move, now: int) -> int | None:
    """The motifs that the side could make next after this move, and could not now.

    None if the move gives check, as the other side then has to answer it.
    """
    if board.gives_check(move):
        return None
    board.push(move)
    found = threatened(board) & ~now
    board.pop()
    return found


def aim(board: chess.Board, move: chess.Move) -> tuple[int, list[float]] | None:
    """What a move prepares, and how often other moves of the same kind of piece do."""
    now = possible(board)
    does = prepares(board, move, now)
    if does is None:
        return None
    piece, takes = board.piece_type_at(move.from_square), board.is_capture(move)
    others = [
        found
        for other in list(board.legal_moves)
        if other != move
        and board.piece_type_at(other.from_square) == piece
        and board.is_capture(other) == takes
        and (found := prepares(board, other, now)) is not None
    ]
    if not others:
        return None
    return does, ((np.array(others)[:, None] & BITS) > 0).mean(axis=0).tolist()


def replay(game: dict) -> dict:
    """What was possible, threatened and played at each half-move of moves 11 to 20."""
    board, moves = chess.Board(), game["moves"].split(" ")[: motifs.END]
    for san in moves[: motifs.START]:
        board.push_san(san)
    chosen = crc32(game["game_id"].encode())
    looks = {2 * (chosen // 7 % TURNS), 2 * (chosen // 77 % TURNS) + 1}
    looks = looks if chosen % AIM == 0 else set()
    row: dict = {
        "game_id": game["game_id"],
        "white_pawns": board.pawns & board.occupied_co[chess.WHITE],
        "black_pawns": chess.flip_vertical(board.pawns & board.occupied_co[chess.BLACK]),
    }
    lists = {x: [] for x in ("could", "threat", "did", "check", "piece")}
    row |= lists | {"does": [None, None], "others": [None, None]}
    for i, san in enumerate(moves[motifs.START :]):
        move = board.parse_san(san)
        could = possible(board)
        lists["could"].append(could)
        lists["threat"].append(threatened(board))
        lists["check"].append(board.is_check())
        lists["piece"].append(board.piece_type_at(move.from_square))
        if i in looks and (found := aim(board, move)):
            row["does"][i % 2], row["others"][i % 2] = found
        lists["did"].append(gains(board, [move])[0])
        board.push(move)
    return row


def sample(games: str, size: int, folder: Path) -> pl.DataFrame:
    """Games of at least 20 moves, each once, with the names of both sides' openings."""
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute(f"SET temp_directory='{folder}'")
    con.execute("CREATE MACRO has(a, b) AS list_contains(a, b)")
    con.execute(f"""COPY (
        WITH picked AS (
            SELECT game_id, any_value(moves) AS moves,
                any_value(IF(color = 'white', player_elo, opp_elo)) AS white_elo,
                any_value(IF(color = 'white', opp_elo, player_elo)) AS black_elo
            FROM read_parquet('{games}')
            WHERE moves IS NOT NULL AND n_plies >= {motifs.END}
                AND abs(player_elo - opp_elo) <= {plans.GAP}
            GROUP BY game_id ORDER BY hash(game_id) LIMIT {size}
        ), sides AS (
            SELECT *, string_split(replace(left(moves, 120), '+', ''), ' ')[:12] AS f,
                unnest([false, true]) AS black
            FROM picked
        ), named AS (
            SELECT * EXCLUDE (f), f[1] AS start,
                CASE WHEN black THEN f[2:12:2] ELSE f[1:12:2] END AS m,
                CASE WHEN black THEN f[1:12:2] ELSE f[2:12:2] END AS o
            FROM sides
        )
        SELECT game_id, any_value(moves) AS moves, any_value(white_elo) AS white_elo,
            any_value(black_elo) AS black_elo,
            any_value(IF(start IN ('e4', 'd4', 'c4', 'Nf3'), start, 'other')) AS first,
            any_value({plans.OPENINGS}) FILTER (NOT black) AS white_named,
            any_value({plans.OPENINGS}) FILTER (black) AS black_named
        FROM named GROUP BY game_id ORDER BY game_id
        ) TO '{folder}/sample.parquet' (FORMAT parquet)""")
    table = pl.read_parquet(folder / "sample.parquet")
    (folder / "sample.parquet").unlink()
    return table


def record(games: str, size: int, out: Path, processes: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    table = sample(games, size, out.parent)
    print(len(table), "games", flush=True)
    schema = {
        "game_id": pl.String, "white_pawns": pl.UInt64, "black_pawns": pl.UInt64,
        **dict.fromkeys(("could", "threat", "did"), pl.List(pl.UInt32)),
        "check": pl.List(pl.Boolean), "piece": pl.List(pl.UInt8),
        "does": pl.List(pl.UInt32), "others": pl.List(pl.List(pl.Float32)),
    }  # fmt: skip
    rows, parts = [], []
    with Pool(processes) as pool:
        work = pool.imap(replay, table.select("game_id", "moves").iter_rows(named=True), 200)
        for i, row in enumerate(work, 1):
            rows.append(row)
            if i % 10_000 == 0 or i == len(table):
                parts.append(pl.DataFrame(rows, schema=schema))
                rows = []
                print(i, flush=True)
    table.drop("moves").join(pl.concat(parts), on="game_id").write_parquet(out)


class Sides:
    """Both sides of all games, each as it sees the game: White's first, then Black's."""

    def __init__(self, table: pl.DataFrame) -> None:
        def wide(column: str) -> np.ndarray:
            return table[column].explode().to_numpy().reshape(len(table), SPAN)

        could, threat, did, check, piece = map(wide, ("could", "threat", "did", "check", "piece"))
        turns = (slice(0, None, 2), slice(1, None, 2))
        both = [np.concatenate([x[:, t] for t in turns]) for x in (could, did, check, piece)]
        self.could, self.did, self.check, self.piece = both
        # After a side's move at one turn, what it could do next: seen while the other is to move.
        # Nothing is known before Black's first turn, as White's move there is not looked back from.
        blank = np.zeros((len(table), 1), threat.dtype)
        self.ready = np.concatenate([threat[:, 1::2], np.hstack([threat[:, 2::2], blank])])
        self.ready_check = np.concatenate(
            [check[:, 1::2], np.hstack([check[:, 2::2], blank.astype(bool)])]
        )
        elo = np.concatenate([table["white_elo"].to_numpy(), table["black_elo"].to_numpy()])
        self.rating = np.digitize(elo, [1400, 1800, 2200])
        self.black = np.repeat([False, True], len(table))
        self.first = np.tile(table["first"].to_numpy(), 2)
        self.named = np.concatenate(
            [table[f"{x}_named"].fill_null("other").to_numpy() for x in ("white", "black")]
        )
        block = (table["game_id"].hash(plans.SEED) % BLOCKS).to_numpy().astype(int)
        self.block = np.tile(block, 2)
        pawns = np.concatenate([table["white_pawns"].to_numpy(), table["black_pawns"].to_numpy()])
        _, number, count = np.unique(pawns, return_inverse=True, return_counts=True)
        place = np.empty(len(count), int)
        place[np.argsort(-count)] = np.arange(len(count))
        self.structure = np.minimum(place[number], STRUCTURES)
        self.does = [table["does"].list.get(i) for i in (0, 1)]
        self.others = [table["others"].list.get(i) for i in (0, 1)]


def origins(sides: Sides, bit: np.uint32) -> tuple[np.ndarray, np.ndarray]:
    """Where the chance for a motif came from at each turn (0 for none), and for how many turns.

    A chance that goes away and comes back is a new one, and so is one after playing the motif.
    """
    could, did, ready = (x & bit > 0 for x in (sides.could, sides.did, sides.ready))
    origin, age = np.zeros(could.shape, np.int8), np.zeros(could.shape, np.int8)
    origin[:, 0] = START * could[:, 0]
    for k in range(1, TURNS):
        lasts = could[:, k] & could[:, k - 1] & ~did[:, k - 1]
        unknown = sides.check[:, k - 1] | sides.ready_check[:, k - 1]
        new = np.where(unknown, UNKNOWN, np.where(ready[:, k - 1], OWN, OTHER))
        origin[:, k] = np.where(lasts, origin[:, k - 1], new * could[:, k])
        age[:, k] = np.where(lasts, age[:, k - 1] + 1, 0)
    return origin, age


def leave_out(found: Callable[[np.ndarray], np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """A result from the blocks of games that are used, and its error from leaving each out."""
    use = np.ones(BLOCKS, bool)
    parts = np.stack([found(use & (np.arange(BLOCKS) != i)) for i in range(BLOCKS)])
    spread = ((parts - parts.mean(axis=0)) ** 2).sum(axis=0)
    return found(use), np.sqrt((BLOCKS - 1) / BLOCKS * spread)


def by_block(block: np.ndarray, *columns: np.ndarray) -> np.ndarray:
    """Sums for each block of games."""
    return np.stack([np.bincount(block, x, BLOCKS) for x in columns], axis=1)


def ratio(sums: np.ndarray, top: int, bottom: int) -> Callable[[np.ndarray], np.ndarray]:
    return lambda use: sums[use, top].sum() / max(sums[use, bottom].sum(), 1e-12)


def came(sides: Sides) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Where the chances for the motifs that were played came from, and what prepared them."""
    rows, steps = [], []
    for name, bit in zip(NAMES, BITS, strict=True):
        origin, age = origins(sides, bit)
        did = sides.did & bit > 0
        block = np.repeat(sides.block[:, None], TURNS, axis=1)
        known = did & (origin != UNKNOWN)
        rating = np.repeat(sides.rating[:, None], TURNS, axis=1)
        row: dict = {"motif": name, "played": int(did.sum())}
        row |= {"played per game and side": float(did.sum() / len(did))}
        row |= {"unknown": float((did & (origin == UNKNOWN)).sum() / max(did.sum(), 1))}
        for what, label in ORIGINS.items():
            sums = by_block(block[known], origin[known] == what, np.ones(known.sum()))
            value, error = leave_out(ratio(sums, 0, 1))
            row |= {label: float(value), f"{label} error": float(error)}
        new = (age == 0) & (origin != 0)
        row["at once"] = float((known & new & (origin != START)).sum() / max(known.sum(), 1))
        for what in (OWN, OTHER):
            some = new & (origin == what)
            sums = by_block(block[some], did[some], np.ones(some.sum()))
            value, error = leave_out(ratio(sums, 0, 1))
            label = f"taken at once after {ORIGINS[what]}"
            row |= {label: float(value), f"{label} error": float(error)}
        for i in range(4):
            here = known & (rating == i) & (origin != START)
            row[f"own move, rating {i}"] = float((origin[here] == OWN).mean()) if here.any() else 0
        rows.append(row)
        side, turn = np.nonzero(did & (origin == OWN))
        before = turn - age[side, turn] - 1  # the move that prepared it
        piece = np.bincount(sides.piece[side, before], minlength=7)[1:]
        plan = ((sides.did[side, before][:, None] & BITS) > 0).mean(axis=0) if len(side) else None
        step: dict = {"motif": name, "prepared": len(side)}
        step |= {p: float(n / max(len(side), 1)) for p, n in zip(PIECES, piece, strict=True)}
        if plan is not None:
            step["a motif itself"] = float((sides.did[side, before] > 0).mean())
            step |= {"most often": NAMES[plan.argmax()], "share": float(plan.max())}
        steps.append(step)
    return pl.DataFrame(rows), pl.DataFrame(steps)


def aims(sides: Sides) -> pl.DataFrame:
    """How often moves prepare a motif, against other moves of the same kind of piece."""
    does, others, block, rating = [], [], [], []
    for i in (0, 1):
        here = (sides.does[i].is_not_null() & sides.others[i].is_not_null()).to_numpy()
        rows = np.flatnonzero(here) + i * len(here)
        does.append(sides.does[i].filter(here).to_numpy()[:, None] & BITS > 0)
        others.append(np.stack(sides.others[i].filter(here).to_list()).reshape(-1, len(BITS)))
        block.append(sides.block[rows])
        rating.append(sides.rating[rows])
    does, others, block, rating = map(np.concatenate, (does, others, block, rating))
    asks = [(name, does[:, j], others[:, j]) for j, name in enumerate(NAMES)]
    asks.insert(0, ("any (number of motifs)", does.sum(axis=1), others.sum(axis=1)))
    rows = []
    for name, x, y in asks:
        sums = by_block(block, x, y)
        value, error = leave_out(ratio(sums, 0, 1))
        row: dict = {"motif": name, "moves": len(x), "prepares": float(x.mean())}
        row |= {"other moves": float(y.mean()), "times": float(value), "times error": float(error)}
        for half, label in enumerate("AB"):
            row[f"times {label}"] = float(ratio(sums, 0, 1)(np.arange(BLOCKS) % 2 == half))
        for i in range(4):
            sums = by_block(block[rating == i], x[rating == i], y[rating == i])
            value, error = leave_out(ratio(sums, 0, 1))
            row |= {f"times, rating {i}": float(value), f"rating {i} error": float(error)}
        rows.append(row)
    return pl.DataFrame(rows)


def counts(sides: Sides, part: slice = slice(None)) -> tuple[np.ndarray, np.ndarray]:
    """For each side and motif the turns at which it was possible, and those it was played at."""
    could, did = (
        np.stack([(x[:, part] & bit > 0).sum(axis=1) for bit in BITS], axis=1).astype(np.float32)
        for x in (sides.could, sides.did)
    )
    return could, did


def grouped(x: np.ndarray, cell: np.ndarray, n: int) -> np.ndarray:
    return np.stack([np.bincount(cell, column, n) for column in x.T], axis=1)


def groups(sides: Sides) -> list[tuple[str, str, np.ndarray]]:
    """The named openings, each with its kind and whose games they are."""
    white, black = ~sides.black, sides.black
    asks = (
        ("White's first move", white, sides.first),
        ("White with 1.d4", white & (sides.first == "d4"), sides.named),
        ("Black against 1.e4", black & (sides.first == "e4"), sides.named),
        ("Black against 1.d4", black & (sides.first == "d4"), sides.named),
    )
    out = []
    for kind, use, names in asks:
        here = np.where(use, names.astype(str), "")
        out += [(kind, str(name), here) for name in np.unique(here) if name]
    return out


def offered(sides: Sides, points: dict[str, tuple[float, float]]) -> dict[str, pl.DataFrame]:
    """Whether openings differ in how often a motif is possible or in how often it is taken."""
    could, did = counts(sides)
    n = len(could) // 2
    worth = np.array([points[name] for name in NAMES])
    spot = sides.block * 4 + sides.rating
    asks, tables = groups(sides), []
    for _, name, here in asks:  # sums by block: possible, played, and what is usual for the kind
        mine, kind = here == name, here != ""
        rows = []
        for x in (could, did, np.roll(did, n, axis=0)):  # the last is what the other side plays
            got = grouped(x[mine], spot[mine], 4 * BLOCKS).reshape(BLOCKS, 4, -1)
            total = grouped(x[kind], spot[kind], 4 * BLOCKS).reshape(BLOCKS, 4, -1)
            rows += [got, total]
        size = [
            np.bincount(spot[w], minlength=4 * BLOCKS).reshape(BLOCKS, 4, 1) for w in (mine, kind)
        ]
        tables.append((rows, size))

    def sums(i: int, use: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        """Turns possible, plays and the other side's plays: what came and what is usual."""
        rows, size = tables[i]
        mine, kind = (x[use].sum(axis=0) for x in size)
        got = np.stack([x[use].sum(axis=(0, 1)) for x in rows[::2]])
        usual = np.stack(
            [(x[use].sum(axis=0) / kind.clip(1) * mine).sum(axis=0) for x in rows[1::2]]
        )
        return got, usual, float(mine.sum())

    half = np.arange(BLOCKS) % 2 == 0
    enough = np.stack(
        [
            np.minimum(sums(i, use)[0][1], sums(i, use)[1][1]) >= LEAST
            for i in range(len(asks))
            for use in (half, ~half)
        ]
    ).reshape(len(asks), 2, -1)
    enough = enough.all(axis=1)

    def logs(use: np.ndarray) -> np.ndarray:
        """Of each opening and motif: how many times as often possible and played, as logarithms."""
        out = []
        for i in range(len(asks)):
            got, usual, _ = sums(i, use)
            out.append(np.log(np.maximum(got[:2], 1e-9) / np.maximum(usual[:2], 1e-9)))
        return np.stack(out)

    def share(use: np.ndarray) -> np.ndarray:
        """How much of the differences in playing comes from what is possible, without noise."""
        a, b = (logs(use & h) for h in (half, ~half))
        x = [v[:, 0][enough] for v in (a, b)]
        y = [v[:, 1][enough] for v in (a, b)]
        cover = np.mean(x[0] * y[1]) + np.mean(x[1] * y[0])
        return np.array(cover / (2 * np.mean(y[0] * y[1])))

    def gain(i: int) -> Callable[[np.ndarray], np.ndarray]:
        def value(use: np.ndarray) -> np.ndarray:
            got, usual, size = sums(i, use)
            more = (got - usual) / size
            mine, theirs = more[1] @ worth[:, 0], more[2] @ worth[:, 0]
            return np.array([mine, -theirs, mine - theirs])

        return value

    everyone = np.ones(BLOCKS, bool)
    times, rows, gains = np.exp(logs(everyone)), [], []
    halves = [np.exp(logs(h)) for h in (half, ~half)]
    for i, (kind, name, _) in enumerate(asks):
        got, usual, size = sums(i, everyone)
        for j, motif in enumerate(NAMES):
            rows.append(
                {"kind": kind, "opening": name, "motif": motif, "sides": int(size)}
                | {"played": float(got[1, j] / size), "times played": float(times[i, 1, j])}
                | {"times possible": float(times[i, 0, j])}
                | {"times taken": float(times[i, 1, j] / times[i, 0, j])}
                | {f"times played {x}": float(halves[h][i, 1, j]) for h, x in enumerate("AB")}
                | {"enough": bool(enough[i, j])}
            )
        value, error = leave_out(gain(i))
        more = (got - usual) / size
        unsure = np.sqrt((((more[1] - more[2]) * worth[:, 1]) ** 2).sum())
        gains.append(
            {"kind": kind, "opening": name, "sides": int(size), "own motifs": float(value[0])}
            | {"other side's motifs": float(value[1]), "points": float(value[2])}
            | {"points error": float(np.hypot(error[2], unsure))}
        )
    value, error = leave_out(share)
    summary = pl.DataFrame(
        {"what": ["openings"], "share from being possible": [float(value)], "error": [float(error)],
         "compared": [int(enough.sum())]}
    )  # fmt: skip
    return {"openings": pl.DataFrame(rows), "openings-points": pl.DataFrame(gains),
            "openings-share": summary}  # fmt: skip


def followed(sides: Sides, pairs: list[tuple[str, str]]) -> dict[str, pl.DataFrame]:
    """Whether a motif that follows another is possible more often, or taken more often."""
    _, early = counts(sides, slice(None, LATE))
    could, did = counts(sides, slice(LATE, None))
    cell = sides.structure * 4 + sides.rating
    n = 4 * (STRUCTURES + 1)
    size = np.bincount(cell, minlength=n)[:, None].clip(1)
    usual = [(grouped(x, cell, n) / size)[cell] for x in (could, did)]
    pairs = [(a, b) for a, b in pairs if a in NAMES and b in NAMES]
    sums = []
    for first, then in pairs:
        some, j = early[:, NAMES.index(first)] > 0, NAMES.index(then)
        columns = (could[some, j], usual[0][some, j], did[some, j], usual[1][some, j])
        sums.append(by_block(sides.block[some], *columns))
    sums = np.stack(sums)  # pairs, blocks, columns

    def logs(use: np.ndarray) -> np.ndarray:
        """As logarithms: times possible and times played, for each pair."""
        total = sums[:, use].sum(axis=1).clip(1e-9)
        return np.log(np.stack([total[:, 0] / total[:, 1], total[:, 2] / total[:, 3]], axis=1))

    def share(use: np.ndarray) -> np.ndarray:
        found = logs(use)
        return np.array(found[:, 0].sum() / found[:, 1].sum())

    value, error = leave_out(logs)
    taken, taken_error = leave_out(lambda use: logs(use)[:, 1] - logs(use)[:, 0])
    rows = [
        {"first": first, "then": then, "played": int(sums[i, :, 2].sum())}
        | {"times played": float(np.exp(value[i, 1])), "times possible": float(np.exp(value[i, 0]))}
        | {"times taken": float(np.exp(taken[i])), "log error": float(taken_error[i])}
        | {"log error, possible": float(error[i, 0])}
        for i, (first, then) in enumerate(pairs)
    ]
    value, error = leave_out(share)
    summary = pl.DataFrame(
        {"what": ["plans"], "share from being possible": [float(value)], "error": [float(error)],
         "compared": [len(pairs)]}
    )  # fmt: skip
    return {"plans": pl.DataFrame(rows), "plans-share": summary}


def measure(recorded: Path, worth: Path, follow: Path, out: Path) -> None:
    table = pl.read_parquet(recorded)
    sides = Sides(table)
    print(len(table), "games", flush=True)
    found = pl.read_csv(worth)
    points = {m: (p, e) for m, p, e in found.select("motif", "points", "points error").rows()}
    pairs = pl.read_csv(follow).filter("holds").select("first", "then").rows()
    came_, steps = came(sides)
    tables = {"origins": came_, "steps": steps, "aims": aims(sides)}
    tables |= offered(sides, points) | followed(sides, pairs)
    share = pl.concat([tables.pop("openings-share"), tables.pop("plans-share")])
    out.mkdir(parents=True, exist_ok=True)
    for name, some in (tables | {"share": share}).items():
        some.write_csv(out / f"{name}.csv", float_precision=4)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["record", "measure"])
    parser.add_argument("--games", default="data/games/month=2025-06/*.parquet")
    parser.add_argument("--size", type=int, default=300_000)
    parser.add_argument("--processes", type=int, default=5)
    parser.add_argument("--recorded", type=Path, default=Path("data/paths/2025-06.parquet"))
    parser.add_argument("--worth", type=Path, default=Path("reports/motif-worth/played.csv"))
    parser.add_argument("--follow", type=Path, default=Path("reports/setups/follow.csv"))
    parser.add_argument("--out", type=Path, default=Path("reports/paths"))
    args = parser.parse_args()
    if args.step == "record":
        record(args.games, args.size, args.recorded, args.processes)
    else:
        measure(args.recorded, args.worth, args.follow, args.out)


if __name__ == "__main__":
    main()
