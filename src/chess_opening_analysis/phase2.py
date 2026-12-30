"""Phase 2: choice effects by Elo band, from three methods, and what happens around switches.

Each step can run on its own machine (see .github/workflows/phase-2.yml):
    split --month 2025-07 [--part 1/2]   divide extracted files among buckets of players
    summarize --bucket 3                 reduce one bucket to sums per player, node and choice
    estimate                             fit every model to the sums
`all` runs them in turn. The holdout month is never read.
"""

import argparse
from pathlib import Path
from statistics import NormalDist

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.effects import Sums, adjusted, raw, shrink, within
from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.nodes import NODES
from chess_opening_analysis.summarize import split_month, summarize

MIN_PLAYERS = 30  # with 2+ choices, to attempt an estimate


def choice_shares(node: pl.DataFrame, min_share: float) -> pl.DataFrame:
    """Choices with at least `min_share` of a band's games."""
    return (
        node.group_by("band", "choice")
        .agg(pl.col("games").sum())
        .with_columns(share=pl.col("games") / pl.col("games").sum().over("band"))
        .filter(pl.col("share") >= min_share)
        .sort("band", "share", "choice", descending=[False, True, False])
    )


def common_reference(shares: pl.DataFrame) -> str:
    """The most played choice among those kept in every band, to compare the others with."""
    bands = shares["band"].n_unique()
    everywhere = shares.group_by("choice").agg(pl.len(), pl.col("games").sum())
    everywhere = everywhere.filter(pl.col("len") == bands).sort("games", "choice")
    if everywhere.is_empty():
        raise ValueError("no choice is common in every band")
    return everywhere["choice"][-1]


def cell_sums(cell: pl.DataFrame, names: list[str]) -> Sums:
    """Player x choice arrays, with choices outside `names` added up in a last column."""
    player = cell["player"].rank("dense").to_numpy().astype(np.int64) - 1
    codes = {name: code for code, name in enumerate(names)}
    code = cell["choice"].replace_strict(codes, default=len(names), return_dtype=pl.Int64)
    choices = int(code.max()) + 1  # pyright: ignore[reportArgumentType]
    shape = (int(player.max()) + 1, choices)
    position = player * choices + code.to_numpy()

    def by_choice(column: str) -> np.ndarray:
        weights = cell[column].cast(pl.Float64).to_numpy()
        return np.bincount(position, weights, shape[0] * shape[1]).reshape(shape)

    return Sums(
        games=by_choice("games"),
        prior=by_choice("prior"),
        prior_squared=by_choice("prior_squared").sum(axis=1),
        score=by_choice("score"),
        residual=by_choice("residual"),
        residual_prior=by_choice("residual_prior").sum(axis=1),
    )


def estimate_node(
    name: str, node: pl.DataFrame, settings: config.Phase2
) -> tuple[pl.DataFrame, dict[str, object], pl.DataFrame] | None:
    """Estimates per band and choice, the spreads, and each choice's overall effect.

    None if no band has enough players who made 2+ choices.
    """
    shares = choice_shares(node, settings.min_share)
    reference = common_reference(shares)
    rows: list[dict[str, object]] = []
    covs, positions = [], []
    for band in sorted(shares["band"].unique()):
        kept = shares.filter(pl.col("band") == band)
        names = [reference, *(c for c in kept["choice"] if c != reference)]
        sums = cell_sums(node.filter(pl.col("band") == band), names)
        switchers = (sums.games > 0).sum(axis=1) > 1
        if len(names) < 2 or switchers.sum() < MIN_PLAYERS:
            continue
        fits = {
            "raw": raw(sums),
            "adjusted": adjusted(sums),
            "within": within(sums),
            # Added after seeing the first results, as a check. Nothing else uses it.
            "no_practice": within(sums, practice=False),
        }
        named = slice(0, len(names) - 1)  # without "other"
        positions += range(len(rows), len(rows) + len(names) - 1)
        covs.append(fits["within"].cov[named, named])
        for k, choice in enumerate(names[1:]):
            row: dict[str, object] = {
                "node": name,
                "band": BANDS[band],
                "choice": choice,
                "reference": reference,
                "share": kept.filter(pl.col("choice") == choice)["share"].item(),
                "games": int(sums.games[:, k + 1].sum()),
                "players": int((sums.games[:, k + 1] > 0).sum()),
                "players_comparing": int(((sums.games[:, k + 1] > 0) & switchers).sum()),
            }
            for method, fit in fits.items():
                row |= {method: fit.beta[k], f"{method}_se": fit.se[k]}
            for method in ("raw", "adjusted"):
                # The same players' errors partly cancel, so this is not the sum of variances.
                gap = fits[method].influence[:, k] - fits["within"].influence[:, k]
                row[f"{method}_gap_se"] = np.sqrt(np.square(gap).sum())
            row["practice"] = fits["within"].practice
            rows.append(row)

    if not rows:
        return None
    table = pl.DataFrame(rows)
    cov = np.zeros((len(rows), len(rows)))
    start = 0
    for block in covs:
        end = start + len(block)
        cov[start:end, start:end] = block
        start = end
    band_code, choice_code = (
        table[column].rank("dense").to_numpy().astype(int) for column in ("band", "choice")
    )
    fit = shrink(table["within"].to_numpy(), cov, band_code, choice_code)
    # The same model without differences between bands, for Phase 3 to compare with.
    one_effect = shrink(table["within"].to_numpy(), cov, band_code, choice_code, np.zeros(1))
    needed = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(settings.power)
    table = table.with_columns(
        shrunk=pl.Series(fit.beta),
        shrunk_se=pl.Series(np.sqrt(np.diag(fit.cov))),
        one_effect=pl.Series(one_effect.beta),
        one_effect_se=pl.Series(np.sqrt(np.diag(one_effect.cov))),
        enough_data=needed * pl.col("within_se") <= settings.max_detectable,
    )
    for method in ("raw", "adjusted"):
        gap = (pl.col(method) - pl.col("within")).abs()
        disagrees = (gap >= settings.disagreement) & (gap > 1.96 * pl.col(f"{method}_gap_se"))
        table = table.with_columns(disagrees.alias(f"{method}_disagrees"))
    spreads: dict[str, object] = {
        "node": name,
        "reference": reference,
        "choice_sd": fit.choice_sd,
        "band_sd": fit.band_sd,
    }
    overall = pl.DataFrame(
        {
            "node": name,
            "choice": table["choice"].unique().sort(),
            "reference": reference,
            "overall": fit.overall,
            "overall_se": fit.overall_se,
        }
    )
    return table, spreads, overall


