"""Is a motif worth playing for, or only a sign of a position that was good already?

    score --job 3    Stockfish's view of moves 11 to 20 in a sample of games from one raw file, and
                     which motifs were played, possible and threatened
    estimate         what playing, allowing and following up motifs is worth from equal positions

The method is in reports/motif-worth.md, and was written before any result was seen.
"""

import argparse
import re
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from zlib import crc32

import chess
import chess.engine
import motifs
import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.critical import (
    BOARD,
    CLOCK,
    MATE,
    Chances,
    parse,
    sample,
    with_features,
)
from chess_opening_analysis.source import download, list_shards

MONTH = "2025-08"
JOBS = 20  # of evenly spread files
NODES = 100_000
DEEPER = 20  # times as many, for one position in every sixth game, to see how far scores are off
GAP = 400  # most difference in rating
SEED = 20250808
LATER = ("knight rerouted", "queens traded", "bishop for knight", "knight for bishop",
         "pawns doubled")  # fmt: skip
NAMES = [name for name in motifs.NAMES if name not in LATER]  # seen in a single move
LOSSES = ((-np.inf, 0.3), (0.3, 1.0), (1.0, np.inf))  # pawns that a move costs
ENGINE = "what Stockfish sees"
BEYOND = "what it does not"
SIZES = (1, 3)  # pawns ahead, as scores are further off when a side is winning
KNOTS = (-5, -3, -2, -1, -0.5, 0, 0.5, 1, 2, 3, 5)  # pawns, where the slope may change


def gains(board: chess.Board, moves: list[chess.Move]) -> list[int]:
    """The motifs that each move would make at once. Leaves the board as it was."""
    white = board.turn
    mine, theirs = board.occupied_co[white], board.occupied_co[not white]
    free = motifs.passed(board.pawns & mine, board.pawns & theirs, white)
    close = motifs.attackers(board, white) >= 3
    out = []
    for move in moves:
        piece = board.piece_type_at(move.from_square)
        assert piece is not None
        takes, castles = board.is_capture(move), board.is_castling(move)
        board.push(move)
        found = motifs.BIT["castling"] if castles else 0
        if piece == chess.PAWN:
            if not takes:
                found |= motifs.by_pawn(board, move, white)
        elif not castles:
            found |= motifs.by_piece(board, move, piece, white)
        if takes or piece == chess.PAWN:
            own = board.pawns & board.occupied_co[white]
            if motifs.passed(own, board.pawns & board.occupied_co[not white], white) > free:
                found |= motifs.BIT["passed pawn"]
        attacks = not close and piece not in (chess.PAWN, chess.KING)
        if attacks and motifs.attackers(board, white) >= 3:
            found |= motifs.BIT["three pieces at the king"]
        board.pop()
        out.append(found)
    return out


def possible(board: chess.Board) -> int:
    """The motifs that the side to move could make with one move."""
    found = 0
    for some in gains(board, list(board.legal_moves)):
        found |= some
    return found


def threatened(board: chess.Board) -> int:
    """The motifs that the other side could make if it were to move. None in check."""
    if board.is_check():
        return 0
    board.push(chess.Move.null())
    found = possible(board)
    board.pop()
    return found


def ahead(engine: chess.engine.SimpleEngine, board: chess.Board, nodes: int) -> float:
    """How many pawns White is ahead."""
    info = engine.analyse(board, chess.engine.Limit(nodes=nodes), game=object())
    score = info["score"].white().score(mate_score=MATE)  # pyright: ignore[reportTypedDictNotRequiredAccess]
    assert score is not None
    return score / 100


