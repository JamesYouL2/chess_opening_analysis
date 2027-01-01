"""A repertoire for masters, from the three million games of the Lichess masters database.

    crawl      ask for every position that at least 1,000 games reach by move 5, for two eras
    evaluate   Stockfish's score of those positions
    analyse    repertoires chosen in one era and scored in the other, and moves that stand out
    behind     what leaving Stockfish's first choice costs; a part of analyse
    blitz      how the repertoires and moves chosen for blitz do among masters, for the page

The database gives the average rating of the players who made a move, and not of their opponents.
But those move next, so their average is known from the moves after it.

Set before any result: a move needs 1,000 games in an era to be chosen from it. The repertoire tuned
on results is compared with always playing the most popular move, and Stockfish's favorite.
"""

import argparse
import heapq
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from functools import partial
from itertools import pairwise
from multiprocessing import Pool
from pathlib import Path

import chess
import numpy as np
import polars as pl
from fresh import EXPLORER, TRIES, get
from masters import score as score_positions

ERAS = {"1952-2010": {"until": 2010}, "2011-": {"since": 2011}}  # half of the games each
PLIES = 10
LEAST = 1000  # games of a move, to ask for what follows, and to be chosen in an era
LISTED = 100  # the same for a move of the blitz repertoires
SHOWN = 0.03  # share of a repertoire's games that reach a position, for its moves to be listed
PRIOR = 1000  # games that the average of the position before counts for: (35 / 1.1) ** 2
SPREAD = 35  # points, of the result of one game
WHITE = 54.43  # White's points at equal ratings, and for each rating point more; both from the
RATING = 0.105  # broadcast games of `masters.py`, where both ratings are known
START = chess.Board().epd()
STARTS = {
    "white": ["", "e4", "d4", "c4", "Nf3"],
    "black": ["e4", "e4 e5", "e4 c5", "e4 e6", "e4 c6", "d4", "d4 Nf6", "d4 d5", "c4", "Nf3"],
}
KINDS = ("tuned", "popular", "engine")
CLEAR = 3  # standard errors that a move has to be ahead to be called better
BEHIND = [0, 0.1, 0.2, 0.3, 0.5, 1]  # pawns that a move is behind Stockfish's first choice
SCHEMA = {
    "before": pl.String, "after": pl.String, "ply": pl.Int64, "era": pl.String,
    "move": pl.String, "white": pl.Int64, "draws": pl.Int64, "black": pl.Int64,
    "rating": pl.Int64, "line": pl.String,
}  # fmt: skip


def ask(name: str, era: dict[str, int]) -> list[dict]:
    """The moves of masters in a position, in some years. One request at a time."""
    query = {"fen": f"{name} 0 1", "moves": 50, "topGames": 0} | era
    for attempt in range(1, TRIES + 1):
        try:
            with get(EXPLORER + urllib.parse.urlencode(query)) as response:
                return json.load(response)["moves"]
        except urllib.error.HTTPError as error:
            if attempt == TRIES or error.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(65)  # what Lichess asks for after too many requests
        except OSError:
            if attempt == TRIES:
                raise
            time.sleep(10 * attempt)
    raise AssertionError


def after(name: str, move: str) -> str:
    board = chess.Board(f"{name} 0 1")
    board.push_san(move)
    return board.epd()


def listed(path: Path) -> set[tuple[str, str]]:
    """The common moves of the blitz repertoires, by position."""
    table = pl.read_csv(path, infer_schema_length=None)
    table = table.filter(pl.col("reached") >= SHOWN, pl.col("move").is_not_null())
    out = set()
    for line, move in table.select(pl.col("after").fill_null(""), "move").unique().iter_rows():
        board = chess.Board()
        for x in line.split():
            board.push_san(x)
        out.add((board.epd(), move))
    return out


