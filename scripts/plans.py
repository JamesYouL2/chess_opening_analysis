"""What setups players choose, whether each has one plan, and which are worth the most.

The method is in reports/setups.md, and was written before any result. Needs the boards of
`boards.py` and the local sample of games. `define` tries several definitions of a setup without
looking at results, and `measure` tells what the setups of the best one are worth.
"""

import argparse
import json
from collections.abc import Callable, Iterator
from itertools import pairwise
from pathlib import Path

import duckdb
import numpy as np
import polars as pl
from scipy.sparse import csr_matrix
from scipy.stats import norm
from sklearn.cluster import MiniBatchKMeans

KINDS = ("pawns", "knights", "bishops", "queens")  # of a setup
MOVED = ("pawns", "knights", "bishops", "rooks", "queens", "kings")  # of a plan
GROUPS = [24, 48, 96]  # most common setups told apart; the first decides
CHOICE = [
    "opening, 2 moves",
    "opening, 4 moves",
    "own pawns",
    "own pawns and bishops",
    "own pieces",
]
BOTH = "both sides' pawns"
FILES = 0x3C3C3C3C3C3C3C3C  # c to f
FIT = 300_000  # sides to form the groups of pieces from
CHUNK = 100_000
GAP = 400
VALUE = {"pawns": 1, "knights": 3, "bishops": 3, "rooks": 5, "queens": 9}
SEED = 1


# What a side played, by its own first moves. `m` are its moves and `o` the other side's.
OPENINGS = """CASE
    WHEN NOT black AND m[1] = 'd4' THEN CASE
        WHEN has(m[:4], 'c4') AND has(m[:5], 'g3') AND NOT has(o[:4], 'g6')
            THEN 'Catalan: c4 and g3'
        WHEN has(m[:4], 'c4') THEN 'Queen''s Gambit: c4'
        WHEN has(m[:4], 'Bf4') AND has(m[:4], 'Nc3') THEN 'Jobava London: Bf4 and Nc3'
        WHEN has(m[:4], 'Bf4') THEN 'London: Bf4'
        ELSE 'other' END
    WHEN black AND o[1] = 'e4' THEN CASE m[1]
        WHEN 'e5' THEN '1...e5' WHEN 'c5' THEN 'Sicilian' WHEN 'e6' THEN 'French'
        WHEN 'c6' THEN 'Caro-Kann' WHEN 'd5' THEN 'Scandinavian' ELSE 'other' END
    WHEN black AND o[1] = 'd4' THEN CASE
        WHEN has(m[:4], 'c5') AND has(m[:4], 'b5') THEN 'Benko: c5 and b5'
        WHEN has(m[:3], 'd5') AND has(m[:3], 'dxc4') THEN 'Queen''s Gambit Accepted'
        WHEN has(m[:4], 'd5') AND has(m[:3], 'g6') THEN 'Grünfeld: g6 and d5'
        WHEN has(m[:4], 'g6') AND has(m[:6], 'd6') THEN 'King''s Indian: g6 and d6'
        WHEN has(m[:3], 'd5') AND has(m[:3], 'c6') THEN 'Slav: d5 and c6'
        WHEN has(m[:3], 'd5') AND has(m[:3], 'e6') THEN 'Queen''s Gambit Declined: d5 and e6'
        WHEN has(m[:3], 'd5') THEN 'other d5'
        WHEN has(m[:3], 'e6') AND has(m[:4], 'Bb4') THEN 'Nimzo-Indian: e6 and Bb4'
        WHEN has(m[:3], 'c5') THEN 'Benoni: c5'
        ELSE 'other' END END"""


