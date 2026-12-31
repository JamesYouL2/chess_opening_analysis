"""Which repertoire steers best into good positions, once transpositions are merged?

    collect      counts every order of moves to move 5, into data/transpositions
    evaluate     has Stockfish score the common positions
    tree         best repertoires to move 5, chosen on half of the players and scored on the others
    families     where 1.d4, 1.c4 and 1.Nf3 move orders lead by move 5, and how White scores there
    depth        how many games are still in a known position after moves 5, 8 and 10
    sidesteps    ways to avoid the Nimzo-Indian and the Benoni, with Stockfish's opinion
    gambits      how well-known gambits score for the side that offers them

Uses the local sample (every game of 5% of players, June to September 2025). A position counts as
the same whatever the order of the moves. Results are points per 100 games beyond what the rating
gap and the color predict.
"""

import argparse
from collections import defaultdict
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import duckdb
import numpy as np
import polars as pl

GAMES = "data/games/*/*.parquet"
DEPTH = 10  # half-moves
LEAST = 50  # games of a move order, to be followed
CHOICE = 300  # games of a position in one half of the players, to be chosen
PRIOR = 1000  # games that the average of the position before counts for
BLOCKS = 20  # of players; even ones are one half, odd ones the other
SPREAD = 48  # points, of the result of one game
START = chess.Board().epd()
NEW = 10  # first games of a player after the same three moves of each side
SOUND = 0.5  # pawns that a sound repertoire may be worse than the starting position
FIRST = ["e4", "d4", "c4", "Nf3"]
# Black's replies to 1.e4 and 1.d4 that are played in at least 1% of games, each with its own
# repertoire. The empty start leaves White's first move free.
REPLIES = {
    "e4": ["e5", "c5", "d5", "e6", "c6", "d6", "g6", "b6", "Nf6", "Nc6"],
    "d4": ["d5", "Nf6", "e6", "e5", "g6", "d6", "c6", "c5", "f5", "b6"],
}
STARTS: dict[str, list[tuple[str, ...]]] = {
    "white": [(), *((move,) for move in FIRST)],
    "black": [
        *((move,) for move in FIRST),
        *((move, reply) for move, replies in REPLIES.items() for reply in replies),
    ],
}
HALVES = [np.arange(0, BLOCKS, 2), np.arange(1, BLOCKS, 2)]


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'; SET threads = 4; SET preserve_insertion_order = false")
    con.execute(f"""CREATE TEMP TABLE played AS SELECT color, plies, block, nth <= {NEW} AS new,
            100 * (score - avg(score) OVER (PARTITION BY color, gap, level)) AS points
        FROM (SELECT game_id, color, plies, score, (hash(player) % {BLOCKS})::INT AS block,
                round((player_elo - opp_elo) / 20) AS gap, player_elo // 200 AS level,
                row_number() OVER (PARTITION BY player, color, plies[1:6]
                    ORDER BY timestamp, game_id) AS nth
            FROM read_parquet('{GAMES}') WHERE abs(player_elo - opp_elo) <= 400)""")
    return con


def epd(line: str) -> str:
    board = chess.Board()
    for move in line.split():
        board.push_san(move)
    return board.epd()


Lines = dict[str, tuple[np.ndarray, np.ndarray]]


def collect(folder: Path) -> None:
    """Games and points of every order of moves with enough games, for each block of players."""
    folder.mkdir(parents=True, exist_ok=True)
    con = connect()
    for color in ("white", "black"):
        parts = [
            con.execute(f"""SELECT line, block, n, s, n_new, s_new FROM (
                SELECT array_to_string(plies[1:{ply}], ' ') AS line, block, count(*) AS n,
                    sum(points) AS s, count(*) FILTER (new) AS n_new,
                    coalesce(sum(points) FILTER (new), 0) AS s_new,
                    sum(count(*)) OVER (PARTITION BY line) AS total
                FROM played WHERE color = '{color}' AND len(plies) >= {ply} GROUP BY 1, 2)
                WHERE total >= {LEAST}""").fetchnumpy()
            for ply in range(DEPTH + 1)
        ]
        table = pl.concat([pl.DataFrame({k: np.asarray(v) for k, v in x.items()}) for x in parts])
        table.write_parquet(folder / f"{color}.parquet")


