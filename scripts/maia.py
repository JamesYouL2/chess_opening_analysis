"""Does Maia, a model of how people play, know which openings work beyond what Stockfish knows?

    positions    positions after moves 2 to 5 that were common in 2026, and what people did in 2025
    engine       Stockfish's score of every legal move in them, in parts
    analyse      what Maia adds to predictions of the results, and to the choice of a move

Maia itself runs in maia_moves.py, after `positions`. All of it runs in .github/workflows/maia.yml.

Maia-3 learned from blitz games up to July 2025, including how they ended. So results here are only
from games of 2026, which neither Maia nor any model here saw: points per 100 games for White beyond
what the rating gap and the color predict. People's mistakes and earlier results are from a sixth of
the players of January to September 2025.

Set before any result: Maia adds something if, for openings and players of 2026 that the model did
not see, its parts explain more than Stockfish alone, and if the moves chosen with it score more in
2026 than those chosen with Stockfish alone, both by more than two standard errors.
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import numpy as np
import playability as pb
import polars as pl
import transpositions as tr

LATER = 200  # games of a position in 2026, to be used
SOME, MANY = 1000, 4000  # of them, from which a position is less rare
PAST = 100  # games of a position in the sixth of 2025's players, to count its moves and results
SEEN = 0.01  # chance of a move from which Maia's mistakes ahead follow it
SHRINK = pb.NOISE / pb.REAL**2  # games without an edge that an earlier result is averaged with
LEVEL = 300  # games of a level in a position, to compare its moves
RARE = 0.1  # share of games in which a move counts as rarely played
BINS = [1, 2, 4]  # points that a move should gain
DRAWS = 400  # of openings, for standard errors
STOCKFISH = ["pawns", "turn", "curve"]
BOARD = ["material", "open files", "queen out"]  # parts of the adjusted score read off the board
SETS = {
    "Stockfish": STOCKFISH,
    "Maia's score alone": ["maia score"],
    "Stockfish, Maia's mistakes at the next move": [*STOCKFISH, "maia next"],
    "Stockfish, Maia's mistakes ahead": [*STOCKFISH, "maia ahead"],
    "Stockfish, Maia's score": [*STOCKFISH, "maia score"],
    "Stockfish, Maia's mistakes and score": [*STOCKFISH, "maia ahead", "maia score"],
    "Stockfish, real mistakes ahead": [*STOCKFISH, "ahead"],
    "Adjusted score": [*STOCKFISH, *BOARD, "ahead"],
    "Adjusted score, with Maia's mistakes": [*STOCKFISH, *BOARD, "maia ahead"],
    "Adjusted score, Maia's score": [*STOCKFISH, *BOARD, "ahead", "maia score"],
    "Stockfish, results of 2025": [*STOCKFISH, "past"],
    "Stockfish, results of 2025, Maia's score": [*STOCKFISH, "past", "maia score"],
}
PAIRS = [  # what the second adds to the first
    ("Stockfish", "Stockfish, Maia's mistakes at the next move"),
    ("Stockfish", "Stockfish, Maia's mistakes ahead"),
    ("Stockfish", "Stockfish, Maia's score"),
    ("Stockfish, Maia's score", "Stockfish, Maia's mistakes and score"),
    ("Stockfish, real mistakes ahead", "Stockfish, Maia's mistakes ahead"),
    ("Adjusted score", "Stockfish, Maia's score"),
    ("Adjusted score", "Adjusted score, Maia's score"),
    ("Stockfish, results of 2025", "Stockfish, results of 2025, Maia's score"),
]


def positions(folder: Path) -> None:
    pb.positions(folder / "past", PAST)
    pb.positions(folder, LATER)


def engine(folder: Path, path: str, part: tuple[int, int], processes: int) -> None:
    names = pl.read_parquet(folder / "positions.parquet")["epd"].unique().sort().to_list()
    names = names[part[0] - 1 :: part[1]]
    rows = []
    with Pool(processes) as pool:
        parts = [names[i : i + 20] for i in range(0, len(names), 20)]
        for i, found in enumerate(pool.imap_unordered(partial(pb.score_moves, path), parts)):
            rows += found
            if i % 25 == 0:
                print(f"{i * 20} of {len(names)}", flush=True)
    (folder / "engine").mkdir(exist_ok=True)
    pl.DataFrame(rows, schema=["epd", "move", "deep", "glance"], orient="row").write_parquet(
        folder / "engine" / f"{part[0]}.parquet"
    )


def maia(table: pl.DataFrame, moves: pl.DataFrame, values: pl.DataFrame, engine: pl.DataFrame):
    """Maia's score and mistakes for each position from White's side, for all levels together.

    `maia score i` is for one level, in points from the score it gives the starting position.
    """
    share = np.array([table[f"n {x}"].sum() for x in pb.LEVELS], dtype=float)
    share /= share.sum()
    white = pl.col("epd").str.contains(" w ")
    win = pl.col("win") + pl.col("draw") / 2
    values = values.with_columns(score=100 * pl.when(white).then(win).otherwise(1 - win))
    start = values.filter(epd=tr.START).select("level", start="score").unique("level")
    values = values.unique(["epd", "level"]).join(start, on="level")
    values = values.with_columns(pl.col("score") - pl.col("start"))
    wide = values.pivot("level", index="epd", values="score", sort_columns=True)
    names = [f"maia score {i}" for i in range(len(share))]
    wide = wide.rename({str(i): x for i, x in enumerate(names)})
    wide = wide.with_columns(
        **{
            "maia score": pl.sum_horizontal(
                pl.col(x) * w for x, w in zip(names, share, strict=True)
            )
        }
    )
    weight = pl.col("level").replace_strict(dict(enumerate(share)), return_dtype=pl.Float64)
    together = moves.group_by("epd", "move").agg(n=(pl.col("p") * weight).sum())
    loss = (pl.col("deep").max().over("epd") - pl.col("deep")).clip(0, pb.WORST)
    lost = together.join(engine.with_columns(loss=loss), on=["epd", "move"])
    lost = lost.group_by("epd").agg((pl.col("n") * pl.col("loss")).sum() / pl.col("n").sum())
    table = table.join(wide, on="epd", how="left", maintain_order="left")
    table = table.join(lost.rename({"n": "lost maia"}), on="epd", how="left", maintain_order="left")
    table = table.with_columns(**{"maia next": pl.col("turn") * pl.col("lost maia")})
    ahead = pb.ahead(
        table.select("epd", "ply", human="maia next"), together.filter(pl.col("n") >= SEEN)
    )
    return table.with_columns(pl.Series("maia ahead", ahead))


def described(folder: Path) -> pl.DataFrame:
    """Every position with its results in 2026, and all that could predict them."""
    engine = pl.read_parquet(folder / "engine" / "*.parquet")
    engine.write_parquet(folder / "engine.parquet")
    table = pb.described(folder, folder / "past" / "moves.parquet")
    moves, values = (
        pl.read_parquet(folder / "maia" / f"{x}-*.parquet") for x in ("moves", "values")
    )
    table = maia(table, moves, values, engine)
    games = pl.col("n0") + pl.col("n1")
    past = pl.read_parquet(folder / "past" / "positions.parquet").select(
        "epd", "ply", before=games, past=(pl.col("s0") + pl.col("s1")) / (games + SHRINK)
    )
    table = table.join(past, on=["epd", "ply"], how="left", maintain_order="left")
    return table.with_columns(
        pl.col("before", "past").fill_null(0),
        curve=(pl.col("pawns") / 2).tanh(),
        points=(pl.col("s0") + pl.col("s1")) / games,
        games=games,
    )


def resampled(table: pl.DataFrame) -> np.ndarray:
    """How often each position counts in each draw of openings. The first draw is the real one."""
    openings = table["opening"].unique().sort()
    rng = np.random.default_rng(2)
    draws = rng.multinomial(len(openings), np.full(len(openings), 1 / len(openings)), DRAWS)
    where = np.searchsorted(openings.to_numpy(), table["opening"].to_numpy())
    return np.concatenate([np.ones((1, len(table))), draws[:, where]])


def explained(table: pl.DataFrame, out: np.ndarray, often: np.ndarray) -> np.ndarray:
    """Share of the real differences explained, in each draw, on the other half of the players."""
    shares = []
    for i in range(2):
        m, r = (table[c].to_numpy() for c in (f"n{1 - i}", f"s{1 - i}"))
        test, v = r / m, often / (pb.REAL**2 + pb.NOISE / m)
        total = v.sum(axis=1)
        noise = v @ (pb.NOISE / m) / total
        every = v @ test**2 / total - (v @ test / total) ** 2 - noise
        shares.append(1 - (v @ (test - out[i]) ** 2 / total - noise) / every)
    return np.mean(shares, axis=0)


def groups(table: pl.DataFrame) -> dict[str, np.ndarray]:
    games = table["games"].to_numpy()
    return {
        "all": games >= 0,
        "common": games >= MANY,
        "less common": (games >= SOME) & (games < MANY),
        "rare": games < SOME,
    }


def spread(table: pl.DataFrame) -> float:
    """The typical real difference of a position from the average, in points."""
    shares = []
    for i in range(2):
        n, s = (table[c].to_numpy() for c in (f"n{i}", f"s{i}"))
        v = 1 / (pb.REAL**2 + pb.NOISE / n)
        mean = np.average(s / n, weights=v)
        shares.append(np.average((s / n - mean) ** 2 - pb.NOISE / n, weights=v))
    return float(np.sqrt(np.mean(shares)))


def worth(share: float, spread: float) -> float:
    """Games of a position whose results alone would explain this share of the differences."""
    return share / (1 - share) * pb.NOISE / spread**2


def calibration(listed: pl.DataFrame) -> pl.DataFrame:
    """Whether moves chosen with Maia instead of the usual ones gain what the model expects."""
    size = pl.sum_horizontal(pl.col("expected") >= x for x in BINS)
    names = {0: "below 1", 1: "1 to 2", 2: "2 to 4", 3: "4 and more"}
    part = listed.filter(pl.col("with Maia") != pl.col("usual"))
    part = part.with_columns(size=size, rarely=pl.col("share") < RARE)
    found = part.group_by("rarely", "size").agg(
        pl.len().alias("moves"),
        pl.col("expected", "gain").mean(),
        error=pl.col("gain").std() / pl.len().sqrt(),
        better=(pl.col("gain") > 0).mean(),
    )
    return found.sort("rarely", "size").with_columns(
        pl.col("size").replace_strict(names).alias("points expected")
    ).drop("size")  # fmt: skip


def compared(draws: dict[str, np.ndarray], group: str, n: int) -> tuple[list[dict], list[dict]]:
    """The value of each set in a group of positions, and what one adds to another."""
    each = [
        {"positions": group, "number": n, "from": x, "value": d[0], "error": d[1:].std()}
        for x, d in draws.items()
    ]
    pairs = [
        {"positions": group, "from": a, "to": b, "gain": (draws[b] - draws[a])[0]}
        | {"error": (draws[b] - draws[a])[1:].std()}
        for a, b in PAIRS
    ]
    return each, pairs


def options(table: pl.DataFrame, moves: pl.DataFrame) -> pl.DataFrame:
    """Moves between these positions, with the row of the position each leads to.

    Only where there are at least two to choose from.
    """
    where = {(e, p): i for i, (e, p) in enumerate(table.select("epd", "ply").iter_rows())}
    rows = []
    for name, ply, move, n in moves.select("epd", "ply", "move", "n").iter_rows():
        if (name, ply) not in where:
            continue
        board = chess.Board(f"{name} 0 1")
        board.push_san(move)
        to = where.get((board.epd(), ply + 1))
        if to is not None:
            rows.append((where[name, ply], move, n, to))
    found = pl.DataFrame(rows, schema=["at", "move", "n", "to"], orient="row")
    return found.filter(pl.len().over("at") > 1).sort("at", "to")


def chosen(options: pl.DataFrame, side: np.ndarray, scores: np.ndarray) -> np.ndarray:
    """The row in `options` of each position's best move, by a score for White."""
    at, to = options["at"].to_numpy(), options["to"].to_numpy()
    ranked = options.select("at").with_columns(
        row=pl.int_range(pl.len()), score=pl.Series(side[at] * scores[to])
    )
    return ranked.sort(["at", "score"], descending=[False, True], maintain_order=True).unique(
        "at", keep="first", maintain_order=True
    )["row"].to_numpy()  # fmt: skip