def load(games: str, boards: Path, folder: Path) -> pl.DataFrame:
    """One row per sampled player and game, in the order that they were played."""
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute(f"SET temp_directory='{folder}'")
    con.execute("CREATE MACRO has(a, b) AS list_contains(a, b)")
    con.execute(f"""COPY (
        WITH moved AS (
            SELECT *, color = 'black' AS black,
                string_split(replace(left(moves, 120), '+', ''), ' ')[:12] AS f
            FROM read_parquet('{games}')
            WHERE abs(player_elo - opp_elo) <= {GAP} AND n_plies >= 20
        ), sides AS (
            SELECT *, CASE WHEN black THEN f[2:12:2] ELSE f[1:12:2] END AS m,
                CASE WHEN black THEN f[1:12:2] ELSE f[2:12:2] END AS o
            FROM moved
        ), played AS (
            SELECT game_id, hash(player) AS player, black, timestamp,
                hash(plies[1:4]) AS opening2, hash(plies[1:8]) AS opening4,
                hash(player) % 2 AS half, {OPENINGS} AS named,
                CASE WHEN f[1] IN ('e4', 'd4', 'c4', 'Nf3') THEN f[1] ELSE 'other' END AS first,
                black AND has(o[:3], 'c4') AS c4,
                round((player_elo - opp_elo) / 20) AS gap, player_elo // 200 AS level, score
            FROM sides
        ), scored AS (
            SELECT *, 100 * (score - avg(score) OVER (PARTITION BY black, gap, level)) AS points
            FROM played
        )
        SELECT s.* EXCLUDE (game_id, half, gap, level, score, points),
            s.half::INT AS half, s.points::FLOAT AS points,
            b.* EXCLUDE (game_id, rooks15, kings15)
        FROM scored s JOIN read_parquet('{boards}/*.parquet') b USING (game_id)
        ORDER BY s.timestamp, s.player
        ) TO '{folder}/played.parquet' (FORMAT parquet)""")
    return pl.read_parquet(folder / "played.parquet")


def seen(table: pl.DataFrame, time: int, kind: str, own: bool) -> np.ndarray:
    """The squares of one kind of piece, seen from the side whose pieces they are."""
    flip = table["black"].to_numpy() == own  # the side looked at is Black
    white, black = (table[f"{x}{time}"].fill_null(0).to_numpy() for x in ("white", "black"))
    found = table[f"{kind}{time}"].fill_null(0).to_numpy() & np.where(flip, black, white)
    return np.where(flip, found.byteswap(), found)  # ranks the other way round


def bits(table: pl.DataFrame, time: int, kinds: tuple, own: bool) -> np.ndarray:
    """A column for each kind of piece and square."""
    out = []
    for kind in kinds:
        raw = seen(table, time, kind, own).astype("<u8").view(np.uint8).reshape(-1, 8)
        out.append(np.unpackbits(raw, axis=1, bitorder="little"))
    return np.concatenate(out, axis=1)


def form(table: pl.DataFrame) -> np.ndarray:
    """The centers of the groups of a side's pieces, from half A."""
    rows = np.random.default_rng(SEED).permutation(np.flatnonzero(table["half"].to_numpy() == 0))
    x = bits(table[np.sort(rows[:FIT])], 10, KINDS, True).astype(np.float32)
    found = MiniBatchKMeans(GROUPS[0], n_init=10, batch_size=8192, random_state=SEED)  # pyright: ignore[reportArgumentType]
    return np.asarray(found.fit(x).cluster_centers_)


def nearest(table: pl.DataFrame, centers: np.ndarray, time: int, own: bool) -> np.ndarray:
    """The group of each side's pieces."""
    out = np.zeros(len(table), dtype=np.uint64)
    size = (centers**2).sum(axis=1)
    for at in range(0, len(table), CHUNK):
        x = bits(table[at : at + CHUNK], time, KINDS, own).astype(np.float32)
        out[at : at + CHUNK] = (size - 2 * x @ centers.T).argmin(axis=1)
    return out


def keys(
    table: pl.DataFrame, what: str, time: int = 10, own: bool = True, centers=None
) -> np.ndarray:
    """A number for the setup of each row: two rows with the same setup have the same number."""
    if what.startswith("opening"):
        return table.get_column("opening" + what.split()[1]).to_numpy()
    if what == "own pieces":
        return nearest(table, form(table) if centers is None else centers, time, own)
    parts = [seen(table, time, "pawns", own) & np.uint64(FILES)]
    if what == "own pawns and bishops":
        parts.append(seen(table, time, "bishops", own))
    elif what == BOTH:
        parts.append(seen(table, time, "pawns", not own) & np.uint64(FILES))
    if len(parts) == 1:
        return parts[0]
    return pl.DataFrame(parts, schema=["a", "b"]).select(pl.struct("a", "b").hash())["a"].to_numpy()


