"""Print the Phase 1 tables from saved results."""

import argparse
from pathlib import Path

import polars as pl

from chess_opening_analysis.feasibility import BANDS
from chess_opening_analysis.nodes import NODES

POWER = 0.8
# Smallest effect found 80% of the time at the 5% level, in standard errors.
DETECTABLE = 2.8
PASSING = ("node", "band", "reference", "choice", "choice_switchers", "found_s3_e2")


def by_node_and_band(results: pl.DataFrame, value: pl.Expr) -> pl.DataFrame:
    """One row per node, one column per band."""
    table = results.group_by("node", "band").agg(value.alias("value"))
    wide = table.pivot(on="band", index="node", values="value")
    order = pl.DataFrame({"node": list(NODES)})
    return order.join(wide, on="node", how="left").select("node", *BANDS)


def projected(choices: pl.DataFrame) -> pl.DataFrame:
    """Choices and cells with enough power if there were `factor` times as many games.

    Assumes standard errors shrink with the square root of the number of games.
    """
    rows = []
    for factor in (1, 2, 4, 8, 16, 40):
        detectable = DETECTABLE * 100 * pl.col("se_s3_e0") / factor**0.5
        row: dict[str, object] = {"times_this_data": factor}
        for effect in (2, 1, 0.5):
            passing = choices.filter(detectable <= effect)
            row[f"choices_{effect}pt"] = passing.height
            row[f"cells_{effect}pt"] = passing.select("node", "band").n_unique()
        rows.append(row)
    return pl.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    results = pl.read_parquet(args.data_dir / "phase_1/feasibility.parquet")
    choices = results.filter(pl.col("choice").is_not_null())
    # The scenario where players differ by 3 points in what suits them: the cautious one.
    good = pl.col("found_s3_e2") >= POWER
    detectable = DETECTABLE * 100 * pl.col("se_s3_e0")
    tables = {
        "Switchers": by_node_and_band(results, pl.col("switchers").first()),
        "Choices tested against the most common one": by_node_and_band(choices, pl.len()),
        "Of those, 80% power for 2 points": by_node_and_band(choices, good.sum()),
        "Smallest detectable effect, best choice (points)": by_node_and_band(
            choices, detectable.min().round(1)
        ),
        "Smallest detectable effect, median choice (points)": by_node_and_band(
            choices, detectable.median().round(1)
        ),
    }
    scenarios = [f"s{spread}_e{effect}" for spread in (0, 3) for effect in (0, 1, 2)]
    overall = pl.DataFrame(
        {
            "scenario": scenarios,
            "mean_estimate_points": [
                choices.select((100 * pl.col(f"mean_{s}")).median()).item() for s in scenarios
            ],
            "share_found": [choices[f"found_{s}"].mean() for s in scenarios],
            "choices_80pct_power": [(choices[f"found_{s}"] >= POWER).sum() for s in scenarios],
            "real_se_over_simulated": [
                choices.select((pl.col("real_se") / pl.col(f"se_{s}")).median()).item()
                for s in scenarios
            ],
        }
    )
    with pl.Config(
        tbl_hide_dataframe_shape=True,
        tbl_hide_column_data_types=True,
        tbl_cols=-1,
        tbl_rows=-1,
        tbl_width_chars=160,
        float_precision=3,
    ):
        print(f"{choices.height} choices tested\n", overall, sep="\n")
        print("\nProjected with more data", projected(choices), sep="\n")
        print("\nPassing now", choices.filter(good).select(PASSING), sep="\n")
        for title, table in tables.items():
            print(f"\n{title}", table, sep="\n")


if __name__ == "__main__":
    main()
