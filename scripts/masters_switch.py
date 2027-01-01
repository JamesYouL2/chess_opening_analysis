"""What if the blitz repertoires used the moves that masters clearly do better with?

Goes through the repertoires of `transpositions.py`, and looks for moves where masters clearly do
better with another one (`better` in `masters_database.py`). Everything is scored in blitz, where
the moves come from one half of the players and the scores from the other, and among masters.

switch.csv takes all of those moves, then finds new ones for the rest until masters have no more
objections. switch-moves.csv switches each alone: what that changes in the games that get there. It
is empty for moves that only come up after another switch. Both are for the sound repertoires.

hybrid.csv, hybrid-moves.csv and hybrid-lines.csv have a repertoire for both, for the page. It takes
such a move only if masters gain more by it than blitz players lose, in the games that get there.
Set before any result: both count equally.

`0` to `3` after a name are the levels of rating in `transpositions.py`, with the same moves.
"""

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl
from masters_database import ERAS, Era, better, load, result, together, value
from transpositions import LEVELS, Case, Games, Policy, Total, Tree, choices, tested

COMMON = 0.01  # share of a repertoire's games that a move has to be reached in, to be listed


def solve(t: Tree, games: Total, start: tuple[str, ...], fixed: Policy) -> Policy:
    """The best moves if those in `fixed` are given."""
    every = t.moves
    t.moves = [
        {fixed[node]: moves[fixed[node]]} if node in fixed else moves
        for node, moves in enumerate(every)
    ]
    try:
        return t.solve(games, start)
    finally:
        t.moves = every


def reached(t: Tree, every: Total, start: tuple[str, ...], policy: Policy) -> dict[int, float]:
    """The share of games in which a repertoire gets to each position, in their order."""
    share = [0.0] * len(t.name)
    share[0] = 1.0
    for node, moves in enumerate(t.moves):
        here, ply = share[node], t.ply[node]
        if not here:
            continue
        if ply < len(start):
            share[moves[start[ply]][1]] += here
        elif ply % 2 == t.own:
            if node in policy:
                share[moves[policy[node]][1]] += here
        elif every.count[node]:
            for edge, child in moves.values():
                share[child] += here * every.played[edge] / every.count[node]
    return {node: here for node, here in enumerate(share) if here}


def objections(
    t: Tree, views: tuple, start: tuple[str, ...], policy: Policy, whole: Era, eras: list[Era]
) -> dict[int, dict]:
    """Where masters clearly do better with another move, that is sound and common in blitz."""
    halves, _, every = views
    found = {}
    for node, share in reached(t, every, start, policy).items():
        move, moves = policy.get(node), t.moves[node]
        if move is None or move not in whole.moves.get(t.name[node], {}):
            continue
        row = better(t.name[node], move, whole, eras)
        if not row or row["better"] not in moves:
            continue
        both = [moves[x][1] for x in (move, row["better"])]
        common = all(half.count[child] >= t.choice for half in halves for child in both)
        if common and t.sound(both[1]):
            found[node] = {"move": move, "reached": share} | row
    return found


@dataclass
class Study:
    """One kind of repertoire, in the games of blitz and of masters."""

    case: Case
    kind: str
    t: Tree
    games: Games
    views: tuple
    levels: dict[str, tuple]
    both: Era
    eras: list[Era]
    random: list[Era]  # the games of masters with random results

    def solve(self, start: tuple[str, ...], fixed: Policy) -> tuple[Policy, list[Policy]]:
        """The moves that each half of the players would choose, and everyone."""
        halves = [solve(self.t, half, start, fixed) for half in self.views[0]]
        return solve(self.t, self.views[2], start, fixed), halves  # leaves everyone's options

    def objections(self, start: tuple[str, ...], policy: Policy) -> dict[int, dict]:
        return objections(self.t, self.views, start, policy, self.both, self.eras)

    def masters(self, start: tuple[str, ...], policy: Policy, than: Policy | None = None) -> tuple:
        """What a repertoire scores among masters, or how much more than another, and the error."""

        def score(era: Era) -> float:
            values = [
                value(era, list(start), self.t.own, None, named, 0)
                for named in (
                    {self.t.name[node]: move for node, move in x.items()}
                    for x in (policy, *([than] if than is not None else []))
                )
            ]
            return values[0] - sum(values[1:])

        return score(self.both), float(np.std([score(era) for era in self.random]))

    def blitz(
        self, name: str, run: Callable[[Total, int], float],
        start: tuple[str, ...] = (), node: int = 0, policy: Policy | None = None,
    ) -> dict:  # fmt: skip
        """`run` on all games and on each level, over the share that `policy` brings to `node`."""
        out = {}
        for level, views in {"": self.views, **self.levels}.items():
            share = reached(self.t, views[2], start, policy).get(node, 0) if policy else 1
            score, error = tested(run, views)
            out[f"{name}{level}"] = score / share if share else None
            out[f"{name}{level}_error"] = error / share if share else None
        return out

    def change(
        self, start: tuple[str, ...], one: Policy, other: Policy,
        node: int = 0, policy: Policy | None = None,
    ) -> dict:  # fmt: skip
        """What blitz players gain by fixing the moves of `other` in place of those of `one`."""
        a, b = self.solve(start, one)[1], self.solve(start, other)[1]
        return self.blitz(
            "change",
            lambda games, i: self.t.score(games, b[i], start) - self.t.score(games, a[i], start),
            start, node, policy,
        )  # fmt: skip


