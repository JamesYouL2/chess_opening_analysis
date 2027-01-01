"""Stockfish's score for every position in the repertoires on the page.

The repertoires were chosen with a quick look at positions that are common enough. This takes a
longer one at all that the page shows: after each move of a repertoire, each move that is about as
good, each move that masters do better with, and each move of the opponent that leads to a line
listed elsewhere. Positions that the file already has with as many nodes are left as they are.
"""

import argparse
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import polars as pl

LINES = ["transpositions/lines.csv", "masters/hybrid-lines.csv"]
LINES += ["page/lines.csv", "page/hybrid-lines.csv"]
MASTERS = ["masters/blitz-moves.csv", "page/blitz-moves.csv"]
OTHERS = ["also", "instead", "masters_better"]  # columns with moves in place of the one listed
SCHEMA = {"epd": pl.String, "pawns": pl.Float64, "depth": pl.Int64, "nodes": pl.Int64}


def after(line: str) -> str:
    board = chess.Board()
    for move in line.split():
        board.push_san(move)
    return board.epd()


def shown(reports: Path) -> set[str]:
    """Every position in the tables of repertoires and gambits."""
    lines = {"", *pl.read_csv(reports / "transpositions/gambits.csv")["line"]}
    for path in LINES:
        table = pl.read_csv(reports / path, infer_schema_length=None)
        for row in table.filter(pl.col("kind") != "by order").iter_rows(named=True):
            start = row["after"] or ""
            lines.add(f"{start} {row['move'] or ''}".strip())
            for name in OTHERS:
                lines |= {f"{start} {move}".strip() for move in (row.get(name) or "").split()}
    for path in MASTERS:
        masters = pl.read_csv(reports / path, infer_schema_length=None)
        for start, move in masters.select("after", "better").drop_nulls("better").iter_rows():
            lines.add(f"{start or ''} {move}".strip())
    return {after(line) for line in lines}


def score(path: str, nodes: int, names: list[str]) -> list[tuple[str, float, int, int]]:
    """In pawns for White. 100 and more is a forced mate."""
    out = []
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        engine.configure({"Hash": 128})
        for name in names:
            board = chess.Board(f"{name} 0 1")
            info = engine.analyse(board, chess.engine.Limit(nodes=nodes), game=object())
            found = info.get("score")
            assert found is not None
            pawns = found.white().score(mate_score=100_000) / 100
            out.append((name, pawns, info.get("depth", 0), nodes))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stockfish", required=True)
    parser.add_argument("--nodes", type=int, default=3_000_000)
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--known", type=Path, default=Path("reports/transpositions/stockfish.csv"))
    parser.add_argument("--out", type=Path, default=Path("reports/transpositions/stockfish.csv"))
    args = parser.parse_args()
    wanted = shown(args.reports)
    known = pl.DataFrame(schema=SCHEMA)
    if args.known.exists():
        known = pl.read_csv(args.known, schema=SCHEMA)
        known = known.filter(pl.col("epd").is_in(wanted), pl.col("nodes") >= args.nodes)
    index, parts = map(int, args.part.split("/"))
    todo = sorted(wanted - set(known["epd"]))[index - 1 :: parts]
    print(f"{len(todo)} positions to do, of {len(wanted)}", flush=True)
    with Pool(args.processes) as pool:
        work = partial(score, args.stockfish, args.nodes)
        found = pool.map(work, [todo[i : i + 20] for i in range(0, len(todo), 20)], 1)
    table = pl.DataFrame([x for part in found for x in part], schema=SCHEMA, orient="row")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pl.concat([known, table]).sort("epd").write_csv(args.out, float_precision=2)


if __name__ == "__main__":
    main()
