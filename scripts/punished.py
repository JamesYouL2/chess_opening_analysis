"""Which opening moves do masters punish, and do blitz players?

punished.csv has every move that masters played in `LEAST` games or more, against the other moves in
the same position (`compare` in `masters_database.py`): what it scores, what it costs by Stockfish,
the same in blitz, and how often masters and blitz players answer it with Stockfish's best reply.
`punished` marks those that do worse by more than `CLEAR` standard errors, in both eras.

risky.csv has the moves of the recommended repertoires that Stockfish likes least, with its replies
from a longer look: how often blitz players find one that is nearly the best, and the score then.

gambits.csv has known gambits, those of `transpositions.py` and `MORE`. The ones that are too rare
for the crawl of `masters_database.py` are asked for here.
"""

import argparse
import math
import time
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import numpy as np
import polars as pl
from masters_database import CLEAR, ERAS, SCHEMA, after, ask, load, position, together
from masters_database import SPREAD as MASTERS_SPREAD
from transpositions import EVERYONE, SPREAD, Total, Tree, read

LEAST = 400  # games of masters with a move
COMMON = (1000, 5000)  # games of masters and of blitz with a move, for the correlations
# The recommended repertoires, for blitz and for masters as well.
STARTS = {"white": ["d4", "e4"], "black": ["e4 e5", "d4 c5", "d4 Nf6"]}
REACHED = 0.03  # share of a repertoire's games
WORSE = 0.25  # pawns below the starting position
NEAR = 0.2  # pawns behind the best reply
SECONDS = 8
MORE = {  # gambits that masters play, with the move that offers the pawn last
    "white": {
        "Marshall Gambit (Semi-Slav)": "d4 d5 c4 e6 Nc3 c6 e4",
        "Anti-Moscow Gambit": "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 Bg5 h6 Bh4",
        "Geller Gambit (Slav)": "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 e4",
        "Shabalov-Shirov Gambit": "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Qc2 Bd6 g4",
        "Milner-Barry Gambit": "e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6 Bd3",
        "Alekhine-Chatard Attack": "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7 e5 Nfd7 h4",
        "Poisoned Pawn (Najdorf)": "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Bg5 e6 f4 Qb6 Qd2",
        "Polugaevsky Gambit": "d4 Nf6 c4 e6 Nf3 b6 g3 Bb7 Bg2 Be7 O-O O-O d5",
        "Catalan, leaving c4": "d4 Nf6 c4 e6 Nf3 d5 g3",
        "Urusov Gambit": "e4 e5 Bc4 Nf6 d4",
        "Reti Gambit": "Nf3 d5 c4",
    },
    "black": {
        "Marshall Attack (Ruy Lopez)": "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O c3 d5",
        "Two Knights, 5...Na5": "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5",
        "Falkbeer Countergambit": "e4 e5 f4 d5",
        "Scandinavian with 2...Nf6": "e4 d5 exd5 Nf6",
        "Poisoned Pawn (Winawer)": "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3 Ne7 Qg4 Qc7",
        "Blumenfeld Gambit": "d4 Nf6 c4 e6 Nf3 c5 d5 b5",
        "Hennig-Schara Gambit": "d4 d5 c4 e6 Nc3 c5 cxd5 cxd4",
        "Winawer Countergambit (Slav)": "d4 d5 c4 c6 Nc3 e5",
        "Fajarowicz Gambit": "d4 Nf6 c4 e5 dxe5 Ne4",
        "Bellon Gambit": "c4 e5 Nc3 Nf6 Nf3 e4 Ng5 b5",
    },
}


class Blitz:
    """Results and replies in blitz, by position and half-move."""

    def __init__(self, folder: Path, color: str) -> None:
        lines = read(folder, "main", color)
        self.color = color
        self.t = Tree(lines, color)
        self.games: Total = self.t.games(lines.sums["all"]).of(EVERYONE)
        self.node = {
            key: i for i, key in enumerate(zip(self.t.name, self.t.ply, strict=True))
        }  # fmt: skip

    def move(self, name: str, ply: int, move: str) -> tuple[float, float, float, float]:
        """Games, share, score, and score beyond the other moves in the position."""
        node = self.node.get((name, ply))
        if node is None or move not in self.t.moves[node]:
            return 0, 0, math.nan, math.nan
        edge = self.t.moves[node][move][0]
        n, points = self.games.played[edge], self.games.scored[edge]
        every, total = self.games.count[node], self.games.points[node]
        rest = (total - points) / (every - n) if every > n else math.nan
        score = points / n if n else math.nan
        return n, n / every if every else 0, score, score - rest