def prepare(case: Case, table: pl.DataFrame, draws: int, kind: str) -> Study:
    t = case.trees[kind]
    both = load(together(table), "both", case.color)
    eras = [load(table, era, case.color) for era in ERAS]
    plies = dict(table.group_by("before").agg(pl.col("ply").min()).iter_rows())
    rng = np.random.default_rng(1)
    random = [both.scramble(sorted(plies, key=lambda x: (plies[x], x)), rng) for _ in range(draws)]
    games = t.games(case.lines.sums["all"])
    levels = {
        f" {level}": t.games(case.lines.sums[f"level {level}"]).views()
        for level in range(len(LEVELS) + 1)
        if f"level {level}" in case.lines.sums
    }
    return Study(case, kind, t, games, games.views(), levels, both, eras, random)


def names(case: Case, t: Tree) -> dict[int, str]:
    """A move order to each position, the most common one."""
    first: dict[int, str] = {}
    for i in np.argsort(-case.lines.sums["all"][0].sum(axis=1), kind="stable"):
        first.setdefault(int(t.node[i]), case.lines.names[i])
    return first


def switch(study: Study) -> dict[str, list[dict]]:
    """Every move that masters clearly do better with."""
    t, first = study.t, names(study.case, study.t)
    scores, moves = [], []
    for start in filter(None, study.case.starts(study.kind)):
        known = {"color": study.case.color, "start": " ".join(start)}
        plain, before = study.solve(start, {})
        now, asked, fixed = plain, {}, {}
        while new := {
            node: row for node, row in study.objections(start, now).items() if node not in fixed
        }:
            asked |= new
            fixed |= {node: row["better"] for node, row in new.items()}
            now = study.solve(start, fixed)[0]
        score = tested(lambda games, i, p=before, s=start: t.score(games, p[i], s), study.views)
        row = known | {"switched": len(fixed), "blitz": score[0], "blitz_error": score[1]}
        row |= study.change(start, {}, fixed) | {"masters": study.masters(start, plain)[0]}
        gain = study.masters(start, now, plain)
        scores.append(row | {"masters_change": gain[0], "masters_change_error": gain[1]})
        print(scores[-1], flush=True)
        for node, row in sorted(asked.items(), key=lambda x: -x[1]["reached"]):
            if row["reached"] < COMMON:
                continue
            ways = {node: row["move"]}, {node: row["better"]}
            costs = study.change(start, *ways, node, plain)
            if plain.get(node) != row["move"]:  # it came up only after another switch
                costs = dict.fromkeys(costs)
            moves.append(known | {"after": first[node]} | row | costs)
    return {"switch": scores, "switch-moves": moves}


def hybrid(study: Study) -> dict[str, list[dict]]:
    """Only the moves that gain masters more than they cost blitz players."""
    t, case, first = study.t, study.case, names(study.case, study.t)
    scores, moves, lines = [], [], []
    for start in filter(None, case.starts(study.kind)):
        known = {"color": case.color, "kind": study.kind, "start": " ".join(start)}
        plain = mix = study.solve(start, {})[0]
        settled, taken = {}, {}
        while new := {
            node: row for node, row in study.objections(start, mix).items() if node not in settled
        }:
            node = min(new)  # the earliest first, as the later ones depend on it
            row = new[node]
            ways = [settled | {node: row[x]} for x in ("move", "better")]
            cost = study.change(start, *ways, node, mix)
            row |= {"change": cost["change"], "change_error": cost["change_error"]}
            row["taken"] = row["by"] + row["change"] > 0
            settled = ways[row["taken"]]
            taken[node] = row
            mix = study.solve(start, settled)[0]
            moves.append(known | {"after": first[node]} | row)
        kept = {node: move for node, move in settled.items() if taken[node]["taken"]}
        mix, alone = study.solve(start, kept)
        every = study.views[2]
        row: dict = known | {"switched": len(kept)}
        row |= study.blitz("blitz", lambda games, i, p=alone, s=start: t.score(games, p[i], s))
        row |= study.change(start, {}, kept)
        row["pawns"] = t.reached(every, mix, start, case.pawns)
        for name, args in (
            ("plain", (plain,)), ("masters", (mix,)), ("masters_change", (mix, plain)),
        ):  # fmt: skip
            row[name], row[f"{name}_error"] = study.masters(start, *args)
        row["masters_usual"] = value(study.both, list(start), -1, None, None, 0)
        scores.append(row)
        print(row, flush=True)
        study.solve(start, kept)  # the options that `choices` lists
        instead = {first[node]: taken[node]["move"] for node in kept}
        for line in choices(t, study.games, every, mix, alone, start, case.pawns):
            own = line["move"] is not None
            node = t.at(tuple(line["after"].split())) if own else -1
            found = result(t.name[node], line["move"], study.both, study.eras) if own else {}
            line["instead"] = instead.get(first[node]) if own else None
            lines.append(known | line | {f"masters_{k}": v for k, v in found.items()})
    return {"hybrid": scores, "hybrid-moves": moves, "hybrid-lines": lines}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--color", choices=["white", "black"], required=True)
    parser.add_argument("--folder", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--table", type=Path, default=Path("data/masters/database.parquet"))
    parser.add_argument("--draws", type=int, default=100)
    parser.add_argument("--out", type=Path, default=Path("reports/masters"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    case = Case(args.folder, args.color)
    del case.trees["by order"]  # it takes memory
    table = pl.read_parquet(args.table)
    tables: dict[str, list[dict]] = {}
    for kind in ("sound", "best"):
        study = prepare(case, table, args.draws, kind)
        for name, rows in (hybrid(study) | (switch(study) if kind == "sound" else {})).items():
            tables.setdefault(name, []).extend(rows)
        del study
    for name, rows in tables.items():
        found = pl.DataFrame(rows, infer_schema_length=None)
        found.write_csv(args.out / f"{name}-{args.color}.csv", float_precision=4)


if __name__ == "__main__":
    main()
