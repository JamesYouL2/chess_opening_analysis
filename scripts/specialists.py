"""Are the best openings different for specialists?

    collect      games and points by order of moves, for everyone and for specialists, and of each
                 first and second move by the player's experience with it
    moves        the best first and second moves for everyone, for new players and for specialists

The repertoires use the steps `newcomers`, `policies` and `check` of transpositions.py with
`--players known`, or `rest` for everyone else. Runs on every player in
.github/workflows/specialists.yml.

A specialist has played the same opening, up to their own second move, in 30 or more earlier games
since January 2025. For single moves the opening ends with that move. Set before any result:

- Moves chosen from specialists' games are only worth recommending if they do better, on average
  over the repertoires, than the moves chosen from everyone's games. Both are scored on specialists
  that they were not chosen from. Games from 2026 are a second test.
- Single moves compare players with their own results with the other color, and each other. The best
  move is chosen on half of the players and scored on the other half.
"""

import argparse
from pathlib import Path

import numpy as np
import polars as pl
import transpositions as tr

BOUNDS = [10, 30, 100]  # earlier games with a move that divide players by experience
NAMES = ["under 10", "10 to 29", "30 to 99", "100 and up"]
KNOWN = 30  # earlier games of a specialist
GROUPS = {"everyone": [0, 1, 2, 3], "new": [0], "specialists": [2, 3]}
RARE = 20  # games of a move in one group of players, to be counted
CHOICE = 2000  # games of a move in each half, by the players it is chosen for
USUAL = 20_000  # games of a position, to be listed


def collect(folder: Path, block: int, memory: str) -> None:
    """Counts of one group of players, in `counts` and, for games of 2026, `later/counts`.

    Files from 2026 are those whose name starts with `later-`. Earlier games count from both.
    """
    con = tr.connect(memory)
    own = "(color = 'black')::INT"  # White's moves are half-moves 1 and 3, Black's 2 and 4
    earlier = "row_number() OVER (PARTITION BY player, color, {} ORDER BY timestamp, game) - 1"
    con.execute(f"""CREATE TEMP TABLE scored AS SELECT player, color, plies, later,
            {earlier.format(f"hash(plies[1:1 + {own}])")} AS first,
            {earlier.format(f"hash(plies[1:3 + {own}])")} AS second,
            100 * (score - avg(score) OVER (PARTITION BY later, color, gap, rating // 200))
                AS points
        FROM (SELECT * EXCLUDE plies, plies[1:{tr.DEPTH["main"]}] AS plies,
                contains(filename, '/later-') AS later
            FROM read_parquet('{folder}/split/*/block={block}/*.parquet',
                hive_partitioning = false, filename = true))""")
    con.execute(f"""CREATE TEMP TABLE played AS
        SELECT s.* EXCLUDE player, points - average AS beyond, second >= {KNOWN} AS known
        FROM scored s LEFT JOIN (SELECT player, color, later, avg(points) AS average FROM scored
            GROUP BY ALL HAVING count(*) >= {tr.OTHER}) o
        ON o.player = s.player AND o.color <> s.color AND o.later = s.later""")
    con.execute("DROP TABLE scored")
    for later, to in ((False, folder), (True, folder / "later")):
        if not con.execute(f"SELECT count(*) FROM played WHERE later = {later}").fetchall()[0][0]:
            continue
        (to / "counts").mkdir(parents=True, exist_ok=True)
        (to / "moves").mkdir(parents=True, exist_ok=True)
        for color in ("white", "black"):
            here = f"played WHERE color = '{color}' AND later = {later}"
            con.execute("""CREATE OR REPLACE TEMP TABLE counts (line VARCHAR, level INT, n BIGINT,
                s DOUBLE, n_known BIGINT, s_known DOUBLE, n_known_other BIGINT,
                s_known_other DOUBLE)""")
            for ply in range(tr.DEPTH["main"] + 1):
                con.execute(f"""INSERT INTO counts
                    SELECT array_to_string(plies[1:{ply}], ' ') AS line, NULL,
                        count(*), sum(points), count(*) FILTER (known),
                        coalesce(sum(points) FILTER (known), 0),
                        count(beyond) FILTER (known), coalesce(sum(beyond) FILTER (known), 0)
                    FROM {here} AND len(plies) >= {ply} GROUP BY line
                    HAVING count(*) >= {2 if later else tr.KEEP}""")
            con.execute(f"""COPY counts TO '{to}/counts/main-{color}-{block:02}.parquet'
                (FORMAT parquet, COMPRESSION zstd)""")
            parts = []
            for ply, games in ((1, "first"), (3, "second")):
                ply += color == "black"
                level = " + ".join(f"({games} >= {x})::INT" for x in BOUNDS)
                parts.append(f"""SELECT array_to_string(plies[1:{ply}], ' ') AS line,
                        {level} AS experience, count(*) AS n, sum(points) AS s,
                        count(beyond) AS n_other, coalesce(sum(beyond), 0) AS s_other
                    FROM {here} AND len(plies) >= {ply} GROUP BY line, experience
                    QUALIFY sum(count(*)) OVER (PARTITION BY line) >= {RARE}""")
            con.execute(f"""COPY ({" UNION ALL ".join(parts)})
                TO '{to}/moves/{color}-{block:02}.parquet' (FORMAT parquet, COMPRESSION zstd)""")


Moves = dict[str, np.ndarray]  # by line: games, points, games compared with the other color, points


def read(folder: Path, color: str) -> Moves:
    """Four numbers for each experience and group of players."""
    out: Moves = {}
    for file in sorted((folder / "moves").glob(f"{color}-*.parquet")):
        block = int(file.stem[-2:])
        for line, experience, *values in pl.read_parquet(file).iter_rows():
            if line not in out:
                out[line] = np.zeros((4, len(NAMES), tr.BLOCKS))
            out[line][:, experience, block] = values
    return out


