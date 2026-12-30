"""Within-player regression: score residual ~ choice + log(1 + prior games) + player effect."""

from dataclasses import dataclass

import numpy as np


@dataclass
class Design:
    """Regressors for one node and Elo band, sorted by player and demeaned within player."""

    x: np.ndarray
    starts: np.ndarray  # first row of each player
    sizes: np.ndarray

    @classmethod
    def build(
        cls, player: np.ndarray, choice: np.ndarray, prior: np.ndarray, n_choices: int
    ) -> "Design":
        """`player` must be sorted. Choice 0 is the reference that the others compare with."""
        starts = np.flatnonzero(np.r_[True, player[1:] != player[:-1]])
        sizes = np.diff(np.r_[starts, len(player)])
        columns = [(choice == k).astype(float) for k in range(1, n_choices)]
        design = cls(np.empty(0), starts, sizes)
        design.x = design.demean(np.column_stack([*columns, np.log1p(prior)]))
        return design

    def demean(self, values: np.ndarray) -> np.ndarray:
        means = np.add.reduceat(values, self.starts) / self.sizes[:, None]
        return values - np.repeat(means, self.sizes, axis=0)

    def fit(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Coefficients and player-clustered standard errors, for each column of `y`."""
        y = self.demean(y)
        bread = np.linalg.inv(self.x.T @ self.x)
        beta = bread @ (self.x.T @ y)
        residual = y - self.x @ beta
        n, k, players = len(y), self.x.shape[1], len(self.starts)
        # Same small-sample correction as pyfixest and fixest: player effects are nested in
        # the clusters, so only one of them counts as a parameter.
        correction = players / (players - 1) * (n - 1) / (n - k - 1)
        influence = self.x @ bread
        variance = np.stack(
            [
                np.square(np.add.reduceat(influence[:, [j]] * residual, self.starts)).sum(axis=0)
                for j in range(k)
            ]
        )
        return beta, np.sqrt(correction * variance)
