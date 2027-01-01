"""What if the blitz repertoires used the moves that masters clearly do better with?

Goes through each sound repertoire of `transpositions.py`, and wherever masters clearly do better
with another move (`better` in `masters_database.py`), switches to it. Then finds new moves for the
rest, until masters have no more objections. Both versions are scored in blitz, where the moves come
from one half of the players and the scores from the other, and among masters.

switch.csv has a row per repertoire, and switch-moves.csv one per move, each switched alone: what
that changes in the games that get there. It is empty for moves that only come up after another
switch.

hybrid.csv and hybrid-moves.csv have a repertoire for both: it takes such a move only if masters gain
more by it than blitz players lose, in the games that get there. Set before any result: both count
equally.

`change 0` to `change 3` are for the levels of rating in `transpositions.py`, with the same moves.
"""

import argparse
from pathlib import Path

import numpy as np
import polars as pl
from masters_database import ERAS, Era, better, load, together, value
from transpositions import LEVELS, Case, Policy, Total, Tree, tested

COMMON = 0.01  # share of a repertoire's games that a move has to be reached in, to be listed
SHOWN = 0.03  # the same for the moves of the hybrid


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


def switch(
    case: Case, table: pl.DataFrame, draws: int, kind: str = "sound"
) -> dict[str, list[dict]]:
    t = case.trees[kind]
    views = t.games(case.lines.sums["all"]).views()
    halves, _, every = views
    levels = {
        f" {level}": t.games(case.lines.sums[f"level {level}"]).views()
        for level in range(len(LEVELS) + 1)
        if f"level {level}" in case.lines.sums
    }
    both = load(together(table), "both", case.color)
    eras = [load(table, era, case.color) for era in ERAS]
    plies = dict(table.group_by("before").agg(pl.col("ply").min()).iter_rows())
    rng = np.random.default_rng(1)
    random = [both.scramble(sorted(plies, key=lambda x: (plies[x], x)), rng) for _ in range(draws)]
    first: dict[int, str] = {}  # a move order to each position, the most common one
    for i in np.argsort(-case.lines.sums["all"][0].sum(axis=1), kind="stable"):
        first.setdefault(int(t.node[i]), case.lines.names[i])

    scores, moves, hybrids, hybrid_moves = [], [], [], []
    for start in filter(None, case.starts(kind)):
        known = {"color": case.color, "start": " ".join(start)}
        plain = solve(t, every, start, {})

        def masters(era: Era, policy: Policy, start=start) -> float:
            named = {t.name[node]: move for node, move in policy.items()}
            return value(era, list(start), t.own, None, named, 0)

        def change(one: Policy, other: Policy, node: int = 0, start=start, plain=plain) -> dict:
            """What blitz players gain by choosing one move in place of another, at `node`."""
            a, b = ([solve(t, half, start, x) for half in halves] for x in (one, other))
            out = {}
            for name, some in {"": views, **levels}.items():
                share = reached(t, some[2], start, plain).get(node, 0)
                gain, error = tested(
                    lambda games, i: t.score(games, b[i], start) - t.score(games, a[i], start),
                    some,
                )
                out[f"change{name}"] = gain / share if share else None
                out[f"change{name}_error"] = error / share if share else None
            return out

        now = plain
        asked: dict[int, dict] = {}
        fixed: Policy = {}
        while new := objections(t, views, start, now, both, eras):
            new = {node: row for node, row in new.items() if node not in fixed}
            if not new:
                break
            asked |= new
            fixed |= {node: row["better"] for node, row in new.items()}
            now = solve(t, every, start, fixed)
        before = [solve(t, half, start, {}) for half in halves]
        score = tested(lambda games, i, p=before, s=start: t.score(games, p[i], s), views)
        level = masters(both, plain)
        chance = [masters(x, now) - masters(x, plain) for x in random]
        row = known | {"switched": len(fixed), "blitz": score[0], "blitz_error": score[1]}
        row |= change({}, fixed) | {"masters": level}
        row |= {"masters_change": masters(both, now) - level}
        scores.append(row | {"masters_change_error": np.std(chance)})
        print(scores[-1], flush=True)

        mix, settled, taken = plain, {}, {}
        while new := {
            node: row
            for node, row in objections(t, views, start, mix, both, eras).items()
            if node not in settled
        }:
            node = min(new)  # the earliest first, as the later ones depend on it
            old, better_move = ({**settled, node: new[node][x]} for x in ("move", "better"))
            gain = change(old, better_move, node, plain=mix)["change"]
            taken[node] = new[node] | {"change": gain, "taken": new[node]["by"] + gain > 0}
            settled = better_move if taken[node]["taken"] else old
            mix = solve(t, every, start, settled)
        kept = {node: move for node, move in settled.items() if taken[node]["taken"]}
        chance = [masters(x, mix) - masters(x, plain) for x in random]
        row = known | {"switched": len(kept), "blitz": score[0], "blitz_error": score[1]}
        row |= change({}, kept) | {"masters": level, "masters_change": masters(both, mix) - level}
        hybrids.append(row | {"masters_change_error": np.std(chance)})
        print("hybrid", hybrids[-1], flush=True)
        for node, share in reached(t, every, start, mix).items():
            if node in mix and share >= SHOWN:
                asked_for = taken.get(node, {})
                hybrid_moves.append(
                    known
                    | {"after": first[node], "move": mix[node], "reached": share}
                    | {"taken": asked_for.get("taken"), "blitz_move": asked_for.get("move")}
                    | {"masters_move": asked_for.get("better"), "by": asked_for.get("by")}
                    | {"by_error": asked_for.get("by_error"), "change": asked_for.get("change")}
                )
        for node, row in sorted(asked.items(), key=lambda x: -x[1]["reached"]):
            if row["reached"] >= COMMON:
                both_ways = ({node: row["move"]}, {node: row["better"]})
                costs = change(*both_ways, node)
                if plain.get(node) != row["move"]:  # it came up only after another switch
                    costs = dict.fromkeys(costs)
                moves.append(known | {"after": first[node]} | row | costs)
    return {
        "switch": scores,
        "switch-moves": moves,
        "hybrid": hybrids,
        "hybrid-moves": hybrid_moves,
    }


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
    case.trees = {"sound": case.trees["sound"]}  # the others take memory
    tables = switch(case, pl.read_parquet(args.table), args.draws)
    for name, rows in tables.items():
        found = pl.DataFrame(rows, infer_schema_length=None)
        found.write_csv(args.out / f"{name}-{args.color}.csv", float_precision=3)


if __name__ == "__main__":
    main()