def read(folder: Path, color: str, new: bool = False) -> Lines:
    """All games, or only those of players who are new to a line."""
    lines: Lines = {}
    columns = ["line", "block", *(["n_new", "s_new"] if new else ["n", "s"])]
    table = pl.read_parquet(folder / f"{color}.parquet", columns=columns).select(columns)
    for line, block, n, s in table.iter_rows():
        counts, sums = lines.setdefault(line, (np.zeros(BLOCKS), np.zeros(BLOCKS)))
        counts[block], sums[block] = n, s
    # Lines whose start was too rare cannot be followed.
    return {line: v for line, v in lines.items() if line.rpartition(" ")[0] in lines}


def scramble(lines: Lines, rng: np.random.Generator) -> Lines:
    """The same games with random results: what chance alone would give."""
    own = {line: counts.copy() for line, (counts, _) in lines.items()}
    for line, (counts, _) in lines.items():
        if line:
            own[line.rpartition(" ")[0]] -= counts
    sums = {line: rng.normal(0, SPREAD * np.sqrt(np.maximum(n, 0))) for line, n in own.items()}
    for line in sorted(lines, key=lambda x: -len(x.split())):
        if line:
            sums[line.rpartition(" ")[0]] += sums[line]
    return {line: (counts, sums[line]) for line, (counts, _) in lines.items()}


class Tree:
    """Positions by half-move, with games and points of each block of players."""

    def __init__(self, lines: Lines, names: dict[str, str], color: str) -> None:
        self.own = 0 if color == "white" else 1
        self.pawns: dict[str, float] = {}  # for the player; given to make a repertoire sound

        def empty() -> dict:
            return defaultdict(lambda: np.zeros(BLOCKS))

        self.count, self.points = ([empty() for _ in range(DEPTH + 1)] for _ in range(2))
        self.moves: dict[tuple[int, str], dict[str, str]] = defaultdict(dict)
        self.played, self.scored = empty(), empty()
        self.orders: list[tuple[int, str, int, float]] = []
        for line, (counts, sums) in lines.items():
            ply, name = len(line.split()), names[line]
            self.count[ply][name] += counts
            self.points[ply][name] += sums
            if line:
                before, _, move = line.rpartition(" ")
                parent = names[before]
                self.moves[ply - 1, parent][move] = name
                self.played[ply - 1, parent, move] += counts
                self.scored[ply - 1, parent, move] += sums
                self.orders.append(
                    (ply, name, int(counts.sum()), sums.sum() / max(counts.sum(), 1))
                )

    def mean(self, ply: int, name: str, use: np.ndarray, before: float, prior: float) -> float:
        n, s = self.count[ply][name][use].sum(), self.points[ply][name][use].sum()
        return (s + prior * before) / (n + prior) if n + prior else before

    def sound(self, name: str) -> bool:
        return not self.pawns or self.pawns.get(name, -99) >= self.pawns[START] - SOUND

    def allows(self, start: tuple[str, ...]) -> bool:
        """Whether a start keeps the rule of a sound repertoire with the player's own moves."""
        name, fine = START, True
        for ply, move in enumerate(start):
            name = self.moves[ply, name][move]
            fine &= ply % 2 != self.own or self.sound(name)
        return fine

    def solve(self, use: np.ndarray, start: tuple[str, ...]) -> dict[tuple[int, str], str]:
        """The best move in each position where it is one's turn, by the players in `use`."""
        policy: dict[tuple[int, str], str] = {}
        self._value(0, START, use, 0.0, PRIOR, policy, None, start, {})
        return policy

    def score(
        self, use: np.ndarray, policy: dict[tuple[int, str], str], start: tuple[str, ...]
    ) -> float:
        """What a repertoire scores with the players in `use`, and how they were answered."""
        return self._value(0, START, use, 0.0, 0, None, policy, start, {})

    def _value(self, ply, name, use, before, prior, learn, follow, start, done) -> float:
        if (ply, name) in done:
            return done[ply, name]
        mean = self.mean(ply, name, use, before, prior)
        moves = self.moves.get((ply, name), {})
        rest = self.count[ply][name][use].sum()
        value = mean
        if ply < len(start):
            # The first moves are given: the repertoire's own, or what Black faces.
            child = moves[start[ply]]
            value = self._value(ply + 1, child, use, mean, prior, learn, follow, start, done)
        elif ply % 2 == self.own:
            if learn is not None:
                options = {
                    move: self._value(ply + 1, child, use, mean, prior, learn, None, start, done)
                    for move, child in moves.items()
                    if self.count[ply + 1][child][use].sum() >= CHOICE and self.sound(child)
                }
                if options:
                    learn[ply, name] = max(options, key=lambda m: options[m])
                    value = max(options.values())
            elif (ply, name) in follow:
                child = moves[follow[ply, name]]
                value = self._value(ply + 1, child, use, mean, prior, None, follow, start, done)
        elif moves and rest:
            # Opponents play as they do. Rare moves count with their average result.
            total, points = 0.0, self.points[ply][name][use].sum()
            for move, child in moves.items():
                n = self.played[ply, name, move][use].sum()
                points -= self.scored[ply, name, move][use].sum()
                rest -= n
                total += n * self._value(
                    ply + 1, child, use, mean, prior, learn, follow, start, done
                )
            left = (points + prior * mean) / (rest + prior) if rest + prior else mean
            value = (total + rest * left) / self.count[ply][name][use].sum()
        done[ply, name] = value
        return value


