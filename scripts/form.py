"""Do openings only look good because people try them when their rating is too low?

Exploratory. Uses the local sample of 5% of players, June to August 2025, and writes
reports/form.csv. For each move: its edge over the usual move, the same with recent form allowed
for, the same against the usual move in the hands of players who know it, and a placebo: how the
player's next game with the other color goes, which the move cannot affect.
"""

import tempfile
from pathlib import Path

import duckdb
import numpy as np
import polars as pl
from within import MOVES, USUAL, within

from chess_opening_analysis.expected import CONTROL, DIFF
from chess_opening_analysis.nodes import NODES

MONTHS = ["2025-06", "2025-07", "2025-08"]  # June only counts earlier games


def extract(folder: Path) -> None:
    files = [f"data/games/month={month}/*.parquet" for month in MONTHS]
    con = duckdb.connect()
    con.execute("SET memory_limit = '4GB'")
    con.execute(f"SET temp_directory = '{folder / 'spill'}'")
    con.execute(
        f"""CREATE TABLE form AS
        WITH games AS (
            SELECT hash(player) AS player, color, player_elo::FLOAT AS elo, timestamp,
                plies[1:3] AS plies,
                (100 * (score - expected))::FLOAT AS result,
                row_number() OVER (PARTITION BY player ORDER BY timestamp, game_id) AS game
            FROM (SELECT *, {CONTROL} AS control, {DIFF} AS diff FROM read_parquet({files}))
            JOIN 'reports/phase_2/expected.parquet' USING (color, control, diff)
        )
        SELECT * EXCLUDE (elo),
            coalesce(lag(result) OVER own, 0) AS last_game,
            coalesce(avg(result) OVER (own ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING), 0) AS last_5,
            coalesce(avg(result) OVER (own ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING), 0)
                AS last_20,
            elo - coalesce(avg(elo) OVER (own ROWS BETWEEN 100 PRECEDING AND 1 PRECEDING), elo)
                AS above_average,
            CASE WHEN lead(color) OVER own <> color
                AND lead(timestamp) OVER own - timestamp < INTERVAL 1 HOUR
                THEN lead(result) OVER own END AS next_other_color
        FROM games WINDOW own AS (PARTITION BY player ORDER BY game)"""
    )
    for node, prefix in NODES.items():
        color = "black" if len(prefix) % 2 else "white"
        con.execute(
            f"""COPY (
                SELECT dense_rank() OVER (ORDER BY player) - 1 AS player,
                    * EXCLUDE (player, game, timestamp, plies, color) FROM (
                    SELECT *, plies[{len(prefix) + 1}] AS move, row_number() OVER (
                        PARTITION BY player, plies[{len(prefix) + 1}] ORDER BY game) - 1 AS prior
                    FROM form
                    WHERE color = '{color}' AND plies[1:{len(prefix)}] = {list(prefix)}::VARCHAR[]
                ) WHERE timestamp >= '2025-07-01'
            ) TO '{folder / node}.parquet' (FORMAT parquet)"""
        )
    con.close()


def check(node: str, games: pl.DataFrame) -> list[dict]:
    player = games["player"].to_numpy().astype(np.int64)
    result = games["result"].to_numpy().astype(float)
    level = np.digitize(games["prior"].to_numpy(), [10, 30])
    played = {move: (games["move"] == move).to_numpy() for move in [USUAL[node], *MOVES[node]]}
    usual = played.pop(USUAL[node])
    named = [(move, i) for move in played for i in (0, 2)]
    rest = [
        ~usual & ~np.any(list(played.values()), axis=0),
        np.any(list(played.values()), axis=0) & (level == 1),
    ]
    moves = np.column_stack([played[move] & (level == i) for move, i in named] + rest)
    columns = ["last_game", "last_5", "last_20", "above_average"]
    form = games.select(columns).to_numpy().astype(float)
    following = games["next_other_color"].to_numpy().astype(float)
    has_next = np.isfinite(following)
    learning = np.column_stack([usual & (level == 0), usual & (level == 1)])
    answers = {
        "edge": within(result, moves, player),
        "with_form": within(result, np.column_stack([moves, form]), player),
        "known_usual": within(result, np.column_stack([moves, learning]), player),
        "next_other_color": within(following[has_next], moves[has_next], player[has_next]),
    }
    return [
        {"node": node, "move": move, "experience": "new" if i == 0 else "30+"}
        | {"games": int(moves[:, j].sum())}
        | {
            k: v
            for name, (b, e) in answers.items()
            for k, v in ((name, b[j]), (f"{name}_95", e[j]))
        }
        for j, (move, i) in enumerate(named)
    ]


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        extract(Path(folder))
        rows = [
            row
            for node in NODES
            for row in check(node, pl.read_parquet(f"{folder}/{node}.parquet"))
        ]
    pl.DataFrame(rows).write_csv("reports/form.csv", float_precision=3)


if __name__ == "__main__":
    main()