def common(key: np.ndarray, half: np.ndarray, groups: int) -> np.ndarray:
    """The most common keys of half A, in order."""
    counts = pl.DataFrame({"key": key[half == 0]}).group_by("key").len()
    return counts.sort(["len", "key"], descending=[True, False])["key"].to_numpy()[:groups]


def number(key: np.ndarray, top: np.ndarray) -> np.ndarray:
    """The place of each key among the most common ones, or one more than the last for the rest."""
    order = np.argsort(top)
    at = np.searchsorted(top[order], key).clip(max=len(top) - 1)
    return np.where(top[order][at] == key, order[at], len(top)).astype(np.int16)


def material(table: pl.DataFrame) -> np.ndarray:
    """How far ahead the player is after move 10."""
    black = table["black"].to_numpy()
    white, other = (table[f"{x}10"].to_numpy() for x in ("white", "black"))
    out = np.zeros(len(table), dtype=np.int16)
    for kind, worth in VALUE.items():
        here = table[f"{kind}10"].to_numpy()
        ahead = np.bitwise_count(here & white).astype(int) - np.bitwise_count(here & other)
        out += (worth * ahead).astype(np.int16)
    return np.where(black, -out, out)


def matches(setup: np.ndarray, by: np.ndarray, groups: int) -> float:
    """How much likelier two games with the same `by` are to have the same setup, beyond chance."""
    table = pl.DataFrame({"by": by, "setup": setup}).group_by("by", "setup").len()
    table = table.with_columns(pl.col("len").cast(pl.Float64))  # pairs overflow 32 bits
    totals = table.group_by("by").agg(
        pl.col("len").sum().alias("n"), (pl.col("len") * (pl.col("len") - 1)).sum().alias("same")
    )
    totals = totals.filter(pl.col("n") > 1).with_columns(pairs=pl.col("n") * (pl.col("n") - 1))
    # Each `by` counts by its games, not its pairs, or a few would decide.
    rate = np.average((totals["same"] / totals["pairs"]).to_numpy(), weights=totals["n"].to_numpy())
    share = np.bincount(setup, minlength=groups) / len(setup)
    chance = float((share**2).sum())
    return (float(rate) - chance) / (1 - chance)


