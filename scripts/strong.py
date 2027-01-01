"""Which repertoire for players rated 2200 and up, with Maia's help?

    slim         only their games, from the counts of transpositions.py, and everyone else's apart
    positions    what they get to often enough, for Stockfish and Maia to look at
    engine       Stockfish's score where there is none yet, in parts
    analyse      repertoires chosen in five ways, scored on their games of 2026

There are few games at this level. So a position's result starts from a guess, and their own games
then count by their number. The guess is fitted to their results in half of the players, from
Stockfish's score and from one or both of: results of everyone else in that position, and what
Maia-3 expects for two players rated 2300. Maia runs in maia_moves.py after `positions`. All of it
runs in .github/workflows/strong.yml. Results are points per 100 games for the player beyond what
the rating gap and the color predict.

Set before any result: moves chosen with all three replace the published ones at this level if the
average sound repertoire scores more with them in the games of 2026, by more than two standard
errors. What Maia adds is the difference from the same choice without it.

That was met, but the gain disappears if rarely played moves are left out (`STRICTER`, added later).
"""

import argparse
import json
from array import array
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import maia
import masters_switch as ms
import numpy as np
import playability as pb
import polars as pl
import transpositions as tr
from page_stockfish import score as look

LEVEL = 3  # of transpositions.py
LEAST = {"now": 100, "later": 10}  # their games of an order of moves, to be followed
FEW = 50  # of their games in one half, for a move to be chosen with a guess
STRICTER = [500, 2000]  # the same, to see whether the gains come from rarely played moves
NODES = 1_000_000  # of Stockfish, for each new position
SHRINK = pb.NOISE / pb.REAL**2  # games without an edge that others' results are averaged with
FIRST = 2  # half-moves from which results are used to fit the guess
TESTED = 200  # of their games of a position in 2026, to compare guesses there
REACHED = 0.01  # share of a repertoire's games in which a move comes up, to be listed
ENGINE = ["pawns", "curve", "turn"]
GUESSES = {
    "results and everyone else's": [*ENGINE, "others"],
    "results and Maia": [*ENGINE, "maia"],
    "results, everyone else's and Maia": [*ENGINE, "others", "maia"],
}
OLD, ALONE, FULL = "published", "results alone", "results, everyone else's and Maia"
WITHOUT = "results and everyone else's"  # the full one without Maia
CALLS = {  # the published move, and another that was about as good at this level (masters.md)
    "white": [("e4 e5", "Nc3", "Nf3"), ("d4 Nf6", "Nc3", "c4"), ("d4 c5", "c3", "d5"),
              ("d4 d5 c4 e6", "Nc3", "Nf3"), ("d4 d5", "c4", "Bf4")],
    "black": [("d4", "c5", "Nf6"), ("d4", "c5", "d5"), ("e4", "e5", "c5"),
              ("e4 e5 Nf3 Nc6 Bb5", "f5", "Nf6"), ("e4 c5 Nf3", "e6", "d6"),
              ("d4 Nf6 c4", "c5", "e6")],
}  # fmt: skip


def slim(raw: Path, out: Path, least: int) -> None:
    """Counts in the same form, where `n` has their games and `n_others` everyone else's."""
    (out / "counts").mkdir(parents=True, exist_ok=True)
    con = tr.connect("10GB")
    for color in ("white", "black"):
        files = sorted((raw / "counts").glob(f"main-{color}-*.parquet"))
        con.execute(f"""CREATE OR REPLACE TEMP TABLE kept AS SELECT line
            FROM read_parquet({[str(x) for x in files]}) WHERE level = {LEVEL}
            GROUP BY line HAVING sum(n) >= {least}""")
        for file in files:
            con.execute(f"""COPY (SELECT line, NULL::INT AS level,
                    coalesce(sum(n) FILTER (level = {LEVEL}), 0)::BIGINT AS n,
                    coalesce(sum(s) FILTER (level = {LEVEL}), 0) AS s,
                    coalesce(sum(n) FILTER (level <> {LEVEL}), 0)::BIGINT AS n_others,
                    coalesce(sum(s) FILTER (level <> {LEVEL}), 0) AS s_others
                FROM read_parquet('{file}') WHERE line IN (SELECT line FROM kept) GROUP BY line
            ) TO '{out / "counts" / file.name}' (FORMAT parquet, COMPRESSION zstd)""")


