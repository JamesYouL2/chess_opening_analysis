"""Phase 6: the data behind the page in `docs/`, which reports on one Lichess player's openings.

The page downloads the player's games in the browser and does the rest there (`docs/report.js`).
This puts the lists of best moves, their cost according to Stockfish, and the expected scores into
`docs/data.json`. Run it again when any of those change.
"""

import argparse
import json
import math
from pathlib import Path
from typing import Any

import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.expected import MAX_DIFF
from chess_opening_analysis.nodes import NODES

KINDS = ("new", "specialist")


def pool(values: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """One estimate and 95% interval from independent ones, wider if they disagree."""
    weights = [(3.92 / (high - low)) ** 2 for _, low, high in values]
    mean = sum(w * v[0] for w, v in zip(weights, values, strict=True)) / sum(weights)
    disagreement = sum(w * (v[0] - mean) ** 2 for w, v in zip(weights, values, strict=True))
    spread = max(1.0, disagreement / max(1, len(values) - 1))
    half = 1.96 * math.sqrt(spread / sum(weights))
    return mean, mean - half, mean + half


def positions(lists: Path, common_share: float) -> list[dict[str, Any]]:
    """Every move at each position: its edge over the usual move, in points per 100 games.

    July, August and May together. `listed` says whether a move may be recommended: common moves
    may, and rarer ones only if May confirmed them.
    """
    search = pl.read_csv(lists / "moves.csv")
    confirm = pl.read_csv(lists / "confirm/moves.csv")
    keys = ["node", "list", "choice"]
    found: dict[tuple[str, str, str], list[tuple[float, float, float]]] = {}
    for frame in (search, confirm):
        for *key, edge, low, high in frame.select(*keys, "edge", "low", "high").iter_rows():
            found.setdefault((key[0], key[1], key[2]), []).append((edge, low, high))
    listed = {
        *search.filter(pl.col("share") >= common_share).select(keys).iter_rows(),
        *confirm.filter("confirmed").select(keys).iter_rows(),
    }
    usual = dict(search.select("node", "usual").unique().iter_rows())
    nodes: dict[str, dict[str, Any]] = {
        node: {
            "node": node,
            "prefix": prefix,
            "usual": usual[node],
            "moves": {
                usual[node]: {kind: {"edge": [0, 0, 0], "listed": True} for kind in KINDS},
            },
        }
        for node, prefix in NODES.items()
    }
    for key, values in found.items():
        node, kind, move = key
        edge = [round(100 * value, 3) for value in pool(values)]
        nodes[node]["moves"].setdefault(move, {})[kind] = {"edge": edge, "listed": key in listed}
    scored = pl.read_csv(lists / "stockfish.csv").filter(pl.col("choice") != "")
    for node, move, cost, replies in scored.select(
        "node", "choice", "given_up", "best_replies"
    ).iter_rows():
        if move in nodes[node]["moves"]:
            nodes[node]["moves"][move] |= {"cost": cost, "replies": (replies or "").split()}
    return list(nodes.values())


def later_moves(folder: Path) -> list[dict[str, Any]]:
    """The confirmed picks at moves 2 to 5, those that matter in most games first."""
    picks = (
        pl.read_csv(folder / "moves.csv")
        .filter("confirmed")
        .join(pl.read_csv(folder / "cost.csv"), on=["position", "move"], validate="1:1")
    )
    out = []
    for row in picks.iter_rows(named=True):
        edge = pool(
            [
                (value, value - 1.96 * sd, value + 1.96 * sd)
                for value, sd in ((row["expected"], row["sd"]), (row["may"], row["may_error"]))
            ]
        )
        out.append(
            {
                "prefix": row["position"].split(),
                "usual": row["usual"],
                "move": row["move"],
                "edge": [round(value, 3) for value in edge],
                "share": row["position_share"],
                "cost": row["given_up"],
                "reply": row["best_reply"],
            }
        )
    return sorted(out, key=lambda line: -line["share"] * line["edge"][0])


def expected(model: Path) -> dict[str, dict[str, list[float]]]:
    """Expected scores by color and time control, for rating differences from -600 to 600."""
    curves = pl.read_parquet(model / "expected.parquet").sort("diff")
    out: dict[str, dict[str, list[float]]] = {}
    for (color, control), part in curves.group_by("color", "control", maintain_order=True):
        assert part["diff"].to_list() == list(range(-MAX_DIFF, MAX_DIFF + 1))
        out.setdefault(str(color), {})[str(control)] = part["expected"].round(4).to_list()
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--out", type=Path, default=Path("docs/data.json"))
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings, repertoire = cfg.page, cfg.repertoire
    assert settings is not None and repertoire is not None
    data = {
        "settings": {
            "ratingGames": settings.rating_games,
            "minGames": settings.min_games,
            "ownGames": settings.own_games,
            "specialistFrom": repertoire.specialist_from,
            "punishable": settings.punishable,
            "margin": settings.margin,
            "topRating": settings.top_rating,
        },
        "positions": positions(Path(settings.lists), repertoire.common_share),
        "lines": later_moves(Path(settings.lines)),
        "expected": expected(Path(settings.model)),
    }
    args.out.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
