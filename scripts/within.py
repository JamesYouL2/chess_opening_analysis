"""Least squares comparing each player with themselves. Used by the one-off checks here."""

import numpy as np

USUAL = {
    "white_move_1": "e4",
    "black_vs_e4": "e5",
    "black_vs_d4": "d5",
    "white_vs_e4_e5": "Nf3",
    "white_vs_e4_c5": "Nf3",
    "white_vs_d4_d5": "c4",
    "white_vs_d4_Nf6": "c4",
}
MOVES = {
    "white_move_1": ["c4", "d4", "Nf3"],
    "black_vs_e4": ["c6", "c5", "e6", "d5"],
    "black_vs_d4": ["c5", "e5", "Nf6"],
    "white_vs_e4_e5": ["d4", "Bc4", "Nc3"],
    "white_vs_e4_c5": ["c3", "d4", "Nc3"],
    "white_vs_d4_d5": ["Nf3", "Bf4"],
    "white_vs_d4_Nf6": ["Nc3", "Bf4", "Nf3"],
}


def within(y: np.ndarray, x: np.ndarray, player: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Slopes and half their 95% intervals, with players' averages removed and errors by player."""
    _, player = np.unique(player, return_inverse=True)
    games = np.bincount(player)
    x = np.array(x, np.float64, order="F")
    for i in range(x.shape[1]):
        x[:, i] -= (np.bincount(player, x[:, i]) / games)[player]
    y = y - (np.bincount(player, y) / games)[player]
    bread = np.linalg.pinv(x.T @ x)
    beta = bread @ (x.T @ y)
    error = y - x @ beta
    scores = np.column_stack([np.bincount(player, column * error) for column in x.T]) @ bread
    return beta, 1.96 * np.sqrt((scores**2).sum(axis=0))
