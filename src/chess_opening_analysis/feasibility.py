"""Phase 1: which nodes and Elo bands have enough switchers to estimate choice effects?

Reads the first training month only. Reports counts, standard errors and simulated power,
never an estimated choice effect.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.expected import ExpectedScore
from chess_opening_analysis.nodes import NODES
from chess_opening_analysis.panel import Design

FIRST_EDGE, LAST_EDGE, WIDTH = 800, 2200, 200
OTHER = "other"
DRAW_RATE = 0.04
BATCH = 10  # simulations held in memory at once


EDGES = list(range(FIRST_EDGE, LAST_EDGE + 1, WIDTH))
BANDS = [
    f"under {FIRST_EDGE}",
    *(f"{edge}-{edge + WIDTH - 1}" for edge in EDGES[:-1]),
    f"{LAST_EDGE}+",
]


def band_label(elo: pl.Expr) -> pl.Expr:
    return elo.cut(EDGES, labels=BANDS, left_closed=True).cast(pl.String)


def load_month(data: Path, month: str) -> pl.DataFrame:
    """Decisions with expected score, and each player's band from their median Elo."""
    games = pl.read_parquet(
        data / f"games/month={month}/*.parquet",
        columns=["game_id", "player", "color", "player_elo", "opp_elo", "time_control", "score"],
    )
    expected = ExpectedScore().fit(games).predict(games)
    bands = games.group_by("player").agg(band_label(pl.col("player_elo").median()).alias("band"))
    games = games.select("game_id", "player", pl.Series("expected", expected))
    decisions = pl.read_parquet(
        data / f"decisions/month={month}/*.parquet",
        columns=["game_id", "player", "node", "choice", "prior_games_with_choice", "score"],
    )
    return decisions.join(games, on=["game_id", "player"]).join(bands, on="player")


def label_choices(cell: pl.DataFrame, min_share: float) -> tuple[pl.DataFrame, list[str]]:
    """Group rare choices, and code the rest by popularity so that 0 is the most common."""
    shares = cell["choice"].value_counts(normalize=True, sort=True, name="share")
    kept = shares.filter(pl.col("share") >= min_share)["choice"].to_list()
    names = [*kept, OTHER] if len(kept) < len(shares) else kept
    codes = pl.col("choice").replace_strict(
        {name: code for code, name in enumerate(kept)}, default=len(kept), return_dtype=pl.Int32
    )
    return cell.with_columns(codes.alias("code")), names


def switcher_counts(cell: pl.DataFrame, names: list[str], min_games: int) -> pl.DataFrame:
    """Players with `min_games` of 2+ named choices: in all, and by choice."""
    used = (
        cell.filter(pl.col("code") < len([n for n in names if n != OTHER]))
        .group_by("player", "code")
        .len("games")
        .filter(pl.col("games") >= min_games)
    )
    return used.filter(pl.len().over("player") >= 2)


def simulate_scores(rng: np.random.Generator, mean: np.ndarray) -> np.ndarray:
    """A win, draw or loss for each game (row) and simulation (column) of mean scores."""
    mean = mean.clip(0.005, 0.995)
    draw = np.minimum(DRAW_RATE, 2 * np.minimum(mean, 1 - mean))
    win = mean - draw / 2
    u = rng.random(mean.shape)
    return (u < win) + 0.5 * ((u >= win) & (u < win + draw))


def study_cell(
    node: str, band: str, cell: pl.DataFrame, settings: config.Phase1, seed: list[int]
) -> list[dict[str, object]]:
    """Counts, real standard errors and simulated power for every choice in one cell."""
    cell, names = label_choices(cell, settings.min_share)
    switchers = switcher_counts(cell, names, settings.min_games)
    by_choice = dict(switchers.group_by("code").len().iter_rows())
    share = dict(cell.group_by("code").agg(pl.len() / cell.height).iter_rows())
    base: dict[str, object] = {
        "node": node,
        "band": band,
        "players": cell["player"].n_unique(),
        "games": cell.height,
        "switchers": switchers["player"].n_unique(),
        "reference": names[0],
    }
    # Players with one choice carry no information about choice effects.
    cell = cell.filter(pl.col("code").n_unique().over("player") > 1).sort("player")
    if len(names) < 2 or cell["player"].n_unique() < 30:
        return [base | {"choice": None}]

    player = cell["player"].rank("dense").to_numpy().astype(np.int64) - 1
    code = cell["code"].to_numpy()
    expected = cell["expected"].to_numpy()
    design = Design.build(player, code, cell["prior_games_with_choice"].to_numpy(), len(names))
    residual = cell["score"].to_numpy() - expected
    real_se = design.fit(residual[:, None])[1][:, 0]
    # Shrunken player effects make the simulated players about as varied as the real ones.
    player_effect = np.add.reduceat(residual, design.starts) / (design.sizes + 25)
    base_mean = expected + player_effect[player]

    rng = np.random.default_rng(seed)
    results: dict[tuple[float, float], tuple[np.ndarray, np.ndarray]] = {}
    for spread in settings.player_spreads:
        for effect in settings.effects:
            betas, errors = [], []
            for _ in range(settings.simulations // BATCH):
                # Every non-reference choice gets the effect, plus a personal deviation.
                personal = rng.normal(0, spread, (len(design.starts), len(names), BATCH))
                shift = effect * (code > 0)[:, None] + personal[player, code]
                scores = simulate_scores(rng, base_mean[:, None] + shift)
                beta, se = design.fit(scores - expected[:, None])
                betas.append(beta)
                errors.append(se)
            results[spread, effect] = np.hstack(betas), np.hstack(errors)

    rows = []
    for k, name in enumerate(names[1:], start=1):
        if name == OTHER:
            continue
        row = base | {
            "choice": name,
            "share": share[k],
            "choice_switchers": by_choice.get(k, 0),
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
    prepared: Path, node: str, band: str, settings: config.Phase1, seed: list[int]
) -> list[dict[str, object]]:
    cell = pl.scan_parquet(prepared).filter(node=node, band=band).drop("node", "band").collect()
    return study_cell(node, band, cell, settings, seed)


def run(prepared: Path, settings: config.Phase1, workers: int) -> pl.DataFrame:
    sizes = {
        (node, band): games
        for node, band, games in pl.scan_parquet(prepared)
        .group_by("node", "band")
        .len()
        .collect()
        .iter_rows()
    }
    order = [(node, band) for node in NODES for band in BANDS if (node, band) in sizes]
    # Largest first, so that no worker is left with a big cell at the end. Seeds follow the
    # fixed order, not the queue, so results do not depend on scheduling.
    queue = sorted(order, key=lambda key: -sizes[key])
    # Spawned, because forking after Polars has started its threads can deadlock.
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        futures = {
            key: pool.submit(
                study_saved_cell, prepared, *key, settings, [settings.seed, order.index(key)]
            )
            for key in queue
        }
        return pl.DataFrame(
            [row for key in order for row in futures[key].result()], infer_schema_length=None
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    settings = config.load(args.config).phase1
    assert settings is not None
    # One thread per worker. Read when each worker starts.
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["POLARS_MAX_THREADS"] = "1"

    folder = args.data_dir / "phase_1"
    folder.mkdir(parents=True, exist_ok=True)
    prepared = folder / "decisions.parquet"
    load_month(args.data_dir, settings.month).sort("node", "band").write_parquet(prepared)
    print(f"prepared {prepared}", flush=True)
    results = run(prepared, settings, args.workers)
    results.write_parquet(folder / "feasibility.parquet")
    print(f"{results.height} rows written to {folder / 'feasibility.parquet'}")


if __name__ == "__main__":
    main()
