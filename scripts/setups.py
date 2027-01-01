"""Which opening setups are worth the most, and for how few moves to learn?

Each setup gives some moves of a sound repertoire, such as 2.Nc3 and 3.Bf4 for the Jobava London.
The other moves are those of the page (swap.py): the best sound ones, and a common one where a
rarer one is not clearly better. So two setups differ only by what they stand for.

setups.csv has each one's score, chosen on half of the players and scored on the others, for the
games of 2025 and of 2026, for players new to the lines, by level, and among masters. `behind` is
how much less it scores than the first setup of its group. `learn 5` is the score of a player who
knows only the 5 moves that come up most, and plays as people usually do from there on. The moves
that a setup starts with are not counted.

Set before any result: a setup is better than another if it is ahead in both years, and by two
standard errors in 2025. Results are points per 100 games beyond what the rating gap and the color
predict. Runs in .github/workflows/setups.yml.
"""

import argparse
from contextlib import suppress
from functools import partial
from pathlib import Path

import polars as pl
import transpositions as tr
from masters_switch import prepare, reached
from swap import DRAWS, Leaning, located, moved, sets

LEARN = [5, 10, 20, 40]
CLASSICAL = {
    "e4 e5 Nf3 Nc6 Bb5": "a6", "e4 e5 Nf3 Nc6 Bc4": "Bc5", "e4 e5 Nf3 Nc6 d4": "exd4",
}  # fmt: skip
GAMBIT = {x: "c4" for x in ("d4 d5", "d4 Nf6", "d4 e6", "d4 c6")}
LONDON = {x: "Bf4" for x in ("d4 d5", "d4 Nf6", "d4 e6", "d4 c6")}
JOBAVA = {
    "d4 d5": "Nc3", "d4 d5 Nc3 Nf6": "Bf4", "d4 d5 Nc3 e6": "Bf4", "d4 d5 Nc3 c6": "Bf4",
    "d4 Nf6": "Nc3", "d4 e6": "Nc3", "d4 c6": "Nc3",
}  # fmt: skip
INDIAN = {f"d4 Nf6 {x}": "g6" for x in ("c4", "Nf3", "Bf4", "e3")}
KINGS = INDIAN | {
    "d4 Nf6 c4 g6 Nc3": "Bg7", "d4 Nf6 c4 g6 Nf3": "Bg7", "d4 Nf6 c4 g6 Nc3 Bg7 e4": "d6",
    "d4 Nf6 c4 g6 Nc3 Bg7 Nf3": "d6",
}  # fmt: skip
# By group: the name, the moves it starts with, and its move after each of these lines. The first
# of a group is what the others are compared with.
SETUPS: dict[str, dict[str, list[tuple[str, str, dict[str, str]]]]] = {
    "white": {
        "First move": [
            ("1.d4", "d4", {}), ("1.e4", "e4", {}), ("1.Nf3", "Nf3", {}), ("1.c4", "c4", {}),
        ],
        "With 1.d4": [
            ("Page: 2.c4, or 2.Nc3 against 1...Nf6", "d4", {}),
            ("Queen's Gambit: 2.c4 always", "d4", GAMBIT),
            ("Catalan: 2.c4, then g3", "d4",
             GAMBIT | {"d4 d5 c4 e6": "g3", "d4 Nf6 c4 e6": "g3", "d4 Nf6 c4 g6": "g3"}),
            ("Jobava London: 2.Nc3, then Bf4", "d4", JOBAVA),
            ("London: 2.Bf4 always", "d4", LONDON),
            ("2.Bf4, or 2.Nc3 against 1...Nf6", "d4", LONDON | {"d4 Nf6": "Nc3"}),
        ],
        "With 1.d4 d5": [
            ("Queen's Gambit: 2.c4", "d4 d5 c4", {}),
            ("Jobava London: 2.Nc3, then Bf4", "d4 d5 Nc3", JOBAVA),
            ("London: 2.Bf4", "d4 d5 Bf4", {}), ("2.Nf3", "d4 d5 Nf3", {}),
        ],
        "With 1.d4 Nf6": [
            ("2.Nc3", "d4 Nf6 Nc3", {}), ("2.c4", "d4 Nf6 c4", {}),
            ("London: 2.Bf4", "d4 Nf6 Bf4", {}),
            ("Trompowsky: 2.Bg5", "d4 Nf6 Bg5", {}), ("2.Nf3", "d4 Nf6 Nf3", {}),
        ],
    },
    "black": {
        "Against 1.e4": [
            ("1...e5", "e4 e5", {}), ("1...e5, classical", "e4 e5", CLASSICAL),
            ("Caro-Kann: 1...c6", "e4 c6", {}), ("French: 1...e6", "e4 e6", {}),
            ("Scandinavian: 1...d5", "e4 d5", {}), ("Sicilian: 1...c5", "e4 c5", {}),
        ],
        "Against 1.d4": [
            ("1...c5, then the Benko", "d4 c5", {}),
            ("1...Nf6, then the Benko", "d4 Nf6", {"d4 Nf6 c4": "c5", "d4 Nf6 c4 c5 d5": "b5"}),
            ("King's Indian", "d4 Nf6", KINGS),
            ("Grünfeld", "d4 Nf6", INDIAN | {"d4 Nf6 c4 g6 Nc3": "d5"}),
            ("Nimzo-Indian", "d4 Nf6", {"d4 Nf6 c4": "e6", "d4 Nf6 c4 e6 Nc3": "Bb4"}),
            ("Queen's Gambit Accepted", "d4 d5", {"d4 d5 c4": "dxc4"}),
            ("Queen's Gambit Declined", "d4 d5", {"d4 d5 c4": "e6"}),
            ("Slav", "d4 d5", {"d4 d5 c4": "c6"}),
        ],
        "Against 1.d4 Nf6 2.c4": [
            ("Benko: 2...c5 3.d5 b5", "d4 Nf6 c4 c5", {"d4 Nf6 c4 c5 d5": "b5"}),
            ("King's Indian", "d4 Nf6 c4 g6", KINGS),
            ("Grünfeld", "d4 Nf6 c4 g6", {"d4 Nf6 c4 g6 Nc3": "d5"}),
            ("Nimzo-Indian", "d4 Nf6 c4 e6", {"d4 Nf6 c4 e6 Nc3": "Bb4"}),
            ("Old Indian: 2...d6", "d4 Nf6 c4 d6", {}),
        ],
        "Against 1.d4 d5 2.c4": [
            ("Queen's Gambit Accepted", "d4 d5 c4 dxc4", {}), ("Slav", "d4 d5 c4 c6", {}),
            ("Queen's Gambit Declined", "d4 d5 c4 e6", {}),
        ],
    },
}  # fmt: skip


