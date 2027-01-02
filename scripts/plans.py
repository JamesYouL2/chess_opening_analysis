"""What setups players choose, whether each has one plan, and which are worth the most.

The method is in reports/setups.md, and was written before any result. Needs the boards of
`boards.py` and the local sample of games. Nothing here knows the names of openings.
"""

import argparse
import json
from collections.abc import Callable, Iterator
from itertools import pairwise
from pathlib import Path

import duckdb
import numpy as np
import polars as pl
from scipy.stats import norm
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import adjusted_rand_score

KINDS = ("pawns", "knights", "bishops", "queens")  # of a setup
MOVED = ("pawns", "knights", "bishops", "rooks", "queens", "kings")  # of a plan
GROUPS = [8, 12, 16, 24, 32, 48]
AGREE = 0.7  # adjusted Rand index
FIT = 300_000  # sides to form the groups from, in each half
CHUNK = 200_000
GAP = 400
VALUE = {"pawns": 1, "knights": 3, "bishops": 3, "rooks": 5, "queens": 9}
SEED = 1


def load(games: str, boards: Path) -> pl.DataFrame:
    """One row per sampled player and game, in the order that they were played."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET preserve_insertion_order=false")
    return con.execute(f"""
        WITH played AS (
            SELECT game_id, hash(player) AS player, color = 'black' AS black, timestamp,
                plies[1:4] AS start, hash(player) % 2 AS half,
                round((player_elo - opp_elo) / 20) AS gap, player_elo // 200 AS level, score
            FROM read_parquet('{games}') WHERE abs(player_elo - opp_elo) <= {GAP}
        ), scored AS (
            SELECT *, 100 * (score - avg(score) OVER (PARTITION BY black, gap, level)) AS points
            FROM played
        )
        SELECT s.player, s.black, s.half::INT AS half, s.timestamp, s.points::FLOAT AS points,
            hash(s.start) AS opening, b.* EXCLUDE (game_id)
        FROM scored s JOIN read_parquet('{boards}/*.parquet') b USING (game_id)
        ORDER BY s.timestamp, s.player""").pl()


def bits(table: pl.DataFrame, time: int, kinds: tuple, own: bool) -> np.ndarray:
    """A column for each kind of piece and square, seen from the side whose pieces they are."""
    black = table["black"].to_numpy()
    side = np.where(
        black == own, *(table[f"{x}{time}"].fill_null(0).to_numpy() for x in ("black", "white"))
    )
    flip = black == own  # the side looked at is Black
    out = []
    for kind in kinds:
        found = table[f"{kind}{time}"].fill_null(0).to_numpy() & side
        found = np.where(flip, found.byteswap(), found)  # ranks the other way round
        raw = found.astype("<u8").view(np.uint8).reshape(-1, 8)
        out.append(np.unpackbits(raw, axis=1, bitorder="little"))
    return np.concatenate(out, axis=1)


def form(table: pl.DataFrame) -> tuple[np.ndarray, pl.DataFrame]:
    """The centers of the groups, and how well both halves agree for each number of groups."""
    rng = np.random.default_rng(SEED)
    half = table["half"].to_numpy()
    samples, tests = [], []
    for name in (0, 1):
        rows = rng.permutation(np.flatnonzero(half == name))
        samples.append(bits(table[np.sort(rows[:FIT])], 10, KINDS, True).astype(np.float32))
        tests.append(bits(table[np.sort(rows[FIT : FIT + FIT // 6])], 10, KINDS, True))
    test = np.concatenate(tests).astype(np.float32)
    rows, centers = [], {}
    for groups in GROUPS:
        found = [
            MiniBatchKMeans(groups, n_init=10, batch_size=8192, random_state=SEED).fit(sample)  # pyright: ignore[reportArgumentType]
            for sample in samples
        ]
        agree = adjusted_rand_score(*(x.predict(test) for x in found))
        rows.append({"groups": groups, "agreement": agree})
        print(rows[-1], flush=True)
        centers[groups] = found[0].cluster_centers_
    good = [x["groups"] for x in rows if x["agreement"] >= AGREE]
    best = max(good) if good else max(rows, key=lambda x: x["agreement"])["groups"]
    return centers[best], pl.DataFrame(rows).with_columns(chosen=pl.col("groups") == best)


def nearest(table: pl.DataFrame, centers: np.ndarray, time: int, own: bool) -> np.ndarray:
    """The group of each side's pieces, or -1 if the game was over."""
    out = np.full(len(table), -1, dtype=np.int16)
    size = (centers**2).sum(axis=1)
    for at in range(0, len(table), CHUNK):
        x = bits(table[at : at + CHUNK], time, KINDS, own).astype(np.float32)
        out[at : at + CHUNK] = (size - 2 * x @ centers.T).argmin(axis=1)
    out[table[f"white{time}"].is_null().to_numpy()] = -1
    return out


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
    totals = table.group_by("by").agg(
        pl.col("len").sum().alias("n"), (pl.col("len") * (pl.col("len") - 1)).sum().alias("same")
    )
    totals = totals.filter(pl.col("n") > 1).with_columns(pairs=pl.col("n") * (pl.col("n") - 1))
    # Each `by` counts by its games, not its pairs, or a few would decide.
    rate = np.average((totals["same"] / totals["pairs"]).to_numpy(), weights=totals["n"].to_numpy())
    share = np.bincount(setup, minlength=groups) / len(setup)
    chance = float((share**2).sum())
    return (float(rate) - chance) / (1 - chance)


