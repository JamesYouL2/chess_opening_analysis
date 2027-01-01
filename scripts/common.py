"""Do the repertoires rely on rarely played moves, and where is a common one as good?

limits.csv has the sound repertoires chosen again from moves that enough people play, scored in the
games of 2025 and of 2026 by the other half of the players, and by those new to the lines.

moves.csv compares each move of the published ones with the best sound move there that is played at
least twice as often, in the games that reach it, with the best moves after both. `promised` is the
gain in the games that the moves were chosen from, and the others are from other players.
sizes.csv shows whether moves with fewer games keep less of it, and costs.csv what a repertoire
would lose by all the more common moves that the rule below prefers.

Set before any result: a repertoire should use the more common move if the rarer one gains less
than half a point over it, or less than two standard errors, in 2025 and 2026 together, or if
players new to it lose by it. Results are points per 100 games beyond what the rating gap and the
color predict. Runs in .github/workflows/common.yml.
"""

import argparse
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path

import numpy as np
import polars as pl
import transpositions as tr

LIMITS = [0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 1]  # share of games there; 1: the most played only
LATER = 20  # games of an order of moves in 2026, to be followed
TWICE = 2  # times as often as the published move, for another to be more common
ENOUGH = 0.5  # points that a rarer move should gain
SIZES = [10_000, 100_000, 1_000_000]  # games of a move
SHARES = [0.02, 0.05, 0.1, 0.2]  # of the games there
SETS = ["2025", "2025 new", "2026", "2026 new"]

Moves = list[dict[str, tuple[int, int]]]


def limited(t: tr.Tree, every: tr.Total, share: float) -> Moves:
    """The moves that may be chosen: those played often enough, or else the most played sound one.

    The moves that begin a repertoire are not limited.
    """
    out = []
    for node, moves in enumerate(t.moves):
        if t.ply[node] < 2 or t.ply[node] % 2 != t.own or not moves:
            out.append(moves)
            continue
        fit = {m: x for m, x in moves.items() if every.count[x[1]] >= t.choice and t.sound(x[1])}
        kept = {m: x for m, x in fit.items() if every.played[x[0]] >= share * every.count[node]}
        if fit and not kept:
            top = max(fit, key=lambda m: every.played[fit[m][0]])
            kept = {top: fit[top]}
        out.append(kept)
    return out


def solve(t: tr.Tree, games: tr.Total, moves: Moves) -> tr.Policy:
    """The best of these moves in every position that can be reached, whatever the first ones."""
    every, t.moves = t.moves, moves
    try:
        return t.solve(games, ())
    finally:
        t.moves = every


def routes(t: tr.Tree) -> list[tuple[str, ...]]:
    """One order of moves to each position."""
    out: list[tuple[str, ...]] = [()] * len(t.name)
    for node, moves in enumerate(t.moves):  # in the order of their half-moves
        for move, (_, child) in moves.items():
            out[child] = out[child] or (*out[node], move)
    return out


def compared(t: tr.Tree, every: tr.Total, policy: tr.Policy, options: dict,
             published: pl.DataFrame) -> list[dict]:  # fmt: skip
    """Each published move, with the best sound one that is more common, if there is any."""
    where = {(p, x): i for i, (p, x) in enumerate(zip(t.ply, t.name, strict=True))}
    rows: dict[tuple, dict] = {}
    for row in published.iter_rows(named=True):
        line, move = row["after"] or "", row["move"]
        node = where.get((len(line.split()), tr.epd(line)))
        if node is None or len(line.split()) < len(row["start"].split()):
            continue
        if policy.get(node) != move:
            print(f"not as published: {line} {move}, {policy.get(node)}", flush=True)
            continue
        if (node, move) in rows:
            old = rows[node, move]
            old["starts"] += f", {row['start']}"
            old["reached"] = max(old["reached"], row["reached"])
            continue
        played = {m: every.played[edge] for m, (edge, _) in t.moves[node].items()}
        more = {m: v for m, v in options[node].items() if played[m] >= TWICE * played[move]}
        found = {"node": node, "after": line, "published": move, "reached": row["reached"]}
        found |= {"starts": row["start"], "share": played[move] / every.count[node]}
        found |= {"games": int(every.count[t.moves[node][move][1]]), "common": None}
        if more:
            best = max(more, key=lambda m: more[m])
            found |= {"common": best, "common share": played[best] / every.count[node]}
            found |= {"common games": int(every.count[t.moves[node][best][1]])}
            found |= {"promised": options[node][move] - more[best]}
            for name, m in (("pawns", move), ("common pawns", best)):
                found[name] = t.pawns.get(t.name[t.moves[node][m][1]])
        rows[node, move] = found
    return list(rows.values())