def reached(t: Tree, policy: dict, start: tuple[str, ...], pawns: dict[str, float]) -> float:
    """Stockfish's score for the player after move 5, or where the common positions end."""
    everyone, done = np.arange(BLOCKS), {}

    def value(ply: int, name: str, before: float) -> float:
        if (ply, name) in done:
            return done[ply, name]
        here = pawns.get(name, before)
        moves = t.moves.get((ply, name), {})
        out = here
        if ply < len(start):
            out = value(ply + 1, moves[start[ply]], here)
        elif ply % 2 == t.own:
            if (ply, name) in policy:
                out = value(ply + 1, moves[policy[ply, name]], here)
        elif moves:
            part = {m: t.played[ply, name, m][everyone].sum() for m in moves}
            total = t.count[ply][name].sum()
            out = sum(n * value(ply + 1, moves[m], here) for m, n in part.items()) / total
            out += (1 - sum(part.values()) / total) * here
        done[ply, name] = out
        return out

    return value(0, START, 0.0)


def score_positions(path: str, positions: list[str]) -> list[tuple[str, float]]:
    out = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for name in positions:
            info = engine.analyse(chess.Board(f"{name} 0 1"), chess.engine.Limit(nodes=150_000))
            out.append((name, info["score"].white().score(mate_score=3000) / 100))  # pyright: ignore[reportOptionalOperand, reportTypedDictNotRequiredAccess]
    return out


def evaluate(folder: Path, path: str, processes: int) -> None:
    """Positions common enough to be chosen in a half of the players."""
    wanted = {START}
    for color in ("white", "black"):
        lines = read(folder, color)
        t = Tree(lines, {line: epd(line) for line in lines}, color)
        for level in t.count:
            for name, n in level.items():
                if max(n[::2].sum(), n[1::2].sum()) >= CHOICE:
                    wanted.add(name)
    todo = sorted(wanted)
    print(f"{len(todo)} positions", flush=True)
    work = partial(score_positions, path)
    with Pool(processes) as pool:
        parts = pool.map(work, [todo[i : i + 50] for i in range(0, len(todo), 50)], 1)
    table = pl.DataFrame([x for y in parts for x in y], schema=["epd", "pawns"], orient="row")
    table.write_parquet(folder / "pawns.parquet")