def plans(table: pl.DataFrame, setup: np.ndarray, groups: int) -> tuple[np.ndarray, np.ndarray]:
    """How alike the plans of each setup are, beyond any two games; and where its pieces go."""
    width = 64 * len(MOVED)
    total, count = np.zeros((groups, width)), np.zeros(groups)
    unit = np.zeros((groups, width))
    there = table["white20"].is_not_null().to_numpy()
    for at in range(0, len(table), CHUNK):
        part, use = table[at : at + CHUNK], there[at : at + CHUNK]
        part, mine = part.filter(pl.Series(use)), setup[at : at + CHUNK][use]
        x = bits(part, 20, MOVED, True) & ~bits(part, 10, MOVED, True) & 1
        x = x.astype(np.float32)
        norm = np.sqrt(x.sum(axis=1, keepdims=True))
        for group in range(groups):
            own = mine == group
            total[group] += x[own].sum(axis=0)
            unit[group] += (x[own] / np.maximum(norm[own], 1)).sum(axis=0)
            count[group] += own.sum()
    every = unit.sum(axis=0)
    n = count.sum()
    base = ((every**2).sum() - n) / (n * (n - 1))
    inside = ((unit**2).sum(axis=1) - count) / (count * (count - 1))
    return inside - base, total / count[:, None]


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


def value(table: pl.DataFrame, groups: int) -> tuple[np.ndarray, np.ndarray]:
    """Each setup's points beyond the average setup, and the standard errors."""
    setup, other = table["setup"].to_numpy(), table["other"].to_numpy()

    def x(rows: np.ndarray) -> np.ndarray:
        return np.hstack([dummies(setup[rows], groups), dummies(other[rows], groups)])

    beta, cov = regress(table["points"].to_numpy().astype(float), x, person(table))
    share = np.bincount(setup, minlength=groups) / len(setup)
    less = np.eye(groups) - share  # beyond the average, weighted by how common each is
    beta, cov = less @ beta[:groups], less @ cov[:groups, :groups] @ less.T
    return beta, np.sqrt(np.diag(cov))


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

    table = table.with_columns(
        setups=before("setup"), openings=before("opening"), games=before()
    )  # fmt: skip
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