def positions(folder: Path) -> None:
    rows: dict[str, tuple[str, int, float]] = {}
    for color in ("white", "black"):
        lines = tr.read(folder / "now", "main", color, LEAST["now"])
        for name, line, n in zip(
            [tr.epd(x) for x in lines.names], lines.names, lines.sums["all"][0].sum(axis=1),
            strict=True,
        ):  # fmt: skip
            if name not in rows or n > rows[name][2]:
                rows[name] = line, len(line.split()), n
    table = pl.DataFrame([(k, *v) for k, v in rows.items()], schema=["epd", "line", "ply", "n"],
                         orient="row").filter(pl.col("line") != "")  # fmt: skip
    table.write_parquet(folder / "positions.parquet")
    missing = len(set(table["epd"]) - set(tr.stockfish(folder, "white")))
    print(f"{len(table)} positions, {missing} without a score by Stockfish", flush=True)


def engine(folder: Path, path: str, part: tuple[int, int], processes: int) -> None:
    names = set(pl.read_parquet(folder / "positions.parquet")["epd"])
    todo = sorted(names - set(tr.stockfish(folder, "white")))[part[0] - 1 :: part[1]]
    with Pool(processes) as pool:
        work = [todo[i : i + 20] for i in range(0, len(todo), 20)]
        found = pool.map(partial(look, path, NODES), work, 1)
    rows = [x[:2] for y in found for x in y]
    (folder / "new").mkdir(exist_ok=True)
    pl.DataFrame(rows, schema={"epd": pl.String, "pawns": pl.Float64}, orient="row").write_parquet(
        folder / "new" / f"strong-{part[0]}.parquet"
    )


def expected(folder: Path) -> dict[str, float]:
    """Maia's score for White in each position, in points from that of the start."""
    table = pl.read_parquet(folder / "maia" / "values-*.parquet").filter(level=0)
    win = pl.col("win") + pl.col("draw") / 2
    white = pl.when(pl.col("epd").str.contains(" w ")).then(win).otherwise(1 - win)
    found = dict(table.select("epd", 100 * white).iter_rows())
    return {name: score - found[tr.START] for name, score in found.items()}


def parts(t: tr.Tree, pawns: dict, maia: dict, others: tr.Total) -> dict[str, np.ndarray]:
    """All that a guess can use for each position, from the player's side. NaN where unknown."""
    sign = 1 if t.own == 0 else -1
    deep = np.clip([pawns.get(x, np.nan) for x in t.name], -4, 4)
    return {
        "pawns": deep,
        "curve": np.tanh(deep / 2),
        "turn": np.where(np.array(t.ply) % 2 == t.own, -1.0, 1.0),  # 1 if the opponent moves
        "others": np.array(others.points) / (np.array(others.count) + SHRINK),
        "maia": sign * np.array([maia.get(x, np.nan) for x in t.name]),
    }


def guess(
    t: tr.Tree, games: tr.Total, known: dict[str, np.ndarray], columns: list[str]
) -> tuple[np.ndarray, float]:
    """The result to expect in each position before any of these games, and for how many it counts.

    That is the number of games whose chance is as large as the guess is wrong.
    """
    x = np.column_stack([known[c] for c in columns])
    n, s = np.array(games.count), np.array(games.points)
    use = (n >= FEW) & (np.array(t.ply) >= FIRST) & np.isfinite(x).all(axis=1)
    y, w = s[use] / n[use], 1 / (pb.REAL**2 + pb.NOISE / n[use])
    b = pb.fit(x[use], y, w)
    found = b[0] + x @ b[1:]
    wrong = np.average((y - found[use]) ** 2 - pb.NOISE / n[use], weights=w)
    return found, pb.NOISE / max(wrong, 0.1)