def compare(t: Tree, color: str, new: Tree) -> dict[str, tuple[float, float, float]]:
    """Each start's repertoire, in the half of players that it was not chosen on.

    With all games, with those of players new to a line, and what the start usually scores.
    """
    found = {}
    for start in filter(t.allows, STARTS[color]):
        name = START
        for ply, move in enumerate(start):
            name = t.moves[ply, name][move]
        best, fresh, usual = [], [], []
        for learn, test in (HALVES, HALVES[::-1]):
            policy = t.solve(learn, start)
            best.append(t.score(test, policy, start))
            fresh.append(new.score(test, policy, start))
            usual.append(t.mean(len(start), name, test, 0, 0))
        found[" ".join(start)] = tuple(float(np.mean(x)) for x in (best, fresh, usual))
    return found


KINDS = ("best", "sound", "by order")


class Case:
    """One color's games, and how to turn them into the three kinds of repertoire."""

    def __init__(self, folder: Path, color: str) -> None:
        self.color = color
        self.lines, self.fresh = read(folder, color), read(folder, color, new=True)
        merged = {line: epd(line) for line in self.lines}
        apart = {line: line or START for line in self.lines}
        self.names = {"best": merged, "sound": merged, "by order": apart}
        scores = dict(pl.read_parquet(folder / "pawns.parquet").iter_rows())
        self.pawns = {k: v if color == "white" else -v for k, v in scores.items()}

    def build(self, lines: Lines, kind: str) -> Tree:
        t = Tree(lines, self.names[kind], self.color)
        t.pawns = self.pawns if kind == "sound" else {}
        return t

    def results(self, lines: Lines, fresh: Lines) -> dict[str, dict]:
        return {
            kind: compare(self.build(lines, kind), self.color, self.build(fresh, kind))
            for kind in KINDS
        }

    def chance(self, seed: np.random.SeedSequence) -> dict[str, dict]:
        """The same with random results."""
        rng = np.random.default_rng(seed)
        return self.results(scramble(self.lines, rng), scramble(self.fresh, rng))


def tree(folder: Path, out: Path, draws: int, processes: int) -> None:
    """`error` is the spread of the same calculation over random results, whose mean is `chance`."""
    rows, moves, orders, book = [], [], [], []
    for color, seed in zip(("white", "black"), np.random.SeedSequence(1).spawn(2), strict=True):
        case = Case(folder, color)
        with Pool(processes, maxtasksperchild=5) as pool:
            null = pool.map(case.chance, seed.spawn(draws), 1)
        for kind, found in case.results(case.lines, case.fresh).items():
            t = case.build(case.lines, kind)
            for start, (best, new, usual) in found.items():
                chance = np.array([x[kind][start] for x in null])
                first = tuple(start.split())
                policy = t.solve(np.arange(BLOCKS), first)
                by_position = kind != "by order"
                pawns = reached(t, policy, first, case.pawns) if by_position else None
                rows.append(
                    {"color": color, "kind": kind, "start": start or "free choice"}
                    | {
                        "repertoire": best,
                        "error": chance[:, 0].std(),
                        "chance": chance[:, 0].mean(),
                    }
                    | {"new_players": new, "new_error": chance[:, 1].std()}
                    | {"usual_play": usual, "usual_error": chance[:, 2].std(), "pawns": pawns}
                )
                if by_position and start:
                    halves = [t.solve(half, first) for half in HALVES]
                    moves += [
                        {"color": color, "kind": kind, "start": start} | x
                        for x in choices(t, policy, halves, first, case.pawns)
                    ]
            book.append({"color": color, "kind": kind} | coverage(t))
            if kind == "best":
                orders.append({"color": color} | order_effect(t))
    pl.DataFrame(rows).write_csv(out / "repertoires.csv", float_precision=3)
    pl.DataFrame(moves, infer_schema_length=None).write_csv(out / "lines.csv", float_precision=4)
    pl.DataFrame(orders).write_csv(out / "orders.csv", float_precision=4)
    pl.DataFrame(book).write_csv(out / "book.csv", float_precision=4)


