# Which opening moves can be punished?

Stockfish 19 scored every move played in at least 0.2% of games at the seven positions, for 12
seconds on one thread with its six best replies (depth 18 to 23). Cost is in pawns, against the best
move in the same position. The groups were fixed before the scores were seen. Costs vary by
about 0.1 between depths, so moves near a cutoff could go either way.

Results are points per 100 games over the usual move, comparing players with themselves (July and
August 2025). New: fewer than 10 earlier games with the move since June. Specialist: 30 or more.

## The moves on the two lists

| Move | Cost | Group | Best reply | New | Specialist |
|---|---|---|---|---|---|
| 1.c4 | 0.08 | sound | | +1.3 | +1.6 |
| 1.d4 | 0.09 | sound | | +1.2 | +1.3 |
| 1.e4 c6 | 0.07 | sound | | +2.0 | +2.3 |
| 1.e4 c5 2.c3 | 0.16 | sound | | +1.1 | +1.1 |
| 1.d4 d5 2.c4 | 0.11 | sound | | usual | usual |
| 1.d4 Nf6 2.Nc3 | 0.34 | small concession | 2...d5 | +2.0 | +1.4 |
| 1.b4 (specialists only) | 0.45 | small concession | any sensible move | 0.0 | +3.3 |
| 1.e4 e5 2.d4 | 0.53 | small concession | 2...exd4 | +0.6 | +1.7 |
| 1.d4 c5 | 0.56 | small concession | 2.d5 | +2.6 | +2.7 |
| **1.d4 e5** | **1.34** | **punishable** | **2.dxe5** | +1.8 | +3.4 |

## Punishable: gives up 0.6 or more

**Punished in practice, even for specialists** (no better than the usual move):
1.d4 d5 2.f4 and 2.e4; 1.e4 c5 2.Qh5 and 2.Qf3; 1.e4 e5 2.c3 and 2.f3.

**Punished when new, but not for specialists:** 1.g4 (-2.1, then +1.6); 1.e4 e5 2.Qh5 (-1.7, then
+1.1), 2.f4 (-0.5, then +0.9), 2.g3, 2.c4 and 2.Qf3; 1.e4 c5 2.e5; 1.d4 Nf6 2.f3 (-1.2, then
+1.0).

**Punishable, but not punished:** 1.d4 e5 (+1.8 and +3.4), 1.d4 b6 (+0.6 and +1.6), 1.e4 b6 (+0.7
and +1.7).

Too few specialists to say: 1.d4 d5 2.Qd3 and 2.f3, which cost newcomers 3 to 4 points, and
1.d4 Nf6 2.e4 (-1.0). 1.e4 c5 2.b4 and 1.d4 Nf6 2.f4 are about level for newcomers.

## One split by rating, at 1600

The same model below and from 1600, with the split chosen before looking. The lists hold: the
pick is the same in 10 of 14 cases, and using separate picks gains almost nothing.

| | Below 1600 | From 1600 |
|---|---|---|
| Black's edges against 1.e4 | larger: 1...c6 +2.4 new, +3.0 specialist | smaller: +1.6 and +1.7 |
| White, 1.d4 when new | +0.7 | +1.7, now ahead of 1.c4 (+1.5) |
| White, 1.e4 e5 2.d4 when new | +0.2 | +1.2 |
| Best specialist reply to 1.e4 | 1...c6 (+3.0) | 1...d5 (+2.2), 1...c6 (+1.7) |
| Specialist moves after 1.e4 c5 and 1.d4 Nf6 | not clearly better than the usual move | 2.c3 (+1.2) and 2.Nc3 (+1.8) |

1.b4 is the only rare candidate for specialists in both halves.

## Does the cost show up in results?

| Moves | Points per 0.1 pawn given up, new | Specialist |
|---|---|---|
| All | -0.17 (-0.28 to -0.09) | +0.04 (-0.03 to 0.12) |
| Played in 2% of games or more | -0.02 (-0.19 to 0.08) | +0.14 (0.03 to 0.20) |
| Rarer | -0.18 (-0.31 to -0.08) | +0.01 (-0.10 to 0.08) |

Yes for players new to a move, and no for specialists. A move that costs half a pawn more does
about 0.9 points worse for someone new to it. This comes from White's moves; Black's show no such
pattern. People stay with moves that work for them, so the specialist results do not show that
practice removes the cost.

This analysis was not planned beforehand. A game with a strange first move may also be less
serious, which would make rare moves look worse for newcomers.

`repertoire/stockfish.csv` has every move, with the replies that keep at least half of what it
gave up. A single such reply is not always hard to find: often it is just a capture.
