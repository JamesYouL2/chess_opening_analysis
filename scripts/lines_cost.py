"""What each pick at moves 2 to 5 gives up according to Stockfish. Writes reports/lines/cost.csv.

uv run --with chess python scripts/lines_cost.py PATH_TO_STOCKFISH
"""

import sys
from multiprocessing import Pool

import chess
import chess.engine
import polars as pl

NODES = 4_000_000  # for the best move, and again for the pick


def cost(job: tuple[str, str]) -> dict:
    position, move = job
    board = chess.Board()
    for played in position.split():
        board.push_san(played)
    engine = chess.engine.SimpleEngine.popen_uci(sys.argv[1])
    limit = chess.engine.Limit(nodes=NODES)
    best = engine.analyse(board, limit)["score"].pov(board.turn).score(mate_score=3000)
    side = board.turn
    board.push_san(move)
    after = engine.analyse(board, limit)
    engine.quit()
    value = after["score"].pov(side).score(mate_score=3000)
    reply = board.san(after["pv"][0])
    given_up = max(0, best - value)
    return {"position": position, "move": move, "given_up": given_up, "value": value} | {
        "best_reply": reply
    }


def main() -> None:
    picks = pl.read_csv("reports/lines/moves.csv").filter("pick").select("position", "move")
    with Pool(5) as pool:
        rows = pool.map(cost, picks.rows(), chunksize=1)
    pl.DataFrame(rows).write_csv("reports/lines/cost.csv")


if __name__ == "__main__":
    main()
