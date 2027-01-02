"""Why following the usual plan pays in November 2026 but not in June 2025.

Asked after both results were seen. November's games are from about one week, so June is split by
week, by how many games a player has and by rating. Run `plans.py define --only 'own pawns'` first.
"""

from pathlib import Path

import numpy as np
import plans
import polars as pl

FOLDER = Path("data/setups")
GROUPS = plans.GROUPS[0]
WEEKS = ((1, 7), (8, 14), (15, 21), (22, 31))
GAMES = ((1, 29), (30, 99), (100, 299), (300, 10**6))


def followed(table: pl.DataFrame) -> pl.DataFrame:
    """Level games, with how close each is to the usual plan, in standard deviations."""
    level = table.filter(pl.col("white20").is_not_null(), ahead=0)
    level = level.filter(pl.Series(plans.material(level, 20) == 0))
    close = plans.closeness(table, level, GROUPS)
    moves = np.zeros(len(level))
    for rows, went in plans.moved(level):
        moves[rows] = went.sum(axis=1)
    return level.with_columns(close=pl.Series(close / close.std()), moves=pl.Series(moves))


def worth(part: pl.DataFrame) -> tuple[float, float]:
    setup, close, moves = (part[name].to_numpy() for name in ("setup", "close", "moves"))

    def x(use: np.ndarray) -> np.ndarray:
        counts = np.stack([close[use], moves[use], moves[use] ** 2], axis=1)
        return np.hstack([counts, plans.dummies(setup[use], GROUPS)])

    beta, cov = plans.regress(part["points"].to_numpy().astype(float), x, plans.person(part))
    return float(beta[0]), float(np.sqrt(cov[0, 0]))


def main() -> None:
    found = [pl.read_parquet(FOLDER / f"{name}.parquet") for name in ("table", "own-pawns")]
    when = pl.read_parquet(FOLDER / "played.parquet", columns=["timestamp"])
    table = pl.concat([*found, when], how="horizontal")
    table = table.with_columns(games=pl.len().over("player"), day=pl.col("timestamp").dt.day())
    level = followed(table.filter(pl.col("setup") < GROUPS))
    parts = {"all": level}
    parts |= {f"days {a} to {b}": level.filter(pl.col("day").is_between(a, b)) for a, b in WEEKS}
    parts |= {f"{a} to {b} games": level.filter(pl.col("games").is_between(a, b)) for a, b in GAMES}
    parts |= {name: level.filter(rating=i) for i, name in enumerate(plans.RATINGS)}
    for name, part in parts.items():
        points, error = worth(part)
        print(f"{name:24}{points:6.2f} ± {error:.2f}  {len(part):,} games")


if __name__ == "__main__":
    main()