def edge(move: np.ndarray, usual: np.ndarray, use: np.ndarray = tr.EVERYONE) -> tr.Score:
    """How far one move is ahead of another, in points, with a 95% range. Games by group first."""
    (n, s), (m, r) = move[:, use], usual[:, use]
    if not n.sum() or not m.sum():
        return float("nan"), float("nan")
    a, b = s.sum() / n.sum(), r.sum() / m.sum()
    # Both moves are often the same players' games, so the groups are compared as a whole.
    left = (s - a * n) / n.sum() - (r - b * m) / m.sum()
    return float(a - b), float(1.96 * np.sqrt((left**2).sum() * len(use) / (len(use) - 1)))


def of(moves: Moves, line: str, group: str) -> np.ndarray:
    """Games and points beyond the other color, by group of players."""
    if line not in moves:
        return np.zeros((2, tr.BLOCKS))
    return moves[line][2:, GROUPS[group]].sum(axis=1)


def choose(moves: Moves, lines: list[str], usual: str, group: str, use: np.ndarray) -> str | None:
    """The move with the best edge among these players, if two or more have enough games."""
    games = {x: of(moves, x, group) for x in lines}
    enough = [x for x in lines if min(games[x][0, half].sum() for half in tr.HALVES) >= CHOICE]
    if usual not in enough or len(enough) < 2:
        return None
    return max(enough, key=lambda x: edge(games[x], games[usual], use)[0])


def described(found: dict[str, Moves], line: str, usual: str) -> dict:
    """A move's edge over the usual one for each group, and its own results by experience."""
    row: dict = {}
    for months, table in found.items():
        for group in GROUPS:
            here, name = of(table, line, group), f"{group} {months}".strip()
            row[f"{name} games"] = int(here[0].sum())
            row[name], row[f"{name} error"] = edge(here, of(table, usual, group))
    for i, name in enumerate(NAMES):
        n, s, m, r = found[""][line][:, i].sum(axis=1)
        row |= {f"{name}: games": int(n), f"{name}: points": s / n if n else None}
        row[f"{name}: beyond"] = r / m if m else None
    return row


def picked(found: dict[str, Moves], lines: list[str], usual: str, group: str) -> dict | None:
    """The best move for a group, and what it and the best move for everyone gain there."""
    table, row = found[""], {}
    picks = {
        name: [choose(table, lines, usual, x, use) for use in (*tr.HALVES, tr.EVERYONE)]
        for name, x in (("own", group), ("general", "everyone"))
    }
    for name, (*both, whole) in picks.items():
        if whole is None:
            return None
        row |= {f"{name} move": whole.rpartition(" ")[2], f"{name} agrees": {*both} == {whole}}
        parts = [
            edge(of(table, x or usual, group), of(table, usual, group), tr.HALVES[1 - i])
            for i, x in enumerate(both)
        ]
        row[name] = np.mean([x for x, _ in parts])
        row[f"{name} error"] = np.sqrt(sum(e**2 for _, e in parts)) / 2
        later = found["2026"]
        row[f"{name} 2026"], row[f"{name} 2026 error"] = edge(
            of(later, whole, group), of(later, usual, group)
        )
    return row


def moves(folder: Path, out: Path, color: str) -> None:
    """Every common first and second move against the usual one, by experience with it.

    `usual` is the move that everyone plays most. An edge compares players of the same experience
    with their own move, beyond their results with the other color. best-moves.csv has the best
    move for each group of players (`own`) next to the best for everyone (`general`), both scored on
    players of the group that they were not chosen from.
    """
    found = {"": read(folder, color), "2026": read(folder / "later", color)}
    pawns = tr.stockfish(folder, color)
    after: dict[str, list[str]] = {}
    for line in found[""]:
        after.setdefault(line.rpartition(" ")[0], []).append(line)
    count = {line: table[0].sum() for line, table in found[""].items()}
    first = 1 if color == "white" else 2  # half-move
    total = sum(n for line, n in count.items() if len(line.split()) == first)
    rows, best = [], []
    for position, lines in after.items():
        reached = sum(count[x] for x in lines)
        if reached < USUAL:
            continue
        lines.sort(key=lambda x: -count[x])
        usual = lines[0]
        here = {"color": color, "after": position, "usual": usual.rpartition(" ")[2]}
        for line in lines:
            row = here | {"move": line.rpartition(" ")[2], "pawns": pawns.get(tr.epd(line))}
            row |= {"games": int(count[line]), "share": count[line] / reached}
            rows.append(row | described(found, line, usual))
        for group in GROUPS:
            if row := picked(found, lines, usual, group):
                best.append(here | {"reached": reached / total, "group": group} | row)
    for name, table in (("moves", rows), ("best-moves", best)):
        pl.DataFrame(table, infer_schema_length=None).write_csv(
            out / f"{name}-{color}.csv", float_precision=3
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["collect", "moves"])
    parser.add_argument("--data", type=Path, default=Path("data/transpositions"))
    parser.add_argument("--block", type=int, help="group of players to collect; all by default")
    parser.add_argument("--color", choices=["white", "black"], default="white")
    parser.add_argument("--memory", default="4GB")
    parser.add_argument("--out", type=Path, default=Path("reports/specialists"))
    args = parser.parse_args()
    if args.step == "collect":
        for block in tr.EVERYONE.tolist() if args.block is None else [args.block]:
            collect(args.data, block, args.memory)
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        moves(args.data, args.out, args.color)


if __name__ == "__main__":
    main()