def score_game(engine: chess.engine.SimpleEngine, nodes: int, game: dict) -> list[dict]:
    """One row for each position from after move 10 to after move 20."""
    moves, clocks = parse(game["movetext"])
    base = re.match(r"([1-9]\d*)\+", game["time_control"] or "")  # not only an increment
    if len(moves) < motifs.START or not base or abs(game["difference"]) > GAP:
        return []
    board = chess.Board()
    try:
        for san in moves[: motifs.START]:
            board.push_san(san)
        sets = motifs.motifs(board.copy(stack=False), moves[motifs.START : motifs.END])
    except ValueError:
        return []
    rows, chosen = [], crc32(game["game"].encode())
    span = motifs.END - motifs.START + 1
    deep = motifs.START + chosen // 6 % span if chosen % 6 == 0 else None
    for ply in range(motifs.START, min(len(moves), motifs.END) + 1):
        if board.is_game_over():
            break
        last = ply == len(moves)
        move = None if last else board.parse_san(moves[ply])
        rows.append(
            {
                "game": game["game"],
                "ply": ply,
                "pawns": ahead(engine, board, nodes),
                "deep": ahead(engine, board, nodes * DEEPER) if ply == deep else None,
                "white_seconds": clocks[ply - 2 + ply % 2],
                "black_seconds": clocks[ply - 1 - ply % 2],
                "could": possible(board),
                "threat": threatened(board),
                "did": gains(board, [move])[0] if move else None,
                "takes": board.is_capture(move) if move else None,
                "checks": board.gives_check(move) if move else None,
            }
        )
        if move:
            board.push(move)
    keep = {key: game[key] for key in ("rating", "difference", "score")}
    keep |= {"base": int(base[1]), **dict(zip(motifs.COLUMNS, sets, strict=True))}
    return [row | keep for row in rows]


def score_games(path: str, nodes: int, games: list[dict]) -> list[dict]:
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        return [row for game in games for row in score_game(engine, nodes, game)]


def expected(table: pl.DataFrame) -> pl.DataFrame:
    """Each position as the side to move sees it, with the expected result before and after."""
    table = with_features(table)
    white = Chances(table, [*BOARD, *CLOCK], SEED).of(table)
    table = table.with_columns(
        chance=pl.when(pl.col("ply") % 2 == 0).then(pl.Series(white)).otherwise(1 - white),
        result=pl.when(pl.col("ply") % 2 == 0).then("score").otherwise(1 - pl.col("score")),
        own=pl.when(pl.col("ply") % 2 == 0).then("pawns").otherwise(-pl.col("pawns")),
        gap=pl.when(pl.col("ply") % 2 == 0).then("difference").otherwise(-pl.col("difference")),
        left=pl.when(pl.col("ply") % 2 == 0).then("white_left").otherwise("black_left"),
        other_left=pl.when(pl.col("ply") % 2 == 0).then("black_left").otherwise("white_left"),
        half=(pl.col("game").hash(SEED) % 2).cast(pl.Int64),
    )
    table = table.with_columns(
        after=1 - pl.col("chance").shift(-1).over("game", order_by="ply"),
        then=-pl.col("own").shift(-1).over("game", order_by="ply"),
        could_next=pl.col("could").shift(-1).over("game", order_by="ply"),
        did_next=pl.col("did").shift(-1).over("game", order_by="ply"),
    )
    cost = pl.col("chance") - pl.col("after")
    side = ["game", pl.col("ply") % 2]
    return table.with_columns(
        others=(cost.sum().over(side) - cost) / (cost.count().over(side) - 1).clip(1),
        loss=pl.col("own") - pl.col("then"),
    )


