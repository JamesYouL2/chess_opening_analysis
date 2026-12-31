# Move orders: which repertoire steers into good positions?

**For White, 1.d4 without an early c4 is the simplest answer: 2.Bf4 against 1...d5, and 2.Nc3 against
1...Nf6.** Both orders meet in the same position (the Jobava London), and the Nimzo-Indian, Benoni,
King's Indian and Gruenfeld hardly ever appear. With sound moves to move 5 it scores 3.1 points per
100 games more than expected, against 0.6 for 1.d4 as usually played.

**1.e4 and 1.Nf3 do about as well, within the error; 1.c4 less.** Which first move matters less than
what follows.

**Nothing steers a game to move 10.** Positions repeat until about move 5 to 8.

All results are points per 100 blitz games beyond what the rating gap and color predict. Ranges are
95%.

## How it works

The local sample has every game of 5% of players from June to September 2025, 16.7 million in all. A
position counts as the same whatever the order of the moves. In each position the repertoire picks
the move with the best future, while opponents answer as they really do. It is chosen on half of the
players and scored on the other half. The same steps on random results give about zero, and their
spread gives the ranges.

"Sound" means never more than half a pawn worse than the starting position, by Stockfish 19.

## The best repertoires to move 5

| White starts | Usual play | Sound repertoire | Players new to the lines | Stockfish after it | Best without that rule |
|---|---:|---:|---:|---:|---:|
| 1.d4 | +0.6 | **+3.1 ± 0.7** | +3.0 ± 0.6 | +0.27 | +3.2 ± 0.8 |
| 1.e4 | -0.3 | **+2.8 ± 0.9** | +2.5 ± 0.5 | +0.24 | +4.3 ± 1.0 |
| 1.Nf3 | +0.8 | **+2.7 ± 0.6** | +2.7 ± 0.6 | +0.27 | +2.5 ± 0.7 |
| 1.c4 | +0.8 | **+1.5 ± 0.5** | +1.6 ± 0.7 | +0.28 | +1.4 ± 0.9 |

| Black faces | Sound first move | Usual play | Sound repertoire | Players new to the lines |
|---|---|---:|---:|---:|
| 1.e4 | 1...d5 (2.exd5 Nf6) | +0.3 | **+3.1 ± 0.7** | +2.9 ± 0.9 |
| 1.d4 | 1...c5 (2.d5 Nf6, then ...b5) | -0.6 | **+2.9 ± 0.9** | +2.8 ± 0.6 |
| 1.c4 | 1...g6 | -0.9 | +0.4 ± 1.0 | +0.4 ± 1.1 |
| 1.Nf3 | 1...g6 | -0.6 | +0.8 ± 0.8 | +0.7 ± 1.2 |

- **Sound costs little.** Without that rule 1.e4 gains more, but with gambits that leave White no
  advantage.
- **New players do as well.** Their score uses only the first 10 games after the same three moves of
  each side.
- **Thinking in positions instead of move orders helps a little:** about 0.5 points on average over
  the eight cases, though not clearly in any single one.

### White's main moves with 1.d4

| Black plays | Then | Share of games | Average score after it |
|---|---|---:|---:|
| 1...d5 | 2.Bf4 | 44% | +1.7 |
| ...2...Nf6 or 2...Nc6 | 3.Nc3 | 21% | +1.9, +4.4 |
| ...2...e6 | 3.c3 | 8% | +4.6 |
| ...2...Bf5 | 3.c4 | 6% | +4.4 |
| 1...Nf6 | 2.Nc3, and 3.Bf4 after 2...d5 | 20% | +1.1, +1.9 |
| ...2...d5 3.Bf4 Nc6 | 4.Nb5 | 6% | +12.1 |
| 1...e6 | 2.e3, and 3.Bd3 after 2...d5 | 10% | +1.2, +4.1 |
| 1...e5 | 2.e4 | 6% | +2.0 |
| 1...c5, 1...c6, 1...d6 | 2.e4 | 4% each | -0.2, -0.5, -0.8 |
| 1...g6 | 2.Nc3 | 4% | +0.7 |

There are about 60 moves that at least 1% of games need. [lines.csv](transpositions/lines.csv) has
them for every start.

## Where 1.d4, 1.c4 and 1.Nf3 lead

White's first two moves, and the kind of opening on the board after move 5, whatever the order:

