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

## Can the recommended repertoires be punished?

**Hardly.** These are the main moves of the [sound repertoires](transpositions.md) that leave you worst off, each with
its best reply by Stockfish (8 seconds a position). The scores are from blitz, in points per
100 games beyond what the ratings predict, and count everyone who played the move, however they went on. "Then" is
after the best reply.

| Move | Stockfish, for you | Best reply | Opponents who find it | Your score overall | Your score then |
|---|---:|---|---:|---:|---:|
| **Black** | | | | | |
| 1.e4 e5 2.d4 **Nc6** | -0.7 | 3.d5 | 64% | -0.2 | +0.6 |
| 1.d4 **c5** | -0.7 | 2.d5 | 35% | +1.2 | +0.5 |
| 1.d4 c5 2.d5 Nf6 3.Nc3 **e6** | -0.7 | 4.e4 | 65% | -1.6 | **-3.6** |
| Benko, 4.cxb5 **a6** | -0.7 | 5.e3 | 16% | +3.3 | +1.4 |
| Scotch, 4.Nxd4 **Qh4** | -0.6 | 5.Nc3 | 43% | +5.6 | +4.2 |
| Schliemann, 3.Bb5 **f5** | -0.6 | 4.Nc3 | 11% | +3.7 | +1.4 |
| **White** | | | | | |
| 1.e4 e5 2.Nf3 Nc6 3.d4 exd4 4.c3 dxc3 5.**Bc4** | -0.2 | 5...cxb2 | 27% | +6.0 | +7.7 |
| 1.e4 e5 2.Nf3 Nc6 3.d4 exd4 4.**c3** | -0.1 | 4...dxc3 | 68% | +4.1 | +5.9 |
| 1.e4 e5 2.**d4** | -0.1 | 2...exd4 | 66% | +1.8 | +1.3 |
| 1.d4 d5 2.c4 e6 3.Nc3 Nf6 4.**Bf4** | -0.1 | 4...c5 | 9% | +2.2 | **-1.7** |
| 1.e4 e6 2.**c4** | -0.1 | 2...d5 | 56% | +1.3 | +2.3 |
| 1.d4 Nf6 2.**Nc3** | 0.0 | 2...d5 | 35% | +1.3 | +0.9 |

- **White risks almost nothing.** The worst of these moves leaves White 0.2 behind.
- **Black is 0.6 to 0.7 behind,** where the starting position is already 0.3 behind. Even the best reply
  usually leaves Black with a good score.
- **3...e6 after 1.d4 c5 2.d5 Nf6 3.Nc3 is the riskiest in practice.** Most opponents find 4.e4, and the usual ways to
  go on then score badly. It was chosen for the best ones, and 3...d6 is about as good.
- **Against stronger opponents, expect the best reply.** Masters do punish 1...c5, 2.Nc3 and 2.d4. See
  [which moves masters punish](masters.md#which-moves-do-masters-punish). The [hybrid](hybrid.md)
  avoids all three.

`masters/risky.csv` has them all.

### A longer look at every position on the page

Stockfish then scored all 2,304 positions of the [page](https://jamesyoul2.github.io/chess_opening_analysis/), for 5
million nodes each, where the moves were chosen with 150,000. The score typically changed by 0.06 pawns, and by more
than 0.3 in 1.7% of them.

- **The sound moves hold up.** Of Black's 1,063, 48 are now past the limit of half a pawn, by at most 0.23 pawns.
  None of White's are.
- **With gambits allowed, some moves are plain blunders** that work only while opponents miss the reply. The worst is
  1.e4 g6 2.d4 Bg7 3.Bh6, 7.4 pawns behind. The page marks any move 1.5 pawns or more behind as "Punishable".

The scores are in `transpositions/stockfish.csv`.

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
