"""Which moves score best at moves 2 to 5, and is there more to gain there than at move 1?

Compares players with themselves, as at the first move, but at every common position. A position is
the exact order of moves so far.

    positions                               common positions and moves, from local games
    split --month 2025-07 [--part 1/2]      divide files among buckets of players
    summarize --bucket 3                    edges over the usual move, in both periods
    estimate                                the picks, and whether May confirms them
"""

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.db import connect
from chess_opening_analysis.expected import CONTROL, DIFF
from chess_opening_analysis.nodes import NODES
from chess_opening_analysis.repertoire import edges
from chess_opening_analysis.summarize import split_month

SPREADS = np.linspace(0, 4, 81)  # of the moves' edges, in points


def positions(files: Sequence[Path], settings: config.Lines, memory: str) -> pl.DataFrame:
    """Common moves at common positions, the usual one first. Uses no scores."""
    done = [" ".join(prefix) for prefix in NODES.values()]
    parts = []
    with connect(memory) as con:
        con.execute(
            f"""CREATE TABLE openings AS SELECT color, plies[1:{settings.max_plies + 1}] AS plies,
                count(*) AS games FROM read_parquet({[str(f) for f in files]}) GROUP BY ALL"""
        )
        for n in range(settings.min_plies, settings.max_plies + 1):
            color = "black" if n % 2 else "white"
            rows = con.execute(
                f"""WITH moves AS (
                    SELECT array_to_string(plies[1:{n}], ' ') AS position, plies[{n + 1}] AS move,
                        sum(games)::BIGINT AS games
                    FROM openings WHERE color = '{color}' AND len(plies) > {n} GROUP BY ALL
                )
                SELECT *, sum(games) OVER (PARTITION BY position)::DOUBLE
                        / (SELECT sum(games) FROM moves) AS position_share,
                    games / sum(games) OVER (PARTITION BY position)::DOUBLE AS move_share
                FROM moves"""
            ).fetchall()
            parts.append(
                pl.DataFrame(
                    rows,
                    ["position", "move", "games", "position_share", "move_share"],
                    orient="row",
                ).with_columns(plies=pl.lit(n))
            )
    return (
        pl.concat(parts)
        .filter(
            pl.col("position_share") >= settings.position_share,
            pl.col("move_share") >= settings.move_share,
            ~pl.col("position").is_in(done),
        )
        .sort("plies", "position", "games", "move", descending=[False, False, True, False])
        .select("plies", "position", "move", "position_share", "move_share")
        .filter(pl.len().over("position") > 1)
    )


def summarize(
    files: Sequence[Path],
    months: Sequence[str],
    chosen: pl.DataFrame,
    settings: config.Lines,
    memory: str,
) -> pl.DataFrame:
    """Edges in points for one bucket of players, by position and move. Scores of the first month
    are not used."""
    out = []
    with connect(memory) as con:
        con.execute(
            f"""CREATE VIEW games AS SELECT player, color, timestamp, plies,
                100 * (score - expected) AS residual
            FROM (SELECT *, {CONTROL} AS control, {DIFF} AS diff
                FROM read_parquet({[str(f) for f in files]}, hive_partitioning = false))
            JOIN read_parquet('{Path(settings.model) / "expected.parquet"}')
                USING (color, control, diff)"""
        )
        found = con.execute("SELECT DISTINCT strftime(timestamp, '%Y-%m') FROM games").fetchall()
        if {row[0] for row in found} != set(months):
            raise ValueError(f"found games from {sorted(found)}, expected {months}")
        for (n,), group in chosen.group_by("plies", maintain_order=True):
            assert isinstance(n, int)
            codes = {
                (position, move): i
                for (position,), own in group.group_by("position", maintain_order=True)
                for i, move in enumerate(own["move"])
            }
            con.execute("CREATE OR REPLACE TABLE codes (position VARCHAR, move VARCHAR, code INT)")
            con.executemany(
                "INSERT INTO codes VALUES (?, ?, ?)", [(*key, i) for key, i in codes.items()]
            )
            # Code 0 is the usual move, and -1 everything not compared: other moves, and those
            # that the player already knew.
            con.execute(
                f"""CREATE OR REPLACE TABLE sums AS
                SELECT position, dense_rank() OVER (PARTITION BY position ORDER BY player) - 1
                    AS player, code, count(*) AS games, sum(residual) AS residual
                FROM (
                    SELECT position, player, timestamp, residual,
                        CASE WHEN code = 0 OR prior < {settings.new_below} THEN code ELSE -1 END
                            AS code
                    FROM (
                        SELECT position, player, timestamp, residual, coalesce(code, -1) AS code,
                            row_number() OVER (
                                PARTITION BY player, position, move ORDER BY timestamp
                            ) - 1 AS prior
                        FROM (
                            SELECT *, array_to_string(plies[1:{n}], ' ') AS position,
                                plies[{n + 1}] AS move
                            FROM games
                            WHERE color = '{"black" if n % 2 else "white"}' AND len(plies) > {n}
                        )
                        SEMI JOIN (SELECT DISTINCT position FROM codes) USING (position)
                        LEFT JOIN codes USING (position, move)
                    )
                )
                WHERE timestamp >= '{months[1]}-01'::TIMESTAMP
                GROUP BY position, player, code"""
            )
            for (position,), own in group.group_by("position", maintain_order=True):
                cells = con.execute(
                    "SELECT player, code, games, residual FROM sums WHERE position = $position",
                    {"position": position},
                ).fetchnumpy()
                if len(cells["player"]):
                    out += node_edges(str(position), own["move"].to_list(), cells, settings)
    return pl.DataFrame(out)


