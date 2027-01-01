"""Which positions are easier to play than Stockfish's score says?

    positions    common positions after moves 2 to 5, with White's results, and how people went on
    engine       Stockfish's score of every legal move in them, at depth and at a glance
    analyse      whether people find only moves, and what an adjusted score should count

Results are points per 100 blitz games for White beyond what the rating gap and the color predict.
They use the counts of transpositions.py: two of the twelve files of a run are enough, in
`data/play/counts`. Takes about 40 minutes on 6 cores, nearly all of it for Stockfish.

Set before any result: an adjusted score only counts what improves its predictions for openings that
it has not seen, on players that it has not seen.
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import numpy as np
import polars as pl
import transpositions as tr

PLIES = range(3, 11)
GAMES = 4000  # of a position in these counts, to be used
LISTED = 10_000  # games of a position in scores.csv
LEAST = 200  # games of a move order, to be followed
NODES = 150_000  # for all moves of a position together
GLANCE = 2  # depth at which moves look good or bad at first sight
CLOSE = 0.5  # pawns that a good move may be behind the best
WORST = 5.0  # pawns that a move can lose at most
DOUBT = 0.5  # pawns of difference at a glance that make a move about e times as likely


def positions(folder: Path, least: int = GAMES) -> None:
    """One row per position, and one per move that people played there."""
    tr.LEAST["main"] = LEAST
    lines = tr.read(folder, "main", "white")
    t = tr.Tree(lines, "white")
    games = {name: t.games(sums) for name, sums in lines.sums.items()}
    first: dict[int, str] = {}
    size = lines.sums["all"][0].sum(axis=1)
    best = np.zeros(len(t.name))
    for i, node in enumerate(t.node):  # the most common order of moves names a position
        if size[i] > best[node]:
            best[node], first[node] = size[i], lines.names[i]
    use = [b for b in tr.EVERYONE if games["all"].count[0, b] > 0]
    halves = [[b for b in half if b in use] for half in tr.HALVES]
    levels = [x for x in games if x.startswith("level")]
    rows, moves = [], []
    for node, name in enumerate(t.name):
        count, points = games["all"].count[node], games["all"].points[node]
        if t.ply[node] not in PLIES or count.sum() < least:
            continue
        row = {"epd": name, "ply": t.ply[node], "line": first[node]}
        for i, half in enumerate(halves):
            row |= {f"n{i}": count[half].sum(), f"s{i}": points[half].sum()}
        for x in levels:
            row |= {f"n {x}": games[x].count[node].sum(), f"s {x}": games[x].points[node].sum()}
        rows.append(row)
        for move, (edge, _) in t.moves[node].items():
            row = {"epd": name, "ply": t.ply[node], "move": move}
            row |= {"n": games["all"].played[edge].sum()}
            row |= {f"n {x}": games[x].played[edge].sum() for x in levels}
            moves.append(row)
    pl.DataFrame(rows).write_parquet(folder / "positions.parquet")
    pl.DataFrame(moves).write_parquet(folder / "moves.parquet")
    print(len(rows), "positions", len(moves), "moves")


def score_moves(path: str, names: list[str]) -> list[tuple[str, str, float, float]]:
    """Pawns for the side to move after each legal move, at depth and at a glance."""
    out = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        engine.configure({"Hash": 64})
        for name in names:
            board = chess.Board(f"{name} 0 1")
            many = board.legal_moves.count()
            both = []
            for limit in (chess.engine.Limit(depth=GLANCE), chess.engine.Limit(nodes=NODES)):
                found = engine.analyse(board, limit, multipv=many, game=object())
                both.append(
                    {
                        info["pv"][0]: info["score"].relative.score(mate_score=3000) / 100  # pyright: ignore
                        for info in found
                        if "pv" in info
                    }
                )
            glance, deep = both
            out += [
                (name, board.san(m), deep[m], glance.get(m, min(glance.values()))) for m in deep
            ]
    return out


def engine(folder: Path, path: str, processes: int) -> None:
    names = pl.read_parquet(folder / "positions.parquet")["epd"].unique().sort().to_list()
    with Pool(processes) as pool:
        parts = [names[i : i + 20] for i in range(0, len(names), 20)]
        found = pool.imap_unordered(partial(score_moves, path), parts)
        rows = []
        for i, part in enumerate(found):
            rows += part
            if i % 25 == 0:
                print(f"{i * 20} of {len(names)}", flush=True)
    schema = ["epd", "move", "deep", "glance"]
    pl.DataFrame(rows, schema=schema, orient="row").write_parquet(folder / "engine.parquet")


VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
CENTER = [chess.D4, chess.E4, chess.D5, chess.E5]
LEVELS = [f"level {i}" for i in range(4)]
FOLDS = 10
NOISE = 48.0**2  # of the result of one game, in points
REAL = 3.0  # points, a typical real difference between positions


def traits(board: chess.Board, color: chess.Color) -> dict[str, float]:
    """What a side has in a position, besides Stockfish's score."""
    home = chess.BB_RANK_1 if color else chess.BB_RANK_8
    minors = board.pieces(chess.KNIGHT, color) | board.pieces(chess.BISHOP, color)
    castled = {chess.G1, chess.C1} if color else {chess.G8, chess.C8}
    queen = chess.D1 if color else chess.D8
    enemy, king = board.king(not color), board.king(color)
    assert enemy is not None and king is not None
    other = board.copy(stack=False)
    other.turn, other.ep_square = color, None
    active = {chess.KNIGHT, chess.BISHOP, chess.ROOK}
    return {
        "activity": sum(board.piece_type_at(m.from_square) in active
                        for m in other.pseudo_legal_moves),
        "development": len(minors - chess.SquareSet(home)),
        "castled": king in castled,
        "queen out": any(x != queen for x in board.pieces(chess.QUEEN, color)),
        "center": sum(board.piece_at(x) == chess.Piece(chess.PAWN, color) for x in CENTER),
        "open files": sum(not board.pieces(chess.PAWN, color) & x for x in chess.BB_FILES),
        "king attack": sum(board.is_attacked_by(color, x) for x in board.attacks(enemy)),
        "material": sum(v * len(board.pieces(k, color)) for k, v in VALUES.items()),
    }  # fmt: skip


