"""Which repertoire steers best into good positions, once transpositions are merged?

    split        divides games among groups of players, with their expected scores removed later
    collect      counts every order of moves in one group: to move 5, and for June to move 8
    evaluate     has Stockfish take a quick look at the common positions
    near         lists those whose score decides whether a repertoire may have them
    deepen       has Stockfish take a longer look at those
    tree         best repertoires to move 5, chosen on half of the players and scored on the others
    prepare      what each further move of a repertoire adds, up to move 8
    lines        the moves of those repertoires, and how much merging the orders matters
    newcomers    the same for players new to the lines: with moves chosen from their games alone
    gambits      how well-known gambits score for the side that offers them
    sidesteps    ways to avoid the Nimzo-Indian and the Benoni
    policies     each repertoire's moves by position, to use on other games
    check        saved policies, scored in games that they were not chosen from (see fresh.py)
    combine      one table for both colors, from the results of a run (--data is their folder)
    families     where 1.d4, 1.c4 and 1.Nf3 move orders lead by move 5, and how White scores there
    depth        how many games are still in a known position after moves 5, 8 and 10

Runs on every player in .github/workflows/transpositions.yml; `families` and `depth` use the local
sample of 5% of players. A position counts as the same whatever the order of the moves. Results are
points per 100 games beyond what the rating gap and the color predict.
"""

import argparse
import json
from array import array
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import duckdb
import numpy as np
import polars as pl
from page_stockfish import SCHEMA
from page_stockfish import score as look

GAMES = "data/games/*/*.parquet"
DEPTH = {"main": 10, "deep": 16}  # half-moves; "deep" is June alone, with full move lists
LEAST = {"main": 500, "deep": 200}  # games of a move order, to be followed
CHOICE = {"main": 2000, "deep": 1000}  # games of a position in one half, to be chosen
KEEP = 5  # games of a move order in one group of players, to be counted
PRIOR = 1000  # games that the average of the position before counts for
BLOCKS = 24  # groups of players; even ones are one half, odd ones the other
SPREAD = 48  # points, of the result of one game
START = chess.Board().epd()
NEW = 10  # first games of a player after the same three moves of each side
SOUND = 0.5  # pawns that a sound repertoire may be worse than the starting position
BLUNDER = 1.5  # pawns behind from which no repertoire has a move, as it only works as a trick
QUICK, LONG = 150_000, 5_000_000  # nodes of Stockfish's looks
MATE = 30  # pawns that a forced mate counts as in averages
MARGIN = 0.5  # pawns from a limit within which a quick look does not settle it
OTHER = 20  # games with the other color, to compare a player with
LEVELS = [1400, 1800, 2200]  # ratings that divide the players
LEVEL_NAMES = ["below 1400", "1400 to 1799", "1800 to 2199", "2200 and up"]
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
CLOSE = 0.5  # points that a move's future may be behind the best, to be listed as well
HALVES = [np.arange(0, BLOCKS, 2), np.arange(1, BLOCKS, 2)]
EVERYONE = np.arange(BLOCKS)
KINDS = ("best", "sound", "by order")


def connect(memory: str = "4GB") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{memory}'; SET threads = 4")
    con.execute("SET preserve_insertion_order = false")
    return con


def epd(line: str) -> str:
    board = chess.Board()
    for move in line.split():
        board.push_san(move)
    return board.epd()


def split(folder: Path, games: str, name: str, memory: str) -> None:
    """One file per group of players. June's games keep 8 moves of each side, others 5."""
    (folder / "split").mkdir(parents=True, exist_ok=True)
    long = f"string_split(moves, ' ')[1:{DEPTH['deep']}]"
    connect(memory).execute(f"""COPY (
        SELECT hash(player) AS player, color, score, timestamp, hash(game_id) AS game,
            round((player_elo - opp_elo) / 20)::SMALLINT AS gap, player_elo AS rating,
            moves IS NOT NULL AS deep, (hash(player) % {BLOCKS})::INT AS block,
            CASE WHEN moves IS NULL THEN plies[1:{DEPTH["main"]}] ELSE {long} END AS plies
        FROM read_parquet('{games}') WHERE abs(player_elo - opp_elo) <= 400
    ) TO '{folder / "split" / name}' (FORMAT parquet, PARTITION_BY (block), COMPRESSION zstd,
        OVERWRITE_OR_IGNORE)""")


def collect(folder: Path, block: int, memory: str, keep: int = KEEP) -> None:
    """Games and points of every order of moves in a group of players.

    By level, for games of players new to a line (`new`), and beyond the same player's average with
    the other color (`other`).
    """
    con = connect(memory)
    level = " + ".join(f"(rating >= {x})::INT" for x in LEVELS)
    con.execute(f"""CREATE TEMP TABLE scored AS SELECT player, color, plies, deep, {level} AS level,
            row_number() OVER (PARTITION BY player, color, plies[1:6]
                ORDER BY timestamp, game) <= {NEW} AS new,
            100 * (score - avg(score) OVER (PARTITION BY color, gap, rating // 200)) AS points
        FROM read_parquet('{folder}/split/*/block={block}/*.parquet', hive_partitioning = false)""")
    con.execute(f"""CREATE TEMP TABLE played AS SELECT s.*, points - average AS beyond
        FROM scored s LEFT JOIN (SELECT player, color, avg(points) AS average FROM scored
            GROUP BY ALL HAVING count(*) >= {OTHER}) o
        ON o.player = s.player AND o.color <> s.color""")
    con.execute("DROP TABLE scored")
    (folder / "counts").mkdir(parents=True, exist_ok=True)
    for scope, last in DEPTH.items():
        for color in ("white", "black"):
            con.execute("""CREATE OR REPLACE TEMP TABLE counts (line VARCHAR, level INT, n BIGINT,
                s DOUBLE, n_new BIGINT, s_new DOUBLE, n_other BIGINT, s_other DOUBLE)""")
            for ply in range(last + 1):
                con.execute(f"""INSERT INTO counts SELECT * EXCLUDE total FROM (
                    SELECT array_to_string(plies[1:{ply}], ' ') AS line, level,
                        count(*), sum(points), count(*) FILTER (new),
                        coalesce(sum(points) FILTER (new), 0),
                        count(beyond), coalesce(sum(beyond), 0),
                        sum(count(*)) OVER (PARTITION BY line) AS total
                    FROM played WHERE color = '{color}' AND len(plies) >= {ply}
                        {"AND deep" if scope == "deep" else ""} GROUP BY line, level)
                    WHERE total >= {keep}""")
            con.execute(f"""COPY counts TO '{folder}/counts/{scope}-{color}-{block:02}.parquet'
                (FORMAT parquet, COMPRESSION zstd)""")