def coverage(t: Tree) -> dict[str, float]:
    """Share of games after move 5 in a position with so many games in this sample."""
    games = t.count[0][START].sum()
    sizes = np.array([n.sum() for n in t.count[DEPTH].values()])
    return {f"seen_{k}": sizes[sizes >= k].sum() / games for k in (50, 1000, 10_000)}


def order_effect(t: Tree) -> dict[str, float]:
    """How far results differ between orders of moves that reach the same position.

    The spread between orders beyond what chance gives, in points, against the same for positions.
    """
    groups = defaultdict(list)
    for ply, name, n, mean in t.orders:
        if ply >= 4 and n >= 1000:
            groups[ply, name].append((n, mean))
    top = bottom = 0.0
    used = 0
    for group in groups.values():
        if len(group) < 2:
            continue
        n, mean = np.array(group).T
        middle = (n * mean).sum() / n.sum()
        # Results of single games have a variance of about 48 points squared.
        top += (n * (mean - middle) ** 2).sum() - (len(n) - 1) * SPREAD**2
        bottom += n.sum() - (n**2).sum() / n.sum()
        used += 1
    sizes = np.array([(sum(n for n, _ in g), sum(n * m for n, m in g)) for g in groups.values()])
    n, mean = sizes[:, 0], sizes[:, 1] / sizes[:, 0]
    middle = (n * mean).sum() / n.sum()
    between = (n * (mean - middle) ** 2).sum() - (len(n) - 1) * SPREAD**2
    return {
        "positions_with_two_orders": used,
        "variance_between_orders": top / bottom,
        "variance_between_positions": between / (n.sum() - (n**2).sum() / n.sum()),
    }


def choices(
    t: Tree, policy: dict, halves: list[dict], start: tuple[str, ...], pawns: dict[str, float]
) -> list[dict]:
    """The repertoire's own moves in positions that at least 1% of its games reach.

    `agree` counts the halves of the players that would choose the same move alone. `joins` is the
    more common order that a line runs into; what follows is listed there. Such a row has no move
    if it was the opponent's move that led there.
    """
    level: dict[str, tuple[float, str]] = {START: (1.0, "")}
    rows, everyone = [], np.arange(BLOCKS)
    for ply in range(DEPTH):
        into: dict[str, list[tuple[float, str]]] = defaultdict(list)
        made: list[tuple[dict, str]] = []
        own = ply % 2 == t.own
        for name, (share, line) in level.items():
            moves = t.moves.get((ply, name), {})
            total = t.count[ply][name].sum()
            if ply < len(start):
                steps = {start[ply]: 1.0}
            elif own:
                steps = {policy[ply, name]: 1.0} if (ply, name) in policy else {}
            else:
                steps = {m: t.played[ply, name, m].sum() / total for m in moves}
            for move, part in steps.items():
                child, now = moves[move], share * part
                whole = f"{line} {move}".strip()
                into[child].append((now, whole))
                row = {"after": line if own else whole, "move": move if own else None}
                row |= {"reached": now, "games": None, "average": None, "error": None}
                row |= {"played": None, "pawns": None, "agree": None}
                if own:
                    n = t.count[ply + 1][child].sum()
                    row |= {"games": int(n), "average": t.mean(ply + 1, child, everyone, 0, 0)}
                    row |= {"error": 1.96 * SPREAD / np.sqrt(n), "pawns": pawns.get(child)}
                    row["played"] = t.played[ply, name, move].sum() / total
                    if ply >= len(start):
                        row["agree"] = sum(half.get((ply, name)) == move for half in halves)
                made.append((row, child))
        level = {k: (sum(n for n, _ in v), max(v)[1]) for k, v in into.items()}
        for row, child in made:
            whole = f"{row['after']} {row['move'] or ''}".strip()
            joins = level[child][1] if level[child][1] != whole else None
            if row["reached"] >= 0.01 and (own or joins):
                rows.append(row | {"joins": joins})
    return rows