def informed(t: tr.Tree, games: tr.Total, found: np.ndarray, counts: float) -> tr.Total:
    """The same games, where a position's average starts from the guess.

    Without a guess it starts from the average of the positions before, as in `Tree.means`.
    """
    means = array("d")
    for node, into in enumerate(t.into):
        start, weight = found[node], counts
        if not np.isfinite(start):
            weight = tr.PRIOR
            played = sum(games.played[edge] for edge, _ in into)
            before = sum(games.played[edge] * means[parent] for edge, parent in into)
            start = before / played if played else 0.0
        means.append((games.points[node] + weight * start) / (games.count[node] + weight))
    return replace(games, means={tr.PRIOR: means})


class Study:
    """One color: their games of 2025 and of 2026, and repertoires chosen in each way."""

    def __init__(self, folder: Path, color: str, saved: Path) -> None:
        self.color, self.few = color, FEW
        self.pawns = tr.stockfish(folder, color)
        lines = tr.read(folder / "now", "main", color, LEAST["now"])
        plain = tr.Tree(lines, color)
        sound = tr.Tree(lines, color, names=plain.names)
        sound.pawns = self.pawns
        self.trees = {"best": plain, "sound": sound}
        for t in self.trees.values():
            t.barred = {i for i, x in enumerate(t.name) if self.pawns.get(x, 0) <= -tr.BLUNDER}
        self.games = plain.games(lines.sums["all"])
        self.views = self.games.views()
        self.others = plain.games(lines.sums["others"]).views()
        later = tr.read(folder / "later", "main", color, LEAST["later"])
        self.later = tr.Tree(later, color)
        self.later_games = self.later.games(later.sums["all"])
        self.later_views = self.later_games.views()
        self.maia = expected(folder)
        sets = [*self.views[0], self.views[2]], [*self.others[0], self.others[2]]
        self.known = [parts(plain, self.pawns, self.maia, x) for x in sets[1]]
        # By each half of the players and by everyone, with a guess from the same players
        self.guesses = {
            name: [guess(plain, x, k, columns) for x, k in zip(sets[0], self.known, strict=True)]
            for name, columns in GUESSES.items()
        }
        self.informed = {
            name: [informed(plain, x, *g) for x, g in zip(sets[0], found, strict=True)]
            for name, found in self.guesses.items()
        }
        self.saved = {
            (x["kind"], x["start"]): x["moves"]
            for x in json.loads((saved / f"policies-deeper-{color}.json").read_text())
        }

    def starts(self, kind: str) -> list[tuple[str, ...]]:
        t = self.trees[kind]
        return [
            x for x in tr.STARTS[self.color]
            if x and t.allows(x) and (kind, " ".join(x)) in self.saved
        ]  # fmt: skip

    def solve(self, kind: str, start: tuple[str, ...], way: str) -> list[tr.Policy]:
        """The moves that each half of the players leads to, and everyone."""
        t = self.trees[kind]
        t.choice = tr.CHOICE["main"] if way == ALONE else self.few
        games = [*self.views[0], self.views[2]] if way == ALONE else self.informed[way]
        return [t.solve(x, start) for x in games]

    def policies(self, kind: str, start: tuple[str, ...]) -> dict[str, list[tr.Policy]]:
        t = self.trees[kind]
        moves = self.saved[kind, " ".join(start)]
        found = {OLD: [tr.located(t, x)[0] for x in moves]}
        return found | {way: self.solve(kind, start, way)[:2] for way in (ALONE, *GUESSES)}

    def moved(self, policy: tr.Policy, kind: str = "best") -> tuple[tr.Policy, set[int]]:
        """The same moves in the games of 2026, and where nobody played them."""
        t = self.trees[kind]
        return tr.located(self.later, {f"{t.ply[i]} {t.name[i]}": m for i, m in policy.items()})