def moved(table: pl.DataFrame, step: int = 1) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Which rows still play at move 20, and where their pieces went since move 10, in parts."""
    there = np.flatnonzero(table["white20"].is_not_null().to_numpy())[::step]
    for at in range(0, len(there), CHUNK):
        rows = there[at : at + CHUNK]
        part = table[rows]
        x = bits(part, 20, MOVED, True) & ~bits(part, 10, MOVED, True) & 1
        yield rows, x.astype(np.float32)


def into(group: np.ndarray, groups: int) -> csr_matrix:
    """Sums rows by group when multiplied with them."""
    n = len(group)
    return csr_matrix((np.ones(n, np.float32), (group, np.arange(n))), (groups, n))


def explained(table: pl.DataFrame, setups: dict[str, np.ndarray]) -> dict[str, dict[int, float]]:
    """How much of the variance of the plans in half B the average plans in half A explain."""
    most = max(GROUPS) + 1
    half = table["half"].to_numpy()
    sums = {name: np.zeros((2 * most, 64 * len(MOVED))) for name in setups}
    count = {name: np.zeros(2 * most) for name in setups}
    for rows, x in moved(table):
        for name, setup in setups.items():
            group = setup[rows] + most * half[rows]
            sums[name] += into(group, 2 * most) @ x
            count[name] += np.bincount(group, minlength=2 * most)

    def left(s: np.ndarray, n: np.ndarray) -> float:
        """Squared error in B with the means of A, less the squares of B, which do not change."""
        mean = s[0] / np.maximum(n[0], 1)[:, None]
        return float((n[1] * (mean**2).sum(axis=1)).sum() - 2 * (s[1] * mean).sum())

    out = {}
    for name in setups:
        s, n = sums[name].reshape(2, most, -1), count[name].reshape(2, most)
        every = s.sum(axis=1, keepdims=True), n.sum(axis=1, keepdims=True)
        base = left(*every)
        total = base + float(every[0][1].sum())  # a square of 0 or 1 is itself
        out[name] = {}
        for groups in GROUPS:
            cut = (
                np.concatenate([s[:, :groups], s[:, groups:].sum(axis=1, keepdims=True)], axis=1),
                np.concatenate([n[:, :groups], n[:, groups:].sum(axis=1, keepdims=True)], axis=1),
            )
            out[name][groups] = (base - left(*cut)) / total
    return out


def whole(table: pl.DataFrame, rows: int = 500_000) -> float:
    """The same for a linear model that sees every piece of both sides after move 10."""
    half = table["half"].to_numpy()
    width = 2 * 64 * len(MOVED) + 1
    xx = np.zeros((2, width, width))
    xy = np.zeros((2, width, 64 * len(MOVED)))
    yy = np.zeros((2, 64 * len(MOVED)))  # a square of 0 or 1 is itself
    for at, y in moved(table, max(1, len(table) // rows)):
        part = table[at]
        x = np.ones((len(at), width), np.float32)
        for i, own in enumerate((True, False)):
            x[:, i * 64 * len(MOVED) : (i + 1) * 64 * len(MOVED)] = bits(part, 10, MOVED, own)
        for name in (0, 1):
            mine = half[at] == name
            a, b = x[mine], y[mine]
            xx[name] += a.T @ a
            xy[name] += a.T @ b
            yy[name] += b.sum(axis=0)
    beta = np.linalg.solve(xx[0] + np.eye(width), xy[0])
    mean = xy[0][-1] / xx[0][-1, -1]  # the last column is one for every row
    n = xx[1][-1, -1]
    base = yy[1] - 2 * mean * xy[1][-1] + n * mean**2
    left = yy[1] - 2 * (beta * xy[1]).sum(axis=0) + (beta * (xx[1] @ beta)).sum(axis=0)
    return float(1 - left.sum() / base.sum())


def plans(table: pl.DataFrame, setup: np.ndarray, groups: int) -> tuple[np.ndarray, np.ndarray]:
    """How alike the plans of each setup are, beyond any two games; and where its pieces go."""
    width = 64 * len(MOVED)
    total, count = np.zeros((groups, width)), np.zeros(groups)
    unit = np.zeros((groups, width))
    empty = np.zeros(groups)  # nothing moved, so like no other
    for rows, x in moved(table):
        add = into(setup[rows], groups)
        size = np.sqrt(x.sum(axis=1, keepdims=True))
        total += add @ x
        unit += add @ (x / np.maximum(size, 1))
        count += np.bincount(setup[rows], minlength=groups)
        empty += np.bincount(setup[rows], weights=size[:, 0] == 0, minlength=groups)
    n = count.sum()
    base = ((unit.sum(axis=0) ** 2).sum() - n + empty.sum()) / (n * (n - 1))
    inside = ((unit**2).sum(axis=1) - count + empty) / np.maximum(count * (count - 1), 1)
    return inside - base, total / np.maximum(count, 1)[:, None]


def several(key: np.ndarray, by: np.ndarray, groups: int) -> np.ndarray:
    """How many setups each group has: one over the chance that two of its games share one."""
    table = pl.DataFrame({"by": by, "key": key}).group_by("by", "key").len()
    table = table.with_columns(pl.col("len").cast(pl.Float64))
    n = np.bincount(by, minlength=groups).astype(float)
    same = np.zeros(groups)
    np.add.at(same, table["by"].to_numpy(), (table["len"] * (table["len"] - 1)).to_numpy())
    return n * (n - 1) / np.maximum(same, 1)


def within(x: np.ndarray, who: np.ndarray) -> np.ndarray:
    """Less the average of each `who`, which are numbered from 0."""
    n = np.bincount(who).astype(float)
    means = np.stack([np.bincount(who, column) for column in x.T], axis=1) / n[:, None]
    return x - means[who]


def regress(
    y: np.ndarray, x: Callable[[np.ndarray], np.ndarray], who: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Coefficients with each `who` compared with themselves, and their covariance by `who`.

    `x` gives the columns of some rows, as all of them do not fit in memory.
    """
    order = np.argsort(who, kind="stable")
    new = np.flatnonzero(np.diff(who[order])) + 1  # where the next one begins
    near = np.searchsorted(new, np.arange(CHUNK, len(y), CHUNK))
    cuts = sorted({0, len(y), *(int(new[i]) for i in near if i < len(new))})

    def parts() -> Iterator[tuple[np.ndarray, np.ndarray, np.ndarray]]:
        for start, end in pairwise(cuts):
            rows = order[start:end]
            _, here = np.unique(who[rows], return_inverse=True)
            yield within(x(rows).astype(float), here), within(y[rows, None], here)[:, 0], here

    width = x(order[:1]).shape[1]
    xx, xy, meat = np.zeros((width, width)), np.zeros(width), np.zeros((width, width))
    for a, b, _ in parts():
        xx, xy = xx + a.T @ a, xy + a.T @ b
    bread = np.linalg.pinv(xx, hermitian=True)
    beta = bread @ xy
    for a, b, here in parts():
        left = a * (b - a @ beta)[:, None]
        sums = np.stack([np.bincount(here, column) for column in left.T], axis=1)
        meat = meat + sums.T @ sums
    return beta, bread @ meat @ bread