def crawl(out: Path, wanted: set[tuple[str, str]], minutes: float, pause: float) -> None:
    """The most common positions first, so that it can stop at any time."""
    stop = time.time() + 60 * minutes
    queue = [(-(10**9), 0, START, "")]
    seen: set[str] = set()
    rows: list[tuple] = []
    out.parent.mkdir(parents=True, exist_ok=True)

    def write() -> None:
        pl.DataFrame(rows, schema=SCHEMA, orient="row").write_parquet(out)

    while queue and time.time() < stop:
        games, ply, name, line = heapq.heappop(queue)
        if name in seen:
            continue
        seen.add(name)
        total: dict[str, int] = defaultdict(int)
        for era, years in ERAS.items():
            for x in ask(name, years):
                n = x["white"], x["draws"], x["black"]
                total[x["san"]] += sum(n)
                rows.append(
                    (name, after(name, x["san"]), ply, era, x["san"], *n, x["averageRating"], line)
                )
            time.sleep(pause)
        if ply < PLIES:
            for move, n in total.items():
                if n >= (LISTED if (name, move) in wanted else LEAST):
                    follow = (-n, ply + 1, after(name, move), f"{line} {move}".strip())
                    heapq.heappush(queue, follow)
        if len(seen) % 200 == 0:
            print(f"{len(seen)} positions, {len(queue)} waiting, now {-games:,} games", flush=True)
            write()
    write()
    print(f"{len(seen)} positions, {len(queue)} left", flush=True)


@dataclass
class Era:
    """Results by position, in points for one player beyond what the ratings predict."""

    games: dict[str, float]
    points: dict[str, float]  # the average of each position
    moves: dict[str, dict[str, tuple[str, float]]]  # what each leads to, and its games

    def rest(self, name: str, points: dict[str, float]) -> tuple[float, float]:
        """Games and total points of the moves that were not asked for."""
        known = [(n, points[to]) for to, n in self.moves[name].values() if to in points]
        n = self.games[name] - sum(n for n, _ in known)
        left = self.games[name] * points[name] - sum(n * p for n, p in known)
        return max(n, 0.0), left if n >= 1 else 0.0

    def scramble(self, order: list[str], rng: np.random.Generator) -> "Era":
        """The same games with random results: what chance alone would give."""
        points: dict[str, float] = {}
        for name in reversed(order):  # what follows comes first
            if name not in self.games:
                continue
            known = [(n, points[to]) for to, n in self.moves[name].values() if to in points]
            own = max(self.games[name] - sum(n for n, _ in known), 0.0)
            total = sum(n * p for n, p in known) + rng.normal(0, SPREAD * math.sqrt(own))
            points[name] = total / max(self.games[name], 1)
        return Era(self.games, points, self.moves)


def load(table: pl.DataFrame, era: str, color: str) -> Era:
    """Results of one era, with the gap in ratings taken out."""
    rows = table.filter(era=era).with_columns(n=pl.col("white") + pl.col("draws") + pl.col("black"))
    rows = rows.filter(pl.col("n") > 0)
    n = pl.col("n")
    here = {
        x["before"]: x
        for x in rows.group_by("before").agg(
            n.sum(),
            score=100 * (pl.col("white") + pl.col("draws") / 2).sum() / n.sum(),
            mover=(pl.col("rating") * n).sum() / n.sum(),
            ply=pl.col("ply").min(),
        ).iter_rows(named=True)
    }  # fmt: skip
    arrived = dict(
        rows.group_by("after").agg((pl.col("rating") * n).sum() / n.sum()).iter_rows()
    )  # the rating of the player who has just moved
    moves: dict[str, dict[str, tuple[str, float]]] = {name: {} for name in here}
    for before, to, move, count in rows.select("before", "after", "move", "n").iter_rows():
        moves[before][move] = to, count
    points = {}
    for name, x in here.items():
        gap = x["mover"] - arrived.get(name, x["mover"])
        gap = gap if x["ply"] % 2 == 0 else -gap
        white = x["score"] - WHITE - RATING * gap
        points[name] = white if color == "white" else -white
    return Era({k: float(v["n"]) for k, v in here.items()}, points, moves)


Policy = dict[str, str]