def scores(study: Study) -> tuple[list[dict], dict]:
    """Each repertoire by each way to choose, and the policies for 2026."""
    rows, kept = [], {}
    for kind, t in study.trees.items():
        for start in study.starts(kind):
            found = study.policies(kind, start)
            # As saved, since some of their moves are too rare at this level in 2025
            both = [tr.located(study.later, x) for x in study.saved[kind, " ".join(start)]]
            later = {OLD: both} | {
                way: [study.moved(x) for x in found[way]] for way in found if way != OLD
            }
            usual = [tr.compare(x, start, v) for x, v in
                     ((t, study.views), (study.later, study.later_views))]  # fmt: skip
            games = study.later_views[2].count[study.later.at(start)]
            for way, policies in found.items():
                row = {"color": study.color, "kind": kind, "start": " ".join(start), "way": way}
                row |= {"games": int(games), "usual": usual[1][0], "usual 2025": usual[0][0]}
                row["score"], row["error"] = tr.compare(
                    study.later, start, study.later_views, [x for x, _ in later[way]]
                )
                row["score 2025"], row["error 2025"] = tr.compare(t, start, study.views, policies)
                row["untested"] = float(np.mean([
                    tr.untested(study.later, study.later_views[2], start, *x) for x in later[way]
                ]))  # fmt: skip
                rows.append(row)
            kept[kind, start] = {way: [x for x, _ in later[way]] for way in later}
    return rows, kept


def average(study: Study, kept: dict, kind: str, one: str, other: str) -> tr.Score:
    """What one way to choose gains over another in 2026, for the average start."""
    both = [(start, x[one], x[other]) for (k, start), x in kept.items() if k == kind]

    def run(games: tr.Total, i: int) -> float:
        t = study.later
        gains = [t.score(games, a[i], s) - t.score(games, b[i], s) for s, a, b in both]
        return float(np.mean(gains))

    return tr.tested(run, study.later_views)


def pair(study: Study, start: tuple[str, ...], line: str, one: str, other: str) -> dict | None:
    """What a move gains over another in the games that get there, and what was to be expected.

    The player's own moves before it are given, and those after it are chosen with all three.
    """
    t = study.trees["sound"]
    t.choice = study.few
    try:
        moves = line.split()
        node = t.at(tuple(moves))
        path = {t.at(tuple(moves[:i])): moves[i] for i in range(t.own, len(moves), 2)}
        later = study.later.at(tuple(line.split()))
        places = [t.moves[node][m][1] for m in (one, other)]
    except KeyError:
        return None
    games = study.informed[FULL]
    halves = [[ms.solve(t, x, start, path | {node: m}) for x in games[:2]] for m in (one, other)]
    if any(
        policy.get(node) != m for m, x in zip((one, other), halves, strict=True) for policy in x
    ):
        return None  # not sound, or too rare
    policy = ms.solve(t, games[2], start, path)
    options = t.options.get(node, {})
    count = [int(study.views[2].count[x]) for x in places]
    row = {"color": study.color, "after": line, "published": one, "other": other}
    row |= {"games": count[0], "other games": count[1]}
    for name, index in (("Maia", "maia"), ("Stockfish", "pawns"), ("everyone else", "others")):
        values = study.known[2][index][places]
        row[name] = values[1] - values[0]
    row["with all"] = options[other] - options[one] if {one, other} <= set(options) else None
    moved = [[study.moved(x)[0] for x in y] for y in halves]
    for name, tree, views, at, (a, b) in (
        ("2025", t, study.views, node, halves),
        ("2026", study.later, study.later_views, later, moved),
    ):  # fmt: skip
        run: Callable[[tr.Total, int], float] = partial(
            lambda tree, a, b, g, i: tree.score(g, b[i], start) - tree.score(g, a[i], start),
            tree, a, b,
        )  # fmt: skip
        change, error = tr.tested(run, views)
        known = policy if tree is t else study.moved(policy)[0]
        share = ms.reached(tree, views[2], start, known).get(at, 0)
        row |= {name: change / share if share else None}
        row |= {f"{name} error": error / share if share else None}
        row["reached"] = share if name == "2025" else row["reached"]
    return row


