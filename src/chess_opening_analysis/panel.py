"""Within-player regression: score residual ~ choice + log(1 + prior games) + player effect.

Everything the regression needs is a sum over each player's games, so games can be processed
in blocks of players and no matrix with one row per game is ever built.
"""

from dataclasses import dataclass
from itertools import pairwise

import numpy as np


@dataclass
class Design:
    """Regressors for one node and Elo band, demeaned within player and summed by player."""

    starts: np.ndarray  # first game of each player, then the number of games
    group_starts: np.ndarray  # first game of each player's run of games with one choice
    first_group: np.ndarray  # first such run of each player, then the number of runs
    group_player: np.ndarray
    group_choice: np.ndarray
    share: np.ndarray  # player x choice: share of the player's games
    prior: np.ndarray  # log(1 + prior games), demeaned within player
    cross: np.ndarray  # player x regressor x regressor: X'X

    @classmethod
    def build(
        cls, player: np.ndarray, choice: np.ndarray, prior: np.ndarray, n_choices: int
    ) -> "Design":
        """Games must be sorted by player, then choice. Choice 0 is the reference."""
        new_player = np.r_[True, player[1:] != player[:-1]]
        new_group = new_player | np.r_[True, choice[1:] != choice[:-1]]
        starts = np.flatnonzero(new_player)
        group_starts = np.flatnonzero(new_group)
        group_player = (np.cumsum(new_player) - 1)[group_starts]
        group_choice = choice[group_starts].astype(np.int64)
        players, games = len(starts), len(player)
        keys = group_player * n_choices + group_choice
        if len(np.unique(player[starts])) < players or (np.diff(keys) <= 0).any():
            raise ValueError("games are not sorted by player and choice")

        sizes = np.diff(np.r_[starts, games])
        counts = np.zeros((players, n_choices))
        counts[group_player, group_choice] = np.diff(np.r_[group_starts, games])
        share = counts / sizes[:, None]
        log_prior = np.log1p(prior)
        log_prior -= np.repeat(np.add.reduceat(log_prior, starts) / sizes, sizes)

        cross = np.zeros((players, n_choices, n_choices))
        cross[:, :-1, :-1] = -share[:, 1:, None] * counts[:, None, 1:]
        diagonal = np.arange(n_choices - 1)
        cross[:, diagonal, diagonal] += counts[:, 1:]
        by_choice = np.zeros((players, n_choices))
        by_choice[group_player, group_choice] = np.add.reduceat(log_prior, group_starts)
        cross[:, :-1, -1] = cross[:, -1, :-1] = by_choice[:, 1:]
        cross[:, -1, -1] = np.add.reduceat(np.square(log_prior), starts)
        return cls(
            starts=np.r_[starts, games],
            group_starts=group_starts,
            first_group=np.r_[np.searchsorted(group_player, np.arange(players)), len(group_starts)],
            group_player=group_player,
            group_choice=group_choice,
            share=share,
            prior=log_prior,
            cross=cross,
        )

    @property
    def players(self) -> int:
        return len(self.cross)

    def blocks(self, games: int) -> list[tuple[int, int]]:
        """Consecutive ranges of players with about `games` games each."""
        targets = np.arange(games, self.starts[-1], games)
        edges = np.unique(np.r_[0, np.searchsorted(self.starts, targets), self.players])
        return [(int(a), int(b)) for a, b in pairwise(edges)]

    def moments(self, y: np.ndarray, first: int = 0, last: int | None = None) -> np.ndarray:
        """X'y of players `first` to `last`, for each column of `y`, which has their games."""
        last = self.players if last is None else last
        row, end = self.starts[first], self.starts[last]
        groups = slice(self.first_group[first], self.first_group[last])
        by_group = np.add.reduceat(y, self.group_starts[groups] - row)
        total = np.add.reduceat(by_group, self.first_group[first:last] - groups.start)
        out = np.empty((last - first, self.cross.shape[1], y.shape[1]))
        out[:, :-1] = -self.share[first:last, 1:, None] * total[:, None]
        player, choice = self.group_player[groups] - first, self.group_choice[groups]
        compared = choice > 0
        out[player[compared], choice[compared] - 1] += by_group[compared]
        prior = self.prior[row:end, None].astype(y.dtype)
        out[:, -1] = np.add.reduceat(prior * y, self.starts[first:last] - row)
        return out

    def solve(self, moments: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Coefficients and player-clustered standard errors, for each outcome."""
        bread = np.linalg.inv(self.cross.sum(axis=0))
        beta = bread @ moments.sum(axis=0)
        influence = bread @ (moments - self.cross @ beta)
        n, k, players = self.starts[-1], self.cross.shape[1], self.players
        # Same small-sample correction as pyfixest and fixest: player effects are nested in
        # the clusters, so only one of them counts as a parameter.
        correction = players / (players - 1) * (n - 1) / (n - k - 1)
        return beta, np.sqrt(correction * np.square(influence).sum(axis=0))

    def fit(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return self.solve(self.moments(y))