def family(plies: list[str]) -> str:
    """The kind of opening after move 5, from the moves that both sides made in any order."""
    white, black = (set(m.rstrip("+#") for m in plies[i::2]) for i in (0, 1))
    if "d5" in white and "c5" in black:
        if "e5" in black:
            return "Old Benoni"
        return "Benko" if "b5" in black else "Modern Benoni or similar"
    if {"c4", "d4"} <= white:
        if "d5" in black:
            if "g6" in black:
                return "Gruenfeld"
            if "c6" in black:
                return "Slav"
            if "e6" in black:
                return "Queen's Gambit Declined"
            return "Queen's Gambit Accepted" if "dxc4" in black else "Other with c4 and d4"
        if "Bb4" in black:
            return "Nimzo or Bogo" if "e6" in black else "Other with c4 and d4"
        if "g6" in black:
            return "King's Indian"
        return "Queen's Indian" if {"e6", "b6"} <= black else "Other with c4 and d4"
    if "c4" in white:
        return "English without d4"
    if {"d4", "e4"} <= white:
        return "1.e4 openings"
    return "Queen's pawn without c4" if "d4" in white else "Other"


def families(out: Path, processes: int) -> None:
    con = connect()
    table = con.execute("""SELECT array_to_string(plies, ' '), count(*), sum(points),
            sum(points ** 2)
        FROM (SELECT * FROM played WHERE color = 'white' AND len(plies) = 10
            AND plies[1] IN ('d4', 'c4', 'Nf3'))
        GROUP BY 1""").fetchall()  # fmt: skip
    con.close()
    with Pool(processes) as pool:
        kinds = pool.map(family, [row[0].split() for row in table], 2000)
    seen = pl.DataFrame(table, schema=["line", "games", "points", "squares"], orient="row")
    seen = seen.with_columns(
        family=pl.Series(kinds),
        order=pl.format(
            "1.{} 2.{}",
            pl.col("line").str.split(" ").list.get(0),
            pl.col("line").str.split(" ").list.get(2),
        ),
    )
    common = ["1.d4 2.c4", "1.d4 2.Nf3", "1.d4 2.Bf4", "1.d4 2.Nc3", "1.c4 2.Nc3", "1.c4 2.Nf3"]
    common += ["1.c4 2.g3", "1.c4 2.d4", "1.Nf3 2.d4", "1.Nf3 2.c4", "1.Nf3 2.g3"]
    seen = seen.filter(pl.col("order").is_in(common))
    rows = []
    for keys in (["order"], ["family"], ["order", "family"]):
        rows.append(
            seen.group_by(keys).agg(
                pl.col("games").sum(),
                points=pl.col("points").sum() / pl.col("games").sum(),
                error=(pl.col("squares").sum() / pl.col("games").sum()).sqrt()
                / pl.col("games").sum().sqrt(),
            )
        )
    table = pl.concat(rows, how="diagonal").with_columns(
        pl.col("order").fill_null("all"), pl.col("family").fill_null("all")
    )
    total = table.filter(family="all").select("order", total="games")
    table = table.join(total, on="order", how="left").with_columns(
        share=pl.col("games") / pl.col("total")
    )
    table.drop("total").sort("order", "games", descending=[False, True]).write_csv(
        out / "families.csv", float_precision=3
    )


def positions_at(line: str) -> list[str]:
    board, out = chess.Board(), []
    for ply, move in enumerate(line.split()[:20], 1):
        board.push_san(move)
        if ply in (10, 16, 20):
            out.append(board.epd())
    return out


def depth(out: Path, processes: int) -> None:
    """Share of games whose position others in a random 400,000 also had, with orders merged."""
    con = duckdb.connect()
    con.execute("SET memory_limit = '3GB'; SET threads = 4")
    games = con.execute("""SELECT moves[1:200]
        FROM read_parquet('data/games/month=2025-06/*.parquet')
        WHERE n_plies >= 20 AND color = 'white'
        ORDER BY hash(game_id) LIMIT 400000""").fetchall()
    con.close()
    with Pool(processes) as pool:
        found = pool.map(positions_at, [g[0] for g in games], 2000)
    rows = []
    for i, move in enumerate((5, 8, 10)):
        _, where, counts = np.unique([x[i] for x in found], return_inverse=True, return_counts=True)
        n = counts[where]
        rows.append(
            {"move": move, "games": len(n)} | {f"seen_{k}": (n >= k).mean() for k in (2, 10, 100)}
        )
    pl.DataFrame(rows).write_csv(out / "depth.csv", float_precision=4)


