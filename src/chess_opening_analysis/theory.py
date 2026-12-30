"""Do openings with less theory score better?

Counts the named lines after each move in Lichess's list of openings, and compares that with the
move's edge over the usual move. Exploratory: not planned before the edges were known.
"""

import argparse
import re
import urllib.request
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import polars as pl

from chess_opening_analysis.nodes import NODES

# https://github.com/lichess-org/chess-openings (public domain), at a fixed commit.
SOURCE = (
    "https://raw.githubusercontent.com/lichess-org/chess-openings/"
    "468fab651fdf9d85683f1536b60a90c069b45c32/{}.tsv"
)
MIN_SHARE = 0.02  # of games at the position


def download(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for volume in "abcde":
        target = folder / f"{volume}.tsv"
        if not target.exists():
            with urllib.request.urlopen(SOURCE.format(volume), timeout=60) as reply:
                target.write_bytes(reply.read())


def named_lines(folder: Path) -> list[list[str]]:
    """The moves of every named opening."""
    lines = []
    for file in sorted(folder.glob("*.tsv")):
        for row in file.read_text().splitlines()[1:]:
            lines.append(re.sub(r"\d+\.+", "", row.split("\t")[2]).split())
    return lines


def with_theory(moves: pl.DataFrame, lines: list[list[str]]) -> pl.DataFrame:
    """Common moves with their named lines, including the usual one, whose edge is 0."""
    others = moves.filter(pl.col("choice") != pl.col("usual"))
    usual = others.group_by("node", "list", "usual", maintain_order=True).agg(
        choice=pl.col("usual").first(), share=1 - pl.col("share").sum(), edge=pl.lit(0.0)
    )
    columns = ["node", "list", "choice", "share", "edge"]
    table = pl.concat([others.select(columns), usual.select(columns)])
    counts = [
        sum(line[: len(NODES[node]) + 1] == [*NODES[node], choice] for line in lines)
        for node, choice in table.select("node", "choice").iter_rows()
    ]
    table = table.with_columns(named_lines=pl.Series(counts, dtype=pl.Int64))
    return table.filter(pl.col("share") >= MIN_SHARE).sort("node", "list", "named_lines")


def slopes(table: pl.DataFrame, columns: Sequence[pl.Expr]) -> tuple[np.ndarray, np.ndarray]:
    """Change in edge (points per 100 games) per unit of each column, and half its 95% interval.

    Compares moves at the same position only. Every move counts equally, and errors allow for
    different spreads (HC3), as differences between moves are larger than their noise.
    """
    centered = table.select(
        (column - column.mean().over("node")).alias(str(i))
        for i, column in enumerate([*columns, 100 * pl.col("edge")])
    ).to_numpy()
    x, y = centered[:, :-1], centered[:, -1]
    bread = np.linalg.inv(x.T @ x)
    beta = bread @ x.T @ y
    leverage = ((x @ bread) * x).sum(axis=1) + 1 / table.select(pl.len().over("node")).to_numpy().T
    influence = (x * ((y - x @ beta) / (1 - leverage.ravel()))[:, None]) @ bread
    return beta, 1.96 * np.sqrt(np.diag(influence.T @ influence))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--results", type=Path, default=Path("reports/repertoire"))
    parser.add_argument("--out", type=Path, default=Path("reports/theory"))
    args = parser.parse_args()
    folder = args.data_dir / "openings"
    download(folder)
    lines = named_lines(folder)
    # In halvings, so that positive numbers mean that less theory or popularity is better.
    theory, popularity = -(pl.col("named_lines") + 1).log(2), -pl.col("share").log(2)
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for period, file in (("search", "moves.csv"), ("confirm", "confirm/moves.csv")):
        table = with_theory(pl.read_csv(args.results / file), lines)
        if period == "search":
            table.write_csv(args.out / "moves.csv", float_precision=6)
        for (kind,), part in table.group_by("list", maintain_order=True):
            alone, alone_error = slopes(part, [theory])
            both, both_error = slopes(part, [theory, popularity])
            rows.append(
                {"period": period, "list": kind, "moves": len(part)}
                | {"half_theory": alone[0], "half_theory_95": alone_error[0]}
                | {"same_popularity": both[0], "same_popularity_95": both_error[0]}
                | {"half_popularity": both[1], "half_popularity_95": both_error[1]}
            )
    result = pl.DataFrame(rows)
    result.write_csv(args.out / "slopes.csv", float_precision=4)
    print(result)


if __name__ == "__main__":
    main()