Sums = tuple[np.ndarray, np.ndarray]  # games and points, by line (or position) and block


@dataclass
class Lines:
    """Orders of moves, and the results of different sets of games after each."""

    names: list[str]
    before: np.ndarray  # the line without its last move; -1 for the start
    sums: dict[str, Sums] = field(default_factory=dict)

    def scramble(self, sums: Sums, rng: np.random.Generator) -> Sums:
        """The same games with random results: what chance alone would give."""
        games = sums[0]
        own = games.copy()
        np.subtract.at(own, self.before[1:], games[1:])
        points = rng.normal(0, SPREAD * np.sqrt(np.maximum(own, 0)))
        plies = np.array([len(x.split()) for x in self.names])
        for ply in range(plies.max(), 0, -1):
            here = np.flatnonzero(plies == ply)
            np.add.at(points, self.before[here], points[here])
        return games, points


def read(folder: Path, scope: str, color: str, least: int | None = None) -> Lines:
    """All games ("all"), and a set for each column `n_...`, such as those of new players."""
    files = sorted((folder / "counts").glob(f"{scope}-{color}-*.parquet"))
    tables = [pl.scan_parquet(f).with_columns(block=pl.lit(int(f.stem[-2:]))) for f in files]
    everything = pl.concat(tables)
    games = everything.group_by("line").agg(pl.col("n").sum())
    enough = games.filter(pl.col("n") >= (least or LEAST[scope])).collect(engine="streaming")
    kept = everything.join(enough.lazy().select("line"), on="line", how="semi")
    table = kept.collect(engine="streaming")
    ordered = enough.with_columns(ply=pl.col("line").str.count_matches(" ")).sort("ply", "line")
    # Lines whose start was too rare cannot be followed.
    where: dict[str, int] = {"": 0}
    before = [-1]
    for line in ordered["line"]:
        start = line.rpartition(" ")[0]
        if line and start in where:
            before.append(where[start])
            where[line] = len(where)
    index = pl.DataFrame({"line": list(where), "row": np.arange(len(where))})
    table = table.join(index, on="line", validate="m:1")
    out = Lines(list(where), np.array(before))

    def matrix(part: pl.DataFrame, n: str, s: str) -> Sums:
        games, points = (np.zeros((len(where), BLOCKS)) for _ in range(2))
        at = (part["row"].to_numpy(), part["block"].to_numpy())
        np.add.at(games, at, part[n].to_numpy())
        np.add.at(points, at, part[s].to_numpy())
        return games, points

    out.sums = {"all": matrix(table, "n", "s")}
    for name in [x.removeprefix("n_") for x in table.columns if x.startswith("n_")]:
        out.sums[name] = matrix(table, f"n_{name}", f"s_{name}")
    if "known" in out.sums:  # everyone but the specialists
        games, known = out.sums["all"], out.sums["known"]
        out.sums["rest"] = (games[0] - known[0], games[1] - known[1])
    if table["level"].null_count() < len(table):  # unless the counts have no levels
        for level in range(len(LEVELS) + 1):
            out.sums[f"level {level}"] = matrix(table.filter(level=level), "n", "s")
    return out


Policy = dict[int, str]  # the move in each position


@dataclass
class Total:
    """`Games` of some of the players together. Arrays, as lists take four times the memory."""

    count: Sequence[float]
    points: Sequence[float]
    played: Sequence[float]
    scored: Sequence[float]
    means: dict[float, Sequence[float]] = field(default_factory=dict)  # by prior, once asked for


@dataclass
class Games:
    """Results by position and by move, of one set of games. `of` adds up some of the players."""

    count: np.ndarray
    points: np.ndarray
    played: np.ndarray
    scored: np.ndarray

    def of(self, use: np.ndarray | list) -> Total:
        every = (self.count, self.points, self.played, self.scored)
        return Total(*(array("d", x[:, use].sum(axis=1).tobytes()) for x in every))

    def views(self) -> tuple[list[Total], list[Total], Total]:
        """The two halves, each group of players, and everyone."""
        return (
            [self.of(half) for half in HALVES],
            [self.of([b]) for b in EVERYONE],
            self.of(EVERYONE),
        )


