# How much of a blitz game is decided in the opening?

**Very little.** After move 5, the position says almost nothing about who will win. Most of the
result is still open even after move 12.

This was a quick look, not a planned test. Stockfish scored 6,000 random rated blitz games from June
2025 at five points.

| After move | Share of the result explained by rating | With the position too | One side is a pawn or more ahead | That side then scores |
|---:|---:|---:|---:|---:|
| 5 | 2.9% | 3.1% | 20% of games | 56% |
| 8 | 2.8% | 4.8% | 37% | 61% |
| 12 | 3.0% | 8.6% | 53% | 65% |
| 20 | 2.8% | 17.9% | 76% | 70% |
| 30 | 2.4% | 26.4% | 82% | 75% |

- **A good opening is a small head start.** Being a pawn or more ahead after move 12 is common, and the
  other side still scores 35%.
- **Big mistakes come later.** The typical gap between the sides grows from a third of a pawn after
  move 5 to almost four pawns after move 20.
- **It holds at every level.** Players under 1200 leave the opening with bigger gaps (3.5 pawns is
  typical after move 12, against 0.7 from 2000 up), but at both levels the position after move 12
  explains only 5 to 7 points more of the result than rating does.

So for most players, fewer blunders in the middlegame should be worth far more than any opening
choice. This does not measure that directly.

## Limits

- Ratings explain little here because opponents are matched by rating.
- Later rows only have games that lasted that long, so rows are not quite comparable.
- Players with many games count for more, as in all of these reports.
- A position can suit a player in ways that Stockfish does not see, such as knowing the plans.

[decided.csv](decided.csv) has the numbers by rating. To repeat it: `scripts/decided.py`.