def dummies(values: np.ndarray, groups: int) -> np.ndarray:
    return values[:, None] == np.arange(groups)


def person(table: pl.DataFrame) -> np.ndarray:
    """Each player in each color."""
    return table["player"].to_numpy() // 2 * 2 + table["black"].to_numpy()


def value(
    table: pl.DataFrame, by: str, groups: int, equal: str | None
) -> tuple[np.ndarray, np.ndarray]:
    """Points of each group of `by` beyond the average, with `equal` held equal; and the errors."""
    setup = table[by].to_numpy()
    other = np.zeros(len(table), np.int16) if equal is None else table[equal].to_numpy()
    others = int(other.max()) + 1

    def x(rows: np.ndarray) -> np.ndarray:
        return np.hstack([dummies(setup[rows], groups), dummies(other[rows], others)])

    beta, cov = regress(table["points"].to_numpy().astype(float), x, person(table))
    share = np.bincount(setup, minlength=groups) / len(setup)
    less = np.eye(groups) - share  # beyond the average, weighted by how common each is
    beta, cov = less @ beta[:groups], less @ cov[:groups, :groups] @ less.T
    return beta, np.sqrt(np.diag(cov))


def halves(table: pl.DataFrame, by: str, groups: int, equal: str | None, listed: int) -> dict:
    """The values in each half and in both, and whether they pass the rule for the first ones."""
    out: dict[str, np.ndarray] = {}
    for name, rows in (("A", table.filter(half=0)), ("B", table.filter(half=1)), ("both", table)):
        beta, error = value(rows, by, groups, equal)
        out[name], out[f"{name} error"] = beta[:listed], error[:listed]
    agree = np.sign(out["A"]) == np.sign(out["B"])
    return out | {"clear": agree & discoveries(out["both"] / out["both error"])}


def discoveries(z: np.ndarray, rate: float = 0.05) -> np.ndarray:
    """Which are beyond chance, with this rate of false ones among them (Benjamini-Hochberg)."""
    p = 2 * norm.sf(np.abs(z))
    order = np.argsort(p)
    good = np.flatnonzero(p[order] <= rate * np.arange(1, len(p) + 1) / len(p))
    out = np.zeros(len(p), dtype=bool)
    if len(good):
        out[order[: good.max() + 1]] = True
    return out


def experience(table: pl.DataFrame, groups: int) -> pl.DataFrame:
    """What a doubling of earlier games with the same setup, opening or at all is worth."""

    def before(*by: str) -> pl.Expr:
        return (pl.int_range(pl.len()).over("player", "black", *by) + 1).log(2)

    table = table.with_columns(setups=before("key"), openings=before("opening2"), games=before())
    names = ["setups", "openings", "games"]
    rows = []
    for name, part in (("A", table.filter(half=0)), ("B", table.filter(half=1)), ("both", table)):
        counts = part.select(names).to_numpy()
        setup, other = part["setup"].to_numpy(), part["other"].to_numpy()

        def x(use: np.ndarray, counts=counts, setup=setup, other=other) -> np.ndarray:
            return np.hstack(
                [counts[use], dummies(setup[use], groups), dummies(other[use], groups)]
            )

        beta, cov = regress(part["points"].to_numpy().astype(float), x, person(part))
        for i, what in enumerate(names):
            row = {"half": name, "a doubling of": what, "points": beta[i]}
            rows.append(row | {"error": float(np.sqrt(cov[i, i]))})
    return pl.DataFrame(rows)


