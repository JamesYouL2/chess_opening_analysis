"""Phase 1: which nodes and Elo bands have enough switchers to estimate choice effects?

Reads the first training month only. Reports counts, standard errors and simulated power,
never an estimated choice effect.
"""

import argparse
import os
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.db import connect, fetch_frame
from chess_opening_analysis.expected import CONTROL, DIFF, SCORES_BY_DIFF, fit_expected
from chess_opening_analysis.nodes import NODES
from chess_opening_analysis.panel import Design

FIRST_EDGE, LAST_EDGE, WIDTH = 800, 2200, 200
DRAW_RATE = 0.04
BATCH = 10  # simulations held in memory at once
BLOCK = 20_000  # games simulated at once, few enough to stay in the processor's cache


EDGES = list(range(FIRST_EDGE, LAST_EDGE + 1, WIDTH))
BANDS = [
    f"under {FIRST_EDGE}",
    *(f"{edge}-{edge + WIDTH - 1}" for edge in EDGES[:-1]),
    f"{LAST_EDGE}+",
]


# Position in BANDS of a player's median Elo.
_BAND = f"""least(greatest(
    floor((median(player_elo) - {FIRST_EDGE}) / {WIDTH}) + 1, 0), {len(BANDS) - 1})::INT"""

# Games of players who made 2+ different choices; the others say nothing about choice effects.
# Sorted as the regression needs, with ties broken so that every run is identical.
_PREPARED = f"""
    SELECT node, band, player_id, code, prior, score, expected FROM (
        SELECT node, b.band, b.player_id, coalesce(c.code, o.code)::TINYINT AS code,
            prior_games_with_choice::INT AS prior, d.score, e.expected, timestamp, game_id
        FROM read_parquet($decisions) d
        JOIN bands b USING (player)
        JOIN others o USING (node, band)
        LEFT JOIN codes c USING (node, band, choice)
        JOIN read_parquet($expected) e
            ON e.color = d.color AND e.control = {CONTROL} AND e.diff = {DIFF}
    )
    WINDOW player AS (PARTITION BY node, player_id)
    QUALIFY min(code) OVER player <> max(code) OVER player
    ORDER BY node, band, player_id, code, timestamp, game_id
"""


def prepare(
    data: Path, settings: config.Phase1, out: Path, memory_limit: str = "3GB"
) -> pl.DataFrame:
    """Write the games to simulate, by range of players, and return one row per cell.

    A player's band comes from their median Elo that month. Choices are coded by popularity
    in the cell, so that 0 is the most common, and rare ones share the last code.
    """
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    games = str(data / f"games/month={settings.month}/*.parquet")
    buckets = sorted((data / f"decisions/month={settings.month}").glob("*.parquet"))
    expected = out.with_name("expected.parquet")
    with connect(memory_limit) as con:
        fit_expected(fetch_frame(con, SCORES_BY_DIFF, {"games": games})).write_parquet(expected)
        con.execute(
            f"""CREATE TABLE bands AS
            SELECT player, {_BAND} AS band, row_number() OVER (ORDER BY player)::INT AS player_id
            FROM read_parquet($games) GROUP BY player""",
            {"games": games},
        )
        con.execute(
            """CREATE TABLE choices AS
            SELECT node, band, choice, count(*) AS games,
                count(*) / sum(count(*)) OVER (PARTITION BY node, band) AS share
            FROM read_parquet($decisions) JOIN bands USING (player)
            GROUP BY node, band, choice""",
            {"decisions": [str(path) for path in buckets]},
        )
        con.execute(
            """CREATE TABLE codes AS
            SELECT *, row_number() OVER (
                PARTITION BY node, band ORDER BY games DESC, choice) - 1 AS code
            FROM choices WHERE share >= $min_share""",
            {"min_share": settings.min_share},
        )
        con.execute(
            """CREATE TABLE others AS
            SELECT node, band, count(code) AS code, count(*) > count(code) AS has_other
            FROM choices LEFT JOIN codes USING (node, band, choice) GROUP BY ALL"""
        )
        for number, bucket in enumerate(buckets):
            con.execute(
                f"COPY ({_PREPARED}) TO '{out}/{number:03}.parquet' "
                "(FORMAT parquet, COMPRESSION zstd)",
                {"decisions": str(bucket), "expected": str(expected)},
            )
        return fetch_frame(
            con,
            """SELECT node, band, players, games, names, shares, has_other
            FROM others
            JOIN (SELECT node, band, count(*) AS games, count(DISTINCT player) AS players
                FROM read_parquet($decisions) JOIN bands USING (player) GROUP BY ALL)
                USING (node, band)
            JOIN (SELECT node, band, list(choice ORDER BY code) AS names,
                    list(share ORDER BY code) AS shares
                FROM codes GROUP BY ALL) USING (node, band)
            ORDER BY list_position($nodes, node), band""",
            {"decisions": [str(path) for path in buckets], "nodes": list(NODES)},
        )


def simulate_scores(rng: np.random.Generator, mean: np.ndarray) -> np.ndarray:
    """A win, draw or loss for each game (row) and simulation (column) of mean scores."""
    mean = mean.astype(np.float32).clip(0.005, 0.995)
    half_draw = np.minimum(DRAW_RATE / 2, np.minimum(mean, 1 - mean))
    u = rng.random(mean.shape, dtype=np.float32)
    wins, not_losses = u < mean - half_draw, u < mean + half_draw
    return np.float32(0.5) * (wins.astype(np.float32) + not_losses)


