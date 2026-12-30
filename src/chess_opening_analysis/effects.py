"""Choice effects in one node and Elo band, from sums over each player's games.

Three estimates of how much better a choice scores than the reference, from least to most
careful: the raw difference in score; the same after allowing for Elo, color, time control and
practice; and that again within players, so that each is compared only with themselves.
"""

from dataclasses import dataclass

import numpy as np


@dataclass
class Sums:
    """Sums over games: player x choice where noted, otherwise one per player."""

    games: np.ndarray  # player x choice
    prior: np.ndarray  # player x choice: log(1 + prior games)
    prior_squared: np.ndarray
    score: np.ndarray  # player x choice
    residual: np.ndarray  # player x choice: score minus expected score
    residual_prior: np.ndarray  # residual times log(1 + prior games)


@dataclass
class Estimate:
    beta: np.ndarray  # effect of choices 1, 2, ... against choice 0
    influence: np.ndarray  # player x choice: each player's part of the error in beta
    practice: float = 0.0  # slope on log(1 + prior games), from `within` only

    @property
    def cov(self) -> np.ndarray:
        """Player-clustered covariance."""
        return self.influence.T @ self.influence

    @property
    def se(self) -> np.ndarray:
        return np.sqrt(np.square(self.influence).sum(axis=0))


def _solve(cross: np.ndarray, moments: np.ndarray, games: float, parameters: int) -> Estimate:
    """Least squares from each player's X'X and X'y."""
    bread = np.linalg.inv(cross.sum(axis=0))
    beta = bread @ moments.sum(axis=0)
    influence = (moments - cross @ beta) @ bread
    players = len(cross)
    correction = players / (players - 1) * (games - 1) / (games - parameters)
    return Estimate(beta, influence * np.sqrt(correction))


def _choices_only(estimate: Estimate, columns: slice) -> Estimate:
    return Estimate(estimate.beta[columns], estimate.influence[:, columns])


def raw(sums: Sums) -> Estimate:
    """score ~ choice"""
    players, choices = sums.games.shape
    cross = np.zeros((players, choices, choices))
    diagonal = np.arange(choices)
    cross[:, diagonal, diagonal] = sums.games
    cross[:, 0, 0] = sums.games.sum(axis=1)
    cross[:, 0, 1:] = cross[:, 1:, 0] = sums.games[:, 1:]
    moments = sums.score.copy()
    moments[:, 0] = sums.score.sum(axis=1)
    estimate = _solve(cross, moments, sums.games.sum(), choices)
    return _choices_only(estimate, slice(1, None))


def adjusted(sums: Sums) -> Estimate:
    """score - expected ~ choice + log(1 + prior games)"""
    players, choices = sums.games.shape
    k = choices + 1
    cross = np.zeros((players, k, k))
    diagonal = np.arange(choices)
    cross[:, diagonal, diagonal] = sums.games
    cross[:, 0, 0] = sums.games.sum(axis=1)
    cross[:, 0, 1:choices] = cross[:, 1:choices, 0] = sums.games[:, 1:]
    cross[:, -1, :choices] = cross[:, :choices, -1] = sums.prior
    cross[:, 0, -1] = cross[:, -1, 0] = sums.prior.sum(axis=1)
    cross[:, -1, -1] = sums.prior_squared
    moments = np.column_stack([sums.residual, sums.residual_prior])
    moments[:, 0] = sums.residual.sum(axis=1)
    return _choices_only(_solve(cross, moments, sums.games.sum(), k), slice(1, choices))


