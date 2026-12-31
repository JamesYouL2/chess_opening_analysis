"""Which repertoire steers best into good positions, once transpositions are merged?

    tree         best repertoires to move 5, chosen on half of the players and scored on the others
    families     where 1.d4, 1.c4 and 1.Nf3 move orders lead by move 5, and how White scores there
    sidesteps    ways to avoid the Nimzo-Indian and the Benoni, with Stockfish's opinion

Uses the local sample (every game of 5% of players, June to September 2025). A position counts as
the same whatever the order of the moves. Results are points per 100 games beyond what the rating
gap and the color predict.
"""

import argparse
from collections import defaultdict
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
FIRST = {"white": ["e4", "d4", "c4", "Nf3"], "black": ["e4", "d4", "c4", "Nf3"]}


def connect(placebo: bool) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'; SET threads = 4; SET preserve_insertion_order = false")
    sign = "CASE WHEN hash(game_id) % 2 = 0 THEN 1 ELSE -1 END" if placebo else "1"
    con.execute(f"""CREATE TEMP TABLE played AS SELECT color, plies, block, {sign} * 100
            * (score - avg(score) OVER (PARTITION BY color, gap, level)) AS points
        FROM (SELECT game_id, color, plies, score, (hash(player) % {BLOCKS})::INT AS block,
                round((player_elo - opp_elo) / 20) AS gap, player_elo // 200 AS level
            FROM read_parquet('{GAMES}') WHERE abs(player_elo - opp_elo) <= 400)""")
    return con


def epd(line: str) -> str:
    board = chess.Board()
    for move in line.split():
        board.push_san(move)
    return board.epd()