| White's moves | Score | Queen's Gambit or Slav | King's Indian | Nimzo or Bogo | Benoni or Benko | English | No c4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.d4 2.c4 | +0.7 ± 0.1 | 56% | 14% | 5% | 4% | | |
| 1.d4 2.Nf3 | +0.9 ± 0.2 | 13% | 3% | 1% | 1% | | 74% |
| 1.d4 2.Bf4 | +1.0 ± 0.2 | 6% | 1% | 0% | 0% | | 88% |
| 1.c4 2.Nc3 | +0.7 ± 0.3 | 11% | 8% | 1% | 0% | 68% | |
| 1.c4 2.g3 | +1.6 ± 0.4 | 5% | 3% | 0% | 0% | 89% | |
| 1.Nf3 2.d4 | +0.8 ± 0.3 | 18% | 5% | 1% | 1% | | 60% |
| 1.Nf3 2.c4 | +1.1 ± 0.5 | 16% | 10% | 1% | 0% | 62% | |

| After move 5 | White's score |
|---|---:|
| Queen's Gambit Accepted | +2.6 ± 0.4 |
| Slav, Queen's Gambit Declined | +1.5 ± 0.2 |
| English without d4 | +1.3 ± 0.2 |
| Queen's pawn without c4 | +0.9 ± 0.1 |
| Modern Benoni or similar | +0.7 ± 0.7 |
| Old Benoni | +0.1 ± 1.7 |
| Gruenfeld | +0.0 ± 0.5 |
| King's Indian | -0.6 ± 0.3 |
| Nimzo or Bogo | -0.9 ± 0.5 |
| Benko | -2.9 ± 1.0 |

- **The move order does what it is meant to.** Starting with 1.c4 or 1.Nf3 cuts the Nimzo from 5% to
  1% and nearly ends the Benoni.
- **But it is worth little.** These openings are rare, so avoiding them changes the average by a few
  tenths of a point.

## Avoiding the Nimzo and the Benoni

| Position | Move | White's score | Stockfish |
|---|---|---:|---:|
| 1.d4 Nf6 2.c4 e6 | 3.Nc3 (allows the Nimzo) | 0.0 ± 0.5 | +0.14 |
| | 3.Nf3 | +0.9 ± 0.8 | +0.21 |
| | 3.g3 | +2.2 ± 2.0 | +0.19 |
| | 3.a3 | +2.7 ± 1.7 | 0.00 |
| 1.d4 Nf6 2.c4 c5 | 3.d5 (Benoni or Benko) | **-2.9 ± 0.8** | **+0.70** |
| | 3.Nf3 | -0.1 ± 2.0 | +0.16 |
| | 3.e3 | -0.8 ± 2.5 | +0.20 |
| 1.d4 c5 | 2.d5 | -0.4 ± 0.6 | +0.70 |
| | 2.c3 | +1.9 ± 1.1 | +0.06 |
| 1.d4 c5 2.d5 e5 (old Benoni) | 3.e4 | -0.7 ± 3.4 | +1.37 |
| | 3.c4 | -3.3 ± 2.5 | +0.94 |
| 1.d4 Nf6 2.c4 c5 3.d5 e6 (modern) | 4.Nc3 | -1.0 ± 1.5 | +0.69 |

- **The Benoni is where Stockfish and results differ most.** White is clearly better on the board
  and scores worse than expected. Not playing d5 looks better in practice.
- **Old or modern makes no clear difference** in results, though Stockfish finds the old one much
  worse for Black.
- **Against 2...e6, sidestepping the Nimzo pays.** 3.Nf3, 3.g3 and 3.a3 all scored more than 3.Nc3.
  The gap is clearest for 3.a3.

## How far a repertoire reaches

Share of 400,000 random games that share their position with others among them, orders merged:

| After move | At least one other | 10 or more games | 100 or more |
|---:|---:|---:|---:|
| 5 | 65% | 35% | 10% |
| 8 | 15% | 2% | 0% |
| 10 | 3% | 0% | 0% |

So at move 10 a repertoire can only aim for a type of position, not a position.

## Limits

- **Not proof of cause.** The same position scores differently depending on the order that led to it,
  by about 0.9 points (one standard deviation), against 2.2 between positions. So about a fifth of
  the differences come from who plays what, and gains may be that much smaller.
- **Small next to blunders.** Going from usual play to one of these repertoires gains about 2 to
  3.5 points per 100 games in most cases. That is worth avoiding one average blunder every 6 to 11
  games.
- **"New" players** may have known a line before June 2025.
- **Rare orders are left out:** a move order needs 50 games in the sample to be followed. 27% of games
  are still followed after move 5.
- **Changed along the way.** The first error estimates were too small, as random results showed, and
  were replaced before looking at real ones. Sound repertoires, new players and the last table were
  added after the first results.
- **Many comparisons.** The tables of openings and sidesteps were not tested on a second half.

The tables are in [transpositions/](transpositions/), from
[scripts/transpositions.py](../scripts/transpositions.py).
