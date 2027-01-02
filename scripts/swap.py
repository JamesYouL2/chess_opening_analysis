"""The repertoires on the page, with a more common move wherever a rarer one is not clearly better.

    judge     the rule of common.py on every position, also those that no repertoire reached so far
    apply     the repertoires with the common moves it prefers, and all else as it was, for the page
    combine   one table for both colors (--data is the folder with the results)

Where gambits are allowed the rule depends on how rare a move is. One that under `RARE` of the
players there choose has to pass the same test as a sound one. A more common one only has to be
ahead, as the full rule cost up to 0.7 points there, and some repertoires would have scored less
than the sound ones. That part was set after seeing what the full rule does.

judged.csv has each move that gives way to a more common one, where the page shows it. The follow-up
to a common move is the best one there, unless the rule prefers a more common one again. Moves are
not chosen anew because of a change, so a repertoire differs from that of transpositions.py only
where the rule says so.

changes.csv has what the repertoires gain or lose by it, in the games of 2025 and of 2026. The other
tables are as in `reports/transpositions` and `reports/masters`, with the same names.
"""

import argparse
import gc
from functools import partial
from pathlib import Path

import polars as pl
import transpositions as tr
from common import LATER, TWICE, routes, together, verdict
from masters_database import blitz, position
from masters_switch import Study, hybrid, names, prepare

KINDS = ("sound", "best")
RARE = 0.05  # share of the games there; common.py found that less can be left out at little cost
DRAWS = 100  # random results among masters, for the errors
TABLES = ["changes", "repertoires", "levels", "lines", "hybrid", "hybrid-moves", "hybrid-lines"]


def pairs(t: tr.Tree, every: tr.Total, best: tr.Policy) -> dict[int, tuple[str, str]]:
    """The best move and the best more common one, in each position that has both.

    The first move is what a repertoire is for, so it stays. `t` still has the options of `best`.
    """
    out = {}
    for node, move in best.items():
        played = {m: every.played[edge] for m, (edge, _) in t.moves[node].items()}
        options = t.options[node]
        more = [m for m in options if played[m] >= TWICE * played[move]]
        if more and t.ply[node]:
            out[node] = move, max(more, key=lambda m: options[m])
    return out


def moved(t: tr.Tree, tree: tr.Tree, policy: tr.Policy) -> tr.Policy:
    """A policy for the same positions in another set of games."""
    if tree.names is t.names:
        return policy
    return tr.located(tree, {f"{t.ply[i]} {t.name[i]}": move for i, move in policy.items()})[0]


def sets(folder: Path, case: tr.Case) -> dict[str, tuple[tr.Tree, tuple]]:
    """The games of both years, of everyone and of those new to the lines. Each with its tree."""
    t = case.trees["sound"]
    later = tr.read(folder / "later", "main", case.color, LATER)
    tree = tr.Tree(later, case.color)
    out = {}
    for year, where, sums in (("2025", t, case.lines.sums), ("2026", tree, later.sums)):
        for name, last in (("all", ""), ("new", " new")):
            out[year + last] = where, where.games(sums[name]).views()
    return out


def scored(
    t: tr.Tree, games: dict[str, tuple[tr.Tree, tuple]], halves: list[tr.Policy],
    found: dict[int, tuple[str, str]],
) -> dict[int, dict]:  # fmt: skip
    """Each pair's gain in each set of games, and the verdict."""
    way = routes(t)
    rows: dict[int, dict] = {node: {} for node in found}
    for name, (tree, views) in games.items():
        after = [moved(t, tree, x) for x in halves]

        def gain(
            a: tuple, b: tuple, g: tr.Total, i: int, tree: tr.Tree = tree, after: list = after
        ) -> float:
            return tree.score(g, after[i], a) - tree.score(g, after[i], b)

        for node, both in found.items():
            a, b = ((*way[node], move) for move in both)
            try:
                known = min(views[2].count[tree.at(x)] for x in (a, b)) > 0
            except KeyError:
                known = False
            score = tr.tested(partial(gain, a, b), views) if known else (None, None)
            rows[node] |= {name: score[0], f"{name} error": score[1]}
        print(name, len(found), flush=True)
    for row in rows.values():
        for name, last in (("", ""), ("new ", " new")):
            both = ((row[f"{y}{last}"], row[f"{y}{last} error"]) for y in ("2025", "2026"))
            row[f"{name}gain"], row[f"{name}error"] = together(*both)
        row["verdict"] = verdict(row)
    return rows


def gives_way(kind: str, row: dict, share: float) -> bool:
    """Whether a more common move replaces one that this share of the players there choose."""
    if kind == "sound" or share < RARE:
        return row["verdict"] != "rare"
    return not row["gain"] > 0


def judge(folder: Path, color: str) -> tuple[list[dict], list[dict]]:
    """The moves that give way, and what each repertoire loses or gains by all of them."""
    case = tr.Case(folder, color)
    case.trees.pop("by order", None)
    games = sets(folder, case)
    judged, changes = [], []
    for kind in KINDS:
        t, first = case.trees[kind], names(case, case.trees[kind])
        halves, _, every = games["2025"][1]
        alone = [t.solve(half, ()) for half in halves]
        best = t.solve(every, ())  # last, as `pairs` needs its options
        found = pairs(t, every, best)
        rows = {}
        for node, row in scored(t, games, alone, found).items():
            move, common = found[node]
            share = [every.played[t.moves[node][m][0]] / every.count[node] for m in (move, common)]
            if not gives_way(kind, row, share[0]):
                continue
            rows[node] = row
            known = {"color": color, "kind": kind, "ply": t.ply[node], "epd": t.name[node]}
            known |= {"after": first[node], "move": move, "common": common}
            judged.append(known | {"share": share[0], "common share": share[1]} | row)
        common = {node: found[node][1] for node in rows}
        for start in filter(None, case.starts(kind)):
            row: dict = {"color": color, "kind": kind, "start": " ".join(start)}
            for name, (tree, views) in games.items():
                was = [moved(t, tree, x) for x in alone]
                now = [moved(t, tree, x | common) for x in alone]
                score = tr.tested(partial(tr.gain, tree, start, now, was), views)
                row |= {name: score[0], f"{name} error": score[1]}
            changes.append(row)
            print(row, flush=True)
    return judged, changes