def study_cell(
    info: dict[str, Any], cell: pl.DataFrame, settings: config.Phase1, seed: list[int]
) -> list[dict[str, object]]:
    """Counts, real standard errors and simulated power for every choice in one cell.

    `info` is a row from `prepare`, and `cell` its games, sorted by player and choice.
    """
    names: list[str] = info["names"]
    n_choices = len(names) + info["has_other"]
    base: dict[str, object] = {
        "node": info["node"],
        "band": BANDS[info["band"]],
        "players": info["players"],
        "games": info["games"],
        "switchers": 0,
        "reference": names[0],
    }
    if cell.is_empty():
        return [base | {"choice": None}]
    code = cell["code"].to_numpy().astype(np.int64)
    expected = cell["expected"].to_numpy()
    design = Design.build(cell["player_id"].to_numpy(), code, cell["prior"].to_numpy(), n_choices)
    sizes = np.diff(design.starts)

    # Players with `min_games` of 2+ named choices: in all, and by choice.
    used = np.rint(design.share[:, : len(names)] * sizes[:, None]) >= settings.min_games
    switchers = used[used.sum(axis=1) >= 2]
    base["switchers"] = len(switchers)
    if n_choices < 2 or design.players < 30:
        return [base | {"choice": None}]

    residual = cell["score"].to_numpy() - expected
    real_se = design.fit(residual[:, None])[1][:, 0]
    # Shrunken player effects make the simulated players about as varied as the real ones.
    player_effect = np.add.reduceat(residual, design.starts[:-1]) / (sizes + 25)
    mean = (expected + np.repeat(player_effect, sizes)).astype(np.float32)
    # The regression is linear in the outcome, so the expected score is subtracted once here.
    expected_moments = design.moments(expected[:, None])
    del cell, residual

    rng = np.random.default_rng(seed)
    blocks = design.blocks(BLOCK)
    moments = np.empty((*expected_moments.shape[:2], BATCH))
    results: dict[tuple[float, float], tuple[np.ndarray, np.ndarray]] = {}
    for spread in settings.player_spreads:
        for effect in settings.effects:
            betas, errors = [], []
            for _ in range(settings.simulations // BATCH):
                for first, last in blocks:
                    rows = slice(design.starts[first], design.starts[last])
                    # Every non-reference choice gets the effect, plus a personal deviation.
                    shift = rng.normal(0, spread, (last - first, n_choices, BATCH))
                    shift[:, 1:] += effect
                    player = np.repeat(np.arange(last - first), sizes[first:last])
                    means = shift.astype(np.float32)[player, code[rows]] + mean[rows, None]
                    scores = simulate_scores(rng, means)
                    moments[first:last] = design.moments(scores, first, last)
                beta, se = design.solve(moments - expected_moments)
                betas.append(beta)
                errors.append(se)
            results[spread, effect] = np.hstack(betas), np.hstack(errors)

    rows = []
    for k, name in enumerate(names[1:], start=1):
        row = base | {
            "choice": name,
            "share": info["shares"][k],
            "choice_switchers": int(switchers[:, k].sum()),
            "real_se": real_se[k - 1],
        }
        for (spread, effect), (beta, se) in results.items():
            key = f"s{round(spread * 100)}_e{round(effect * 100)}"
            row[f"found_{key}"] = float((np.abs(beta[k - 1]) > 1.96 * se[k - 1]).mean())
            row[f"mean_{key}"] = float(beta[k - 1].mean())
            row[f"se_{key}"] = float(se[k - 1].mean())
        rows.append(row)
    return rows


def study_saved_cell(
    prepared: Path, info: dict[str, Any], settings: config.Phase1, seed: list[int]
) -> list[dict[str, object]]:
    # Files hold increasing ranges of players, so reading them in order keeps players sorted.
    games = pl.scan_parquet(sorted(prepared.glob("*.parquet")))
    cell = games.filter(node=info["node"], band=info["band"]).drop("node", "band").collect()
    return study_cell(info, cell, settings, seed)


def run(prepared: Path, cells: pl.DataFrame, settings: config.Phase1, workers: int) -> pl.DataFrame:
    order = cells.rows(named=True)
    # Largest first, so that no worker is left with a big cell at the end. Seeds follow the
    # fixed order, not the queue, so results do not depend on scheduling.
    queue = sorted(range(len(order)), key=lambda i: -order[i]["games"])
    # Spawned, because forking after Polars has started its threads can deadlock.
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        futures = {
            i: pool.submit(study_saved_cell, prepared, order[i], settings, [settings.seed, i])
            for i in queue
        }
        rows = [row for i in range(len(order)) for row in futures[i].result()]
        return pl.DataFrame(rows, infer_schema_length=None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings = cfg.phase1
    assert settings is not None
    # One thread per worker. Read when each worker starts.
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["POLARS_MAX_THREADS"] = "1"

    start = time.monotonic()
    folder = args.data_dir / "phase_1"
    prepared = folder / "prepared"
    cells = prepare(args.data_dir, settings, prepared, cfg.memory_limit)
    print(f"prepared {cells.height} cells in {time.monotonic() - start:.0f} s", flush=True)
    results = run(prepared, cells, settings, args.workers)
    results.write_parquet(folder / "feasibility.parquet")
    print(
        f"{results.height} rows written to {folder / 'feasibility.parquet'} "
        f"after {time.monotonic() - start:.0f} s"
    )


if __name__ == "__main__":
    main()
