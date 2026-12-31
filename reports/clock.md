# Do the better openings work by saving time?

**Partly, by the look of it.** Players are usually 2 to 4 seconds further ahead on the clock after
move 10 when they choose a less common move. That could explain roughly a quarter of the gains.

This was a quick look, not a planned test. It uses about 640,000 rated blitz games from one file of
July 2025, as only the raw files have clock times. Players are compared with themselves.

| Move | Seconds further ahead after move 10 | What that lead is worth | Gain when new |
|---|---:|---:|---:|
| 1.d4 | 2.3 ± 0.6 | 0.4 | 1.2 |
| 1.c4 | 2.6 ± 1.3 | 0.4 | 1.3 |
| 1...c6 against 1.e4 | 2.7 ± 1.3 | 0.4 | 2.0 |
| 1...c5 against 1.e4 | 1.9 ± 0.9 | 0.3 | 1.9 |
| 1...e6 against 1.e4 | 3.7 ± 1.0 | 0.6 | 1.7 |
| 1...d5 against 1.e4 | 3.2 ± 0.9 | 0.5 | 0.9 |
| 1...e5 against 1.d4 | 2.6 ± 1.7 | 0.4 | 1.8 |
| 2.d4 after 1.e4 e5 | 3.4 ± 1.5 | 0.5 | 0.6 |

The last two columns are points per 100 games. Gains are from the [lists](repertoire.md).

This fits the [surprise test](surprise.md), which put surprise at about a fifth of the gains. The two
probably overlap: opponents who do not know a move think longer.

## Limits

- **The value of time is likely too high.** Ten seconds more goes with 1.6 points per 100 games, but
  players are also ahead on the clock because they are winning. So a quarter is closer to the most
  that time explains than to the least.
- For White's second moves the numbers are too uncertain to say much.
- One file covers part of a month.

[clock.csv](clock.csv) has every move. To repeat it: `scripts/clock.py`.