def close(study: Study) -> list[dict]:
    """The close calls, with the moves after them as limited as `study.few` says."""
    rows = []
    for line, one, other in CALLS[study.color]:
        start = tuple(line.split()[: 1 if study.color == "white" or len(line.split()) < 2 else 2])
        if row := pair(study, start, line, one, other):
            rows.append({"least games": study.few} | row)
    return rows


def changes(study: Study, published: pl.DataFrame) -> list[dict]:
    """Every move of the published sound repertoires that all three would change."""
    changed: dict[tuple, dict] = {}
    t = study.trees["sound"]
    for start in study.starts("sound"):
        part = published.filter(pl.col("start") == " ".join(start), pl.col("move").is_not_null())
        old = {
            tr.epd(line or ""): (line or "", move)
            for line, move in part.select("after", "move").iter_rows()
        }
        policy = study.solve("sound", start, FULL)[2]
        for node, share in ms.reached(t, study.views[2], start, policy).items():
            if share < REACHED or node not in policy or t.name[node] not in old:
                continue
            line, move = old[t.name[node]]
            if move == policy[node]:
                continue
            row = pair(study, start, line, move, policy[node])
            if row and row["reached"] > changed.get((line, move), {"reached": 0})["reached"]:
                changed[line, move] = row
    return sorted(changed.values(), key=lambda x: -x["reached"])


def explained(study: Study) -> pl.DataFrame:
    """How much of the real differences at this level each guess explains in 2026.

    For openings and players that it was not fitted to, as in maia.py.
    """
    t, later = study.trees["best"], study.later
    where = {(p, x): i for i, (p, x) in enumerate(zip(later.ply, later.name, strict=True))}
    first: dict[int, str] = {}
    lines = list(t.moves)
    path = {0: ""}
    for node, moves in enumerate(lines):  # in the order of their half-moves
        for move, (_, child) in moves.items():
            path.setdefault(child, f"{path[node]} {move}".strip())
    first = {node: " ".join(line.split()[:4]) for node, line in path.items()}
    own = np.array(study.views[2].points) / (np.array(study.views[2].count) + SHRINK)
    known = study.known[2] | {"past": own}
    rows = []
    for node, name in enumerate(t.name):
        at = where.get((t.ply[node], name))
        if at is None or t.ply[node] <= FIRST:
            continue
        row = {"opening": first[node], "ply": t.ply[node]} | {k: v[node] for k, v in known.items()}
        for i, half in enumerate(study.later_views[0]):
            row |= {f"n{i}": half.count[at], f"s{i}": half.points[at]}
        rows.append(row)
    table = pl.DataFrame(rows).fill_nan(None).drop_nulls()
    table = table.filter(pl.col("n0") + pl.col("n1") >= TESTED, pl.min_horizontal("n0", "n1") > 0)
    often = maia.resampled(table)
    sets = {
        "Stockfish": ENGINE,
        "Stockfish, Maia": [*ENGINE, "maia"],
        "Stockfish, everyone else": [*ENGINE, "others"],
        "Stockfish, everyone else, Maia": [*ENGINE, "others", "maia"],
        "Stockfish, everyone else, own results": [*ENGINE, "others", "past"],
        "all": [*ENGINE, "others", "past", "maia"],
    }
    draws = {x: maia.explained(table, pb.crossed(table, y)[0], often) for x, y in sets.items()}
    return pl.DataFrame(
        [{"color": study.color, "positions": len(table), "from": x, "explained": d[0],
          "error": d[1:].std(), "spread": maia.spread(table)} for x, d in draws.items()]
    )  # fmt: skip