class Tree:
    """Positions by half-move, and the moves between them. With orders merged unless `apart`."""

    def __init__(
        self, lines: Lines, color: str, scope: str = "main", apart: bool = False,
        names: list[str] | None = None,
    ) -> None:  # fmt: skip
        self.own = 0 if color == "white" else 1
        self.choice = CHOICE[scope]
        self.pawns: dict[str, float] = {}  # for the player; given to make a repertoire sound
        self.barred: set[int] = set()  # positions never to choose, as the move is a blunder
        self.name: list[str] = []
        self.ply: list[int] = []
        self.moves: list[dict[str, tuple[int, int]]] = []  # move: its number, and what it leads to
        self.options: dict[int, dict[str, float]] = {}  # of the last solution
        if apart:
            names = [x or START for x in lines.names]
        self.names = names or [epd(x) for x in lines.names]
        nodes: dict[tuple[int, str], int] = {}
        self.node = np.zeros(len(lines.names), dtype=int)  # of each line
        self.edge = np.full(len(lines.names), -1)
        edges = 0
        for i, line in enumerate(lines.names):
            ply = len(line.split())
            key = ply, self.names[i]
            if key not in nodes:
                nodes[key] = len(nodes)
                self.name.append(key[1])
                self.ply.append(ply)
                self.moves.append({})
            self.node[i] = nodes[key]
            if line:
                moves = self.moves[self.node[lines.before[i]]]
                move = line.rpartition(" ")[2]
                if move not in moves:
                    moves[move] = edges, nodes[key]
                    edges += 1
                self.edge[i] = moves[move][0]
        self.edges = edges
        self.into: list[list[tuple[int, int]]] = [[] for _ in self.name]  # moves that lead there
        for node, moves in enumerate(self.moves):
            for edge, child in moves.values():
                self.into[child].append((edge, node))

    def means(self, games: Total, prior: float) -> Sequence[float]:
        """Each position's average, drawn towards that of the positions before it."""
        if prior in games.means:
            return games.means[prior]
        count, points, played = games.count, games.points, games.played
        means = array("d")
        games.means[prior] = means
        for node, into in enumerate(self.into):  # positions are in the order of their half-moves
            weight = sum(played[edge] for edge, _ in into)
            if weight:
                before = sum(played[edge] * means[parent] for edge, parent in into) / weight
            else:
                before = means[into[0][1]] if into else 0.0
            n = count[node] + prior
            means.append((points[node] + prior * before) / n if n else before)
        return means

    def games(self, sums: Sums) -> Games:
        count, points = (np.zeros((len(self.name), BLOCKS)) for _ in range(2))
        played, scored = (np.zeros((self.edges, BLOCKS)) for _ in range(2))
        np.add.at(count, self.node, sums[0])
        np.add.at(points, self.node, sums[1])
        np.add.at(played, self.edge[1:], sums[0][1:])
        np.add.at(scored, self.edge[1:], sums[1][1:])
        return Games(count, points, played, scored)

    def at(self, start: tuple[str, ...]) -> int:
        node = 0
        for move in start:
            node = self.moves[node][move][1]
        return node

    def sound(self, node: int) -> bool:
        if node in self.barred:
            return False
        return not self.pawns or self.pawns.get(self.name[node], -99) >= self.pawns[START] - SOUND

    def allows(self, start: tuple[str, ...]) -> bool:
        """Whether a start keeps the rule of a sound repertoire with the player's own moves."""
        mine = range(self.own + 1, len(start) + 1, 2)
        return all(self.sound(self.at(start[:ply])) for ply in mine)

    def solve(self, games: Total, start: tuple[str, ...], depth: int = 99) -> Policy:
        """The best move in each position where it is one's turn, for the first `depth` plies."""
        policy: Policy = {}
        self.options = {}
        self._value(games, start, PRIOR, depth, policy, None)
        return policy

    def score(self, games: Total, policy: Policy, start: tuple[str, ...]) -> float:
        """What a repertoire scores in these games, and how they were answered."""
        return self._value(games, start, 0, 99, None, policy)

    def _value(
        self, games: Total, start: tuple[str, ...], prior: float, depth: int,
        learn: Policy | None, follow: Policy | None,
    ) -> float:  # fmt: skip
        count, points, played, scored = games.count, games.points, games.played, games.scored
        means = self.means(games, prior)
        done: dict[int, float] = {}

        def value(node: int) -> float:
            if node in done:
                return done[node]
            n, ply, moves = count[node], self.ply[node], self.moves[node]
            out = mean = means[node]
            if ply < len(start):
                # The first moves are given: the repertoire's own, or what Black faces.
                out = value(moves[start[ply]][1])
            elif ply % 2 == self.own:
                if learn is not None:
                    options = {
                        move: value(child)
                        for move, (_, child) in moves.items()
                        if ply < depth and count[child] >= self.choice and self.sound(child)
                    }
                    if options:
                        self.options[node] = options
                        learn[node] = max(options, key=lambda m: options[m])
                        out = options[learn[node]]
                elif follow is not None and node in follow:
                    out = value(moves[follow[node]][1])
            elif moves and n:
                # Opponents play as they do. Rare moves count with their average result.
                total, rest, left = 0.0, n, points[node]
                for edge, child in moves.values():
                    left -= scored[edge]
                    rest -= played[edge]
                    total += played[edge] * value(child)
                last = (left + prior * mean) / (rest + prior) if rest + prior else mean
                out = (total + rest * last) / n
            done[node] = out
            return out

        return value(0)

    def reached(self, games: Total, policy: Policy, start: tuple[str, ...], pawns: dict) -> float:
        """Stockfish's score for the player after move 5, or where the common positions end."""
        count, played = games.count, games.played
        done: dict[int, float] = {}

        def value(node: int, before: float) -> float:
            if node in done:
                return done[node]
            ply, moves = self.ply[node], self.moves[node]
            here = out = pawns.get(self.name[node], before)
            if ply < len(start):
                out = value(moves[start[ply]][1], here)
            elif ply % 2 == self.own:
                if node in policy:
                    out = value(moves[policy[node]][1], here)
            elif moves:
                rest = count[node]
                total = 0.0
                for edge, child in moves.values():
                    total += played[edge] * value(child, here)
                    rest -= played[edge]
                out = (total + rest * here) / count[node]
            done[node] = out
            return out

        return value(0, 0.0)


def score_positions(path: str, positions: list[str]) -> list[tuple[str, float]]:
    out = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        for name in positions:
            info = engine.analyse(chess.Board(f"{name} 0 1"), chess.engine.Limit(nodes=QUICK))
            out.append((name, info["score"].white().score(mate_score=100 * MATE) / 100))  # pyright: ignore[reportOptionalOperand, reportTypedDictNotRequiredAccess]
    return out