def together(one: tuple, other: tuple) -> tr.Score:
    """Two estimates as one, by how sure they are."""
    known = [(x, e) for x, e in (one, other) if x is not None and e]
    if not known:
        return float("nan"), float("nan")
    weights = [1 / e**2 for _, e in known]
    return sum(x * w for (x, _), w in zip(known, weights, strict=True)) / sum(weights), float(
        1 / np.sqrt(sum(weights))
    )


def verdict(row: dict) -> str:
    gain, error, new = row["gain"], row["error"], row["new gain"]
    if not gain >= ENOUGH:
        return "common: no real gain"
    if gain < 2 * error:
        return "common: not sure"
    if new < 0:
        return "common: not for new players"
    return "rare"


def sets(folder: Path, color: str, t: tr.Tree, lines: tr.Lines) -> Iterator[tuple]:
    """Each set of games with its tree, one at a time, as all of them do not fit in memory."""
    for name in ("all", "new"):
        yield (
            "2025" + name.removeprefix("all").replace("new", " new"),
            t,
            t.games(lines.sums[name]).views(),
        )
    lines.sums.clear()
    later = tr.read(folder / "later", "main", color, LATER)
    tree = tr.Tree(later, color)
    for name in ("all", "new"):
        yield (
            "2026" + name.removeprefix("all").replace("new", " new"),
            tree,
            tree.games(later.sums[name]).views(),
        )


def study(folder: Path, color: str, published: pl.DataFrame) -> tuple[list[dict], list[dict]]:
    case = tr.Case(folder, color)
    t = case.trees["sound"]
    case.trees.clear()
    for name in [x for x in case.lines.sums if x not in ("all", "new")]:
        del case.lines.sums[name]
    halves, _, every = t.games(case.lines.sums["all"]).views()
    policies = {
        x: [solve(t, half, limited(t, every, x)) for half in halves] for x in LIMITS
    }  # fmt: skip
    free = solve(t, every, t.moves)
    rows = compared(t, every, free, t.options, published)
    way = routes(t)
    starts = [x for x in tr.STARTS[color] if x and t.allows(x)]
    limits: dict[float, dict] = {x: {"color": color, "least share": x} for x in LIMITS}
    del halves, every
    for name, tree, views in sets(folder, color, t, case.lines):
        moved = {
            x: [
                p if tree is t
                else tr.located(tree, {f"{t.ply[i]} {t.name[i]}": m for i, m in p.items()})[0]
                for p in both
            ]
            for x, both in policies.items()
        }  # fmt: skip

        def average(x: float, than: float | None, games: tr.Total, i: int,
                    tree: tr.Tree = tree, moved: dict = moved) -> float:  # fmt: skip
            values = [
                tree.score(games, moved[x][i], s)
                - (0 if than is None else tree.score(games, moved[than][i], s))
                for s in starts
            ]
            return float(np.mean(values))

        for x in LIMITS:
            score = tr.tested(partial(average, x, None), views)
            limits[x] |= {name: score[0], f"{name} error": score[1]}
            score = tr.tested(partial(average, x, 0), views)
            limits[x] |= {f"{name} change": score[0], f"{name} change error": score[1]}

        def gain(a: tuple, b: tuple, games: tr.Total, i: int,
                 tree: tr.Tree = tree, moved: dict = moved) -> float:  # fmt: skip
            return tree.score(games, moved[0][i], a) - tree.score(games, moved[0][i], b)

        for row in rows:
            if row["common"] is None:
                continue
            a, b = ((*way[row["node"]], row[x]) for x in ("published", "common"))
            try:
                count = [int(views[2].count[tree.at(x)]) for x in (a, b)]
            except KeyError:
                count = [0, 0]
            run: Callable[[tr.Total, int], float] = partial(gain, a, b)
            score = tr.tested(run, views) if min(count) else (None, None)
            row |= {f"{name} games": count[0], name: score[0], f"{name} error": score[1]}
        del views
    for row in rows:
        if row["common"] is not None:
            for name, last in (("", ""), ("new ", " new")):
                both = ((row[f"{y}{last}"], row[f"{y}{last} error"]) for y in ("2025", "2026"))
                row[f"{name}gain"], row[f"{name}error"] = together(*both)
            row["verdict"] = verdict(row)
    return list(limits.values()), [{"color": color} | row for row in rows]