def choices(
    table: pl.DataFrame, moves: pl.DataFrame, out: dict[str, np.ndarray]
) -> tuple[pl.DataFrame, dict[str, np.ndarray], pl.DataFrame]:
    """The positions with a choice, what each way to choose gains there over usual play in 2026."""
    found = options(table, moves)
    at, to, n = (found[x].to_numpy() for x in ("at", "to", "n"))
    side = -table["turn"].to_numpy()  # 1 if White is to move
    points = table["points"].to_numpy()
    sums = np.zeros((2, len(table)))
    np.add.at(sums[0], at, n * points[to])
    np.add.at(sums[1], at, n)
    places = np.unique(at)
    usual = (sums[0] / np.maximum(sums[1], 1))[places]
    gains, picks = {}, {}
    for name, scores in out.items():
        picks[name] = chosen(found, side, scores.mean(axis=0))
        gains[name] = side[places] * (points[to[picks[name]]] - usual)
    halves = [(table[f"s{i}"] / table[f"n{i}"]).to_numpy() for i in range(2)]
    gains["Results of 2026, other players"] = np.mean(
        [
            side[places] * (halves[1 - i][to[chosen(found, side, halves[i])]] - usual)
            for i in range(2)
        ],
        axis=0,
    )
    best, plain = (picks[f"Stockfish{x}"] for x in (", Maia's score", ""))
    model = out["Stockfish, Maia's score"].mean(axis=0)
    share = n / sums[1][at]
    names = found["move"].to_numpy()
    usually = found.with_row_index("row").sort("n", descending=True).unique("at", keep="first")
    top = usually.sort("at")["row"].to_numpy()
    listed = pl.DataFrame(
        {
            "after": table["line"].to_numpy()[places], "games": sums[1][places].astype(int),
            "usual": names[top], "Stockfish": names[plain], "with Maia": names[best],
            "share": share[best],
            "pawns": side[places] * table["pawns"].to_numpy()[to[best]],
            "expected": side[places] * (model[to[best]] - model[to[top]]),
            "gain": side[places] * (points[to[best]] - points[to[top]]),
        }
    )  # fmt: skip
    return table[places], gains, listed