def punished(moves: pl.DataFrame, table: pl.DataFrame, pawns: dict, blitz: Blitz) -> pl.DataFrame:
    color = blitz.color
    sign = 1 if color == "white" else -1
    both = load(together(table), "both", color)
    rows = []
    for row in moves.filter(pl.col("games") >= LEAST, color=color).iter_rows(named=True):
        after = row["after"] or ""
        name, ply = position(after), len(after.split())
        known = both.moves[name]
        to = known[row["move"]][0]
        worth = {move: sign * pawns[x] for move, (x, _) in known.items() if x in pawns}
        out = {k: row[k] for k in ("color", "after", "move", "games", "edge", "error")}
        out["after"] = after
        out |= {"score": both.points.get(to), "cost": None}
        out["punished"] = row["edge"] < -CLEAR * row["error"] and all(
            row[f"edge {era}"] < 0 for era in ERAS
        )
        if row["move"] in worth:
            out["cost"] = max(worth.values()) - worth[row["move"]]
        n, _, score, edge = blitz.move(name, ply, row["move"])
        rest = (blitz.games.count[blitz.node[name, ply]] if n else 0) - n
        out |= {"blitz_games": int(n), "blitz_score": score, "blitz_edge": edge}
        out["blitz_error"] = SPREAD * math.sqrt(1 / n + 1 / rest) if n and rest else None
        replies = both.moves.get(to, {})
        ahead = {move: sign * pawns[x] for move, (x, _) in replies.items() if x in pawns}
        out |= {"reply": None, "masters_find": None, "blitz_find": None}
        if ahead:
            best = min(ahead, key=lambda move: ahead[move])
            total = sum(k for _, k in replies.values())
            out |= {"reply": best, "masters_find": replies[best][1] / total}
            out["blitz_find"] = blitz.move(to, ply + 1, best)[1]
        rows.append(out)
    return pl.DataFrame(rows, infer_schema_length=None).fill_nan(None).sort("edge")


def agreement(found: pl.DataFrame) -> pl.DataFrame:
    """How well blitz and Stockfish predict which moves do well among masters."""
    common = found.filter(
        pl.col("games") >= COMMON[0], pl.col("blitz_games") >= COMMON[1]
    ).drop_nulls(["cost", "blitz_edge"])
    edge = common["edge"].to_numpy()
    return pl.DataFrame(
        {
            "moves": [len(common)],
            "with_blitz": [np.corrcoef(edge, common["blitz_edge"].to_numpy())[0, 1]],
            "with_stockfish": [np.corrcoef(edge, -common["cost"].to_numpy())[0, 1]],
        }
    )


def look(work: tuple[str, str]) -> list[tuple[str, float]]:
    """The best replies after a line, in pawns for the player who has just moved."""
    line, path = work
    board = chess.Board(f"{position(line)} 0 1")
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        engine.configure({"Threads": 1, "Hash": 128})
        found = engine.analyse(board, chess.engine.Limit(time=SECONDS), multipv=8)
    return [
        (board.san(x["pv"][0]), x["score"].pov(not board.turn).score(mate_score=10_000) / 100)
        for x in found
        if "pv" in x and "score" in x
    ]


def risky(lines: pl.DataFrame, blitz: Blitz, path: str, processes: int) -> pl.DataFrame:
    """`lines` has the moves of the recommended repertoires, with Stockfish's pawns for each."""
    color = blitz.color
    start = 0.34 if color == "white" else -0.34
    here = lines.filter(
        pl.col("start").is_in(STARTS[color]), pl.col("move").is_not_null(),
        pl.col("reached") >= REACHED, pl.col("pawns") <= start - WORSE,
        color=color, kind="sound",
    ).sort("reached", descending=True)  # fmt: skip
    here = here.with_columns(pl.col("after").fill_null("")).unique(
        ["after", "move"], keep="first", maintain_order=True
    )
    whole = [f"{after} {move}".strip() for after, move in here.select("after", "move").iter_rows()]
    with Pool(processes) as pool:
        replies = pool.map(look, [(line, path) for line in whole], 1)
    rows = []
    for row, line, found in zip(here.iter_rows(named=True), whole, replies, strict=True):
        ply = len(line.split())
        near = [move for move, pawns in found if pawns <= found[0][1] + NEAR]
        seen = [blitz.move(position(line), ply, move) for move in near]
        games = sum(n for n, *_ in seen)
        points = sum(n * score for n, _, score, _ in seen if n)
        best = blitz.move(position(line), ply, near[0])
        rows.append(
            {k: row[k] for k in ("color", "start", "after", "move", "reached")}
            | {"pawns": found[0][1], "average": row["average"], "reply": near[0]}
            | {"found": best[1], "score_then": best[2], "near": " ".join(near)}
            | {"near_found": sum(share for _, share, *_ in seen)}
            | {"near_score": points / games if games else None}
        )
    return pl.DataFrame(rows, infer_schema_length=None).fill_nan(None).sort("pawns")