def node_edges(
    position: str, moves: list[str], cells: Mapping[str, Any], settings: config.Lines
) -> list[dict[str, Any]]:
    """Edges of the moves with enough players over the first one."""
    player = np.asarray(cells["player"], np.int64)
    code = np.asarray(cells["code"], np.int64)
    code = np.where(code < 0, len(moves), code)
    shape = (int(player.max()) + 1, len(moves) + 1)
    games, residual = (
        np.bincount(
            player * shape[1] + code, np.asarray(cells[name], float), shape[0] * shape[1]
        ).reshape(shape)
        for name in ("games", "residual")
    )
    comparing = (games > 0).sum(axis=1) > 1
    players = (games[comparing] > 0).sum(axis=0)
    kept = [i for i in range(1, len(moves)) if players[i] >= settings.min_players]
    if not kept or players[0] < settings.min_players:
        return []
    # What is not compared shares the last group.
    rest = [i for i in range(1, len(moves) + 1) if i not in kept]
    groups = [
        np.column_stack([table[:, [0, *kept]], table[:, rest].sum(axis=1)])
        for table in (games, residual)
    ]
    if not (groups[0][comparing, -1] > 0).any():
        groups = [table[:, :-1] for table in groups]
    beta, cov = edges(groups[0], groups[1])
    return [
        {
            "position": position,
            "move": moves[i],
            "players": int(players[i]),
            "games": int(games[comparing, i].sum()),
            "edge": float(beta[j]),
            "error": float(np.sqrt(cov[j, j])),
        }
        for j, i in enumerate(kept)
    ]


def combine(buckets: pl.DataFrame) -> pl.DataFrame:
    """One edge from independent buckets of players, weighted by their games."""
    share = pl.col("games") / pl.col("games").sum()
    return (
        buckets.group_by("position", "move", maintain_order=True)
        .agg(
            pl.col("players", "games").sum(),
            edge=(share * pl.col("edge")).sum(),
            error=(share * pl.col("error")).pow(2).sum().sqrt(),
        )
        .sort("position", "move")
    )