class Leaning(Study):
    """Repertoires with the given common moves. Nothing else is chosen anew because of a change."""

    def lean(self, common: tr.Policy) -> "Leaning":
        self.alone = [self.t.solve(half, ()) | common for half in self.views[0]]
        self.best = self.t.solve(self.views[2], ()) | common
        self.choices = self.t.options
        for node, move in common.items():  # rarer moves that seem much better are not as good
            near, worth = self.choices[node], self.choices[node][move]
            self.choices[node] = {m: v for m, v in near.items() if v - worth < tr.CLOSE}
        return self

    def solve(self, start: tuple[str, ...], fixed: tr.Policy) -> tuple[tr.Policy, list[tr.Policy]]:
        self.t.options = self.choices | {node: {move: 0.0} for node, move in fixed.items()}
        return self.best | fixed, [x | fixed for x in self.alone]


def located(t: tr.Tree, judged: pl.DataFrame, kind: str) -> tr.Policy:
    where = {(p, x): i for i, (p, x) in enumerate(zip(t.ply, t.name, strict=True))}
    rows = judged.filter(kind=kind).select("ply", "epd", "common").iter_rows()
    return {where[ply, name]: move for ply, name, move in rows}


def blitz_tables(study: Leaning, published: pl.DataFrame) -> dict[str, list[dict]]:
    """Scores, by level too, and the moves. The errors are at least the published ones."""
    t, case = study.t, study.case
    every = study.views[2]
    out: dict[str, list[dict]] = {"repertoires": [], "levels": [], "lines": []}
    for start in filter(None, case.starts(study.kind)):
        known = {"color": case.color, "kind": study.kind, "start": " ".join(start)}
        old = published.filter(**known).row(0, named=True)
        policy, alone = study.solve(start, {})
        score, error = tr.compare(t, start, study.views, alone)
        row = known | {"repertoire": score, "error": max(error, old["error"])}
        row |= {"published": old["repertoire"], "usual_play": old["usual_play"]}
        out["repertoires"].append(row | {"pawns": t.reached(every, policy, start, case.pawns)})
        for level, views in study.levels.items():
            score, error = tr.compare(t, start, views, alone)
            row = known | {"level": tr.LEVEL_NAMES[int(level)], "repertoire": score}
            out["levels"].append(row | {"repertoire_error": error})
        for line in tr.choices(t, study.games, every, policy, alone, start, case.pawns):
            out["lines"].append(known | line)
    return out


def combine(data: Path, out: Path) -> None:
    """Both colors, and of the judged moves only those in positions that the page shows."""

    def both(name: str) -> pl.DataFrame:
        files = [next(data.rglob(f"{name}-{color}.csv")) for color in ("white", "black")]
        found = [pl.read_csv(x, infer_schema_length=None) for x in files]
        return pl.concat(found, how="diagonal_relaxed")

    tables = {name: both(name) for name in [*TABLES, "blitz-moves"]}
    places = ["color", "kind", "after"]
    lines = pl.concat([tables["lines"].select(places), tables["hybrid-lines"].select(places)])
    shown = {(color, kind, position(after)) for color, kind, after in lines.unique().iter_rows()}
    judged = both("judged")
    use = [x in shown for x in judged.select("color", "kind", "epd").iter_rows()]
    tables["judged"] = judged.filter(pl.Series(use))
    for name, table in tables.items():
        table.write_csv(out / f"{name}.csv", float_precision=4)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["judge", "apply", "combine"])
    parser.add_argument("--data", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--color", choices=["white", "black"], default="white")
    parser.add_argument("--table", type=Path, default=Path("data/masters/database.parquet"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--out", type=Path, default=Path("reports/page"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    def write(name: str, rows: list[dict]) -> None:
        table = pl.DataFrame(rows, infer_schema_length=None)
        table.write_csv(args.out / f"{name}-{args.color}.csv", float_precision=4)

    if args.step == "judge":
        judged, changes = judge(args.data, args.color)
        write("judged", judged)
        write("changes", changes)
    elif args.step == "apply":
        judged = pl.read_csv(args.out / f"judged-{args.color}.csv", infer_schema_length=None)
        published = pl.read_csv(args.reports / "transpositions/repertoires.csv")
        masters = pl.read_parquet(args.table)
        case = tr.Case(args.data, args.color)
        del case.trees["by order"]
        tables: dict[str, list[dict]] = {}
        for kind in KINDS:
            study = Leaning(**vars(prepare(case, masters, DRAWS, kind)))
            study.lean(located(study.t, judged, kind))
            for name, rows in (blitz_tables(study, published) | hybrid(study)).items():
                tables.setdefault(name, []).extend(rows)
            del study
            gc.collect()
        for name, rows in tables.items():
            write(name, rows)
        lines = pl.DataFrame(tables["lines"], infer_schema_length=None)
        write("blitz-moves", blitz(masters, lines, (args.color,)).to_dicts())
    else:
        combine(args.data, args.out)


if __name__ == "__main__":
    main()
