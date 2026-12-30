"""Expected score from Elo difference, color and time control, fitted from data.

A separate smooth curve of Elo difference for each color and time control. Elo differences are
whole numbers, so counts and mean scores per difference give the same least-squares fit as the
games themselves, however many there are.
"""

import numpy as np
import polars as pl
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer

MAX_DIFF = 600  # larger Elo gaps are treated as this large
COMMON_TIME_CONTROLS = ("180+0", "300+0", "180+2", "300+3")

# SQL for the columns that identify a curve and a point on it.
CONTROL = f"CASE WHEN time_control IN {COMMON_TIME_CONTROLS} THEN time_control ELSE 'other' END"
DIFF = f"greatest(least(player_elo::INT - opp_elo::INT, {MAX_DIFF}), -{MAX_DIFF})"
SCORES_BY_DIFF = f"""
    SELECT color, {CONTROL} AS control, {DIFF} AS diff, count(*) AS games, avg(score) AS score
    FROM read_parquet($games) GROUP BY ALL ORDER BY ALL
"""


def fit_expected(scores: pl.DataFrame, points: pl.DataFrame | None = None) -> pl.DataFrame:
    """Fit a table with the columns of SCORES_BY_DIFF, and add `expected` to it.

    With `points`, a table of color, control and diff, `expected` is added to that instead.
    """
    points = scores if points is None else points
    knots = np.linspace(-MAX_DIFF, MAX_DIFF, 9).reshape(-1, 1)
    parts = []
    for (color, control), part in scores.group_by("color", "control", maintain_order=True):
        spline = SplineTransformer(knots=knots, include_bias=False)  # pyright: ignore[reportArgumentType]
        curve = make_pipeline(spline, LinearRegression())
        diff = part["diff"].cast(pl.Float64).to_numpy().reshape(-1, 1)
        weights = part["games"].cast(pl.Float64).to_numpy()
        curve.fit(diff, part["score"].to_numpy(), linearregression__sample_weight=weights)
        at = points.filter(color=color, control=control)
        diff = at["diff"].cast(pl.Float64).to_numpy().reshape(-1, 1)
        parts.append(at.with_columns(expected=curve.predict(diff).clip(0.01, 0.99)))
    return pl.concat(parts)