def given(t: tr.Tree, every: tr.Total, moves: dict[str, str]) -> tuple[tr.Policy, str | None]:
    """The setup's moves by position, and those that are not sound or not common enough."""
    out, bad = {}, []
    for line, move in moves.items():
        node = t.at(tuple(line.split()))
        child = t.moves[node].get(move, (0, -1))[1]
        if child < 0 or every.count[child] < t.choice or not t.sound(child):
            bad.append(f"{line} {move}")
        else:
            out[node] = move
    return out, ", ".join(bad) or None


def first(
    t: tr.Tree, every: tr.Total, start: tuple[str, ...], policy: tr.Policy, n: int
) -> set[int]:
    """The positions with the n moves that come up most, after those of the start."""
    share = reached(t, every, start, policy)
    own = [x for x in share if x in policy and t.ply[x] >= len(start)]
    return set(sorted(own, key=lambda x: (-share[x], x))[:n])


def measure(study: Leaning, games: dict[str, tuple[tr.Tree, tuple]], color: str) -> list[dict]:
    t, every = study.t, study.views[2]
    rows = []
    for group, setups in SETUPS[color].items():
        base: tuple | None = None
        for name, line, moves in setups:
            start = tuple(line.split())
            fixed, left_out = given(t, every, moves)
            policy, alone = study.solve(start, fixed)
            row: dict = {"color": color, "group": group, "setup": name, "start": line}
            row |= {"sound": t.allows(start), "left out": left_out}
            row["games"] = int(every.count[t.at(start)])
            row["usual"] = tr.compare(t, start, study.views)[0]
            base = base or (start, alone)

            for year, (tree, views) in games.items():
                mine, other = ([moved(t, tree, x) for x in y] for y in (alone, base[1]))

                def behind(
                    g: tr.Total, i: int, tree: tr.Tree = tree, mine: list = mine,
                    other: list = other, than: tuple = base[0], start: tuple = start,
                ) -> float:  # fmt: skip
                    return tree.score(g, other[i], than) - tree.score(g, mine[i], start)

                row[year], row[f"{year} error"] = tr.compare(tree, start, views, mine)
                row[f"{year} behind"], row[f"{year} behind error"] = tr.tested(behind, views)
            for level, views in study.levels.items():
                row[f"level{level}"], row[f"level{level} error"] = tr.compare(
                    t, start, views, alone
                )
            for n in LEARN:
                known = first(t, every, start, policy, n)
                some = [{x: m for x, m in y.items() if x in known} for y in alone]
                row[f"learn {n}"] = tr.tested(partial(play, t, some, start), study.views)[0]
            row["pawns"] = t.reached(every, policy, start, study.case.pawns)
            row["masters"], row["masters error"] = None, None
            with suppress(KeyError):  # masters never play it
                row["masters"], row["masters error"] = study.masters(start, policy)
            rows.append(row)
            print(row, flush=True)
    return rows


def play(t: tr.Tree, some: list[tr.Policy], start: tuple, games: tr.Total, i: int) -> float:
    return t.score(games, some[i], start)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["measure", "combine"])
    parser.add_argument("--color", choices=["white", "black"], default="white")
    parser.add_argument("--data", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--judged", type=Path, default=Path("parts"), help="results of swap.py")
    parser.add_argument("--table", type=Path, default=Path("data/masters/database.parquet"))
    parser.add_argument("--out", type=Path, default=Path("reports/setups"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.step == "measure":
        case = tr.Case(args.data, args.color)
        del case.trees["by order"]
        path = next(args.judged.rglob(f"judged-{args.color}.csv"))
        judged = pl.read_csv(path, infer_schema_length=None)
        study = Leaning(**vars(prepare(case, pl.read_parquet(args.table), DRAWS, "sound")))
        study.lean(located(study.t, judged, "sound"))
        rows = measure(study, sets(args.data, case), args.color)
        pl.DataFrame(rows, infer_schema_length=None).write_csv(
            args.out / f"setups-{args.color}.csv", float_precision=4
        )
    else:
        files = [next(args.data.rglob(f"setups-{x}.csv")) for x in ("white", "black")]
        tables = [pl.read_csv(x, infer_schema_length=None) for x in files]
        pl.concat(tables, how="diagonal_relaxed").write_csv(args.out / "setups.csv")


if __name__ == "__main__":
    main()