class Tree:
    """Positions by half-move, with games and points of each block of players."""

    def __init__(self, con: duckdb.DuckDBPyConnection, color: str, merge: bool) -> None:
        self.own = 0 if color == "white" else 1
        self.count: list[dict[str, np.ndarray]] = [defaultdict(lambda: np.zeros(BLOCKS))]
        self.points: list[dict[str, np.ndarray]] = [defaultdict(lambda: np.zeros(BLOCKS))]
        self.moves: dict[tuple[int, str], dict[str, str]] = defaultdict(dict)
        self.played: dict[tuple[int, str, str], np.ndarray] = defaultdict(lambda: np.zeros(BLOCKS))
        self.scored: dict[tuple[int, str, str], np.ndarray] = defaultdict(lambda: np.zeros(BLOCKS))
        self.orders: list[tuple[int, str, int, float]] = []
        root = chess.Board().epd()
        names = {"": root}
        for block, n, s in con.execute(
            f"SELECT block, count(*), sum(points) FROM played WHERE color = '{color}' GROUP BY 1"
        ).fetchall():
            self.count[0][root][block], self.points[0][root][block] = n, s
        for ply in range(1, DEPTH + 1):
            rows = con.execute(f"""SELECT line, block, n, s FROM (
                SELECT array_to_string(plies[1:{ply}], ' ') AS line, block, count(*) AS n,
                    sum(points) AS s, sum(count(*)) OVER (PARTITION BY line) AS total
                FROM played WHERE color = '{color}' AND len(plies) >= {ply} GROUP BY 1, 2)
                WHERE total >= {LEAST}""").fetchall()
            here: dict[str, tuple[np.ndarray, np.ndarray]] = {}
            for line, block, n, s in rows:
                counts, sums = here.setdefault(line, (np.zeros(BLOCKS), np.zeros(BLOCKS)))
                counts[block], sums[block] = n, s
            self.count.append(defaultdict(lambda: np.zeros(BLOCKS)))
            self.points.append(defaultdict(lambda: np.zeros(BLOCKS)))
            new = {}
            for line, (counts, sums) in here.items():
                before, _, move = line.rpartition(" ")
                if before not in names:
                    continue
                name = epd(line) if merge else line
                new[line] = name
                self.count[ply][name] += counts
                self.points[ply][name] += sums
                parent = names[before]
                self.moves[ply - 1, parent][move] = name
                self.played[ply - 1, parent, move] += counts
                self.scored[ply - 1, parent, move] += sums
                self.orders.append((ply, name, int(counts.sum()), sums.sum() / counts.sum()))
            names = new

    def mean(self, ply: int, name: str, use: np.ndarray, before: float, prior: float) -> float:
        n, s = self.count[ply][name][use].sum(), self.points[ply][name][use].sum()
        return (s + prior * before) / (n + prior) if n + prior else before

    def solve(self, use: np.ndarray, first: str | None) -> dict[tuple[int, str], str]:
        """The best move in each position where it is one's turn, by the players in `use`."""
        policy: dict[tuple[int, str], str] = {}
        self._value(0, chess.Board().epd(), use, 0.0, PRIOR, policy, None, first, {})
        return policy

    def score(
        self, use: np.ndarray, policy: dict[tuple[int, str], str], first: str | None
    ) -> float:
        """What a repertoire scores with the players in `use`, and how they were answered."""
        return self._value(0, chess.Board().epd(), use, 0.0, 0, None, policy, first, {})

    def _value(self, ply, name, use, before, prior, learn, follow, first, done) -> float:
        if (ply, name) in done:
            return done[ply, name]
        mean = self.mean(ply, name, use, before, prior)
        moves = self.moves.get((ply, name), {})
        rest = self.count[ply][name][use].sum()
        value = mean
        if ply == 0 and first:
            # White's first move is given: the repertoire's own, or what Black faces.
            value = self._value(1, moves[first], use, mean, prior, learn, follow, None, done)
        elif ply % 2 == self.own:
            if learn is not None:
                options = {
                    move: self._value(ply + 1, child, use, mean, prior, learn, None, None, done)
                    for move, child in moves.items()
                    if self.count[ply + 1][child][use].sum() >= CHOICE
                }
                if options:
                    learn[ply, name] = max(options, key=lambda m: options[m])
                    value = max(options.values())
            elif (ply, name) in follow:
                child = moves[follow[ply, name]]
                value = self._value(ply + 1, child, use, mean, prior, None, follow, None, done)
        elif moves and rest:
            # Opponents play as they do. Rare moves count with their average result.
            total, points = 0.0, self.points[ply][name][use].sum()
            for move, child in moves.items():
                n = self.played[ply, name, move][use].sum()
                points -= self.scored[ply, name, move][use].sum()
                rest -= n
                total += n * self._value(
                    ply + 1, child, use, mean, prior, learn, follow, None, done
                )
            left = (points + prior * mean) / (rest + prior) if rest + prior else mean
            value = (total + rest * left) / self.count[ply][name][use].sum()
        done[ply, name] = value
        return value


def tree(out: Path, placebo: bool) -> None:
    con = connect(placebo)
    halves = [np.arange(0, BLOCKS, 2), np.arange(1, BLOCKS, 2)]
    rows, lines, orders, book = [], [], [], []
    for color in ("white", "black"):
        for merge in (True, False):
            t = Tree(con, color, merge)
            if not merge:
                # The start has the same name either way.
                book.append({"color": color, "merged": False} | coverage(t))
            else:
                book.append({"color": color, "merged": True} | coverage(t))
                orders.append({"color": color} | order_effect(t))
            for first in [*([None] if color == "white" else []), *FIRST[color]]:
                scores, errors, plain = [], [], []
                for learn, test in (halves, halves[::-1]):
                    policy = t.solve(learn, first)
                    scores.append(t.score(test, policy, first))
                    without = [t.score(test[test != b], policy, first) for b in test]
                    errors.append(np.sqrt(9 / 10 * np.var(without) * 10))
                    if first:
                        child = t.moves[0, chess.Board().epd()][first]
                        plain.append(t.mean(1, child, test, 0, 0))
                rows.append(
                    {"color": color, "merged": merge, "first": first or "free choice"}
                    | {
                        "repertoire": np.mean(scores),
                        "error": np.sqrt(np.mean(np.square(errors)) / 2),
                    }
                    | {"usual_play": np.mean(plain) if plain else 0.0}
                )
                if merge and first:
                    lines += choices(t, t.solve(np.arange(BLOCKS), first), color, first)
    name = "placebo" if placebo else "repertoires"
    pl.DataFrame(rows).write_csv(out / f"{name}.csv", float_precision=3)
    if not placebo:
        pl.DataFrame(lines).write_csv(out / "lines.csv", float_precision=4)
        pl.DataFrame(orders).write_csv(out / "orders.csv", float_precision=4)
        pl.DataFrame(book).write_csv(out / "book.csv", float_precision=4)


