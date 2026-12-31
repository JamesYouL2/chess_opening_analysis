"""Do the better openings work by saving time on the clock?

Exploratory. Needs one raw file of July 2025 from Hugging Face, which has the clock times:
    python scripts/clock.py data/raw/data/year=2025/month=07/train-00020-of-00066.parquet
Writes reports/clock.csv: how far ahead on the clock players are after move 10, by opening move,
compared with their own games with the usual move.
"""

import sys
import tempfile

import duckdb
import numpy as np
import polars as pl
from within import MOVES, USUAL, within

from chess_opening_analysis.expected import COMMON_TIME_CONTROLS, MAX_DIFF
from chess_opening_analysis.nodes import NODES


def extract(raw: str) -> pl.DataFrame:
    """Both sides' clocks in seconds after move 10, and the first three half-moves."""
    con = duckdb.connect()
    con.execute("SET memory_limit = '3GB'; SET threads = 2")
    comments = r"regexp_replace(left(movetext, 900), '\{[^}]*\}', ' ', 'g')"
    numbers = r"'\d+\.+|\$\d+|[?!]+|1-0|0-1|1/2-1/2|\*'"
    with tempfile.NamedTemporaryFile(suffix=".parquet") as out:
        con.execute(
            rf"""COPY (
                SELECT White, Black, WhiteElo::INT AS white_elo, BlackElo::INT AS black_elo,
                    TimeControl AS time_control, clocks[19] AS white_clock,
                    clocks[20] AS black_clock, plies,
                    CASE Result WHEN '1-0' THEN 1 WHEN '0-1' THEN 0 ELSE 0.5 END::DOUBLE AS score
                FROM (
                    SELECT *, list_transform(
                            regexp_extract_all(movetext, '\[%clk ([0-9:]+)\]', 1)[1:20],
                            lambda x: epoch(('0' || x)::INTERVAL)) AS clocks,
                        list_filter(string_split_regex(
                            regexp_replace({comments}, {numbers}, ' ', 'g'), '\s+'),
                            lambda x: x <> '')[1:3] AS plies
                    FROM read_parquet($raw)
                    WHERE regexp_matches(Event, '^(Rated )?Blitz ') AND Result <> '*'
                        AND WhiteTitle IS DISTINCT FROM 'BOT' AND BlackTitle IS DISTINCT FROM 'BOT'
                ) WHERE len(clocks) = 20
            ) TO '{out.name}' (FORMAT parquet)""",
            {"raw": raw},
        )
        return pl.read_parquet(out.name)


def sides(games: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game."""
    parts = []
    for color, player, own, other, score in (
        ("white", "White", "white", "black", pl.col("score")),
        ("black", "Black", "black", "white", 1 - pl.col("score")),
    ):
        diff = pl.col(f"{own}_elo") - pl.col(f"{other}_elo")
        parts.append(
            games.select(
                "time_control",
                "plies",
                player=player,
                color=pl.lit(color),
                diff=diff.clip(-MAX_DIFF, MAX_DIFF).cast(pl.Int64),
                score=score,
                clock=pl.col(f"{own}_clock"),
                ahead=pl.col(f"{own}_clock") - pl.col(f"{other}_clock"),
                control=pl.when(pl.col("time_control").is_in(COMMON_TIME_CONTROLS))
                .then("time_control")
                .otherwise(pl.lit("other")),
            )
        )
    table = pl.concat(parts).join(
        pl.read_parquet("reports/phase_2/expected.parquet"), on=["color", "control", "diff"]
    )
    return table.with_columns(
        # White's clock is read a move earlier, so each color is compared with its average.
        ahead=pl.col("ahead") - pl.col("ahead").mean().over("color", "time_control"),
        result=100 * (pl.col("score") - pl.col("expected")),
        player=pl.col("player").rank("dense").cast(pl.Int64),
    )


def main() -> None:
    table = sides(extract(sys.argv[1]))
    ahead, player = table["ahead"].to_numpy().astype(float), table["player"].to_numpy()
    value, error = within(table["result"].to_numpy(), ahead[:, None], player)
    print(f"{len(table):,} rows. One second ahead: {value[0]:.3f} ± {error[0]:.3f} points")
    rows = []
    for node, prefix in NODES.items():
        here = table.filter(
            pl.col("color") == ("black" if len(prefix) % 2 else "white"),
            *[pl.col("plies").list.get(i) == move for i, move in enumerate(prefix)],
        ).with_columns(move=pl.col("plies").list.get(len(prefix)))
        moves = [*MOVES[node]]
        x = np.column_stack(
            [(here["move"] == move).to_numpy() for move in moves]
            + [(~here["move"].is_in([*moves, USUAL[node]])).to_numpy()]
        )
        seconds, ranges = within(
            here["ahead"].to_numpy().astype(float), x, here["player"].to_numpy()
        )
        for i, move in enumerate(moves):
            rows.append(
                {"node": node, "move": move, "games": int(x[:, i].sum())}
                | {"seconds_ahead": seconds[i], "seconds_95": ranges[i]}
                | {"worth_points": seconds[i] * value[0]}
            )
    pl.DataFrame(rows).write_csv("reports/clock.csv", float_precision=3)


if __name__ == "__main__":
    main()