def squares(shares: np.ndarray, kinds: tuple, least: float, most: int = 12) -> str:
    """The squares that at least this share of games has one of the pieces on."""
    out = []
    for i in np.argsort(-shares)[:most]:
        if shares[i] >= least:
            kind = kinds[i // 64]
            letter = {"pawns": "", "knights": "N"}.get(kind, kind[0].upper())
            out.append(f"{letter}{'abcdefgh'[i % 8]}{i % 64 // 8 + 1} {shares[i]:.0%}")
    return ", ".join(out)


def pawns(key: int) -> str:
    """The pawns of a skeleton."""
    return " ".join(f"{'abcdefgh'[i % 8]}{i // 8 + 1}" for i in range(64) if key >> i & 1)


def define(table: pl.DataFrame, out: Path) -> str:
    """The definition of a setup that tells most about the plan."""
    half = table["half"].to_numpy()
    setups = {}
    for what in (*CHOICE, BOTH):
        key = keys(table, what)
        setups[what] = number(key, common(key, half, max(GROUPS)))
        print(what, len(np.unique(key)), "setups", flush=True)
    found = explained(table, setups)
    best = max(CHOICE, key=lambda what: found[what][GROUPS[0]])
    rows = []
    for what, scores in found.items():
        row: dict = {"definition": what} | {f"{n} setups": scores[n] for n in GROUPS}
        for n in GROUPS:
            row[f"in {n}"] = float((setups[what] < n).mean())
        rows.append(row | {"chosen": what == best})
    some = {f"{n} setups": whole(table) if n == GROUPS[0] else None for n in GROUPS}
    rows.append({"definition": "every piece of both sides, linear"} | some)
    pl.DataFrame(rows).write_csv(out / "definitions.csv", float_precision=4)
    print(pl.DataFrame(rows))
    return best


def describe(table: pl.DataFrame, best: str, out: Path) -> pl.DataFrame:
    """Each setup of this definition, without results. Returns the table with the setups."""
    groups = GROUPS[0]
    half, who = table["half"].to_numpy(), person(table)
    centers = form(table) if best == "own pieces" else None
    key = keys(table, best, centers=centers)
    top = common(key, half, groups)
    setup = number(key, top)
    other = number(keys(table, best, own=False, centers=centers), top)
    checks = {
        "definition": best, "games": len(table), "players": table["player"].n_unique(),
        "in these setups": float((setup < groups).mean()),
        "same player": matches(setup, who, groups + 1),
        "same setup of the opponent": matches(setup, other, groups + 1),
    }  # fmt: skip
    stays = np.zeros(len(table), bool)
    if not best.startswith("opening"):
        there = table["white15"].is_not_null().to_numpy()
        later = np.full(len(table), -1)
        later[there] = number(keys(table.filter(pl.Series(there)), best, 15, True, centers), top)
        shares = [np.bincount(x[there], minlength=groups + 1) / there.sum() for x in (setup, later)]
        chance = float(shares[0] @ shares[1])
        stays = setup == later
        checks["persistence"] = (float(stays[there].mean()) - chance) / (1 - chance)
    (out / "checks.json").write_text(json.dumps(checks, indent=1) + "\n")
    print(checks, flush=True)
    like, goes = plans(table, setup, groups + 1)
    share = np.bincount(setup, minlength=groups + 1) / len(setup)
    every = share @ goes
    black = table["black"].to_numpy()
    other_first = pl.format(
        "{} 1.{}", pl.when("black").then(pl.lit("against")).otherwise(pl.lit("")), "first"
    )
    named = table.select(pl.coalesce("named", other_first.str.strip_chars()))["named"].to_numpy()
    rows = []
    for i in range(groups):
        mine = np.flatnonzero(setup == i)
        some = table[mine[:: max(1, len(mine) // 20_000)]]
        stands = bits(some, 10, KINDS, True).mean(axis=0)
        names = pl.Series(named[mine]).value_counts(sort=True).head(4)
        rows.append(
            {"setup": i, "share": share[i], "white": float((~black[mine]).mean())}
            | {"still there": float(stays[mine].mean()), "coherence": like[i]}
            | {"pawns": pawns(int(top[i])) if best == "own pawns" else ""}
            | {"stands": squares(stands, KINDS, 0.3)}
            | {"goes to": squares(np.where(goes[i] > every, goes[i], 0), MOVED, 0.1, 10)}
            | {"openings": ", ".join(f"{a} {n / len(mine):.0%}" for a, n in names.iter_rows())}
        )
    pl.DataFrame(rows).write_csv(out / "groups.csv", float_precision=3)
    return pl.DataFrame({"key": key, "setup": setup, "other": other})


PARTS = {  # of the named openings: whose games, and what tells them apart
    "White's first move": (~pl.col("black"), "first"),
    "White with 1.d4": (~pl.col("black") & (pl.col("first") == "d4"), "named"),
    "Black against 1.e4": (pl.col("black") & (pl.col("first") == "e4"), "named"),
    "Black against 1.d4": (pl.col("black") & (pl.col("first") == "d4"), "named"),
}


def openings(table: pl.DataFrame) -> pl.DataFrame:
    """The same measures for the openings that have names."""
    rows = []
    for part, (which, column) in PARTS.items():
        some = table.filter(which)
        names = some[column].value_counts(sort=True)[column].to_list()
        places = dict(zip(names, range(len(names)), strict=True))
        some = some.with_columns(
            name=pl.col(column).replace_strict(places, return_dtype=pl.Int16),
            c4=pl.col("c4").cast(pl.Int16),
        )
        at, n = some["name"].to_numpy(), len(names)
        like, goes = plans(some, at, n)
        many = several(some["key"].to_numpy(), at, n)
        found = halves(some, "name", n, "c4", n)
        share = np.bincount(at, minlength=n) / len(at)
        every = share @ goes
        for i, name in enumerate(names):
            far = squares(np.where(goes[i] > every, goes[i], 0), MOVED, 0.1, 10)
            row = {"part": part, "opening": name, "share": share[i], "setups": many[i]}
            row |= {"coherence": like[i]} | {k: v[i].item() for k, v in found.items()}
            rows.append(row | {"goes to": far})
    return pl.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["define", "measure"])
    parser.add_argument("--games", default="data/games/month=2025-06/*.parquet")
    parser.add_argument("--boards", type=Path, default=Path("data/boards"))
    parser.add_argument("--folder", type=Path, default=Path("data/setups"))
    parser.add_argument("--out", type=Path, default=Path("reports/setups"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    args.folder.mkdir(parents=True, exist_ok=True)
    if args.step == "define":
        table = load(args.games, args.boards, args.folder)
        print(len(table), "games", flush=True)
        best = define(table, args.out)
        for what in dict.fromkeys(["own pawns", best]):  # the pawns as well, as they can be read
            folder = args.out / what.replace(" ", "-")
            folder.mkdir(exist_ok=True)
            found = describe(table, what, folder).select("key", "setup", "other")
            found.write_parquet(args.folder / f"{folder.name}.parquet")
        table = table.with_columns(ahead=pl.Series(material(table)))
        late = [name for name in table.columns if name.endswith("15")]
        table.drop("timestamp", "opening4", *late).write_parquet(args.folder / "table.parquet")
    else:
        table = pl.read_parquet(args.folder / "table.parquet")
        groups = GROUPS[0]
        for found in sorted(args.folder.glob("own-*.parquet")):
            out = args.out / found.stem
            some = pl.concat([table, pl.read_parquet(found)], how="horizontal")
            rows = {"setup": np.arange(groups)}
            rows |= halves(some, "setup", groups + 1, "other", groups)
            level = halves(some.filter(ahead=0), "setup", groups + 1, "other", groups)
            rows |= {f"level {name}": column for name, column in level.items()}
            pl.DataFrame(rows).write_csv(out / "value.csv", float_precision=3)
            experience(some, groups + 1).write_csv(out / "experience.csv", float_precision=4)
            openings(some).write_csv(out / "named.csv", float_precision=3)


if __name__ == "__main__":
    main()