SIDESTEPS = {
    "Nimzo": ("d4 Nf6 c4 e6", ["Nc3", "Nf3", "g3", "a3", "Bg5", "e3"]),
    "Benoni": ("d4 Nf6 c4 c5", ["d5", "Nf3", "e3", "dxc5", "Nc3"]),
    "Benoni, 2.Nf3": ("d4 Nf6 Nf3 c5", ["d5", "c3", "e3", "dxc5", "c4", "Nc3"]),
    "Benoni, 1...c5": ("d4 c5", ["d5", "c3", "e3", "dxc5", "Nf3", "c4", "e4"]),
    "Benoni after 3.Nf3": ("d4 Nf6 c4 e6 Nf3 c5", ["d5", "e3", "Nc3", "g3", "dxc5"]),
    "Old Benoni": ("d4 c5 d5 e5", ["e4", "c4", "dxe6", "Nc3"]),
    "Modern Benoni": ("d4 Nf6 c4 c5 d5 e6", ["Nc3", "dxe6", "Nf3", "g3"]),
    "King's Indian": ("d4 Nf6 c4 g6", ["Nc3", "Nf3", "g3", "f3"]),
}


def sidesteps(out: Path, path: str) -> None:
    con = connect()
    rows = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for name, (line, moves) in SIDESTEPS.items():
            plies = len(line.split())
            # Every order that reaches the position, among those with enough games.
            goal = epd(line)
            seen_lines = con.execute(f"""SELECT array_to_string(plies[1:{plies}], ' ') AS line
                FROM played WHERE color = 'white' GROUP BY 1
                HAVING count(*) >= {LEAST}""").fetchall()
            same = [
                seen
                for (seen,) in seen_lines
                if sorted(seen.split()[::2]) == sorted(line.split()[::2]) and epd(seen) == goal
            ]
            wanted = ", ".join(f"'{s}'" for s in same)
            for move, n, mean, error in con.execute(f"""SELECT plies[{plies + 1}], count(*),
                    avg(points), stddev(points) / sqrt(count(*)) FROM played
                    WHERE color = 'white' AND array_to_string(plies[1:{plies}], ' ') IN ({wanted})
                    GROUP BY 1""").fetchall():
                if move not in moves:
                    continue
                board = chess.Board(f"{goal} 0 1")
                board.push_san(move)
                info = engine.analyse(board, chess.engine.Limit(nodes=2_000_000))
                pawns = info["score"].white().score(mate_score=3000) / 100  # pyright: ignore[reportOptionalOperand, reportTypedDictNotRequiredAccess]
                rows.append(
                    {"against": name, "after": line, "move": move, "orders": len(same)}
                    | {"games": n, "points": mean, "error": error, "pawns": pawns}
                )
    pl.DataFrame(rows).sort("against", "points", descending=[False, True]).write_csv(
        out / "sidesteps.csv", float_precision=3
    )


