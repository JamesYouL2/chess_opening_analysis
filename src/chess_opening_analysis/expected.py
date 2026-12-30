"""Expected score from Elo difference, color and time control, fitted from data."""

import numpy as np
import polars as pl
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import SplineTransformer

MAX_DIFF = 600  # larger Elo gaps are treated as this large
COMMON_TIME_CONTROLS = ("180+0", "300+0", "180+2", "300+3")


def _groups(games: pl.DataFrame) -> pl.Series:
    control = pl.col("time_control")
    label = pl.when(control.is_in(COMMON_TIME_CONTROLS)).then(control).otherwise(pl.lit("other"))
    return games.select((pl.col("color").cast(pl.String) + " " + label).alias("group"))["group"]


def _diff(games: pl.DataFrame) -> np.ndarray:
    diff = games["player_elo"].cast(pl.Float64) - games["opp_elo"].cast(pl.Float64)
    return diff.clip(-MAX_DIFF, MAX_DIFF).to_numpy().reshape(-1, 1)


class ExpectedScore:
    """A separate smooth curve of Elo difference for each color and time control."""

    def fit(self, games: pl.DataFrame) -> "ExpectedScore":
        diff, groups, score = _diff(games), _groups(games).to_numpy(), games["score"].to_numpy()
        knots = np.linspace(-MAX_DIFF, MAX_DIFF, 9).reshape(-1, 1)
        self.curves: dict[str, Pipeline] = {}
        for group in np.unique(groups):
            rows = groups == group
            spline = SplineTransformer(knots=knots, include_bias=False)  # pyright: ignore[reportArgumentType]
            curve = make_pipeline(spline, LinearRegression())
            self.curves[group] = curve.fit(diff[rows], score[rows])
        return self

    def predict(self, games: pl.DataFrame) -> np.ndarray:
        diff, groups = _diff(games), _groups(games).to_numpy()
        out = np.empty(len(groups))
        for group in np.unique(groups):
            rows = groups == group
            out[rows] = self.curves[group].predict(diff[rows])
        return out.clip(0.01, 0.99)