def shrink(edge: np.ndarray, error: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Posterior means and spreads, if the true edges are normal; and their mean and spread.

    The mean and spread of the true edges are the most likely ones, as there are many moves.
    """
    best = (-np.inf, 0.0, 0.0)
    for spread in SPREADS:
        weight = 1 / (spread**2 + error**2)
        mean = (weight * edge).sum() / weight.sum()
        fit = 0.5 * (np.log(weight) - weight * (edge - mean) ** 2).sum()
        best = max(best, (fit, float(mean), float(spread)))
    _, mean, spread = best
    trust = spread**2 / (spread**2 + error**2)
    return mean + trust * (edge - mean), np.sqrt(trust) * error, mean, spread


def estimate(
    search: pl.DataFrame, confirm: pl.DataFrame, chosen: pl.DataFrame, settings: config.Lines
) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any]]:
    """Every move with its expected edge and result in May, a summary by depth, and overall."""
    normal = NormalDist()
    usual = chosen.group_by("position", maintain_order=True).agg(usual=pl.col("move").first())
    may = combine(confirm).select("position", "move", may="edge", may_error="error")
    table = (
        combine(search)
        .join(chosen, on=["position", "move"])
        .join(usual, on="position")
        .join(may, on=["position", "move"], how="left")
    )
    parts, depths = [], []
    for (plies,), own in table.group_by("plies"):
        mean, sd, center, spread = shrink(own["edge"].to_numpy(), own["error"].to_numpy())
        beats = [
            1 - normal.cdf((settings.margin - m) / s) if s > 0 else float(m > settings.margin)
            for m, s in zip(mean, sd, strict=True)
        ]
        own = own.with_columns(expected=pl.Series(mean), sd=pl.Series(sd), beats=pl.Series(beats))
        parts.append(own)
        depths.append({"plies": plies, "average": center, "spread": spread})
    table = pl.concat(parts).sort("plies", "position", "expected", descending=[False, False, True])
    table = table.with_columns(
        pick=(pl.col("expected") == pl.col("expected").max().over("position"))
        & (pl.col("beats") >= settings.beats)
    ).with_columns(
        confirmed=pl.col("pick")
        & (pl.col("may") / pl.col("may_error") > normal.inv_cdf(settings.confirm_beats)).fill_null(
            False
        )
    )
    summary = (
        table.group_by("plies")
        .agg(
            pl.col("position").n_unique().alias("positions"),
            pl.len().alias("moves"),
            pl.col("pick", "confirmed").sum(),
            pick_expected=pl.col("expected").filter("pick").mean(),
            pick_may=pl.col("may").filter("pick").mean(),
            # Per 100 of all games with that color, if every pick were played.
            gain_may=(pl.col("may") * pl.col("position_share")).filter("pick").sum(),
        )
        .join(pl.DataFrame(depths), on="plies")
        .sort("plies")
    )
    both = table.drop_nulls("may")
    x, y, w = (both[c].to_numpy() for c in ("expected", "may", "may_error"))
    w = 1 / w**2
    x0, y0 = x - (w * x).sum() / w.sum(), y - (w * y).sum() / w.sum()
    overall = {
        "positions": table["position"].n_unique(),
        "moves": len(table),
        "picks": int(table["pick"].sum()),
        "confirmed": int(table["confirmed"].sum()),
        # 1 if differences expected from the search came true in May.
        "slope": float((w * x0 * y0).sum() / (w * x0**2).sum()),
        "slope_error": float((w * x0**2).sum() ** -0.5),
    }
    return table, summary, overall


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["positions", "split", "summarize", "estimate"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=12)
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--month")
    parser.add_argument("--part", default="1/1", help="names the output; use as for extracting")
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings = cfg.lines
    assert settings is not None
    folder, memory = args.data_dir / "lines", args.memory_limit or cfg.memory_limit
    chosen_path = Path(settings.positions)
    if args.step == "positions":
        months = settings.search[1:]
        files = [f for m in months for f in (args.data_dir / f"games/month={m}").glob("*.parquet")]
        chosen_path.parent.mkdir(parents=True, exist_ok=True)
        positions(sorted(files), settings, memory).write_csv(chosen_path, float_precision=5)
        return
    if args.step == "split":
        split_month(
            args.data_dir, args.month, args.part, folder, args.buckets, False, memory,
            settings.max_plies + 1,
        )  # fmt: skip
        return
    chosen = pl.read_csv(chosen_path)
    periods = {"search": settings.search, "confirm": settings.confirm}
    if args.step == "summarize":
        for name, months in periods.items():
            files = [
                f
                for m in months
                for f in folder.glob(f"split/{m}-*/bucket={args.bucket}/*.parquet")
            ]
            (folder / name).mkdir(parents=True, exist_ok=True)
            result = summarize(sorted(files), months, chosen, settings, memory)
            result.write_parquet(folder / name / f"{args.bucket:03}.parquet")
        return
    tables = []
    for name in periods:
        files = sorted((folder / name).glob("*.parquet"))
        if len(files) != args.buckets:
            raise ValueError(f"{len(files)} of {args.buckets} buckets in {folder / name}")
        tables.append(pl.read_parquet(files))
    table, summary, overall = estimate(tables[0], tables[1], chosen, settings)
    out = folder / "results"
    out.mkdir(parents=True, exist_ok=True)
    table.write_csv(out / "moves.csv", float_precision=4)
    summary.write_csv(out / "depths.csv", float_precision=4)
    (out / "overall.json").write_text(json.dumps(overall, indent=1) + "\n")


if __name__ == "__main__":
    main()