SETS = {  # of columns, each added to those before
    "Stockfish": ["pawns", "turn"],
    "few good moves": ["narrow", "gap"],
    "traps": ["trap"],
    "activity": ["activity"],
    "development": ["development", "castled"],
    "queen out": ["queen out"],
    "open files": ["open files"],
    "material": ["material"],
    "center and king": ["center", "king attack"],
    "mistakes ahead": ["ahead"],
}
SCORE = ["pawns", "turn", "ahead", "material", "open files", "queen out"]  # what helped


def described(folder: Path, moves: Path | None = None) -> pl.DataFrame:
    """Each position from White's side. What is hard for the side to move counts for the other.

    `moves` has how people went on, if that is from other games than the results.
    """
    engine = pl.read_parquet(folder / "engine.parquet")
    people = pl.read_parquet(moves or folder / "moves.parquet")
    best = pl.col("deep").max().over("epd")
    engine = engine.with_columns(loss=(best - pl.col("deep")).clip(0, WORST))
    look = ((pl.col("glance") - pl.col("glance").max().over("epd")) / DOUBT).exp()
    engine = engine.with_columns(good=pl.col("loss") <= CLOSE, look=look)
    hard = engine.group_by("epd").agg(
        pl.col("deep").max(),
        good=pl.col("good").sum(),
        gap=pl.col("loss").sort().slice(1, 1).sum().clip(0, 2),
        trap=(pl.col("loss") * pl.col("look")).sum() / pl.col("look").sum(),
        # The best good move at a glance, against the best of the others
        hidden=pl.col("glance").filter(~pl.col("good")).max()
        - pl.col("glance").filter(pl.col("good")).max(),
    )
    people = people.join(engine, on=["epd", "move"], how="left").with_columns(
        pl.col("good").fill_null(False), pl.col("loss").fill_null(0)
    )
    names = {"": "n"} | {f" {x}": f"n {x}" for x in LEVELS}
    found = people.group_by("epd").agg(
        *[
            ((pl.col("good") * pl.col(n)).sum() / pl.col(n).sum()).alias(f"found{x}")
            for x, n in names.items()
        ],
        *[
            ((pl.col("loss") * pl.col(n)).sum() / pl.col(n).sum()).alias(f"lost{x}")
            for x, n in names.items()
        ],
        followed=pl.col("n").sum(),
    )
    table = pl.read_parquet(folder / "positions.parquet").join(hard, on="epd")
    table = table.join(found, on="epd", how="left")
    sign = pl.when(pl.col("ply") % 2 == 1).then(1).otherwise(-1)  # 1 if Black is to move
    sides = []
    for name in table["epd"]:
        board = chess.Board(f"{name} 0 1")
        mine, theirs = traits(board, chess.WHITE), traits(board, chess.BLACK)
        sides.append({k: float(mine[k]) - float(theirs[k]) for k in mine})
    table = pl.concat([table, pl.DataFrame(sides)], how="horizontal")
    table = table.with_columns(
        pl.col([x for x in table.columns if x.startswith("lost")]).fill_nan(0)
    )
    table = table.with_columns(
        turn=sign, pawns=(-sign * pl.col("deep")).clip(-4, 4),
        narrow=-sign * pl.col("good").cast(pl.Float64).log(), gap=sign * pl.col("gap"),
        trap=sign * pl.col("trap"), human=sign * pl.col("lost"),
        opening=pl.col("line").str.split(" ").list.slice(0, 4).list.join(" "),
    )  # fmt: skip
    return table.with_columns(ahead=pl.Series(ahead(table, people)))


