"""Phase 3: score the frozen Phase 2 model on the holdout month.

Three predictions of how a player's score differs between choices: no difference, one effect
per choice at every Elo, and an effect per choice and Elo band. All use the frozen expected
scores and practice slopes. Only differences within a player are scored, because the model says
nothing about how good a player is.

    split --month 2025-09 [--part 1/2]   as in Phase 2, for the holdout and every earlier month
    summarize --bucket 3                 sums of the holdout month
    evaluate                             compare the predictions
"""

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.effects import within
from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.phase2 import MIN_PLAYERS, cell_sums
from chess_opening_analysis.summarize import split_month, summarize

RESAMPLES_AT_ONCE = 25

# For each player and node: sums over games of products of the predicted and actual
# differences from the player's own average. e: Elo-specific, g: one effect, y: actual.
PRODUCTS = ("ee", "gg", "eg", "ey", "gy")


def with_predictions(sums: pl.DataFrame, model: pl.DataFrame) -> pl.DataFrame:
    """Sums for choices the model covers, with its predictions against the reference."""
    bands = {label: i for i, label in enumerate(BANDS)}
    model = model.with_columns(band=pl.col("band").replace_strict(bands, return_dtype=pl.Int32))
    choices = model.select("node", "band", "choice", "shrunk", "one_effect", "practice")
    references = model.select(
        "node", "band", pl.col("reference").alias("choice"), "practice"
    ).unique()
    references = references.with_columns(shrunk=pl.lit(0.0), one_effect=pl.lit(0.0))
    predictions = pl.concat([choices, references.select(choices.columns)])
    return sums.with_columns(pl.col("band").cast(pl.Int32)).join(
        predictions, on=["node", "band", "choice"]
    )


def differences(games: pl.DataFrame, practice: bool = True) -> pl.DataFrame:
    """Each choice's average difference from the player's own average: predicted and actual."""
    keys = ["node", "player"]
    adjustment = pl.col("practice") * pl.col("prior") if practice else 0.0
    total = pl.col("games").sum().over(keys)
    actual = pl.col("residual") - adjustment
    return games.select(
        *keys,
        "seen_before",
        "games",
        e=pl.col("shrunk") - (pl.col("shrunk") * pl.col("games")).sum().over(keys) / total,
        g=pl.col("one_effect") - (pl.col("one_effect") * pl.col("games")).sum().over(keys) / total,
        y=actual / pl.col("games") - actual.sum().over(keys) / total,
        choices=pl.len().over(keys),
    ).filter(pl.col("choices") > 1)


def product_sums(rows: pl.DataFrame) -> pl.DataFrame:
    """PRODUCTS and the number of games, by player and node."""
    return rows.group_by("player", "node", "seen_before").agg(
        pl.col("games").sum().cast(pl.Float64),
        *((pl.col("games") * pl.col(p[0]) * pl.col(p[1])).sum().alias(p) for p in PRODUCTS),
    )


def statistics(sums: np.ndarray) -> dict[str, np.ndarray]:
    """Comparisons from [..., games and PRODUCTS] sums.

    A gain is how much a prediction lowers the squared error per game, in points squared.
    A slope is how much scores differ per unit of predicted difference: 1 is ideal, 0 useless.
    """
    games, ee, gg, eg, ey, gy = np.moveaxis(sums, -1, 0)
    elo_gain, one_gain = 2 * ey - ee, 2 * gy - gg
    # Regression of actual on both the one-effect prediction and what Elo adds to it.
    dd, gd, dy = ee - 2 * eg + gg, eg - gg, ey - gy
    return {
        "elo_gain": 1e4 * elo_gain / games,
        "one_effect_gain": 1e4 * one_gain / games,
        "elo_over_one_effect": 1e4 * (elo_gain - one_gain) / games,
        "elo_slope": ey / ee,
        "one_effect_slope": gy / gg,
        "elo_part_slope": (dy * gg - gy * gd) / (dd * gg - gd**2),
    }


def resample(
    columns: np.ndarray, rng: np.random.Generator, resamples: int
) -> tuple[np.ndarray, np.ndarray]:
    """Totals of player x column, and totals for random draws of players with replacement."""
    values = columns.astype(np.float64)
    draws = []
    for start in range(0, resamples, RESAMPLES_AT_ONCE):
        size = min(RESAMPLES_AT_ONCE, resamples - start)
        # How often each player is drawn, independently, which is the usual limit for many.
        weights = rng.poisson(1.0, (size, len(values))).astype(np.float64)
        draws.append(weights @ values)
    return values.sum(axis=0), np.concatenate(draws)


