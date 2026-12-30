# Do less common moves score well because they surprise?

Partly. If opponents knew these moves as well as they know the usual one, about a fifth of the
average edge would go: 1.28 points would become 0.99. The rest is not surprise, as measured here.
Stronger players choosing different openings does not explain it either.

An edge is how many points per 100 games a move scores above the usual move, comparing players
with themselves. Everything uses July and August 2025, with June as history. September was not
read. These are observational estimates, not proof of what a change of opening would do.

## Surprise

The test counts how often each opponent had already faced a move, and asks how the edge changes
with that. "Known" is the edge if they had faced it as often as the usual move.

| Elo | Edge now | Edge if known | Surprise (95% interval) |
|---|---|---|---|
| under 800 | 2.17 | 1.59 | 0.58 (0.01 to 1.15) |
| 800-999 | 1.36 | 1.25 | 0.11 (-0.24 to 0.46) |
| 1000-1199 | 1.30 | 0.89 | 0.41 (0.13 to 0.69) |
| 1200-1399 | 1.32 | 1.12 | 0.20 (-0.03 to 0.43) |
| 1400-1599 | 1.54 | 1.22 | 0.32 (0.12 to 0.52) |
| 1600-1799 | 1.39 | 1.06 | 0.33 (0.15 to 0.51) |
| 1800-1999 | 1.24 | 0.89 | 0.35 (0.19 to 0.51) |
| 2000-2199 | 0.92 | 0.80 | 0.12 (-0.07 to 0.31) |
| 2200+ | 0.47 | 0.32 | 0.15 (-0.09 to 0.39) |
| **All** | **1.28** | **0.99** | **0.28 (0.20 to 0.36)** |

This meets the rule set beforehand (above zero, with an interval that excludes zero).

**It is the second test, and the first said the opposite.** The first found that edges were larger
against opponents who knew the move (surprise of -0.40), so by its rule there was no surprise
effect. That test cannot tell knowing a move from being the kind of opponent who has met it often.
The second subtracts what the same experience does in games where the usual move was played, when
knowing the other move cannot help. That placebo effect is -0.61 points per unit of log
experience, about twice the effect of interest (-0.27), so the first test was misleading. The
second was designed after seeing the first, with its rule set before its own results.

Opponents' games before June are unknown. Some who look new to a move are not, which probably
makes surprise look smaller than it is.

## Strength

- **Stronger players choosing different openings: no.** Between players, relative to their rating,
  the edge is 0.80 points. Within players it is 1.21. Better players choosing these moves would
  make it the other way round.
- **The edge fades with rating, and surprise is not why.** With experience held equal it still
  falls, from 1.22 at 1400-1599 to 0.32 at 2200+.
- **The fade is in Black's replies.** For the same moves in every band, Black's edge against 1.e4
  goes from 2.5 at 1400-1599 to 0.0 at 2200+. White's second moves mostly keep theirs.

## Stockfish and rarity (exploratory)

Stockfish 19 scored each position for 12 seconds on one thread (depth 23 to 33). The rules for
these checks were not set beforehand.

- **For moves played in 2% of games or more, Stockfish's score is worth nothing measurable:** -0.03 points for 0.1 pawns (95% interval -0.13
  to 0.17), and no clear effect in any band. This covers only moves people play, mostly within half
  a pawn of the usual move. With rarer moves included, the score does matter for players new to a
  move, by about 0.17 points for 0.1 pawns: see [punishable.md](punishable.md).
- **With rarity it explains about 2%** of the differences between moves in the same position.
- **One list for all ratings gets 1.57 points on average**, against 1.63 for picks by rating.
  Always playing Stockfish's top choice gets 0.31, and the rarest move 0.72.

## Files

`surprise/pooled.csv` and `choices.csv` are the second test, `surprise/first_test/` the first, and
`stockfish.csv` the engine scores in centipawns for the side that moved.