def ols(y: np.ndarray, x: np.ndarray, who: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Coefficients of several outcomes and their errors, with rows of one `who` not independent."""
    x = np.hstack([x, np.ones((len(x), 1))])
    x = x / np.maximum(scale := np.sqrt((x**2).mean(axis=0)), 1e-12)
    bread = np.linalg.pinv(x.T @ x, hermitian=True)
    beta = bread @ (x.T @ y)
    rest = y - x @ beta
    _, who = np.unique(who, return_inverse=True)
    errors = []
    for column in rest.T:
        sums = np.stack([np.bincount(who, x[:, i] * column) for i in range(x.shape[1])], axis=1)
        errors.append(np.sqrt(np.diag(bread @ (sums.T @ sums) @ bread)))
    scale = np.maximum(scale, 1e-12)[:, None]
    return beta / scale, np.stack(errors, axis=1) / scale


def moved(table: pl.DataFrame) -> pl.DataFrame:
    """The positions whose next one is known as well."""
    return table.filter(pl.col("after").is_not_null(), pl.col("did").is_not_null())


def equal(pawns: np.ndarray, chance: np.ndarray) -> np.ndarray:
    """What holds a position equal. The expected result alone does not, as it is an estimate."""
    pawns = np.clip(pawns, -10, 10)
    bends = [np.maximum(pawns - knot, 0) for knot in KNOTS]
    return np.stack([chance, chance**2, pawns, *bends], axis=1)


def effect(part: pl.DataFrame, what: np.ndarray, others: bool = False) -> dict[str, float]:
    """Points for doing `what`, from equally good positions, and the two parts of it."""
    chance, after, result = (part[x].to_numpy() for x in ("chance", "after", "result"))
    names = ["ply", "takes", "checks", "gap", "left", "other_left"] + ["others"] * others
    x = [what, part["ply"].to_numpy() % 2, *(part[c].to_numpy() for c in names)]
    x = np.stack(x, axis=1).astype(float)
    y = 100 * np.stack([result - chance, after - chance], axis=1)
    start, end = equal(part["own"].to_numpy(), chance), equal(part["then"].to_numpy(), after)
    beta, error = ols(y, np.hstack([x, start]), part["game"].to_numpy())
    # What Stockfish does not see is left when the position after the move is equal instead. Not
    # both: their small difference is mostly error, so a good move would seem to do more.
    y = 100 * (result - after)[:, None]
    rest, rest_error = ols(y, np.hstack([x, end]), part["game"].to_numpy())
    found, errors = (*beta[0], rest[0, 0]), (*error[0], rest_error[0, 0])
    out = {}
    for name, value, size in zip(("points", ENGINE, BEYOND), found, errors, strict=True):
        out |= {name: float(value), f"{name} error": float(size)}
    return out


def halves(part: pl.DataFrame, what: np.ndarray) -> dict[str, float]:
    """The effect in both halves of the games, and together."""
    out: dict[str, float] = {"positions": len(part), "share": float(what.mean())}
    for half, name in enumerate("AB"):
        here = part["half"].to_numpy() == half
        found = effect(part.filter(here), what[here])
        out |= {f"{x} {name}": found[x] for x in ("points", BEYOND)}
    return out | effect(part, what)


def noisier(table: pl.DataFrame) -> pl.DataFrame:
    """The same positions with scores that are off once more, by as much as they are already.

    What they are off by is drawn from positions that were scored deeper, of about the same score.
    """
    chance = np.random.default_rng(SEED)
    known = table.filter(pl.col("deep").is_not_null())
    off = (known["pawns"] - known["deep"]).clip(-10, 10).to_numpy()
    size = np.digitize(known["pawns"].abs().to_numpy(), SIZES)
    pawns = table["pawns"].to_numpy().copy()
    here = np.digitize(np.abs(pawns), SIZES)
    for i in range(len(SIZES) + 1):
        rows = np.flatnonzero(here == i)
        pawns[rows] += chance.choice(off[size == i], len(rows))
    return table.with_columns(pawns=pl.Series(pawns))


def correct(found: pl.DataFrame, noisy: pl.DataFrame) -> pl.DataFrame:
    """Takes off what the errors of Stockfish's scores add, as told by adding them once more."""
    kinds = ("points", ENGINE, BEYOND, f"{BEYOND}, other moves equal")
    names = [n for k in kinds for n in (k, f"{k} A", f"{k} B") if n in found.columns]
    return found.with_columns(
        *((2 * pl.col(n) - noisy[n]).alias(n) for n in names),
        *(pl.col(k).alias(f"{k}, not corrected") for k in ("points", BEYOND)),
    )


def judge(table: pl.DataFrame, many: bool) -> pl.DataFrame:
    """Whether each row passes the rule, for the points and for the part Stockfish does not see."""
    for name in ("points", BEYOND):
        a, b, both, error = (table[f"{name}{x}"].to_numpy() for x in (" A", " B", "", " error"))
        agree = np.sign(a) == np.sign(b)
        clear = motifs.agree(a, b, both, error) if many else agree & (np.abs(both) > 2 * error)
        table = table.with_columns(pl.Series(f"{name} clear", clear))
    return table


def has(part: pl.DataFrame, column: str, name: str) -> np.ndarray:
    return part[column].to_numpy() & motifs.BIT[name] > 0


def played(table: pl.DataFrame) -> pl.DataFrame:
    """What playing each motif is worth when it is possible."""
    table, rows = moved(table), []
    for name in NAMES:
        part = table.filter(has(table, "could", name))
        did = has(part, "did", name)
        if not did.any():
            continue
        same = effect(part, did, others=True)
        extra = {f"{x}, other moves equal": same[x] for x in (BEYOND, f"{BEYOND} error")}
        rows.append({"motif": name} | halves(part, did) | extra)
    return pl.DataFrame(rows)


def allowed(table: pl.DataFrame) -> pl.DataFrame:
    """What preventing each motif of the other side is worth when it threatens."""
    table, rows = moved(table), []
    for name in NAMES:
        part = table.filter(has(table, "threat", name))
        still = has(part, "could_next", name)
        if not still.any():
            continue
        came = part.filter(still, pl.col("did_next").is_not_null())
        row = {"motif": name} | halves(part, ~still)
        rows.append(row | {"played if allowed": float(has(came, "did_next", name).mean())})
    return pl.DataFrame(rows)


def supported(table: pl.DataFrame) -> pl.DataFrame:
    """Motif moves against other moves that cost as much, where a motif is possible."""
    table = moved(table).filter(pl.col("could") > 0)
    rows = []
    for low, high in LOSSES:
        for what, some in (
            ("everyone", pl.lit(True)),
            ("below 1600", pl.col("rating") < 1600),
            ("1600 and above", pl.col("rating") >= 1600),
        ):
            part = table.filter(pl.col("loss") >= low, pl.col("loss") < high, some)
            found = halves(part, part["did"].to_numpy() > 0)
            rows.append({"costs from": low, "to": high, "players": what} | found)
    return pl.DataFrame(rows)


def linked(early: np.ndarray, late: np.ndarray, pairs: list[tuple[str, str]]) -> np.ndarray:
    """The motifs of moves 16 to 20 that follow one of moves 11 to 15 that leads to them."""
    out = np.zeros_like(late)
    for first, then in pairs:
        out |= np.where(early & motifs.BIT[first], late & motifs.BIT[then], 0).astype(late.dtype)
    return out


def contest(table: pl.DataFrame, pairs: list[tuple[str, str]]) -> pl.DataFrame:
    """What plans are worth against the other side's, from equally good positions after move 15."""
    keep = ["game", "half", "score", *motifs.COLUMNS]
    clocks = ["difference", "white_left", "black_left"]
    start = table.filter(ply=motifs.MIDDLE).select(*keep, *clocks, before="chance", pawns="pawns")
    end = table.filter(ply=motifs.END).select("game", after="chance", then="pawns")
    games = start.join(end, on="game").sort("game")
    early = [games[f"{side} early"].to_numpy() for side in ("white", "black")]
    late = [games[f"{side} late"].to_numpy() for side in ("white", "black")]
    plan = [linked(a, b, pairs) for a, b in zip(early, late, strict=True)]
    strength = [np.bitwise_count(x).astype(int) for x in plan]
    alone = [np.bitwise_count(x & ~y).astype(int) for x, y in zip(late, plan, strict=True)]
    first = motifs.flags(early[0]) - motifs.flags(early[1])
    kinds = motifs.flags(late[0]) - motifs.flags(late[1])
    counts = np.stack([strength[0] - strength[1], alone[0] - alone[1]], axis=1)
    before, after, score = (games[x].to_numpy() for x in ("before", "after", "score"))
    y = 100 * np.stack([score - before, after - before], axis=1)
    rest = 100 * (score - after)[:, None]
    start = equal(games["pawns"].to_numpy(), before)
    base = np.hstack([games[clocks].to_numpy(), first])
    later = equal(games["then"].to_numpy(), after)
    everyone = np.ones(len(games), bool)
    one = (strength[0] > 0) != (strength[1] > 0)
    both = (strength[0] > 0) & (strength[1] > 0) & (strength[0] != strength[1])
    sign = np.sign(strength[0] - strength[1])[:, None]
    follows, lone = "a motif that is part of a plan", "a motif on its own"
    asks = [
        ([follows, lone], counts, everyone),
        ([f"{follows}, against the same motif on its own"], np.hstack([counts[:, :1], kinds]),
         everyone),
        (["a plan against none"], sign, one),
        (["a stronger plan against a weaker one"], sign, both),
    ]  # fmt: skip
    rows = []
    half, who = games["half"].to_numpy(), np.arange(len(games))
    for names, x, use in asks:
        x = np.hstack([x, base]).astype(float)
        found = {}
        for name, some in (("A", use & (half == 0)), ("B", use & (half == 1)), ("", use)):
            a = ols(y[some], np.hstack([x, start])[some], who[some])
            b = ols(rest[some], np.hstack([x, later])[some], who[some])
            k = len(names)
            found[name] = [np.hstack([u[:k], v[:k]]) for u, v in zip(a, b, strict=True)]
        for i, name in enumerate(names):
            row: dict = {"what": name, "games": int(use.sum())}
            for j, kind in enumerate(("points", ENGINE, BEYOND)):
                a, b = found["A"][0][i, j], found["B"][0][i, j]
                value, error = (found[""][k][i, j] for k in (0, 1))
                row |= {f"{kind} A": a, f"{kind} B": b, kind: value, f"{kind} error": error}
            rows.append(row)
    return pl.DataFrame(rows)


def estimate(
    table: pl.DataFrame, pairs: list[tuple[str, str]], quiet: bool = False
) -> dict[str, pl.DataFrame]:
    """All the tables, corrected for the errors of Stockfish's scores.

    With `quiet`, only the first two, from moves that do not take anything or give check.
    """
    runs = []
    for some in (table, noisier(table)):
        seen = expected(some)
        if quiet:
            seen = seen.filter(~pl.col("takes"), ~pl.col("checks"))
            runs.append([played(seen), allowed(seen)])
            continue
        runs.append([played(seen), allowed(seen), supported(seen), contest(seen, pairs)])
    names = ("played", "allowed", "supported", "plans")
    return {
        name: judge(correct(found, noisy), many=name in names[:2])
        for name, found, noisy in zip(names[: len(runs[0])], *runs, strict=True)
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["score", "estimate"])
    parser.add_argument("--job", type=int, default=0)
    parser.add_argument("--games", type=int, default=6000, help="from each file")
    parser.add_argument("--nodes", type=int, default=NODES)
    parser.add_argument("--stockfish", default="./engine")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--data", type=Path, default=Path("data/worth"))
    parser.add_argument("--pairs", type=Path, default=Path("reports/setups/follow.csv"))
    parser.add_argument("--quiet", action="store_true", help="only quiet moves, for a check")
    parser.add_argument("--out", type=Path, default=Path("reports/motif-worth"))
    args = parser.parse_args()
    if args.step == "score":
        cfg = config.load(Path("config.every.toml"))
        shards = list_shards(MONTH, cfg.revision)
        raw = download(shards[args.job * len(shards) // JOBS], cfg.revision, Path("data/raw"))
        games = sample(raw, args.games, cfg.memory_limit)
        raw.unlink()
        batches = [games[i : i + 20] for i in range(0, len(games), 20)]
        work, rows = partial(score_games, args.stockfish, args.nodes), []
        with Pool(args.processes) as pool:
            for i, part in enumerate(pool.imap(work, batches), 1):
                rows += part
                if i % 20 == 0:
                    print(f"{20 * i} games", flush=True)
        args.data.mkdir(parents=True, exist_ok=True)
        table = pl.DataFrame(rows, infer_schema_length=None)
        table.write_parquet(args.data / f"{args.job:03}.parquet")
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        pairs = pl.read_csv(args.pairs).filter("holds").select("first", "then").rows()
        table = pl.read_parquet(args.data / "*.parquet").filter(pl.col("base") > 0)
        table = table.sort("game", "ply")
        print(table["game"].n_unique(), "games,", len(table), "positions", flush=True)
        off = table.filter(pl.col("deep").is_not_null()).select(
            size=pl.col("pawns").abs().cut(SIZES), off=pl.col("pawns") - pl.col("deep")
        )
        off = off.group_by("size", maintain_order=True).agg(
            pl.len().alias("positions"),
            typical=pl.col("off").abs().median(),
            spread=pl.col("off").std(),
        )
        off.write_csv(args.out / "errors.csv", float_precision=3)
        for name, found in estimate(table, pairs, args.quiet).items():
            found.write_csv(args.out / f"{name}.csv", float_precision=4)


if __name__ == "__main__":
    main()