def ahead(table: pl.DataFrame, people: pl.DataFrame) -> list[float]:
    """Pawns that Black loses more than White by people's mistakes from here to move 5.

    What they lose at the next move, and after each move the same again, by how often it is played.
    """
    after: dict[str, list[tuple[str, int]]] = {}
    for name, move, n in people.select("epd", "move", "n").iter_rows():
        board = chess.Board(f"{name} 0 1")
        board.push_san(move)
        after.setdefault(name, []).append((board.epd(), n))
    out: dict[str, float] = {}
    for name, human in table.sort("ply", descending=True).select("epd", "human").iter_rows():
        moves = after.get(name, [])
        total = sum(n for _, n in moves)
        out[name] = human or 0.0
        if total:
            out[name] += sum(n * out.get(x, 0.0) for x, n in moves) / total
    return [out[name] for name in table["epd"]]


def fit(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
    x = np.c_[np.ones(len(x)), x]
    s = np.sqrt(w)[:, None]
    return np.linalg.lstsq(x * s, y * s[:, 0], rcond=None)[0]


def crossed(table: pl.DataFrame, columns: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Points, from the results of each half of the players in other openings. And the weights."""
    scale = table.select(pl.col(columns).std()).to_numpy()[0].copy()
    scale[scale == 0] = 1
    x = table.select(columns).to_numpy() / scale
    openings = table["opening"].to_numpy()
    names = np.random.default_rng(1).permutation(np.unique(openings))
    fold = {name: i % FOLDS for i, name in enumerate(names)}
    folds = np.array([fold[o] for o in openings])
    out, weights = np.zeros((2, len(x))), []
    for i in range(2):
        n, s = (table[c].to_numpy() for c in (f"n{i}", f"s{i}"))
        y, w = s / n, 1 / (REAL**2 + NOISE / n)
        for k in range(FOLDS):
            b = fit(x[folds != k], y[folds != k], w[folds != k])
            out[i, folds == k] = b[0] + x[folds == k] @ b[1:]
        weights.append(fit(x, y, w)[1:] / scale)
    return out, np.array(weights).mean(axis=0)


def predicted(table: pl.DataFrame, columns: list[str]) -> tuple[np.ndarray, float, np.ndarray]:
    """Points, from a model that saw neither these openings nor these players.

    Also how much of the real differences between positions it explains, and its weights.
    """
    out, weights = crossed(table, columns)
    share = []
    for i in range(2):
        m, r = (table[c].to_numpy() for c in (f"n{1 - i}", f"s{1 - i}"))
        test, v = r / m, 1 / (REAL**2 + NOISE / m)
        noise = np.average(NOISE / m, weights=v)
        every = np.average((test - np.average(test, weights=v)) ** 2, weights=v) - noise
        share.append(1 - (np.average((test - out[i]) ** 2, weights=v) - noise) / every)
    return out.mean(axis=0), float(np.mean(share)), weights


def finding(table: pl.DataFrame) -> pl.DataFrame:
    """How often people find a good move, and pawns lost on average, by how many there are.

    `looks` says whether a worse move looks better than all of them at a glance. An average over
    positions.
    """
    often = table.filter(pl.col("followed") > GAMES / 2, pl.col("ply") < max(PLIES))
    size = pl.col("good").clip(0, 6)
    looks = pl.when(pl.col("hidden").fill_null(-9) > 0).then(pl.lit("bad"))
    often = often.with_columns(good_moves=size, looks=looks.otherwise(pl.lit("good")))
    values = [
        pl.col(f"{x}{level}").fill_nan(None).mean()
        for x in ("found", "lost")
        for level in ("", *[f" {x}" for x in LEVELS])
    ]
    every = often.group_by("good_moves").agg(pl.len(), *values).with_columns(looks=pl.lit("all"))
    parts = often.group_by("good_moves", "looks").agg(pl.len(), *values)
    return pl.concat([every, parts.select(every.columns)]).sort("looks", "good_moves")


def analyse(folder: Path, out: Path) -> None:
    """finding.csv: how often people find good moves.

    model.csv: what each part of an adjusted score adds to its predictions. scores.csv: common
    positions with Stockfish's score, the adjusted one and the real result.
    """
    table = described(folder)
    table.write_parquet(folder / "table.parquet")
    finding(table).write_csv(out / "finding.csv", float_precision=3)
    # Positions at the end of the counts have no moves after them.
    within = table.filter(pl.col("ply") < max(PLIES))
    columns: list[str] = []
    rows = []
    for name, more in SETS.items():
        columns += more
        alone = list(dict.fromkeys([*SETS["Stockfish"], *more]))
        rows.append(
            {"added": name, "explained": predicted(within, columns)[1]}
            | {"with only Stockfish": predicted(within, alone)[1]}
        )
    points, share, weights = predicted(within, SCORE)
    rows.append({"added": "the adjusted score", "explained": share})
    pl.DataFrame(rows, infer_schema_length=None).write_csv(out / "model.csv", float_precision=3)
    pl.DataFrame({"part": SCORE, "points": weights, "pawns": weights / weights[0]}).write_csv(
        out / "weights.csv", float_precision=3
    )
    games = pl.col("n0") + pl.col("n1")
    worth = [pl.col(x) * w / weights[0] for x, w in zip(SCORE[2:], weights[2:], strict=True)]
    within = within.with_columns(
        games=games,
        points=(pl.col("s0") + pl.col("s1")) / games,
        predicted=points,
        adjusted=pl.col("pawns") + pl.sum_horizontal(worth),
    )
    shown = ["line", "ply", "games", "pawns", "adjusted", "predicted", "points", *SCORE[2:]]
    common = within.filter(pl.col("games") >= LISTED).select(shown)
    common.sort("games", descending=True).write_csv(out / "scores.csv", float_precision=3)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["positions", "engine", "analyse"])
    parser.add_argument("--data", type=Path, default=Path("data/play"))
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("reports/playability"))
    args = parser.parse_args()
    match args.step:
        case "positions":
            positions(args.data)
        case "engine":
            engine(args.data, args.stockfish, args.processes)
        case "analyse":
            args.out.mkdir(parents=True, exist_ok=True)
            analyse(args.data, args.out)


if __name__ == "__main__":
    main()
