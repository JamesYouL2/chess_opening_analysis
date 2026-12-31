# Do openings only look good because of when people play them?

**No.** The gains stay the same after allowing for losing streaks. A hidden bias of up to about half
a point is still possible, so the page now treats smaller differences as none.

This was a quick check after the main results, not a planned test. It uses every game of 5% of
players from June to August 2025.

## The worry

If people try another opening after a few losses, their rating is too low at that moment. They would
then beat expectations with any move, and every less common move would look good.

Part of this is true: a player 100 points below their average over the last 100 games scores about 7
points per 100 games more than expected.

## The checks

Averages over 21 moves at seven positions, in points per 100 games over the usual move:

| | New to the move | 30 or more games |
|---|---:|---:|
| Gain as measured before | +1.1 | +1.5 |
| Allowing for recent results and rating | +1.1 | +1.6 |
| Against the usual move by players who know it well | +1.1 | +1.5 |
| **Placebo:** the next game, with the other color | +0.2 ± 0.3 | -0.1 ± 0.2 |

The move cannot affect the player's next game with the other color. If the time or the mood made the
move look good, that game would look good too. It hardly does.

Against 1.e4, comparing with players who know 1...e5 well lowers the gains by about 0.3: 1...c6 goes
from +2.0 to +1.7 when new, and from +2.3 to +2.0 with 30 or more games.

## Limits

- The placebo leaves room for a bias of about 0.5 points for new players.
- It cannot see a reason that affects only the game itself, such as choosing an opening for a
  particular opponent.
- Single moves have ranges of 0.5 to 3 points here, wider than in the full data.

[form.csv](form.csv) has every move. To repeat it: `uv run python scripts/form.py`, with the local
sample from `uv run chess-opening-analysis --files all`.
