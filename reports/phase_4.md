# Phase 4: style axes

## Answer

Playing style can be measured. All four axes pass the 0.6 reliability cutoff for White and for
Black, so the project goes on to Phase 5.

They also describe the player and not only their openings: a player's scores from White games and
from Black games correlate at 0.61 to 0.71.

This says that style is real and stable. It does not say that style changes which openings score
best. That is what Phase 5 tests.

## The axes

| Axis | Share of variance | Reliability, White | Reliability, Black | White with Black | Correlation with Elo, White / Black | Passes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1. Forcing | 25% | 0.86 | 0.82 | 0.66 | -0.49 / -0.53 | yes |
| 2. Pawns before castling | 19% | 0.91 | 0.89 | 0.71 | -0.00 / +0.00 | yes |
| 3. Long, simplified games | 14% | 0.80 | 0.75 | 0.67 | +0.28 / +0.27 | yes |
| 4. Queenside castling, behind in material | 13% | 0.82 | 0.79 | 0.61 | -0.21 / -0.29 | yes |

- **Reliability:** correlation between two random halves of a player's games, scaled up to all
  their games. The cutoff was fixed in commit `94c7028`, before any reliability was measured.
- **White with Black:** correlation between a player's White and Black scores.
- **Correlation with Elo** is before the Elo adjustment. After it, there is none by construction.

## What they measure

Loadings, with 0.4 or more in bold. The names are only descriptions of these numbers.

| Feature | 1 | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: |
| Queens off | **+0.43** | -0.03 | **+0.43** | -0.34 |
| Late castling | +0.21 | **+0.48** | +0.29 | +0.28 |
| Castled queenside | +0.19 | +0.38 | +0.20 | **+0.46** |
| Pawn moves | -0.24 | **+0.60** | -0.06 | -0.30 |
| Pawns to the fifth rank or beyond | +0.21 | **+0.48** | -0.36 | **-0.44** |
| Captures | **+0.54** | -0.15 | -0.03 | -0.31 |
| Checks | **+0.51** | -0.11 | -0.20 | +0.11 |
| Behind in material | +0.28 | +0.08 | -0.22 | **+0.42** |
| Game length | -0.07 | -0.00 | **+0.68** | -0.15 |

1. **Forcing:** many captures and checks, and early queen trades. Weaker players score higher.
2. **Pawns before castling:** many pawn moves, pawns pushed far, and late or queenside castling.
   Unrelated to Elo.
3. **Long, simplified games:** queens off early, then a long game with few far pawn pushes.
4. **Queenside castling, behind in material:** few captures and few far pawn pushes.

## Method

- **Data:** June 2025 only, the history month. Results of games were not used.
- **Games:** those that lasted at least 15 moves. Features cover the first 15 moves, except game
  length.
- **Players:** 318,578 with 30 or more such games with each color.
- **Openings:** each game is compared with the average of games with the same first four plies,
  color and time control. Openings with under 0.05% of games are grouped.
- **Elo:** a smooth curve over Elo is then removed, for each feature and color.
- **Axes:** principal components of the nine features, the same for both colors.

The features are read from the move list without a chess library, which is much faster. On 27,000
real games they match python-chess exactly.

## Single features

| Feature | Reliability, White | Reliability, Black | White with Black | Correlation with Elo, White / Black |
| --- | ---: | ---: | ---: | ---: |
| Queens off | 0.66 | 0.61 | 0.51 | -0.22 / -0.23 |
| Late castling | 0.95 | 0.94 | 0.69 | -0.25 / -0.26 |
| Castled queenside | 0.89 | 0.86 | 0.53 | -0.08 / -0.15 |
| Pawn moves | 0.91 | 0.90 | 0.73 | +0.14 / +0.10 |
| Pawns to the fifth rank or beyond | 0.82 | 0.76 | 0.58 | -0.04 / +0.08 |
| Captures | 0.82 | 0.79 | 0.66 | -0.47 / -0.50 |
| Checks | 0.79 | 0.74 | 0.56 | -0.38 / -0.40 |
| Behind in material | 0.79 | 0.77 | 0.69 | -0.45 / -0.48 |
| Game length | 0.75 | 0.72 | 0.72 | +0.40 / +0.42 |

## How solid is the result?

White / Black in each column.

| Axis | Two random halves, not scaled up | First against second half of June | Players with 30 to 59 games |
| --- | ---: | ---: | ---: |
| 1. Forcing | 0.75 / 0.70 | 0.84 / 0.81 | 0.79 / 0.73 |
| 2. Pawns before castling | 0.83 / 0.80 | 0.89 / 0.88 | 0.85 / 0.83 |
| 3. Long, simplified games | 0.67 / 0.60 | 0.79 / 0.74 | 0.71 / 0.64 |
| 4. Queenside castling, behind in material | 0.70 / 0.65 | 0.81 / 0.77 | 0.74 / 0.69 |

Every version stays above 0.6 except the third axis for Black: 0.59 without scaling up, comparing
the first half of June with the second.

## Limits

- "Material sacrificed" from the plan became "behind in material". Move lists can't tell a
  sacrifice from a blunder, and weaker players score higher on it.
- Four plies don't fix the whole opening. Someone who always plays one system also castles the
  same way each time, which adds to reliability within a color. The correlation between colors is
  the better sign of real style.
- Players with fewer than 30 long games with each color have no score, so style advice could only
  be given to active players.
- Everything comes from one month. Whether style lasts for years wasn't tested.

## Next

Phase 5 asks whether style adds to the Elo-only model on September. Two things to settle first:

- **Power.** The plan asks for a gain of at least 0.5 points from style. Elo-specific advice added
  only 0.07 points in Phase 3. A simulation should show whether an effect of that size could be
  found.
- **Surprise.** Less common moves score better in Phase 2. If that is because opponents know them
  less, their edge should shrink against opponents who have faced them often. This is not in the
  plan, but it can be tested on July and August without touching September.