def coverage(t: Tree) -> dict[str, float]:
    """Share of games after move 5 in a position with so many games in this sample."""
    games = t.count[0][chess.Board().epd()].sum()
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
        top += (n * (mean - middle) ** 2).sum() - (len(n) - 1) * 48**2
        bottom += n.sum() - (n**2).sum() / n.sum()
        used += 1
    sizes = np.array([(sum(n for n, _ in g), sum(n * m for n, m in g)) for g in groups.values()])
    n, mean = sizes[:, 0], sizes[:, 1] / sizes[:, 0]
    middle = (n * mean).sum() / n.sum()
    between = (n * (mean - middle) ** 2).sum() - (len(n) - 1) * 48**2
    return {
        "positions_with_two_orders": used,
        "variance_between_orders": top / bottom,
        "variance_between_positions": between / (n.sum() - (n**2).sum() / n.sum()),
    }


def choices(t: Tree, policy: dict, color: str, first: str) -> list[dict]:
    """The repertoire's own moves in positions that at least 1% of its games reach."""
    start = chess.Board().epd()
    reach, rows, everyone = {(0, start): (1.0, "")}, [], np.arange(BLOCKS)
    for ply in range(DEPTH):
        for (at, name), (share, line) in list(reach.items()):
            if at != ply:
                continue
            moves = t.moves.get((ply, name), {})
            if ply == 0:
                steps = {first: 1.0}
            elif ply % 2 == t.own:
                steps = {policy[ply, name]: 1.0} if (ply, name) in policy else {}
            else:
                total = t.count[ply][name].sum()
                steps = {m: t.played[ply, name, m].sum() / total for m in moves}
            for move, part in steps.items():
                child, now = moves[move], share * part
                old = reach.get((ply + 1, child), (0.0, f"{line} {move}".strip()))
                reach[ply + 1, child] = (old[0] + now, old[1])
                if ply % 2 == t.own and now >= 0.01:
                    n = t.count[ply + 1][child].sum()
                    rows.append(
                        {"color": color, "first": first, "after": line, "move": move}
                        | {"reached": now, "games": int(n)}
                        | {"average": t.mean(ply + 1, child, everyone, 0, 0)}
                        | {"played": t.played[ply, name, move].sum() / t.count[ply][name].sum()}
                    )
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
    con = connect(False)
    table = con.execute("""SELECT array_to_string(plies, ' '), count(*), sum(points), sum(points ** 2)
        FROM (SELECT * FROM played WHERE color = 'white' AND len(plies) = 10
            AND plies[1] IN ('d4', 'c4', 'Nf3') USING SAMPLE 1500000 ROWS (reservoir, 1))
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
    con = connect(False)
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["tree", "families", "sidesteps"])
    parser.add_argument("--placebo", action="store_true", help="with results of random sign")
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("reports/transpositions"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.step == "tree":
        tree(args.out, args.placebo)
    elif args.step == "families":
        families(args.out, args.processes)
    else:
        sidesteps(args.out, args.stockfish)


if __name__ == "__main__":
    main()