def analyse(folder: Path, saved: Path, reports: Path, out: Path) -> None:
    """ways.csv, gains.csv: the repertoires by how they were chosen, and on average.

    calls.csv, changed.csv: moves compared. explained.csv: how good the guesses are.
    guesses.csv: how many games they count for. lines.csv: the sound repertoires from all three.
    """
    for path in (folder / "new").glob("*.parquet"):
        path.rename(folder / "pawns" / path.name)
    published = pl.read_csv(reports / "transpositions/lines.csv", infer_schema_length=None)
    rows, calls, changed, models, weights, lines = [], [], [], [], [], []
    means: dict[tuple, list[tr.Score]] = {}
    stricter: dict[tuple, list[tr.Score]] = {}
    compared = [(FULL, OLD), (FULL, WITHOUT), (WITHOUT, OLD), ("results and Maia", OLD),
                ("results and Maia", ALONE), (ALONE, OLD)]  # fmt: skip
    for color in ("white", "black"):
        study = Study(folder, color, saved)
        found, kept = scores(study)
        rows += found
        for kind in study.trees:
            for one, other in compared:
                score = average(study, kept, kind, one, other)
                means.setdefault((kind, one, other), []).append(score)
        part = published.filter(pl.col("color") == color, pl.col("kind") == "sound")
        calls, changed = calls + close(study), changed + changes(study, part)
        models.append(explained(study))
        weights += [{"color": color, "way": way, "games": g[2][1]}
                    for way, g in study.guesses.items()]  # fmt: skip
        for few in STRICTER:  # not part of the rule, and added after the first results
            study.few = few
            calls += close(study)
            _, kept = scores(study)
            for one, other in ((FULL, OLD), (FULL, WITHOUT)):
                score = average(study, kept, "sound", one, other)
                stricter.setdefault((few, one, other), []).append(score)
        study.few = FEW
        t = study.trees["sound"]
        for start in study.starts("sound"):
            *halves, policy = study.solve("sound", start, FULL)
            lines += [
                {"color": color, "kind": "sound", "start": " ".join(start)} | x
                for x in tr.choices(t, study.games, study.views[2], policy, halves, start,
                                    study.pawns)
            ]  # fmt: skip
    gains = []
    every = {(kind, FEW, *x): found for (kind, *x), found in means.items()}
    every |= {("sound", *x): found for x, found in stricter.items()}
    for (kind, few, one, other), (white, black) in every.items():
        row = {"kind": kind, "least games": few, "chosen from": one, "over": other}
        row |= {"gain": (white[0] + black[0]) / 2, "error": np.hypot(white[1], black[1]) / 2}
        row |= {"white": white[0], "white error": white[1]}
        gains.append(row | {"black": black[0], "black error": black[1]})
    for name, table in (
        ("ways", rows), ("gains", gains), ("calls", calls), ("changed", changed),
        ("guesses", weights), ("lines", lines),
    ):  # fmt: skip
        pl.DataFrame(table, infer_schema_length=None).write_csv(
            out / f"{name}.csv", float_precision=3
        )
    pl.concat(models).write_csv(out / "explained.csv", float_precision=3)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["slim", "positions", "engine", "analyse"])
    parser.add_argument("--data", type=Path, default=Path("data/strong"))
    parser.add_argument("--raw", type=Path, help="counts of transpositions.py, for `slim`")
    parser.add_argument("--games", choices=list(LEAST), default="now", help="2025 or 2026")
    parser.add_argument("--policies", type=Path, help="folder with the published moves")
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--out", type=Path, default=Path("reports/strong"))
    args = parser.parse_args()
    match args.step:
        case "slim":
            slim(args.raw, args.data / args.games, LEAST[args.games])
        case "positions":
            positions(args.data)
        case "engine":
            part, parts = map(int, args.part.split("/"))
            engine(args.data, args.stockfish, (part, parts), args.processes)
        case "analyse":
            args.out.mkdir(parents=True, exist_ok=True)
            analyse(args.data, args.policies, args.reports, args.out)


if __name__ == "__main__":
    main()
