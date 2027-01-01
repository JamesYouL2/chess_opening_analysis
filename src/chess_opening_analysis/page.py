"""Phase 6: the data behind the page in `docs/`, which reports on one Lichess player's openings.

The page downloads the player's games in the browser and does the rest there (`docs/report.js`).
This puts the lists of best moves, their cost according to Stockfish, and the expected scores into
`docs/data.json`, and the repertoires of `reports/transpositions` into `docs/repertoires.json`. Run
it again when any of those change.
"""

import argparse
import json
import math
from pathlib import Path
from typing import Any

import chess
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.expected import MAX_DIFF
from chess_opening_analysis.nodes import NODES

KINDS = ("new", "specialist")
GAMBIT = 0.5  # pawns given up from the starting position; with less, only the name is a gambit
MASTERS = 400  # games of masters with a move, to show their result; about 3.5 points either way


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


GROUPS = {
    "white": ("White", "white", ""),
    "black-e4": ("Black against 1.e4", "black", "e4"),
    "black-d4": ("Black against 1.d4", "black", "d4"),
}


def in_order(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each line right after the one it continues, and the most common first among the others."""
    below: dict[int | None, list[int]] = {}
    paths = [[*line["after"].split(), *([line["move"]] if line["move"] else [])] for line in lines]
    for i, line in enumerate(lines):
        before = line["after"].split()
        parents = [
            j for j, path in enumerate(paths) if j != i and path and before[: len(path)] == path
        ]
        parent = max(parents, key=lambda j: len(paths[j]), default=None)
        below.setdefault(parent, []).append(i)
    out: list[dict[str, Any]] = []

    def add(parent: int | None) -> None:
        for i in sorted(below.get(parent, []), key=lambda i: -lines[i]["share"]):
            out.append(lines[i])
            add(i)

    add(None)
    return out


Masters = dict[tuple[str, str], dict[str, Any]]  # by the line before, and the move


def among_masters(table: pl.DataFrame, color: str) -> Masters:
    """What masters score with each move, and the one that they clearly do better with, if any."""
    found: Masters = {}
    for row in table.filter(
        pl.col("points").is_not_null(), pl.col("games") >= MASTERS, color=color
    ).iter_rows(named=True):
        entry: dict[str, Any] = {"score": [row["points"], round(1.96 * row["error"], 3)]}
        if row["better"]:
            entry |= {"better": row["better"], "betterScore": row["better_points"]}
        found[row["after"] or "", row["move"]] = entry
    return found


class Stockfish:
    """Its scores of every position on the page, from `scripts/page_stockfish.py`."""

    def __init__(self, path: Path) -> None:
        self.pawns = dict(pl.read_csv(path).select("epd", "pawns").iter_rows())

    def __call__(self, line: str, color: str) -> float:
        """Pawns for a color after a line."""
        board = chess.Board()
        for move in line.split():
            board.push_san(move)
        pawns = self.pawns[board.epd()]
        return pawns if color == "white" else -pawns


def moves_of(
    lines: pl.DataFrame, start: list[str], masters: Masters, stockfish: Stockfish
) -> list[dict[str, Any]]:
    return in_order(
        [
            {
                "after": line["after"] or "",
                "move": line["move"],
                "share": line["reached"],
                "score": line["move"] and [line["average"], line["error"]],
                "pawns": stockfish(f"{line['after'] or ''} {line['move'] or ''}", line["color"]),
                "masters": masters.get((line["after"] or "", line["move"])),
                "also": [
                    [move, stockfish(f"{line['after'] or ''} {move}", line["color"])]
                    for move in (line["also"] or "").split()
                ],
                "joins": line["joins"],
                "unsure": line["agree"] == 0 and not line["also"],
                "instead": line.get("instead"),
            }
            for line in lines.iter_rows(named=True)
            if len((line["after"] or "").split()) >= len(start)
        ]
    )


def repertoires(folder: Path, masters: Path) -> dict[str, Any]:
    """Whole repertoires to move 5, with sound moves only and with any, and known gambits.

    Each for blitz, and for both: with the moves of masters where those gain them more than they
    cost blitz players. `masters` has what masters score with them.
    """

    def table(name: str, where: Path = folder) -> pl.DataFrame:
        return pl.read_csv(where / f"{name}.csv", infer_schema_length=None)

    def score(row: dict[str, Any], name: str, least: float = 0) -> list[float]:
        return [row[name], round(1.96 * max(row[f"{name}_error"], least), 3)]

    scores, lines, levels = table("repertoires"), table("lines"), table("levels")
    hybrid, hybrid_lines = table("hybrid", masters), table("hybrid-lines", masters)
    results = table("blitz-moves", masters)
    stockfish = Stockfish(folder / "stockfish.csv")
    named = {x: x.removeprefix("masters_") for x in hybrid_lines.columns if "masters_" in x}
    hybrid_results = hybrid_lines.select("color", "after", "move", *named).rename(named)
    groups = []
    for key, (title, color, first) in GROUPS.items():
        starts: dict[str, dict[str, Any]] = {}
        moves = among_masters(results, color)
        hybrid_moves = among_masters(hybrid_results, color)
        own = pl.col("start").str.count_matches(" ") == (1 if first else 0)
        here = scores.filter(own, pl.col("start").str.starts_with(first), color=color)
        for row in here.filter(pl.col("start") != "free choice").iter_rows(named=True):
            kind = {"best": "any", "sound": "sound"}.get(row["kind"])
            if kind is None:
                continue
            start = row["start"].split()
            same = {"color": color, "kind": row["kind"], "start": row["start"]}
            both = hybrid.filter(**same).row(0, named=True)
            entry = starts.setdefault(row["start"], {"start": start, "sound": None})
            entry["usual"] = row["usual_play"]
            rated = levels.filter(**same).select("repertoire", "repertoire_error")
            entry[kind] = {
                "blitz": {
                    "score": [row["repertoire"], round(1.96 * row["error"], 3)],
                    "pawns": row["pawns"],
                    "masters": score(both, "plain"),
                    "levels": [
                        [value, round(1.96 * error, 3)] for value, error in rated.iter_rows()
                    ],
                    "lines": moves_of(lines.filter(**same), start, moves, stockfish),
                },
                "both": {
                    # The published error also covers how moves that are lucky get chosen.
                    "score": score(both, "blitz", row["error"]),
                    "pawns": both["pawns"],
                    "masters": score(both, "masters"),
                    "switched": both["switched"],
                    "levels": [score(both, f"blitz {level}") for level in range(4)],
                    "lines": moves_of(hybrid_lines.filter(**same), start, hybrid_moves, stockfish),
                },
            }
        groups.append({"id": key, "title": title, "starts": list(starts.values())})
    gambits = [
        {
            "name": row["gambit"],
            "color": row["color"],
            "line": row["line"],
            "games": row["games"],
            "score": [row["all"], row["all error"]],
            "fresh": [row["new"], row["new error"]],
            "levels": [[row[f"level {i}"], row[f"level {i} error"]] for i in range(4)],
            "before": row["before"],
            "pawns": stockfish(row["line"], row["color"]),
            "sound": row["drop"] <= GAMBIT,
        }
        for row in pl.read_csv(folder / "gambits.csv").iter_rows(named=True)
    ]
    return {"groups": groups, "gambits": gambits}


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
    found = repertoires(Path(settings.repertoires), Path(settings.masters))
    text = json.dumps(found, separators=(",", ":"), ensure_ascii=False)
    args.out.with_name("repertoires.json").write_text(text + "\n")


if __name__ == "__main__":
    main()