def sizes(moves: pl.DataFrame) -> pl.DataFrame:
    """How much of the promised gain is left in other games, by how common the move is."""
    used = moves.drop_nulls(["common", "2025", "2026"])
    rows = []
    for column, limits in (("games", SIZES), ("share", SHARES)):
        for low, high in zip([0, *limits], [*limits, np.inf], strict=True):
            part = used.filter(pl.col(column) >= low, pl.col(column) < high)
            row = {"by": column, "from": low, "below": high, "moves": len(part)}
            if len(part):
                row["promised"] = part["promised"].mean()
                for name in SETS:
                    known = part.drop_nulls(name)
                    row[name] = known[name].mean()
                    row[f"{name} error"] = np.sqrt((known[f"{name} error"] ** 2).sum()) / len(known)
                row["lean to common"] = (part["verdict"] != "rare").mean()
            rows.append(row)
    return pl.DataFrame(rows, infer_schema_length=None)


def costs(moves: pl.DataFrame, lines: pl.DataFrame) -> pl.DataFrame:
    """Points per 100 games that each repertoire loses by the common moves that are to be preferred.

    And what its other moves gain over more common ones. Each counts by how often it comes up.
    """
    known = moves.drop_nulls("common").select(
        "color", "after", "gain", "verdict", move="published"
    )  # fmt: skip
    lines = lines.filter(pl.col("kind") == "sound").with_columns(pl.col("after").fill_null(""))
    found = lines.join(known, on=["color", "after", "move"])
    rare = pl.col("verdict") == "rare"
    worth = pl.col("reached") * pl.col("gain")
    return (
        found.group_by("color", "start", maintain_order=True)
        .agg(
            (~rare).sum().alias("moves to change"), worth.filter(~rare).sum().alias("cost"),
            rare.sum().alias("rare moves to keep"), worth.filter(rare).sum().alias("worth"),
        )
    )  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["compare", "combine"])
    parser.add_argument("--data", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--color", choices=["white", "black"], default="white")
    parser.add_argument("--lines", type=Path, default=Path("reports/transpositions/lines.csv"))
    parser.add_argument("--out", type=Path, default=Path("reports/common"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.step == "compare":
        table = pl.read_csv(args.lines, infer_schema_length=None).filter(
            pl.col("color") == args.color, pl.col("kind") == "sound", pl.col("move").is_not_null()
        )
        limits, moves = study(args.data, args.color, table)
        pl.DataFrame(limits).write_csv(args.out / f"limits-{args.color}.csv", float_precision=3)
        pl.DataFrame(moves, infer_schema_length=None).drop("node").write_csv(
            args.out / f"moves-{args.color}.csv", float_precision=4
        )
    else:
        for name in ("limits", "moves"):
            files = [next(args.data.rglob(f"{name}-{x}.csv")) for x in ("white", "black")]
            table = pl.concat(
                [pl.read_csv(x, infer_schema_length=None) for x in files], how="diagonal_relaxed"
            )
            table.write_csv(args.out / f"{name}.csv")
            if name == "moves":
                sizes(table).write_csv(args.out / "sizes.csv", float_precision=3)
                lines = pl.read_csv(args.lines, infer_schema_length=None)
                costs(table, lines).write_csv(args.out / "costs.csv", float_precision=3)


if __name__ == "__main__":
    main()