def extend(table: pl.DataFrame, lines: list[str], pause: float) -> pl.DataFrame:
    """The games of masters after each line, and in the two positions before, where missing."""
    seen, rows = set(table["before"]), []
    for line in lines:
        moves = line.split()
        for ply in range(max(len(moves) - 2, 0), len(moves) + 1):
            start = " ".join(moves[:ply])
            name = position(start)
            if name in seen:
                continue
            seen.add(name)
            for era, years in ERAS.items():
                for x in ask(name, years):
                    n = x["white"], x["draws"], x["black"]
                    to = after(name, x["san"])
                    rows.append((name, to, ply, era, x["san"], *n, x["averageRating"], start))
                time.sleep(pause)
    new = pl.DataFrame(rows, schema=SCHEMA, orient="row")
    return pl.concat([table.select(list(SCHEMA)), new], how="vertical_relaxed")


def gambits(
    table: pl.DataFrame, known: pl.DataFrame, blitz: Blitz, path: str, processes: int
) -> pl.DataFrame:
    """Each gambit against the other moves in the same position, among masters and in blitz."""
    color = blitz.color
    named = [*known.filter(color=color).select("gambit", "line").iter_rows()]
    named += MORE.get(color, {}).items()
    with Pool(processes) as pool:
        replies = pool.map(look, [(line, path) for _, line in named], 1)
    eras = {"": together(table), **{f" {era}": table.filter(era=era) for era in ERAS}}
    rows = []
    for (gambit, line), found in zip(named, replies, strict=True):
        start, _, move = line.rpartition(" ")
        name, to = position(start), position(line)
        row: dict = {"color": color, "gambit": gambit, "line": line, "pawns": found[0][1]}
        for suffix, games in eras.items():
            near = games.filter(pl.col("before").is_in([name, to]) | pl.col("after").is_in([name]))
            era = load(near, near["era"][0] if len(near) else "", color)
            n, total = era.games.get(to, 0), era.games.get(name, 0)
            row[f"games{suffix}"] = int(era.moves.get(name, {}).get(move, ("", 0))[1])
            if not n or total <= n:
                row |= {f"score{suffix}": None, f"edge{suffix}": None, f"error{suffix}": None}
                continue
            # Other orders of moves can lead to the gambit as well, so count only this one.
            share = row[f"games{suffix}"]
            rest = (total * era.points[name] - share * era.points[to]) / (total - share)
            row |= {f"score{suffix}": era.points[to], f"edge{suffix}": era.points[to] - rest}
            row[f"error{suffix}"] = MASTERS_SPREAD * math.sqrt(1 / n + 1 / (total - share))
        # Each era against its own alternatives, as in `compare`.
        both = [(row[f"edge {x}"], row[f"error {x}"] ** -2) for x in ERAS if row[f"error {x}"]]
        if both:
            weight = sum(w for _, w in both)
            row |= {"edge": sum(e * w for e, w in both) / weight, "error": weight**-0.5}
        n, _, score, edge = blitz.move(name, len(start.split()), move)
        rows.append(row | {"blitz_games": int(n), "blitz_score": score, "blitz_edge": edge})
    return pl.DataFrame(rows, infer_schema_length=None).fill_nan(None).sort("color", "edge")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--table", type=Path, default=Path("data/masters/database.parquet"))
    parser.add_argument("--pawns", type=Path, default=Path("data/masters/database-pawns.parquet"))
    parser.add_argument("--stockfish", required=True)
    parser.add_argument("--processes", type=int, default=3)
    parser.add_argument("--pause", type=float, default=1, help="seconds between requests")
    parser.add_argument("--out", type=Path, default=Path("reports/masters"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    table, pawns = pl.read_parquet(args.table), dict(pl.read_parquet(args.pawns).iter_rows())
    reports = Path("reports")
    moves = pl.read_csv(reports / "masters/moves.csv", infer_schema_length=None)
    lines = pl.concat(
        [
            pl.read_csv(reports / name, infer_schema_length=None)
            for name in ("transpositions/lines.csv", "masters/hybrid-lines.csv")
        ],
        how="diagonal_relaxed",
    )
    known = pl.read_csv(reports / "transpositions/gambits.csv")
    asked = [*known["line"], *(line for more in MORE.values() for line in more.values())]
    wide = extend(table, asked, args.pause)
    found, low, offers = [], [], []
    for color in STARTS:  # one at a time, as both do not fit in memory
        blitz = Blitz(args.folder, color)
        found.append(punished(moves, table, pawns, blitz))
        low.append(risky(lines, blitz, args.stockfish, args.processes))
        offers.append(gambits(wide, known, blitz, args.stockfish, args.processes))
        del blitz
    every = pl.concat(found, how="vertical_relaxed")
    every.write_csv(args.out / "punished.csv", float_precision=3)
    agreement(every).write_csv(args.out / "punished-agreement.csv", float_precision=3)
    pl.concat(low, how="vertical_relaxed").write_csv(args.out / "risky.csv", float_precision=3)
    offers = pl.concat(offers, how="diagonal_relaxed")
    offers.write_csv(args.out / "gambits.csv", float_precision=3)


if __name__ == "__main__":
    main()