def people(folder: Path, engine: pl.DataFrame) -> pl.DataFrame:
    """How well Maia predicts what people of each level play and lose in 2026."""
    real = pl.read_parquet(folder / "moves.parquet")
    expected = pl.read_parquet(folder / "maia" / "moves-*.parquet")
    loss = (pl.col("deep").max().over("epd") - pl.col("deep")).clip(0, pb.WORST)
    engine = engine.with_columns(loss=loss).select("epd", "move", "deep", "loss")
    rows = []
    for i, level in enumerate(pb.LEVELS):
        n = real.group_by("epd", "move").agg(n=pl.col(f"n {level}").sum())
        both = expected.filter(level=i).join(engine, on=["epd", "move"])
        both = both.join(n, on=["epd", "move"], how="left").with_columns(pl.col("n").fill_null(0))
        both = both.filter(pl.col("n").sum().over("epd") >= LEVEL)
        share = pl.col("n") / pl.col("n").sum()
        each = both.group_by("epd").agg(
            maia=pl.col("move").sort_by("p").last() == pl.col("move").sort_by("n").last(),
            stockfish=pl.col("move").sort_by("deep").last() == pl.col("move").sort_by("n").last(),
            apart=(share - pl.col("p")).abs().sum() / 2,
            lost=(share * pl.col("loss")).sum(),
            expected=(pl.col("p") * pl.col("loss")).sum(),
        )
        rows.append(
            each.select(
                pl.lit(tr.LEVEL_NAMES[i]).alias("level"), pl.len().alias("positions"),
                pl.col("maia").mean().alias("Maia's first move is the most played"),
                pl.col("stockfish").mean().alias("Stockfish's is"),
                pl.col("apart").mean().alias("share of moves misjudged"),
                pl.col("lost").mean().alias("pawns lost"),
                pl.col("expected").mean().alias("Maia expects"),
                pl.corr("lost", "expected").alias("correlation"),
            )
        )  # fmt: skip
    return pl.concat(rows)


