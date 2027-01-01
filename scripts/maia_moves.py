# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "maia3 @ git+https://github.com/CSSLab/maia3@1e13597c42d4858b7cfd7cfdae01e297263364b2",
#     "numpy",
#     "polars",
#     "torch",
# ]
#
# [tool.uv.sources]
# torch = { index = "cpu" }
#
# [[tool.uv.index]]
# name = "cpu"
# url = "https://download.pytorch.org/whl/cpu"
# explicit = true
# ///
"""What Maia-3 expects people of several ratings to play in each position, and how they score.

Maia-3 (arXiv 2605.19091) learned from Lichess blitz games from January 2023 to July 2025. It runs
in its own environment: `uv run --script scripts/maia_moves.py`. Writes `maia/moves-*.parquet`, the
chance of every legal move, and `maia/values-*.parquet`, results for the side to move.
"""

import argparse
from collections import deque
from pathlib import Path

import chess
import polars as pl
import torch
from maia3.dataset import get_historical_tokens, get_legal_moves_mask, tokenize_board
from maia3.model_registry import resolve_checkpoint_path
from maia3.uci import load_model, parse_args
from maia3.utils import get_all_possible_moves, mirror_move

MODEL, REVISION = "maia3-23m", "51a0145a8178046f7de23119160b136672deeb2b"
RATINGS = [1200, 1600, 2000, 2300]  # of both players, one for each level of transpositions.py
BATCH = 64


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/maia"))
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--ratings", type=int, nargs="+", default=RATINGS)
    args = parser.parse_args()
    part, parts = map(int, args.part.split("/"))
    cfg = parse_args(["--model", MODEL, "--device", "cpu", "--no-use-amp"])
    cfg.checkpoint_path = resolve_checkpoint_path(cfg.model_spec, revision=REVISION)
    model = load_model(cfg)
    index = {move: i for i, move in enumerate(get_all_possible_moves())}
    table = pl.read_parquet(args.data / "positions.parquet")
    lines = ["", *table.unique("epd", keep="first").sort("epd")["line"]]  # "" is the start
    lines = lines[part - 1 :: parts]
    moves, values = [], []
    for first in range(0, len(lines), BATCH):
        boards, tokens, masks = [], [], []
        for line in lines[first : first + BATCH]:
            board = chess.Board()
            history = deque([tokenize_board(board)], maxlen=cfg.history)
            for move in line.split():
                board.push_san(move)
                history.append(tokenize_board(board))
            boards.append(board)
            tokens.append(get_historical_tokens(history, cfg, 0.0, 0.0, 0.0, 0.0))
            masks.append(get_legal_moves_mask(board, index))
        batch, mask = torch.stack(tokens), torch.stack(masks)
        for level, rating in enumerate(args.ratings):
            ratings = torch.full((len(boards),), rating, dtype=torch.long)
            with torch.inference_mode():
                logits, value, _ = model(batch, ratings, ratings)
            chances = logits.float().masked_fill(~mask, float("-inf")).softmax(-1)
            results = value.float().softmax(-1).tolist()  # loss, draw, win
            for board, chance, result in zip(boards, chances, results, strict=True):
                values.append((board.epd(), level, *result))
                for move in board.legal_moves:
                    name = move.uci() if board.turn else mirror_move(move.uci())
                    p = chance[index[name]].item()
                    moves.append((board.epd(), board.san(move), level, p))
        if first // BATCH % 10 == 0:
            print(f"{first} of {len(lines)}", flush=True)
    out = args.data / "maia"
    out.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(moves, schema=["epd", "move", "level", "p"], orient="row").write_parquet(
        out / f"moves-{part}.parquet"
    )
    schema = ["epd", "level", "loss", "draw", "win"]
    pl.DataFrame(values, schema=schema, orient="row").write_parquet(out / f"values-{part}.parquet")


if __name__ == "__main__":
    main()