def switch_results(switches: pl.DataFrame, settings: config.Phase2) -> pl.DataFrame:
    """Average residuals around switches, by node, and whether the new choice was kept up."""
    periods = ["earlier", "just_before", "first", "later"]
    switches = switches.with_columns(
        kept_up=pl.col("new_games") >= settings.switch_after,
        change_first=pl.col("first") - pl.col("just_before"),
        change_later=pl.col("later") - pl.col("just_before"),
        change_from_earlier=pl.col("first") - pl.col("earlier"),
    )
    values = [*periods, "change_first", "change_later", "change_from_earlier"]
    keys = ["node", "kept_up"]
    errors = switches.with_columns(pl.col(v) - pl.col(v).mean().over(keys) for v in values)
    # Players can switch more than once, so their errors are added up before squaring.
    clustered = (
        errors.group_by(*keys, "player")
        .agg(pl.col(values).sum())
        .group_by(keys)
        .agg(pl.col(v).pow(2).sum().sqrt().alias(f"{v}_se") for v in values)
    )
    means = switches.group_by(keys).agg(
        pl.len().alias("switches"),
        pl.col("player").n_unique().alias("players"),
        pl.col(values).mean(),
        *(pl.col(v).count().alias(f"{v}_n") for v in values),
    )
    order = pl.DataFrame({"node": list(NODES)}).with_row_index("order")
    return (
        means.join(clustered, on=keys)
        .with_columns(pl.col(f"{v}_se") / pl.col(f"{v}_n") for v in values)
        .drop(f"{v}_n" for v in values)
        .join(order, on="node")
        .sort("order", "kept_up", descending=[False, True])
        .drop("order")
    )


def estimate(summary: Path, out: Path, settings: config.Phase2, buckets: int) -> None:
    for folder in ("sums", "switches"):
        if (found := len(list((summary / folder).glob("*.parquet")))) != buckets:
            raise ValueError(f"{found} of {buckets} buckets in {summary / folder}")
    out.mkdir(parents=True, exist_ok=True)
    tables, spreads, overall, switches = [], [], [], []
    for name in NODES:
        node = pl.scan_parquet(summary / "sums/*.parquet").filter(node=name).collect()
        if (result := estimate_node(name, node, settings)) is None:
            print(f"{name}: not enough data in any band")
            continue
        tables.append(result[0])
        spreads.append(result[1])
        overall.append(result[2])
        named = choice_shares(node, settings.min_share).select("band", "choice")
        events = pl.scan_parquet(summary / "switches/*.parquet").filter(node=name).collect()
        switches.append(events.join(named, on=["band", "choice"]))
    pl.concat(tables).write_csv(out / "estimates.csv", float_precision=6)
    pl.DataFrame(spreads).write_csv(out / "spreads.csv", float_precision=6)
    pl.concat(overall).write_csv(out / "overall.csv", float_precision=6)
    results = switch_results(pl.concat(switches), settings)
    results.write_csv(out / "switches.csv", float_precision=6)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["split", "summarize", "estimate", "all"])
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=2)
    parser.add_argument("--month")
    parser.add_argument("--part", default="1/1", help="names the output; use as for fetching")
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings = cfg.phase2
    assert settings is not None
    memory = args.memory_limit or cfg.memory_limit
    folder = args.data_dir / "phase_2"
    months = [settings.history, *settings.train]

    if args.step in ("split", "all"):
        for month in [args.month] if args.month else months:
            if month not in months:
                parser.error(f"{month} is not a history or training month")
            counts = month in settings.train
            split_month(args.data_dir, month, args.part, folder, args.buckets, counts, memory)
    if args.step in ("summarize", "all"):
        for bucket in range(args.buckets) if args.bucket is None else [args.bucket]:
            summarize(folder / "split", bucket, folder / "summary", settings, months, memory)
            print(f"summarized bucket {bucket}", flush=True)
    if args.step in ("estimate", "all"):
        estimate(folder / "summary", folder / "results", settings, args.buckets)
        print(f"results written to {folder / 'results'}")


if __name__ == "__main__":
    main()