def value(
    era: Era, start: list[str], own: int, choose: Policy | None, follow: Policy | None,
    prior: float,
) -> float:  # fmt: skip
    """What a repertoire scores while opponents play as they do. `choose` is filled with the best
    moves, and `follow` has those of a given one."""
    done: dict[str, float] = {}

    def at(name: str, ply: int, before: float) -> float:
        if name in done:
            return done[name]
        n = era.games.get(name, 0.0)
        mean = (n * era.points.get(name, 0.0) + prior * before) / max(n + prior, 1)
        out = mean
        moves = era.moves.get(name, {})
        if ply < len(start):
            out = at(moves[start[ply]][0], ply + 1, mean)
        elif ply >= PLIES:
            pass
        elif ply % 2 == own:
            if choose is not None:
                options = {
                    move: at(to, ply + 1, mean)
                    for move, (to, _) in moves.items()
                    if era.games.get(to, 0) >= LEAST
                }
                if options:
                    choose[name] = max(options, key=lambda m: options[m])
                    out = options[choose[name]]
            elif follow is not None and name in follow and follow[name] in moves:
                to = moves[follow[name]][0]
                if to in era.games:
                    out = at(to, ply + 1, mean)
        elif n:
            rest, left = era.rest(name, era.points)
            known = [(k, to) for to, k in moves.values() if to in era.games]
            total = sum(k * at(to, ply + 1, mean) for k, to in known)
            last = (left + prior * mean) / (rest + prior) if rest + prior else mean
            out = (total + rest * last) / (rest + sum(k for k, _ in known))
        done[name] = out
        return out

    return at(START, 0, 0.0)


def simple(era: Era, plies: dict[str, int], own: int, worth: dict[str, float] | None) -> Policy:
    """The most popular moves, or those that are worth most, of the common ones."""
    out = {}
    for name, moves in era.moves.items():
        if plies[name] % 2 != own:
            continue
        options = {
            move: era.games[to] if worth is None else worth[to]
            for move, (to, _) in moves.items()
            if era.games.get(to, 0) >= LEAST and (worth is None or to in worth)
        }
        if options:
            out[name] = max(options, key=lambda m: options[m])
    return out


def together(table: pl.DataFrame) -> pl.DataFrame:
    """Both eras as one, called "both"."""
    n = pl.col("white") + pl.col("draws") + pl.col("black")
    return table.group_by("before", "after", "ply", "move", "line").agg(
        pl.col("white", "draws", "black").sum(), rating=(pl.col("rating") * n).sum() / n.sum(),
    ).with_columns(era=pl.lit("both"))  # fmt: skip