# From the side that offers the gambit.
GAMBITS = {
    "white": {
        "Queen's Gambit": "d4 d5 c4",
        "King's Gambit": "e4 e5 f4",
        "Vienna Gambit": "e4 e5 Nc3 Nf6 f4",
        "Danish Gambit": "e4 e5 d4 exd4 c3",
        "Goering Gambit": "e4 e5 Nf3 Nc6 d4 exd4 c3",
        "Scotch Gambit": "e4 e5 Nf3 Nc6 d4 exd4 Bc4",
        "Evans Gambit": "e4 e5 Nf3 Nc6 Bc4 Bc5 b4",
        "Halloween Gambit": "e4 e5 Nf3 Nc6 Nc3 Nf6 Nxe5",
        "Cochrane Gambit": "e4 e5 Nf3 Nf6 Nxe5 d6 Nxf7",
        "Smith-Morra Gambit": "e4 c5 d4 cxd4 c3",
        "Wing Gambit (Sicilian)": "e4 c5 b4",
        "Tennison Gambit": "e4 d5 Nf3 dxe4 Ng5",
        "Alapin Gambit (French)": "e4 e6 d4 d5 Be3",
        "Blackmar-Diemer Gambit": "d4 d5 e4",
        "Staunton Gambit": "d4 f5 e4",
    },
    "black": {
        "Englund Gambit": "d4 e5",
        "Englund, 2...d6": "d4 e5 dxe5 d6",
        "Budapest Gambit": "d4 Nf6 c4 e5",
        "Benko Gambit": "d4 Nf6 c4 c5 d5 b5",
        "Albin Countergambit": "d4 d5 c4 e5",
        "Scandinavian, 2...c6": "e4 d5 exd5 c6",
        "Icelandic Gambit": "e4 d5 exd5 Nf6 c4 e6",
        "Portuguese Gambit": "e4 d5 exd5 Nf6 d4 Bg4",
        "Latvian Gambit": "e4 e5 Nf3 f5",
        "Elephant Gambit": "e4 e5 Nf3 d5",
        "Stafford Gambit": "e4 e5 Nf3 Nf6 Nxe5 Nc6",
        "Rousseau Gambit": "e4 e5 Nf3 Nc6 Bc4 f5",
        "Schliemann Gambit": "e4 e5 Nf3 Nc6 Bb5 f5",
        "From's Gambit": "f4 e5",
    },
}


def gambits(folder: Path, out: Path, path: str) -> None:
    """Each gambit's score, orders merged, next to the average of the position it is offered in."""
    rows = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for color, named in GAMBITS.items():
            lines = read(folder, color)
            t = Tree(lines, {line: epd(line) for line in lines}, color)
            new = Tree(read(folder, color, new=True), {line: epd(line) for line in lines}, color)
            everyone = np.arange(BLOCKS)
            for name, line in named.items():
                ply, before = len(line.split()), epd(line.rpartition(" ")[0])
                games = t.count[ply][epd(line)].sum()
                board = chess.Board(f"{epd(line)} 0 1")
                info = engine.analyse(board, chess.engine.Limit(nodes=2_000_000))
                pawns = info["score"].white().score(mate_score=3000) / 100  # pyright: ignore[reportOptionalOperand, reportTypedDictNotRequiredAccess]
                fresh = new.count[ply][epd(line)].sum()
                rows.append(
                    {"color": color, "gambit": name, "line": line, "games": int(games)}
                    | {"points": t.mean(ply, epd(line), everyone, 0, 0)}
                    | {"error": 1.96 * SPREAD / np.sqrt(games)}
                    | {"new_players": new.mean(ply, epd(line), everyone, 0, 0)}
                    | {"new_error": 1.96 * SPREAD / np.sqrt(fresh)}
                    | {"before": t.mean(ply - 1, before, everyone, 0, 0)}
                    | {"pawns": pawns if color == "white" else -pawns}
                )
    pl.DataFrame(rows).sort("color", "points", descending=[True, True]).write_csv(
        out / "gambits.csv", float_precision=3
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "step",
        choices=["collect", "evaluate", "tree", "families", "depth", "sidesteps", "gambits"],
    )
    parser.add_argument("--data", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--draws", type=int, default=60, help="sets of random results")
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("reports/transpositions"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.step == "collect":
        collect(args.data)
    elif args.step == "evaluate":
        evaluate(args.data, args.stockfish, args.processes)
    elif args.step == "tree":
        tree(args.data, args.out, args.draws, args.processes)
    elif args.step == "families":
        families(args.out, args.processes)
    elif args.step == "depth":
        depth(args.out, args.processes)
    elif args.step == "gambits":
        gambits(args.data, args.out, args.stockfish)
    else:
        sidesteps(args.out, args.stockfish)


if __name__ == "__main__":
    main()