def evaluate(folder: Path, path: str, processes: int, part: str, name: str) -> None:
    """Positions common enough to be chosen in a half of the players, and all named ones.

    Those already in the folder are left as they are.
    """
    wanted = {START}
    for named in GAMBITS.values():
        wanted |= {epd(line) for line in named.values()}
    for line, moves in SIDESTEPS.values():
        wanted |= {epd(f"{line} {move}") for move in moves}
    for scope in DEPTH:
        for color in ("white", "black"):
            lines = read(folder, scope, color)
            t = Tree(lines, color, scope)
            count = t.games(lines.sums["all"]).count
            most = np.maximum(*(count[:, half].sum(axis=1) for half in HALVES))
            wanted |= {t.name[i] for i in np.flatnonzero(most >= CHOICE[scope])}
    index, parts = map(int, part.split("/"))
    known = folder / "pawns"
    if list(known.glob("*.parquet")):  # from an earlier run
        wanted -= set(pl.read_parquet(known / "*.parquet")["epd"])
    todo = sorted(wanted)[index - 1 :: parts]
    print(f"{len(todo)} of {len(wanted)} new positions", flush=True)
    work = partial(score_positions, path)
    with Pool(processes) as pool:
        found = pool.map(work, [todo[i : i + 50] for i in range(0, len(todo), 50)], 1)
    table = pl.DataFrame([x for y in found for x in y], schema=["epd", "pawns"], orient="row")
    (folder / "pawns").mkdir(parents=True, exist_ok=True)
    table.write_parquet(folder / f"pawns/{name}-{index}.parquet")


def near(folder: Path) -> None:
    """Positions after a player's own move that are common enough to be chosen from all games, if
    they have no score yet or one close to a limit. And all named ones."""
    pawns = stockfish(folder, "white")
    named = {START}
    for lines in GAMBITS.values():
        named |= {epd(line) for line in lines.values()}
    for line, moves in SIDESTEPS.values():
        named |= {epd(f"{line} {move}") for move in moves}
    wanted = set(named)
    for color, sign in (("white", 1), ("black", -1)):
        limits = SOUND - sign * pawns[START], BLUNDER
        for scope in DEPTH:
            lines = read(folder, scope, color)
            t = Tree(lines, color, scope)
            count = t.games(lines.sums["all"]).count.sum(axis=1)
            for i in np.flatnonzero(count >= CHOICE[scope]):
                score = pawns.get(t.name[i])
                if t.ply[i] % 2 != t.own and (
                    score is None or any(abs(sign * score + x) < MARGIN for x in limits)
                ):
                    wanted.add(t.name[i])
    print(f"{len(wanted)} positions, {len(wanted - set(pawns))} without a score", flush=True)
    rows = [(name, pawns.get(name)) for name in sorted(wanted)]
    pl.DataFrame(rows, schema={"epd": pl.String, "pawns": pl.Float64}, orient="row").write_parquet(
        folder / "near.parquet"
    )


def deepen(folder: Path, path: str, processes: int, part: str, known: Path) -> None:
    """A longer look at the positions of `near`, where `known` does not have one."""
    wanted = pl.read_parquet(folder / "near.parquet")["epd"]
    table = pl.read_csv(known, schema=SCHEMA).filter(pl.col("nodes") >= LONG)
    index, parts = map(int, part.split("/"))
    todo = sorted(set(wanted) - set(table["epd"]))[index - 1 :: parts]
    print(f"{len(todo)} new positions here, of {len(wanted)}", flush=True)
    with Pool(processes) as pool:
        work = [todo[i : i + 20] for i in range(0, len(todo), 20)]
        found = pool.map(partial(look, path, LONG), work, 1)
    new = pl.DataFrame([x for y in found for x in y], schema=SCHEMA, orient="row")
    (folder / "deeper").mkdir(parents=True, exist_ok=True)
    pl.concat([table, new]).write_parquet(folder / f"deeper/{index}.parquet")


def stockfish(folder: Path, color: str) -> dict[str, float]:
    """Pawns for the player, from a longer look where there is one."""
    sign = 1 if color == "white" else -1
    files = [*sorted(folder.glob("pawns/*.parquet")), *sorted(folder.glob("deeper/*.parquet"))]
    rows = (row for file in files for row in pl.read_parquet(file, columns=["epd", "pawns"]).rows())
    return {name: sign * min(max(pawns, -MATE), MATE) for name, pawns in rows}


Score = tuple[float, float]  # and its standard error


def tested(run: Callable[[Total, int], float], views: tuple) -> Score:
    """The mean over both halves of `run(games, half that the moves come from)`.

    The error comes from the spread of the groups of players.
    """
    halves, groups, _ = views
    mean = np.mean([run(halves[1 - i], i) for i in range(2)])
    each = np.array([[run(groups[b], i) for b in HALVES[1 - i]] for i in range(2)])
    each -= each.mean(axis=1, keepdims=True)
    return float(mean), float(np.sqrt((each**2).sum() / (BLOCKS - 2) / BLOCKS))


class Case:
    """One color's games, and the three kinds of repertoire."""

    def __init__(self, folder: Path, color: str, scope: str = "main") -> None:
        self.color = color
        self.lines = read(folder, scope, color)
        self.pawns = stockfish(folder, color)
        merged = Tree(self.lines, color, scope)
        sound = Tree(self.lines, color, scope, names=merged.names)
        sound.pawns = self.pawns
        self.trees = {"best": merged, "sound": sound}
        if scope == "main":
            self.trees["by order"] = Tree(self.lines, color, scope, apart=True)
        # Games that end before move 5 are not in the data. So the results of a move that allows a
        # quick mate come only from opponents who missed it. Other blunders work only as tricks.
        for kind, t in self.trees.items():
            names = merged.names if kind == "by order" else t.name
            t.barred = {i for i, x in enumerate(names) if self.pawns.get(x, 0) <= -BLUNDER}

    def starts(self, kind: str) -> list[tuple[str, ...]]:
        return [x for x in STARTS[self.color] if self.trees[kind].allows(x)]

    def chance(
        self, seed: np.random.SeedSequence, players: str = "all"
    ) -> dict[tuple[str, str], float]:
        """What the repertoires would score if results were random."""
        sums = self.lines.scramble(self.lines.sums[players], np.random.default_rng(seed))
        out = {}
        for kind, t in self.trees.items():
            games = t.games(sums)
            halves = [games.of(half) for half in HALVES]
            for start in self.starts(kind):
                scores = [
                    t.score(halves[1 - i], t.solve(halves[i], start), start) for i in range(2)
                ]
                out[kind, " ".join(start)] = float(np.mean(scores))
        return out