def by_player(rows: pl.DataFrame, group: pl.Expr, columns: list[str], players: pl.Series):
    """Array of player x group x column, and the group names. Missing players get zeros."""
    totals = rows.group_by("player", group.alias("group")).agg(pl.col(columns).sum())
    groups = totals["group"].unique().sort()
    out = np.zeros((len(players), len(groups), len(columns)))
    player = players.search_sorted(totals["player"]).to_numpy()
    out[player, groups.search_sorted(totals["group"]).to_numpy()] = totals.select(
        columns
    ).to_numpy()
    return out, groups.to_list()


def compare(games: pl.DataFrame, settings: config.Phase3) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The model comparison and the calibration table, with 95% intervals over players."""
    rows = differences(games)
    products = product_sums(rows)
    players = products["player"].unique().sort()
    columns = ["games", *PRODUCTS]
    everyone = pl.lit("all nodes")
    seen = pl.when("seen_before").then(pl.lit("seen before")).otherwise(pl.lit("new players"))
    blocks, names = [], []
    for table, group in (
        (products, everyone),
        (products, seen),
        (product_sums(differences(games, practice=False)), pl.lit("without practice term")),
        (products, pl.col("node")),
    ):
        block, found = by_player(table, group, columns, players)
        blocks.append(block)
        names += found

    edges = [-np.inf, *settings.calibration_edges, np.inf]
    calibration = rows.with_columns(
        predicted=pl.col("games") * pl.col("e"),
        actual=pl.col("games") * pl.col("y"),
        games=pl.col("games").cast(pl.Float64),
    )
    group = pl.sum_horizontal(pl.col("e") >= edge for edge in settings.calibration_edges)
    bins, found = by_player(calibration, group, ["games", "predicted", "actual"], players)

    models = np.concatenate(blocks, axis=1)
    split = models.shape[1] * models.shape[2]
    flat = np.column_stack([models.reshape(len(players), -1), bins.reshape(len(players), -1)])
    rng = np.random.default_rng(settings.seed)
    total, draws = resample(flat, rng, settings.resamples)

    shape = (len(names), len(columns))
    estimates = statistics(total[:split].reshape(shape))
    drawn = statistics(draws[:, :split].reshape(-1, *shape))
    result = pl.DataFrame(
        {"group": names, "games": total[:split].reshape(shape)[:, 0].astype(np.int64)}
    )
    for name, value in estimates.items():
        low, high = np.quantile(drawn[name], [0.025, 0.975], axis=0)
        result = result.with_columns(
            pl.Series(name, value), pl.Series(f"{name}_low", low), pl.Series(f"{name}_high", high)
        )

    count, predicted, actual = np.moveaxis(total[split:].reshape(len(found), 3), -1, 0)
    drawn_bins = draws[:, split:].reshape(-1, len(found), 3)
    low, high = np.quantile(drawn_bins[:, :, 2] / drawn_bins[:, :, 0], [0.025, 0.975], axis=0)
    table = pl.DataFrame(
        {
            "from": [edges[i] for i in found],
            "to": [edges[i + 1] for i in found],
            "games": count.astype(np.int64),
            "predicted": predicted / count,
            "actual": actual / count,
            "actual_low": low,
            "actual_high": high,
        }
    )
    return result, table


def advice(sums: pl.DataFrame, model: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, float]]:
    """How each model's top pick did in the holdout, against the reference and each other.

    Picks come from choices with enough training data and the reference. Their holdout effects
    are estimated within players, as in Phase 2. Bands are weighted by their games.
    """
    rows, parts = [], []
    for (node, band), cell_model in model.group_by("node", "band", maintain_order=True):
        reference = cell_model["reference"][0]
        names = [reference, *cell_model["choice"]]
        cell = sums.filter(node=node, band=BANDS.index(str(band)))
        kept = cell_model.filter("enough_data")
        if kept.is_empty() or cell.is_empty():
            continue
        arrays = cell_sums(cell, names)
        if ((arrays.games > 0).sum(axis=1) > 1).sum() < MIN_PLAYERS:
            continue
        fit = within(arrays)
        effect = np.r_[0.0, fit.beta]
        influence = np.column_stack([np.zeros(len(fit.influence)), fit.influence])
        picks = {}
        for name in ("shrunk", "one_effect"):
            best = kept.sort(name)[-1]
            picks[name] = names.index(best["choice"][0]) if best[name][0] > 0 else 0
        elo, one = picks["shrunk"], picks["one_effect"]
        predicted = dict(cell_model.select("choice", "shrunk").iter_rows()) | {reference: 0.0}
        games = float(arrays.games.sum())
        rows.append(
            {
                "node": node,
                "band": band,
                "games": int(games),
                "reference": reference,
                "elo_pick": names[elo],
                "one_effect_pick": names[one],
                "elo_pick_predicted": predicted[names[elo]],
                "elo_pick_actual": effect[elo],
                "elo_pick_se": np.sqrt(np.square(influence[:, elo]).sum()),
                "one_effect_pick_actual": effect[one],
                "difference": effect[elo] - effect[one],
                "difference_se": np.sqrt(np.square(influence[:, elo] - influence[:, one]).sum()),
            }
        )
        parts.append(
            pl.DataFrame(
                {
                    "player": cell["player"].unique().sort(),
                    "elo_pick": games * influence[:, elo],
                    "one_effect_pick": games * influence[:, one],
                    "difference": games * (influence[:, elo] - influence[:, one]),
                }
            )
        )
    table = pl.DataFrame(rows)
    # A player's errors at different nodes are added before squaring.
    errors = pl.concat(parts).group_by("player").agg(pl.exclude("player").sum())
    weight = table["games"] / table["games"].sum()
    summary = {"predicted": float((weight * table["elo_pick_predicted"]).sum())}
    for name, column in (
        ("elo_pick", "elo_pick_actual"),
        ("one_effect_pick", "one_effect_pick_actual"),
        ("difference", "difference"),
    ):
        summary[name] = float((weight * table[column]).sum())
        total = float(np.square(errors[name].to_numpy()).sum())
        summary[f"{name}_se"] = total**0.5 / float(table["games"].sum())
    return table, summary


def evaluate(summary: Path, out: Path, settings: config.Phase3, buckets: int) -> None:
    files = sorted((summary / "sums").glob("*.parquet"))
    if len(files) != buckets:
        raise ValueError(f"{len(files)} of {buckets} buckets in {summary / 'sums'}")
    out.mkdir(parents=True, exist_ok=True)
    sums = pl.read_parquet(files)
    model = pl.read_csv(Path(settings.model) / "estimates.csv")
    results, calibration = compare(with_predictions(sums, model), settings)
    picks, overall = advice(sums, model)
    results.write_csv(out / "comparison.csv", float_precision=6)
    calibration.write_csv(out / "calibration.csv", float_precision=6)
    picks.write_csv(out / "advice.csv", float_precision=6)
    low = results.filter(group="all nodes")["elo_over_one_effect_low"].item()
    verdict = {"elo_beats_one_effect": bool(low > 0), "advice": overall}
    (out / "summary.json").write_text(json.dumps(verdict, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["split", "summarize", "evaluate", "all"])
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=2)
    parser.add_argument("--month")
    parser.add_argument("--part", default="1/1", help="names the output; use as for fetching")
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    training, settings = cfg.phase2, cfg.phase3
    assert training is not None and settings is not None
    memory = args.memory_limit or cfg.memory_limit
    folder = args.data_dir / "phase_3"
    months = [training.history, *training.train, settings.holdout]
    assert settings.holdout == max(months)

    if args.step in ("split", "all"):
        for month in [args.month] if args.month else months:
            split_month(args.data_dir, month, args.part, folder, args.buckets, False, memory)
    if args.step in ("summarize", "all"):
        model = Path(settings.model)
        for bucket in range(args.buckets) if args.bucket is None else [args.bucket]:
            out = folder / "summary"
            summarize(folder / "split", bucket, out, training, months, memory, model)
            print(f"summarized bucket {bucket}", flush=True)
    if args.step in ("evaluate", "all"):
        evaluate(folder / "summary", folder / "results", settings, args.buckets)
        print(f"results written to {folder / 'results'}")


if __name__ == "__main__":
    main()