def within(sums: Sums, practice: bool = True) -> Estimate:
    """score - expected ~ choice + log(1 + prior games) + player effect

    `practice=False` leaves out prior games, to show how much they matter.

    Uses only players who made 2+ choices. The others get no influence, but keep their rows,
    so that estimates from the same players can be compared.
    """
    used = (sums.games > 0).sum(axis=1) > 1
    count, prior, residual = sums.games[used, 1:], sums.prior[used, 1:], sums.residual[used, 1:]
    games = sums.games[used].sum(axis=1)
    all_prior, all_residual = sums.prior[used].sum(axis=1), sums.residual[used].sum(axis=1)
    k = count.shape[1] + 1

    # Subtracting each player's mean from every column turns sums of products into these.
    share = count / games[:, None]
    cross = np.zeros((len(games), k, k))
    cross[:, :-1, :-1] = -share[:, :, None] * count[:, None]
    diagonal = np.arange(k - 1)
    cross[:, diagonal, diagonal] += count
    cross[:, :-1, -1] = cross[:, -1, :-1] = prior - share * all_prior[:, None]
    cross[:, -1, -1] = sums.prior_squared[used] - all_prior**2 / games
    moments = np.column_stack(
        [
            residual - share * all_residual[:, None],
            sums.residual_prior[used] - all_prior * all_residual / games,
        ]
    )
    if not practice:
        cross, moments = cross[:, :-1, :-1], moments[:, :-1]
    # As in pyfixest, player effects are nested in the clusters and count as one parameter.
    fit = _solve(cross, moments, games.sum(), cross.shape[1] + 1)
    estimate = _choices_only(fit, slice(0, k - 1))
    influence = np.zeros((len(used), k - 1))
    influence[used] = estimate.influence
    return Estimate(estimate.beta, influence, float(fit.beta[-1]) if practice else 0.0)


@dataclass
class Shrunk:
    beta: np.ndarray
    cov: np.ndarray
    overall: np.ndarray  # each choice's effect across all bands
    overall_se: np.ndarray
    choice_sd: float  # spread between choices of their overall effects
    band_sd: float  # spread between bands of one choice's effect


# Candidate spreads, in score units. Every spread is equally likely before seeing the data, so
# on this uneven grid each weighs as much as the gap it stands for.
SPREADS = np.geomspace(1e-4, 0.2, 24)


def shrink(
    beta: np.ndarray,
    cov: np.ndarray,
    band: np.ndarray,
    choice: np.ndarray,
    band_spreads: np.ndarray = SPREADS,
) -> Shrunk:
    """Empirical Bayes for one node: every band's effects against the same reference.

    A choice's value in a band is its overall value plus a deviation for the band, both normal.
    Noisy estimates move towards the choice's overall effect, and that moves towards no
    difference between choices. The reference is a choice like any other, so its own value adds
    the same covariance to every effect against it.

    The two spreads are averaged over, weighted by how well they fit the data. Using only the
    best-fitting ones would give intervals that are too narrow. With `band_spreads` of only 0,
    every band gets the same effect, shrunk in the same way.
    """
    band_weight = band_spreads if band_spreads.any() else np.ones(1)
    same_choice = 1.0 + (choice[:, None] == choice)
    same_band = (band[:, None] == band) * same_choice
    to_overall = 1.0 + (np.unique(choice)[:, None] == choice)

    log_weights, spreads, means, covs, overalls, overall_vars = [], [], [], [], [], []
    for choice_sd in SPREADS:
        # All band spreads at once: arrays are spread x effect x effect.
        prior = choice_sd**2 * same_choice + band_spreads[:, None, None] ** 2 * same_band
        inverse = np.linalg.inv(cov + prior)
        fit = np.linalg.slogdet(cov + prior)[1] + (inverse @ beta) @ beta
        log_weights.append(np.log(choice_sd * band_weight) - 0.5 * fit)
        spreads.append(np.column_stack([np.full_like(band_spreads, choice_sd), band_spreads]))
        gain = prior @ inverse
        means.append(gain @ beta)
        covs.append(prior - gain @ prior)
        link = choice_sd**2 * to_overall
        overalls.append(link @ inverse @ beta)
        overall_vars.append(2 * choice_sd**2 - ((link @ inverse) * link).sum(axis=-1))

    log_weight = np.concatenate(log_weights)
    weight = np.exp(log_weight - log_weight.max())
    weight /= weight.sum()
    mean, overall = np.concatenate(means), np.concatenate(overalls)
    posterior, overall_mean = weight @ mean, weight @ overall
    spread_of_means = (mean - posterior).T @ (weight[:, None] * (mean - posterior))
    choice_sd, band_sd = weight @ np.concatenate(spreads)
    return Shrunk(
        beta=posterior,
        cov=np.tensordot(weight, np.concatenate(covs), axes=1) + spread_of_means,
        overall=overall_mean,
        overall_se=np.sqrt(
            weight @ (np.concatenate(overall_vars) + np.square(overall - overall_mean))
        ),
        choice_sd=float(choice_sd),
        band_sd=float(band_sd),
    )
