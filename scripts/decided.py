"""How much of a blitz game is decided in the opening?

Exploratory. Stockfish scores random games of June 2025 after moves 5, 8, 12, 20 and 30, and the
script asks how well rating and position predict the result at each point. Takes about 15 minutes on
four cores, and writes reports/decided.csv.

    uv run --with chess python scripts/decided.py PATH_TO_STOCKFISH [--games 6000]
"""

import argparse
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import duckdb
import numpy as np
import polars as pl
from sklearn.linear_model import LogisticRegression

GAMES = "data/games/month=2025-06/*.parquet"
MOVES = (5, 8, 12, 20, 30)
NODES = 60_000  # Stockfish positions per score
BANDS = {"all": (0, 9999), "under 1200": (0, 1200), "1200 to 1599": (1200, 1600),
         "1600 to 1999": (1600, 2000), "2000 and up": (2000, 9999)}  # fmt: skip


def evaluate(job: tuple[str, list[tuple[str, str]]]) -> list[dict]:
    """Centipawns for White after each of MOVES that the game reached."""
    path, games = job
    engine = chess.engine.SimpleEngine.popen_uci(path)
    out = []
    for game, moves in games:
        board, row = chess.Board(), {"game_id": game}
        for ply, move in enumerate(moves.split()[: 2 * MOVES[-1]], 1):
            board.push_san(move)
            if ply % 2 == 0 and ply // 2 in MOVES and not board.is_game_over():
                score = engine.analyse(board, chess.engine.Limit(nodes=NODES))["score"]
                row[f"after_{ply // 2}"] = score.white().score(mate_score=3000)
        out.append(row)
    engine.quit()
    return out


def explained(x: np.ndarray, score: np.ndarray) -> float:
    """Share of the variance of results that `x` predicts, in games not used to fit it."""
    fold = np.arange(len(score)) % 5
    predicted = np.zeros(len(score))
    for i in range(5):
        fit = fold != i
        # A draw counts as half a win and half a loss.
        model = LogisticRegression(alpha=0.1).fit(
            np.vstack([x[fit], x[fit]]),
            np.repeat([1, 0], fit.sum()),
            sample_weight=np.concatenate([score[fit], 1 - score[fit]]),
        )
        predicted[~fit] = model.predict_proba(x[~fit])[:, 1]
    return 1 - ((score - predicted) ** 2).sum() / ((score - score.mean()) ** 2).sum()


def summarize(games: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for band, (low, high) in BANDS.items():
        own = games.filter(pl.col("rating").is_between(low, high, closed="left"))
        for move in MOVES:
            here = own.drop_nulls(f"after_{move}")
            score = here["score"].to_numpy()
            # White starts about a quarter of a pawn ahead.
            pawns = here[f"after_{move}"].to_numpy() / 100 - 0.25
            rating = here["difference"].to_numpy()[:, None] / 400
            position = np.column_stack([np.tanh(pawns / 5), np.clip(pawns, -3, 3)])
            clear = np.abs(pawns) >= 1
            ahead = np.where(pawns > 0, score, 1 - score)
            rows.append(
                {
                    "rating": band,
                    "after_move": move,
                    "games": len(here),
                    "explained_by_rating": explained(rating, score),
                    "with_position": explained(np.hstack([rating, position]), score),
                    "a_pawn_ahead": clear.mean(),
                    "who_then_scores": ahead[clear].mean(),
                    "typical_gap": np.median(np.abs(pawns)),
                }
            )
    return pl.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stockfish")
    parser.add_argument("--games", type=int, default=6000)
    parser.add_argument("--scores", type=Path, help="scores to use instead of running Stockfish")
    parser.add_argument("--out", type=Path, default=Path("reports/decided.csv"))
    args = parser.parse_args()
    with duckdb.connect() as con:
        con.execute("SET memory_limit = '3GB'")
        rows = con.execute(
            f"""SELECT game_id, any_value(moves), any_value((player_elo + opp_elo) / 2),
                any_value(if(color = 'white', 1, -1) * (player_elo - opp_elo)),
                any_value(if(color = 'white', score, 1 - score))
            FROM read_parquet('{GAMES}') WHERE hash(game_id || 'decided') % 1000 < 4
            GROUP BY game_id ORDER BY hash(game_id) LIMIT {args.games}"""
        ).fetchall()
    columns = ["game_id", "moves", "rating", "difference", "score"]
    games = pl.DataFrame(rows, columns, orient="row")
    if args.scores:
        scores = pl.read_parquet(args.scores)
    else:
        pairs = [(row[0], row[1]) for row in rows]
        jobs = [(args.stockfish, pairs[i : i + 50]) for i in range(0, len(pairs), 50)]
        with Pool(4) as pool:
            found = [row for part in pool.imap_unordered(evaluate, jobs) for row in part]
        scores = pl.DataFrame(found, infer_schema_length=None)
    summarize(games.join(scores, on="game_id")).write_csv(args.out, float_precision=3)


if __name__ == "__main__":
    main()