def repertoires(
    table: pl.DataFrame, pawns: dict[str, float], draws: int
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Scores in the era that the moves do not come from, beyond usual play; and the moves chosen
    from both eras together. The error is the spread of the same steps over random results."""
    plies = dict(table.group_by("before").agg(pl.col("ply").min()).iter_rows())
    order = sorted(plies, key=lambda name: plies[name])
    scores, chosen = [], []
    names = list(ERAS)
    both = together(table)
    for own, color in enumerate(("white", "black")):
        worth = {name: x if color == "white" else -x for name, x in pawns.items()}
        eras = [load(table, era, color) for era in names]
        rng = np.random.default_rng(1)
        random = [[era.scramble(order, rng) for era in eras] for _ in range(draws)]

        def gains(
            pair: list[Era], start: list[str], own: int = own, worth: dict[str, float] = worth
        ) -> dict[str, list[float]]:
            """Of each kind, in each era with moves from the other."""
            out: dict[str, list[float]] = {kind: [] for kind in KINDS}
            for i in range(2):
                source, target = pair[1 - i], pair[i]
                tuned: Policy = {}
                value(source, start, own, tuned, None, PRIOR)
                usual = value(target, start, -1, None, None, 0)
                kinds = {
                    "tuned": tuned,
                    "popular": simple(source, plies, own, None),
                    "engine": simple(source, plies, own, worth),
                }
                for kind, policy in kinds.items():
                    out[kind].append(value(target, start, own, None, policy, 0) - usual)
            return out

        whole = load(both, "both", color)
        for text in STARTS[color]:
            start = text.split()
            node = START
            for move in start:
                node = whole.moves.get(node, {}).get(move, ("",))[0]
            if node not in whole.games:
                continue  # the crawl stopped before it
            real = gains(eras, start)
            null = [gains(pair, start) for pair in random]
            row: dict = {"color": color, "start": text or "any"}
            row["games"] = int(whole.games[node])
            for kind in KINDS:
                chance = np.array([np.mean(x[kind]) for x in null])
                row |= {kind: np.mean(real[kind]), f"{kind}_error": chance.std()}
                row |= {f"{kind}_chance": chance.mean()}
                row |= {f"{kind} {era}": x for era, x in zip(names, real[kind], strict=True)}
            more = [np.mean(x["tuned"]) - np.mean(x["popular"]) for x in null]
            row |= {"beyond_popular": row["tuned"] - row["popular"]}
            row |= {"beyond_popular_error": np.std(more)}
            scores.append(row)
            policy: Policy = {}
            value(whole, start, own, policy, None, PRIOR)
            own_eras = []
            for era in eras:
                own_eras.append({})
                value(era, start, own, own_eras[-1], None, PRIOR)
            popular = simple(whole, plies, own, None)
            chosen += moves_of(whole, start, own, policy, popular, own_eras, worth, color)
    return pl.DataFrame(scores), pl.DataFrame(chosen, infer_schema_length=None)


def moves_of(
    era: Era, start: list[str], own: int, policy: Policy, popular: Policy,
    others: list[Policy], worth: dict[str, float], color: str,
) -> list[dict]:  # fmt: skip
    """The moves of a repertoire, in the positions it reaches."""
    share, line = {START: 1.0}, {START: ""}
    out = []
    level = [START]
    for ply in range(PLIES):
        follow: dict[str, float] = defaultdict(float)
        for name in level:
            moves = era.moves.get(name, {})
            if ply < len(start):
                played = {start[ply]: 1.0}
            elif ply % 2 == own:
                if name not in policy:
                    continue
                move = policy[name]
                played = {move: 1.0}
                to, top = moves[move][0], moves[popular[name]][0]
                if share[name] >= 0.01:
                    out.append({
                        "color": color, "start": " ".join(start) or "any", "after": line[name],
                        "move": move, "reached": share[name], "games": int(era.games[to]),
                        "points": era.points[to], "pawns": worth.get(to),
                        "eras": sum(x.get(name) == move for x in others),
                        "popular": popular[name], "popular_games": int(era.games[top]),
                        "popular_points": era.points[top], "popular_pawns": worth.get(top),
                    })  # fmt: skip
            else:
                played = {move: n / era.games[name] for move, (_, n) in moves.items()}
            for move, part in played.items():
                to = moves[move][0]
                if to in era.games:
                    follow[to] += share[name] * part
                    line.setdefault(to, f"{line[name]} {move}".strip())
        share |= follow
        level = list(follow)
    return out


def compare(
    table: pl.DataFrame, pawns: dict[str, float], wanted: set[tuple[str, str]]
) -> pl.DataFrame:
    """Every move against the others in its position, in each era and in both."""
    names = dict(table.group_by("before").agg(pl.col("line").first()).iter_rows())
    plies = dict(table.group_by("before").agg(pl.col("ply").min()).iter_rows())
    found: dict[tuple[str, str], dict] = {}
    for era in ERAS:
        for own, color in enumerate(("white", "black")):
            data = load(table, era, color)
            for name, moves in data.moves.items():
                if plies[name] % 2 != own or plies[name] >= PLIES:
                    continue
                known = {m: (n, data.points[to], to) for m, (to, n) in moves.items()
                    if to in data.points}  # fmt: skip
                games = sum(n for n, _, _ in known.values())
                total = sum(n * p for n, p, _ in known.values())
                for move, (n, points, to) in known.items():
                    if games - n < LISTED or n < 30:
                        continue
                    row = found.setdefault((name, move), {
                        "color": color, "after": names[name], "move": move,
                        "blitz": (name, move) in wanted, "to": to})  # fmt: skip
                    row[f"n {era}"], row[f"others {era}"] = n, games - n
                    row[f"edge {era}"] = points - (total - n * points) / (games - n)
    follow: dict[str, dict[str, tuple[str, int]]] = defaultdict(dict)
    n = pl.sum_horizontal("white", "draws", "black").sum().alias("n")
    for before, move, to, k in table.group_by("before", "move", "after").agg(n).iter_rows():
        follow[before][move] = to, k
    out = []
    first, second = ERAS
    for (name, _), row in found.items():
        if f"n {first}" not in row or f"n {second}" not in row:
            continue
        error = {
            era: SPREAD * math.sqrt(1 / row[f"n {era}"] + 1 / row[f"others {era}"]) for era in ERAS
        }
        weight = {era: 1 / error[era] ** 2 for era in ERAS}
        edge = sum(row[f"edge {era}"] * weight[era] for era in ERAS) / sum(weight.values())
        sign = 1 if row["color"] == "white" else -1
        rest = [
            (k, pawns[to]) for m, (to, k) in follow[name].items()
            if m != row["move"] and to in pawns
        ]  # fmt: skip
        engine = None
        if rest and row["to"] in pawns:
            engine = pawns[row["to"]] - sum(k * p for k, p in rest) / sum(k for k, _ in rest)
            engine *= sign
        out.append(
            {k: row[k] for k in ("color", "after", "move", "blitz")}
            | {"games": row[f"n {first}"] + row[f"n {second}"], "edge": edge}
            | {"error": 1 / math.sqrt(sum(weight.values())), "engine": engine}
            | {f"edge {era}": row[f"edge {era}"] for era in ERAS}
            | {f"error {era}": error[era] for era in ERAS}
        )
    return pl.DataFrame(out, infer_schema_length=None).sort("games", descending=True)


def behind(out: Path) -> None:
    """What leaving Stockfish's first choice costs, by how far behind it a move is. From moves.csv.

    `points` is the move's edge less that of the first choice in the same position, and `better` the
    share of moves that do better than it. Errors are 95%, from the spread between moves.
    """
    table = pl.read_csv(out / "moves.csv", infer_schema_length=None)
    table = table.with_columns(pl.col("after").fill_null(""))
    table = table.filter(pl.col("engine").is_not_null(), pl.col("games") >= LEAST)
    place = ["color", "after"]
    table = table.with_columns(pawns=pl.col("engine").max().over(place) - pl.col("engine"))
    table = table.filter(pl.len().over(place) > 1)
    first = table.filter(pawns=0).unique(place, keep="first", maintain_order=True)
    table = table.join(first.select(*place, top="edge", top_error="error"), on=place)
    table = table.with_columns(
        points=pl.col("edge") - pl.col("top"),
        weight=1 / (pl.col("error") ** 2 + pl.col("top_error") ** 2 + 1),
    )
    games = table["games"].sum()
    rows = [{"from": 0.0, "to": 0.0, "moves": len(first), "games": first["games"].sum() / games}]
    for low, high in pairwise(BEHIND):
        part = table.filter(pl.col("pawns") > 0, pl.col("pawns") >= low, pl.col("pawns") < high)
        if part.is_empty():
            continue
        points, weight = part["points"].to_numpy(), part["weight"].to_numpy()
        mean = np.average(points, weights=weight)
        spread = np.sqrt(np.average((points - mean) ** 2, weights=weight) / len(part))
        row = {"from": low, "to": high, "moves": len(part), "games": part["games"].sum() / games}
        rows.append(row | {"points": mean, "error": 1.96 * spread, "better": (points > 0).mean()})
    pl.DataFrame(rows, infer_schema_length=None).write_csv(out / "behind.csv", float_precision=3)


def position(line: str | None) -> str:
    board = chess.Board()
    for move in (line or "").split():
        board.push_san(move)
    return board.epd()


def better(name: str, move: str, whole: Era, eras: list[Era]) -> dict:
    """The move that does best against this one, if it is ahead in both eras and clearly so."""
    to = whole.moves[name][move][0]
    found: dict = {}
    for other, (there, _) in whole.moves[name].items():
        if other == move or whole.games.get(there, 0) < LEAST:
            continue
        if not all(x in era.games for x in (to, there) for era in eras):
            continue
        ahead = [era.points[there] - era.points[to] for era in eras]
        error = [SPREAD * math.sqrt(1 / era.games[there] + 1 / era.games[to]) for era in eras]
        weight = [1 / e**2 for e in error]
        by = sum(a * w for a, w in zip(ahead, weight, strict=True)) / sum(weight)
        margin = 1 / math.sqrt(sum(weight))
        if min(ahead) <= 0 or by < CLEAR * margin:
            continue
        if not found or by - margin > found["by"] - found["by_error"]:
            found = {"better": other, "better_points": whole.points[there]}
            found |= {"better_games": int(whole.games[there]), "by": by, "by_error": margin}
    return found


def blitz(
    table: pl.DataFrame, lines: pl.DataFrame, draws: int
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The blitz repertoires of `lines` in the games of masters, and each of their moves.

    `score` is in points beyond the ratings, like the scores of blitz, and `usual` that of all
    games from the same start. Where masters have too few games with a move, all moves there count
    instead: `known` is the share of the repertoire's choices that they have.
    """
    both = together(table)
    plies = dict(table.group_by("before").agg(pl.col("ply").min()).iter_rows())
    order = sorted(plies, key=lambda name: (plies[name], name))
    lines = lines.filter(pl.col("move").is_not_null())
    lines = lines.with_columns(
        epd=pl.col("after").map_elements(position, return_dtype=pl.String, skip_nulls=False)
    )
    scores, moves = [], []
    for own, color in enumerate(("white", "black")):
        whole = load(both, "both", color)
        eras = [load(table, era, color) for era in ERAS]
        rng = np.random.default_rng(1)
        random = [whole.scramble(order, rng) for _ in range(draws)]
        here = lines.filter(color=color)
        for (kind, start), rows in here.group_by(["kind", "start"], maintain_order=True):
            first = str(start).split()
            if start == "free choice" or kind == "by order" or position(str(start)) not in plies:
                continue
            policy = dict(rows.select("epd", "move").iter_rows())
            row: dict = {"color": color, "kind": kind, "start": start}
            row["score"] = value(whole, first, own, None, policy, 0)
            chance = [value(x, first, own, None, policy, 0) for x in random]
            row |= {"error": np.std(chance), "usual": value(whole, first, -1, None, None, 0)}
            weight = {True: 0.0, False: 0.0}
            for name, move, reached in rows.select("epd", "move", "reached").iter_rows():
                to = whole.moves.get(name, {}).get(move, ("",))[0]
                weight[to in whole.games] += reached
            row["known"] = weight[True] / sum(weight.values())
            scores.append(row)
        for after, name, move in here.select("after", "epd", "move").unique(
            maintain_order=True
        ).iter_rows():  # fmt: skip
            to, games = whole.moves.get(name, {}).get(move, ("", 0))
            row = {"color": color, "after": after or "", "move": move, "games": int(games)}
            if to in whole.games:
                row |= {"points": whole.points[to]}
                row |= {"error": SPREAD / math.sqrt(whole.games[to])}
                row |= better(name, move, whole, eras)
            if games:
                moves.append(row)
    return pl.DataFrame(scores), pl.DataFrame(moves, infer_schema_length=None)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["crawl", "evaluate", "analyse", "behind", "blitz"])
    parser.add_argument("--table", type=Path, default=Path("data/masters/database.parquet"))
    parser.add_argument("--pawns", type=Path, default=Path("data/masters/database-pawns.parquet"))
    parser.add_argument("--lines", type=Path, default=Path("reports/transpositions/lines.csv"))
    parser.add_argument("--out", type=Path, default=Path("reports/masters"))
    parser.add_argument("--minutes", type=float, default=300)
    parser.add_argument("--pause", type=float, default=1, help="seconds between requests")
    parser.add_argument("--stockfish", default="stockfish")
    parser.add_argument("--nodes", type=int, default=400_000)
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--draws", type=int, default=100, help="sets of random results")
    args = parser.parse_args()
    if args.step == "crawl":
        crawl(args.table, listed(args.lines), args.minutes, args.pause)
        return
    if args.step == "behind":
        behind(args.out)
        return
    table = pl.read_parquet(args.table)
    if args.step == "evaluate":
        names = table["before"].unique().sort().to_list()
        with Pool(args.processes) as pool:
            work = partial(score_positions, args.stockfish, args.nodes)
            found = pool.map(work, [names[i : i + 20] for i in range(0, len(names), 20)], 1)
        rows = [x for part in found for x in part]
        pl.DataFrame(rows, schema=["epd", "pawns"], orient="row").write_parquet(args.pawns)
        return
    args.out.mkdir(parents=True, exist_ok=True)
    scores, moves = blitz(table, pl.read_csv(args.lines, infer_schema_length=None), args.draws)
    scores.write_csv(args.out / "blitz-repertoires.csv", float_precision=3)
    moves.write_csv(args.out / "blitz-moves.csv", float_precision=3)
    if args.step == "blitz":
        return
    pawns = dict(pl.read_parquet(args.pawns).iter_rows())
    scores, chosen = repertoires(table, pawns, args.draws)
    scores.write_csv(args.out / "repertoires.csv", float_precision=3)
    chosen.write_csv(args.out / "lines.csv", float_precision=3)
    compare(table, pawns, listed(args.lines)).write_csv(args.out / "moves.csv", float_precision=3)
    behind(args.out)
    print(scores)


if __name__ == "__main__":
    main()
