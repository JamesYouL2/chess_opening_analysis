# A Stockfish score for humans

**Yes, Stockfish's score can be adjusted for blitz, and the key is the mistakes people really make.** The
adjusted score explains 27% of the real differences between opening positions, and Stockfish alone 14%.
Both were tested on openings and players that the score had not seen.

**Only moves, traps, activity and development hardly help,** if they are just read off the board. People find
most only moves. What matters is which mistakes they make, and the board alone does not show that.

**The biggest gap is for greedy captures.** Stockfish likes accepting many gambits, and people score badly
after it.

## The score

> **Adjusted = Stockfish + 1.1 × mistakes ahead + 0.3 × pawns sacrificed + 0.4 × open files + 0.4 if your queen
> is out**

All in pawns, and all as yours against your opponent's:

- **Mistakes ahead:** how many pawns opponents typically lose by mistakes from here to move 5, less what you
  lose. Counted from how people really go on, and what Stockfish thinks of those moves.
- **Pawns sacrificed:** at the same Stockfish score, the side that is behind in material does better. It has
  activity for it, which is easier to use than an extra pawn.
- **Open files:** files without one's own pawns.
- **Queen out:** early queen moves do better than Stockfish's score says, as they make threats.

A pawn of Stockfish's score is worth 2.4 points per 100 games here. Most of the differences stay
unexplained.

## What helped and what did not

Each part was added to those above it. The rule was set beforehand: it only counts if it improves
predictions for openings that the score has not seen.

| Added | Explained | With only Stockfish |
|---|---:|---:|
| Stockfish | 14.5% | 14.5% |
| Few good moves | 14.6% | 14.6% |
| Traps (moves that look good at a glance, and are bad) | 14.7% | 14.6% |
| Activity (moves of knights, bishops and rooks) | 14.9% | 14.7% |
| Development (pieces out, castled) | 14.8% | 14.1% |
| Queen out | 15.2% | 14.8% |
| Open files | 17.1% | 15.8% |
| Material given up | 20.4% | 17.6% |
| Center pawns, attacks near the king | 21.0% | 15.1% |
| **Mistakes people make ahead** | **28.1%** | **23.7%** |
| *The adjusted score, with only the parts that matter* | *26.9%* | |

Activity and development are real advantages, but Stockfish already counts them.

## Do people find only moves?

Mostly. A good move is within half a pawn of the best.

| Good moves | Found | If a worse one looks better at a glance | Pawns lost on average |
|---:|---:|---:|---:|
| 1 | 67% | 55% | 0.44 |
| 2 | 76% | 59% | 0.32 |
| 3 | 77% | 62% | 0.31 |
| 4 | 81% | 76% | 0.28 |
| 5 | 84% | 78% | 0.24 |
| 6 and more | 94% | 83% | 0.16 |

With one good move, players below 1400 find it 64% of the time, and those from 2200 up 75%. These are common
positions, where many know the answer. In rarer ones it is probably less.

## Gambits

Stockfish says nothing about which gambits work in blitz: the correlation with their results is 0.0. For
the adjusted score it is 0.4. Scores are for the side that offers it.

| Gambit | Stockfish | Adjusted | Real result |
|---|---:|---:|---:|
| **Vienna** (White) | 0.0 | **+1.0** | +5.2 |
| Scotch (White) | -0.4 | +0.8 | +2.6 |
| Smith-Morra (White) | -0.1 | +0.5 | +0.7 |
| King's (White) | -0.1 | +0.4 | +0.9 |
| Danish (White) | -0.4 | +0.2 | +3.4 |
| Blackmar-Diemer (White) | -0.7 | -0.1 | +1.2 |
| Cochrane (White) | -0.7 | -2.3 | -2.0 |
| **Rousseau** (Black) | -1.2 | **0.0** | +4.2 |
| Stafford (Black) | -1.5 | -0.1 | +3.8 |
| Portuguese (Black) | -1.1 | -0.3 | +5.0 |
| Englund with 2...d6 (Black) | -1.4 | -0.4 | +2.5 |
| Benko (Black) | -0.7 | -0.6 | +3.3 |

Black starts at -0.3. The Vienna Gambit, 1.e4 e5 2.Nc3 Nf6 3.f4, is the best by both the adjusted score and the
results. If Black takes the pawn, 3...exf4 4.e5 scores +13.

The score misses the Halloween Gambit, which does well (+2.1) but is rated at -2.4. It also underrates the
Benko.

## Where Stockfish and people differ most

| Move | Stockfish | Adjusted | Real result |
|---|---:|---:|---:|
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 Nd4 **4.Nxe5** | +0.1 | -3.5 | -26.7 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 f5 **4.exf5** | -0.4 | -1.6 | -11.7 |
| 1.d4 d5 2.c4 dxc4 3.e3 **b5** | -0.9 | -3.6 | -12.3 |
| 1.e4 e5 2.d4 exd4 3.c3 dxc3 4.Bc4 **cxb2** | +0.6 | -1.6 | -6.1 |
| 1.e4 e5 2.Nf3 Nf6 3.Nxe5 Nc6 **4.Nxc6** | +1.8 | -0.3 | -4.9 |
| 1.d4 e5 2.dxe5 d6 **3.exd6** | +1.1 | -0.6 | -3.9 |

All of these take or hold on to a pawn or more. So against a gambit in blitz, the best answer is often not
the greedy one.

## How far to trust this

- **It needs games.** Mistakes ahead are counted from how people play a position, so the score cannot rate a
  line that nobody plays. Stockfish alone could not predict those mistakes.
  [Maia](maia.md), a model of how people play, can.
- **It is partly a description.** An opponent's mistake in the opening is part of why a line scores well.
  Results were never used to count mistakes, but both come from the same games.
- **It stops at move 5.** Traps that come later are not seen.
- **Material changes fast.** In the middle of an exchange, the part for pawns sacrificed is off.

## Data

10,738 positions after moves 2 to 5 with at least 4,000 games, from a sixth of the players of January to
September 2025. Stockfish 19 scored every legal move in each. Results are points per 100 blitz games beyond
what the ratings and the color predict.

`playability/scores.csv` has the common positions, from White's side. `weights.csv` has the parts of the
score, `model.csv` the test above, and `finding.csv` how often people find good moves, by rating. They come from
[playability.py](../scripts/playability.py).