def tree(folder: Path, out: Path, color: str, draws: int, processes: int) -> None:
    """Every start's repertoire, scored by the half of players that it was not chosen on.

    `error` is the larger of two: the spread between groups of players, and the spread of the same
    calculation over random results, whose mean is `chance`. `new_players`, `other` (beyond the same
    player's average with the other color) and the levels use the same moves. `chosen` in
    levels.csv is for moves chosen by players of that level alone.
    """
    case = Case(folder, color)
    with Pool(processes) as pool:
        null = pool.map(case.chance, np.random.SeedSequence(1).spawn(draws), 1)
    rows: dict[tuple[str, str], dict] = {}
    levels: dict[tuple[str, str, str], dict] = {}
    policies: dict[tuple[str, str], list[Policy]] = {}
    for kind, t in case.trees.items():
        starts = {" ".join(start): start for start in case.starts(kind)}
        # One set of games at a time, as all of them do not fit in memory.
        for name, sums in case.lines.sums.items():
            if kind == "by order" and name.startswith("level"):
                continue
            views = t.games(sums).views()
            halves, _, every = views
            for text, start in starts.items():
                at = kind, text
                known: dict = {"color": color, "kind": kind, "start": text or "free choice"}
                if name == "all":
                    policies[at] = [t.solve(half, start) for half in halves]
                usual, best = compare(t, start, views), compare(t, start, views, policies[at])
                if name == "all":
                    chance = np.array([x[at] for x in null])
                    pawns = None
                    if kind != "by order":
                        pawns = t.reached(every, t.solve(every, start), start, case.pawns)
                    rows[at] = known | {
                        "repertoire": best[0], "error": max(best[1], chance.std()),
                        "chance": chance.mean(), "new_players": None, "new_error": None,
                        "other": None, "other_error": None, "other_usual": None,
                        "usual_play": usual[0], "usual_error": usual[1], "pawns": pawns,
                    }  # fmt: skip
                elif name == "new":
                    rows[at] |= {"new_players": best[0], "new_error": best[1]}
                elif name == "other":
                    rows[at] |= {"other": best[0], "other_error": best[1], "other_usual": usual[0]}
                else:
                    own = compare(t, start, views, [t.solve(half, start) for half in halves])
                    level = LEVEL_NAMES[int(name.split()[1])]
                    levels[*at, level] = (
                        known
                        | {"level": level, "games": int(every.count[t.at(start)])}
                        | {"usual": usual[0], "usual_error": usual[1]}
                        | {"repertoire": best[0], "repertoire_error": best[1]}
                        | {"chosen": own[0], "chosen_error": own[1]}
                    )
            del views, halves, every  # before the next set is made
    by_level = [
        levels[*at, level] for at in rows for level in LEVEL_NAMES if (*at, level) in levels
    ]
    table = pl.DataFrame(list(rows.values()))
    table.write_csv(out / f"repertoires-{color}.csv", float_precision=3)
    pl.DataFrame(by_level).write_csv(out / f"levels-{color}.csv", float_precision=3)


def newcomers(
    folder: Path, out: Path, color: str, draws: int, processes: int, players: str = "new"
) -> None:
    """Repertoires for players new to the lines, all scored on their games.

    `same` has the moves chosen from everyone's games, and `chosen` those from the games of new
    players alone; `gain` is the difference. The page uses the second only if they gain on average.
    How often a line comes up is counted in everyone's games. Other `players` work the same way,
    such as the specialists of specialists.py. If the counts have their results beyond their own
    average with the other color, the columns ending in `_other` score those.
    """
    case = Case(folder, color)
    del case.trees["by order"]
    with Pool(processes) as pool:
        seeds = np.random.SeedSequence(2).spawn(draws)
        null = pool.map(partial(case.chance, players=players), seeds, 1)
    rows, moves = [], []
    for kind, t in case.trees.items():
        beyond = f"{players}_other"
        sets = [x for x in ("all", players, beyond) if x in case.lines.sums]
        games = {name: t.games(case.lines.sums[name]) for name in sets}
        views = {name: g.views() for name, g in games.items()}
        for start in filter(None, case.starts(kind)):
            row: dict = {"color": color, "kind": kind, "start": " ".join(start)}
            chance = np.array([x[kind, " ".join(start)] for x in null])
            new = views[players]
            usual = compare(t, start, new)
            found = {"color": color, "kind": kind, "start": " ".join(start)}
            row |= {"usual": usual[0], "usual_error": usual[1], "chance": chance.mean()}
            alone = {}
            if beyond in views:
                row["usual_other"] = compare(t, start, views[beyond])[0]
            for name, source in (("same", "all"), ("chosen", players)):
                halves, _, every = views[source]
                alone[name] = [t.solve(half, start) for half in halves]
                score, error = compare(t, start, new, alone[name])
                policy = t.solve(every, start)  # last, as `choices` needs its options
                row |= {name: score, f"{name}_error": max(error, chance.std())}
                row |= {f"{name}_pawns": t.reached(views["all"][2], policy, start, case.pawns)}
                if beyond in views:
                    row[f"{name}_other"] = compare(t, start, views[beyond], alone[name])[0]
                moves += [
                    found | {"moves": name} | x
                    for x in choices(
                        t, games[players], views["all"][2], policy, alone[name], start, case.pawns
                    )
                ]
            row["gain"], row["gain_error"] = tested(
                partial(gain, t, start, alone["chosen"], alone["same"]), new
            )
            rows.append(row)
    name = {"new": "newcomer", "known": "specialist", "rest": "other"}[players]
    pl.DataFrame(rows).write_csv(out / f"{name}s-{color}.csv", float_precision=3)
    pl.DataFrame(moves, infer_schema_length=None).write_csv(
        out / f"{name}-lines-{color}.csv", float_precision=4
    )


def compare(
    t: Tree, start: tuple[str, ...], views: tuple, policies: list[Policy] | None = None
) -> Score:
    """What repertoires score, or without any, what the start usually does."""
    node = t.at(start)

    def run(games: Total, i: int) -> float:
        if policies is None:
            return games.points[node] / max(games.count[node], 1)
        return t.score(games, policies[i], start)

    return tested(run, views)