def levels(table: pl.DataFrame) -> pl.DataFrame:
    """Whether Maia's score for a level predicts that level's results better than for all levels.

    On unseen openings. The same players, as the results of a level are not divided.
    """
    rows = []
    for i, level in enumerate(pb.LEVELS):
        part = table.filter(pl.col(f"n {level}") >= SOME)
        part = part.with_columns(
            **{f"{x}{half}": pl.col(f"{x} {level}") for x in "ns" for half in range(2)}
        )
        often = resampled(part)
        sets = {
            "Stockfish": STOCKFISH,
            "and Maia's score for all levels": [*STOCKFISH, "maia score"],
            "and Maia's score for this level": [*STOCKFISH, f"maia score {i}"],
        }
        draws = {x: explained(part, pb.crossed(part, y)[0], often) for x, y in sets.items()}
        row = {"level": tr.LEVEL_NAMES[i], "positions": len(part)}
        row |= {x: d[0] for x, d in draws.items()}
        _, every, own = draws.values()
        rows.append(row | {"gain from the level": (own - every)[0], "error": (own - every).std()})
    return pl.DataFrame(rows)


def analyse(folder: Path, out: Path) -> None:
    """model.csv, added.csv: results explained. choice.csv, choice-added.csv: gains of the moves.

    calibration.csv: whether moves chosen with Maia gain what was expected.
    people.csv: how well Maia knows what people play. levels.csv: whether ratings matter to it.
    moves.csv: the moves chosen. scores.csv: common positions.
    """
    table = described(folder)
    table.write_parquet(folder / "table.parquet")
    table = table.filter(pl.col("ply") < max(pb.PLIES))  # others have no moves after them
    used = sorted({x for columns in SETS.values() for x in columns})
    assert not sum(table.select(used).null_count().row(0)), table.select(used).null_count()
    fits = {name: pb.crossed(table, columns) for name, columns in SETS.items()}
    often = resampled(table)
    each, pairs = [], []
    for group, mask in groups(table).items():
        part = table.filter(mask)
        draws = {x: explained(part, p[:, mask], often[:, mask]) for x, (p, _) in fits.items()}
        found = compared(draws, group, len(part))
        real = spread(part)
        for row in found[0]:
            row |= {"spread": real, "worth in games": worth(row["value"], real)}
        each, pairs = each + found[0], pairs + found[1]
    pl.DataFrame(each).write_csv(out / "model.csv", float_precision=4)
    pl.DataFrame(pairs).write_csv(out / "added.csv", float_precision=4)
    weights = [
        {"from": name, "part": x, "points": w}
        for name, (_, found) in fits.items()
        for x, w in zip(SETS[name], found, strict=True)
    ]
    pl.DataFrame(weights).write_csv(out / "weights.csv", float_precision=4)

    moves = pl.read_parquet(folder / "moves.parquet")
    places, gains, listed = choices(table, moves, {name: p for name, (p, _) in fits.items()})
    often = resampled(places)
    each, pairs = [], []
    for group, mask in groups(places).items():
        count = often[:, mask]
        draws = {x: count @ g[mask] / count.sum(axis=1) for x, g in gains.items()}
        found = compared(draws, group, int(mask.sum()))
        each, pairs = each + found[0], pairs + found[1]
    pl.DataFrame(each).write_csv(out / "choice.csv", float_precision=4)
    pl.DataFrame(pairs).write_csv(out / "choice-added.csv", float_precision=4)
    calibration(listed).write_csv(out / "calibration.csv", float_precision=4)
    listed.filter(pl.col("with Maia") != pl.col("usual")).sort(
        "expected", descending=True
    ).write_csv(out / "moves.csv", float_precision=3)

    people(folder, pl.read_parquet(folder / "engine.parquet")).write_csv(
        out / "people.csv", float_precision=4
    )
    levels(table).write_csv(out / "levels.csv", float_precision=4)
    shown = ["line", "ply", "games", "pawns", "maia score", "maia ahead", "ahead", "past", "points"]
    table.with_columns(
        predicted=fits["Stockfish, Maia's score"][0].mean(axis=0)
    ).select(*shown, "predicted").filter(pl.col("games") >= pb.LISTED).sort(
        "games", descending=True
    ).write_csv(out / "scores.csv", float_precision=3)  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["positions", "engine", "analyse"])
    parser.add_argument("--data", type=Path, default=Path("data/maia"))
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("reports/maia"))
    args = parser.parse_args()
    match args.step:
        case "positions":
            positions(args.data)
        case "engine":
            part, parts = map(int, args.part.split("/"))
            engine(args.data, args.stockfish, (part, parts), args.processes)
        case "analyse":
            args.out.mkdir(parents=True, exist_ok=True)
            analyse(args.data, args.out)


if __name__ == "__main__":
    main()