def typical(center: np.ndarray, kinds: tuple, least: float) -> str:
    """Where the pieces usually are: the squares with at least this share of games."""
    out = []
    for i, kind in enumerate(kinds):
        part = center[64 * i : 64 * (i + 1)]
        letter = {"pawns": "", "knights": "N"}.get(kind, kind[0].upper())
        for square in np.flatnonzero(part >= least):
            out.append(f"{letter}{'abcdefgh'[square % 8]}{square // 8 + 1}:{part[square]:.0%}")
    return " ".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["form", "measure"])
    parser.add_argument("--games", default="data/games/month=2025-06/*.parquet")
    parser.add_argument("--boards", type=Path, default=Path("data/boards"))
    parser.add_argument("--folder", type=Path, default=Path("data/setups"))
    parser.add_argument("--out", type=Path, default=Path("reports/setups"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    args.folder.mkdir(parents=True, exist_ok=True)
    if args.step == "form":
        table = load(args.games, args.boards)
        print(len(table), "games", flush=True)
        centers, agreement = form(table)
        agreement.write_csv(args.out / "agreement.csv", float_precision=3)
        np.save(args.folder / "centers.npy", centers)
        groups = len(centers)
        setup, other = (nearest(table, centers, 10, own) for own in (True, False))
        later = nearest(table, centers, 15, True)
        like, goes = plans(table, setup, groups)
        every = np.average(goes, axis=0, weights=np.bincount(setup, minlength=groups))
        black = table["black"].to_numpy()
        share = np.bincount(setup, minlength=groups) / len(setup)
        who = person(table)
        stays = later >= 0
        same = float((setup[stays] == later[stays]).mean())
        chance = float(
            (np.bincount(setup[stays], minlength=groups) / stays.sum())
            @ (np.bincount(later[stays], minlength=groups) / stays.sum())
        )
        checks = {
            "games": len(table), "players": table["player"].n_unique(), "setups": groups,
            "same player": matches(setup, who, groups),
            "same setup of the opponent": matches(setup, other, groups),
            "persistence": (same - chance) / (1 - chance),
        }  # fmt: skip
        (args.out / "checks.json").write_text(json.dumps(checks, indent=1) + "\n")
        print(checks)
        rows = []
        for i in range(groups):
            mine = setup == i
            kept = float((later[mine & stays] == i).mean())
            near = goes[i] - every
            top = np.argsort(-near)[:8]
            letters = ["", "N", "B", "R", "Q", "K"]
            text = " ".join(
                f"{letters[j // 64]}{'abcdefgh'[j % 64 % 8]}{j % 64 // 8 + 1}:{goes[i][j]:.0%}"
                for j in top
            )
            rows.append(
                {"setup": i, "share": share[i], "white": float((~black[mine]).mean())}
                | {"still there": kept, "coherence": like[i]}
                | {"squares": typical(centers[i], KINDS, 0.4), "goes to": text}
            )
        pl.DataFrame(rows).write_csv(args.out / "groups.csv", float_precision=3)
        keep = ["player", "black", "half", "points", "opening"]
        table.select(keep).with_columns(
            setup=pl.Series(setup), other=pl.Series(other), ahead=pl.Series(material(table))
        ).write_parquet(args.folder / "table.parquet")
    else:
        table = pl.read_parquet(args.folder / "table.parquet")
        groups = int(table["setup"].max()) + 1  # pyright: ignore[reportArgumentType, reportOperatorIssue]
        out: dict[str, np.ndarray] = {"setup": np.arange(groups)}
        for name, part in (("", table), ("level ", table.filter(pl.col("ahead").abs() < 1))):
            for half, rows in (
                ("A", part.filter(half=0)), ("B", part.filter(half=1)), ("both", part),
            ):  # fmt: skip
                out[f"{name}{half}"], out[f"{name}{half} error"] = value(rows, groups)
            agree = np.sign(out[f"{name}A"]) == np.sign(out[f"{name}B"])
            sure = discoveries(out[f"{name}both"] / out[f"{name}both error"])
            out[f"{name}clear"] = agree & sure
            out[f"{name}games"] = np.bincount(part["setup"].to_numpy(), minlength=groups)
        pl.DataFrame(out).write_csv(args.out / "value.csv", float_precision=3)
        experience(table, groups).write_csv(args.out / "experience.csv", float_precision=4)


if __name__ == "__main__":
    main()