def prepare(folder: Path, out: Path, color: str) -> None:
    """Repertoires to moves 1 to 8, all scored on the same games of June.

    `added` is the gain over a repertoire that is one move shorter.
    """
    case = Case(folder, color, "deep")
    rows = []
    for kind, t in case.trees.items():
        views = t.games(case.lines.sums["all"]).views()
        for start in filter(None, case.starts(kind)):
            first = (len(start) + 1) // 2
            last: list[Policy] | None = None
            for move in range(first, DEPTH["deep"] // 2 + 1):
                now = [t.solve(half, start, 2 * move) for half in views[0]]
                value, error = compare(t, start, views, now)
                row = {"color": color, "kind": kind, "start": " ".join(start), "move": move}
                row |= {"repertoire": value, "error": error, "added": None, "added_error": None}
                if last:
                    row["added"], row["added_error"] = tested(
                        partial(gain, t, start, now, last), views
                    )
                rows.append(row)
                last = now
    pl.DataFrame(rows, infer_schema_length=None).write_csv(
        out / f"prepare-{color}.csv", float_precision=3
    )


def gain(
    t: Tree, start: tuple[str, ...], now: list[Policy], last: list[Policy], games: Total, i: int
) -> float:
    return t.score(games, now[i], start) - t.score(games, last[i], start)


def list_lines(folder: Path, out: Path, color: str) -> None:
    case = Case(folder, color)
    moves, orders, book = [], [], []
    for kind, t in case.trees.items():
        games = t.games(case.lines.sums["all"])
        every, *halves = (games.of(use) for use in [EVERYONE, *HALVES])
        book.append({"color": color, "kind": kind} | coverage(t, every))
        if kind == "best":
            orders.append({"color": color} | order_effect(t, case.lines))
        for start in case.starts(kind) if kind != "by order" else []:
            if start:
                alone = [t.solve(half, start) for half in halves]
                policy = t.solve(every, start)
                moves += [
                    {"color": color, "kind": kind, "start": " ".join(start)} | x
                    for x in choices(t, games, every, policy, alone, start, case.pawns)
                ]
    table = pl.DataFrame(moves, infer_schema_length=None)
    table.write_csv(out / f"lines-{color}.csv", float_precision=4)
    pl.DataFrame(orders).write_csv(out / f"orders-{color}.csv", float_precision=4)
    pl.DataFrame(book).write_csv(out / f"book-{color}.csv", float_precision=4)


def coverage(t: Tree, every: Total) -> dict[str, float]:
    """Share of games after move 5 in a position with so many games."""
    count = np.array(every.count)
    sizes = count[np.array(t.ply) == DEPTH["main"]]
    return {f"seen_{k}": sizes[sizes >= k].sum() / count[0] for k in (1000, 20_000, 200_000)}


def order_effect(t: Tree, lines: Lines) -> dict[str, float]:
    """How far results differ between orders of moves that reach the same position.

    The spread between orders beyond what chance gives, in points, against the same for positions.
    """
    groups = defaultdict(list)
    counts, sums = (x.sum(axis=1) for x in lines.sums["all"])
    for i in np.flatnonzero(counts >= 1000):
        if t.ply[t.node[i]] >= 4:
            groups[t.node[i]].append((counts[i], sums[i] / counts[i]))
    top = bottom = 0.0
    used = 0
    for group in groups.values():
        if len(group) < 2:
            continue
        n, mean = np.array(group).T
        middle = (n * mean).sum() / n.sum()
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


def average(games: np.ndarray, points: np.ndarray) -> Score:
    """A plain average, with the error from the spread between groups of players."""
    n = games.sum()
    if not n:
        return 0.0, 0.0
    mean = points.sum() / n
    return mean, float(np.sqrt(((points - mean * games) ** 2).sum() * BLOCKS / (BLOCKS - 1)) / n)


def choices(
    t: Tree, games: Games, every: Total, policy: Policy, halves: list[Policy],
    start: tuple[str, ...], pawns: dict[str, float],
) -> list[dict]:  # fmt: skip
    """The repertoire's own moves in positions that at least 1% of its games reach.

    `agree` counts the halves of the players that would choose the same move alone. `also` lists
    moves whose future is less than `CLOSE` points behind, from the solution last made. `joins` is
    the more common order that a line runs into; what follows is listed there. Such a row has no
    move if it was the opponent's move that led there.
    """
    count, played = every.count, every.played
    level: dict[int, tuple[float, str]] = {0: (1.0, "")}
    rows = []
    for ply in range(DEPTH["main"]):
        into: dict[int, list[tuple[float, str]]] = defaultdict(list)
        made: list[tuple[dict, int]] = []
        own = ply % 2 == t.own
        for node, (share, line) in level.items():
            moves = t.moves[node]
            if ply < len(start):
                steps = {start[ply]: 1.0}
            elif own:
                steps = {policy[node]: 1.0} if node in policy else {}
            else:
                steps = {m: played[edge] / count[node] for m, (edge, _) in moves.items()}
            for move, part in steps.items():
                edge, child = moves[move]
                now = share * part
                whole = f"{line} {move}".strip()
                into[child].append((now, whole))
                row = {"after": line if own else whole, "move": move if own else None}
                row |= {"reached": now, "games": None, "average": None, "error": None}
                row |= {"played": None, "pawns": None, "agree": None, "also": None}
                if own:
                    mean, error = average(games.count[child], games.points[child])
                    row |= {"games": int(count[child]), "average": mean, "error": 1.96 * error}
                    row |= {"played": played[edge] / count[node]}
                    row |= {"pawns": pawns.get(t.name[child])}
                    if ply >= len(start):
                        row["agree"] = sum(half.get(node) == move for half in halves)
                        options = t.options[node]
                        near = [m for m, v in options.items() if options[move] - v < CLOSE]
                        near.sort(key=lambda m: -options[m])
                        row["also"] = " ".join(m for m in near if m != move) or None
                made.append((row, child))
        level = {k: (sum(n for n, _ in v), max(v)[1]) for k, v in into.items()}
        for row, child in made:
            whole = f"{row['after']} {row['move'] or ''}".strip()
            joins = level[child][1] if level[child][1] != whole else None
            if row["reached"] >= 0.01 and (own or joins):
                rows.append(row | {"joins": joins})
    return rows


# Named gambits, for the side that offers them. Not all give up enough to be one: see `gambits`.
GAMBITS = {
    "white": {
        "Queen's Gambit": "d4 d5 c4",
        "King's Gambit": "e4 e5 f4",
        "Vienna Gambit": "e4 e5 Nc3 Nf6 f4",
        "Danish Gambit": "e4 e5 d4 exd4 c3",
        "Göring Gambit": "e4 e5 Nf3 Nc6 d4 exd4 c3",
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
        "Englund with 2...d6": "d4 e5 dxe5 d6",
        "Budapest Gambit": "d4 Nf6 c4 e5",
        "Benko Gambit": "d4 Nf6 c4 c5 d5 b5",
        "Albin Countergambit": "d4 d5 c4 e5",
        "Scandinavian with 2...c6": "e4 d5 exd5 c6",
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


def measured(t: Tree, games: dict[str, Games], node: int) -> dict[str, float]:
    """A position's score: for everyone, for players new to it, by level and so on."""
    out = {}
    for name, g in games.items():
        mean, error = average(g.count[node], g.points[node])
        out |= {name: mean, f"{name} error": 1.96 * error}
    return out


def gambits(folder: Path, out: Path) -> None:
    """Each gambit's score, orders merged, next to the average of the position it is offered in.

    `drop` is how many pawns worse than the starting position it is. Up to `SOUND` it is a gambit in
    name only.
    """
    rows = []
    for color, named in GAMBITS.items():
        lines, pawns = read(folder, "main", color), stockfish(folder, color)
        t = Tree(lines, color)
        games = {name: t.games(sums) for name, sums in lines.sums.items()}
        for name, line in named.items():
            node, before = t.at(tuple(line.split())), t.at(tuple(line.split()[:-1]))
            here = pawns[t.name[node]]
            rows.append(
                {"color": color, "gambit": name, "line": line, "pawns": here}
                | {"drop": pawns[START] - here}
                | {"games": int(games["all"].count[node].sum())}
                | {"before": average(games["all"].count[before], games["all"].points[before])[0]}
                | measured(t, games, node)
            )
    pl.DataFrame(rows).sort("color", "all", descending=[True, True]).write_csv(
        out / "gambits.csv", float_precision=3
    )


# Second moves to compare with the best play that follows, besides `STARTS`.
RIVALS: dict[str, list[tuple[str, ...]]] = {
    "white": [("d4", "d5", "Bf4"), ("d4", "d5", "c4")],
    "black": [],
}


def save_policies(folder: Path, out: Path, color: str, name: str, players: str = "all") -> None:
    """Every repertoire's moves by position, as each half of the players would choose them."""
    case = Case(folder, color)
    del case.trees["by order"]
    found = []
    for kind, t in case.trees.items():
        halves = t.games(case.lines.sums[players]).views()[0]
        for start in [*filter(None, case.starts(kind)), *RIVALS[color]]:
            moves = [
                {
                    f"{t.ply[node]} {t.name[node]}": move
                    for node, move in t.solve(half, start).items()
                }
                for half in halves
            ]
            found.append({"kind": kind, "start": " ".join(start), "moves": moves})
    (out / f"policies-{name}-{color}.json").write_text(json.dumps(found))


def located(t: Tree, moves: dict[str, str]) -> tuple[Policy, set[int]]:
    """A saved policy for these games, and the positions where nobody played its move."""
    policy, missing = {}, set()
    for node, (ply, name) in enumerate(zip(t.ply, t.name, strict=True)):
        if move := moves.get(f"{ply} {name}"):
            if move in t.moves[node]:
                policy[node] = move
            else:
                missing.add(node)
    return policy, missing


def untested(t: Tree, every: Total, start: tuple[str, ...], policy: Policy, missing: set) -> float:
    """Share of a repertoire's games that reach a position where nobody played its move."""
    share = [0.0] * len(t.name)
    share[0] = 1.0
    for node, moves in enumerate(t.moves):  # in the order of their half-moves
        here, ply = share[node], t.ply[node]
        if not here:
            continue
        if ply < len(start):
            share[moves[start[ply]][1]] += here
        elif ply % 2 == t.own:
            if node in policy:
                share[moves[policy[node]][1]] += here
        elif every.count[node]:  # of players who may be a part of those with the line
            for edge, child in moves.values():
                share[child] += here * every.played[edge] / every.count[node]
    return sum(share[node] for node in missing)


def check(
    folder: Path, policies: Path, out: Path, color: str, name: str, least: int,
    players: str = "all", sources: tuple[str, str] = ("published", "more"),
) -> None:  # fmt: skip
    """Saved repertoires, scored in games that they were not chosen from.

    Moves chosen by one half of the players are scored on the other half. `usual` is what the start
    scores in the same games, and `gain` what the repertoire adds to that. `more` is what the moves
    from more months add to the published ones, and `untested` the share of games that reach a
    position where nobody played the repertoire's move, so that all moves there count instead.

    Set before any result: the moves from more months replace the published ones unless `difference`
    is below zero on average over the repertoires, in the later months of Lichess.

    Other `sources` are the names of two other sets of saved repertoires, and take their places.
    """
    old, new = sources
    lines = read(folder, "main", color, least)
    t = Tree(lines, color)
    views = t.games(lines.sums[players]).views()
    saved = {
        path.stem.split("-")[1]: {
            (x["kind"], x["start"]): x["moves"] for x in json.loads(path.read_text())
        }
        for path in sorted(policies.rglob(f"policies-*-{color}.json"))
    }
    rows = []
    for kind, line in saved[new]:
        if (kind, line) not in saved[old]:
            continue
        start = tuple(line.split())
        try:
            node = t.at(start)
        except KeyError:
            continue  # nobody played it
        usual = compare(t, start, views)
        row: dict = {"games": name, "color": color, "kind": kind, "start": line}
        row |= {"count": int(views[2].count[node]), "usual": usual[0], "usual_error": usual[1]}
        used = {}
        for source in sources:
            both = [located(t, moves) for moves in saved[source][kind, line]]
            used[source] = chosen = [policy for policy, _ in both]
            row[source], row[f"{source}_error"] = compare(t, start, views, chosen)

            def beyond(games: Total, i: int, node=node, start=start, use=chosen) -> float:
                return t.score(games, use[i], start) - games.points[node] / max(
                    games.count[node], 1
                )

            row[f"{source}_gain"], row[f"{source}_gain_error"] = tested(beyond, views)
            row[f"{source}_untested"] = float(
                np.mean([untested(t, views[2], start, *x) for x in both])
            )
        row["difference"], row["difference_error"] = tested(
            partial(gain, t, start, used[new], used[old]), views
        )
        rows.append(row)
    pl.DataFrame(rows).write_csv(out / f"check-{name}-{color}.csv", float_precision=3)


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


def sidesteps(folder: Path, out: Path) -> None:
    """White's moves in some positions. A move counts whatever the order that led there."""
    lines, pawns = read(folder, "main", "white"), stockfish(folder, "white")
    t = Tree(lines, "white")
    games = {name: t.games(sums) for name, sums in lines.sums.items()}
    # Games where White made the move there, and not those that got to the same position otherwise.
    made = {name: Games(g.played, g.scored, g.played, g.scored) for name, g in games.items()}
    rows = []
    for name, (line, moves) in SIDESTEPS.items():
        here = t.moves[t.at(tuple(line.split()))]
        for move in moves:
            if move in here:
                edge, child = here[move]
                rows.append(
                    {"against": name, "after": line, "move": move, "pawns": pawns[t.name[child]]}
                    | {"games": int(made["all"].count[edge].sum())}
                    | measured(t, made, edge)
                )
    pl.DataFrame(rows).sort("against", "all", descending=[False, True]).write_csv(
        out / "sidesteps.csv", float_precision=3
    )


def combine(folder: Path, out: Path) -> None:
    """The tables of a run in one folder, White's rows before Black's."""
    both = "repertoires levels prepare lines orders book newcomers newcomer-lines"
    both += " check-fresh check-masters"
    for name in both.split():
        parts = [next(folder.glob(f"*/{name}-{color}.csv")) for color in ("white", "black")]
        (header, *white), (same, *black) = (x.read_text().splitlines() for x in parts)
        assert header == same
        (out / f"{name}.csv").write_text("\n".join([header, *white, *black]) + "\n")
    for name in ("gambits", "sidesteps", "masters"):
        (out / f"{name}.csv").write_text(next(folder.glob(f"*/{name}.csv")).read_text())


def sample() -> duckdb.DuckDBPyConnection:
    con = connect()
    con.execute(f"""CREATE TEMP TABLE played AS SELECT color, plies,
            100 * (score - avg(score) OVER (PARTITION BY color, gap, level)) AS points
        FROM (SELECT color, plies, score, round((player_elo - opp_elo) / 20) AS gap,
                player_elo // 200 AS level
            FROM read_parquet('{GAMES}') WHERE abs(player_elo - opp_elo) <= 400)""")
    return con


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
    con = sample()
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


STEPS = [
    "split", "collect", "evaluate", "near", "deepen", "tree", "prepare", "lines", "newcomers",
    "gambits", "sidesteps", "policies", "check",
    "combine", "families", "depth",
]  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("--data", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--games", default=GAMES, help="files to split")
    parser.add_argument("--name", default="all", help="of the files made, or the games checked")
    parser.add_argument("--block", type=int, help="group of players to collect; all by default")
    parser.add_argument("--color", choices=["white", "black"], default="white")
    parser.add_argument("--keep", type=int, default=KEEP, help="games of a line, to be counted")
    parser.add_argument("--least", type=int, default=100, help="games of a line, to be checked")
    parser.add_argument("--policies", type=Path, help="folder with saved policies, to check")
    parser.add_argument("--players", help="set of players, such as known, instead of the usual")
    parser.add_argument("--sources", default="published,more", help="saved policies to compare")
    parser.add_argument("--part", default="1/1", help="of the positions to evaluate, e.g. 2/4")
    parser.add_argument("--draws", type=int, default=100, help="sets of random results")
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument(
        "--known", type=Path, default=Path("reports/transpositions/stockfish.csv"),
        help="positions that already had a longer look",
    )  # fmt: skip
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--memory", default="4GB")
    parser.add_argument("--out", type=Path, default=Path("reports/transpositions"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    match args.step:
        case "split":
            split(args.data, args.games, args.name, args.memory)
        case "collect":
            for block in EVERYONE.tolist() if args.block is None else [args.block]:
                collect(args.data, block, args.memory, args.keep)
        case "evaluate":
            evaluate(args.data, args.stockfish, args.processes, args.part, args.name)
        case "near":
            near(args.data)
        case "deepen":
            deepen(args.data, args.stockfish, args.processes, args.part, args.known)
        case "tree":
            tree(args.data, args.out, args.color, args.draws, args.processes)
        case "prepare":
            prepare(args.data, args.out, args.color)
        case "lines":
            list_lines(args.data, args.out, args.color)
        case "newcomers":
            newcomers(
                args.data, args.out, args.color, args.draws, args.processes, args.players or "new"
            )
        case "gambits":
            gambits(args.data, args.out)
        case "sidesteps":
            sidesteps(args.data, args.out)
        case "policies":
            save_policies(args.data, args.out, args.color, args.name, args.players or "all")
        case "check":
            old, new = args.sources.split(",")
            check(
                args.data, args.policies, args.out, args.color, args.name, args.least,
                args.players or "all", (old, new),
            )  # fmt: skip
        case "combine":
            combine(args.data, args.out)
        case "families":
            families(args.out, args.processes)
        case "depth":
            depth(args.out, args.processes)


if __name__ == "__main__":
    main()
