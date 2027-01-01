# Does Maia add anything to Stockfish?

**Yes, a lot.** Maia is a neural network that predicts how people of a given rating play and how their games
end. Stockfish and Maia together explain 66% of the real differences between opening positions in blitz, and
Stockfish alone 35%. Moves chosen with both also score more in new games.

**But real results are better than both.** Where a position has a few hundred games or more, its own results say
more than Maia does, and Maia then adds almost nothing. So the published repertoires, which were chosen from
results, stay as they are. Maia is for lines with too few games.

## What each one explains

Tested on 2026, for openings and players that the predictions had not seen. "Worth" is how many real games of
a position would say as much about it.

| Predicted from | All positions | 4,000 games and more | 1,000 to 3,999 | 200 to 999 | Worth |
|---|---:|---:|---:|---:|---:|
| Stockfish | 35% | 4% | 27% | 43% | 80 games |
| Stockfish, people's real mistakes ahead | 40% | 19% | 35% | 45% | 100 |
| The [adjusted score](playability.md) | 41% | 22% | 37% | 46% | 100 |
| Stockfish, Maia's mistakes ahead | 46% | 29% | 41% | 51% | 120 |
| Stockfish, Maia's predicted score | 63% | 58% | 59% | 65% | 240 |
| **Stockfish, both from Maia** | **66%** | **63%** | **63%** | **67%** | **280** |
| *Stockfish, real results of 2025* | *88%* | *96%* | *92%* | *85%* | |
| *The same, and Maia's score* | *89%* | *96%* | *92%* | *87%* | |

- **Maia's predicted score** is how it thinks the game will end for two players of the same rating. It is the most
  useful part by far.
- **Maia's mistakes ahead** are the pawns that each side would lose up to move 5, if people played as Maia
  expects and Stockfish judged the moves. They work better than counting people's real mistakes, and need no games.
- **In the most common positions Stockfish says almost nothing** about blitz results. People have mostly
  dropped the moves that it rejects.

## Does it choose better moves?

At 11,548 positions with at least two moves to choose from, each method chose one. This is what the moves scored
in 2026, in points per 100 games above usual play there.

| Chosen with | Gain |
|---|---:|
| Stockfish | +0.60 |
| The adjusted score | +0.73 |
| Stockfish, Maia's predicted score | +0.80 |
| **Stockfish, both from Maia** | **+0.89** |
| *Stockfish, real results of 2025* | *+1.27* |
| *The same, and Maia's score* | *+1.29* |

Maia's score adds 0.19 ± 0.03 to Stockfish's choices, for one move. In the 753 positions with under 1,000 games it
shows no gain (-0.16 ± 0.10), so it is not proven to choose better there, although it predicts results better.

**Its promises hold.** Where the model expected a rarely played move to gain 2 to 4 points over the usual one, the
average gain was 3.0, and 81% of those moves did better. Where it expected less than 1 point, it was hardly better than
chance.

| Gain expected | Real gain, rarely played moves | Real gain, other moves |
|---|---:|---:|
| Below 1 | +0.2 ± 0.1 | +0.3 ± 0.1 |
| 1 to 2 | +1.0 ± 0.2 | +1.1 ± 0.1 |
| 2 to 4 | +3.0 ± 0.3 | +2.3 ± 0.2 |
| 4 and more | +7.3 ± 0.8 | +6.4 ± 0.3 |

Rarely played means in under a tenth of the games there.

## Examples

Moves that the model chose with Maia's predicted score, compared with the most common move there. In all of these
Stockfish preferred the usual move.

| Position | Usual | With Maia | Played | Stockfish | Gain expected | Real gain |
|---|---|---|---:|---:|---:|---:|
| 1.e4 e5 2.Bc4 Bc5 | 3.Nf3 | 3.Qh5 | 12% | -0.1 | +8.2 | +5.8 |
| 1.e4 e5 2.Nf3 Nf6 3.Nxe5 Nc6 (Stafford) | 4.Nxc6 | 4.d4 | 6% | +1.1 | +4.0 | +8.0 |
| 1.e4 e5 2.Nf3 Nc6 3.Bb5 | 3...a6 | 3...f5 (Schliemann) | 3% | -0.4 | +3.9 | +4.7 |
| 1.e4 c6 2.d4 d5 3.f3 | 3...dxe4 | 3...Qb6 | 5% | -0.2 | +3.7 | +7.8 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.b4 (Evans) | 4...Bxb4 | 4...Bb6 | 16% | -0.4 | +3.5 | +8.3 |
| 1.e4 e6 2.d4 d5 3.Nc3 Bb4 | 4.e5 | 4.Qg4 | 2% | 0.0 | +3.3 | +3.0 |
| 1.d4 d5 2.Nc3 Nf6 3.Bf4 Bf5 | 4.e3 | 4.Nb5 | 19% | 0.0 | +7.0 | **-0.8** |

Stockfish's score is in pawns for the side that moves. The Schliemann is already in the published repertoire, which
was chosen from results.

## Gambits

For the side that offers it. Maia's score is in points per 100 games, for everyone together.

| Gambit | Stockfish | Maia | Real result, 2026 |
|---|---:|---:|---:|
| Vienna (White) | 0.0 | +4.6 | +5.3 |
| Danish (White) | -0.4 | +5.3 | +3.5 |
| Scotch (White) | -0.4 | +3.1 | +2.8 |
| Blackmar-Diemer (White) | -0.6 | +2.2 | +3.7 |
| Smith-Morra (White) | -0.1 | +0.7 | +0.6 |
| King's (White) | -0.1 | +0.3 | +1.0 |
| Halloween (White) | -2.5 | **-3.2** | +3.5 |
| Portuguese (Black) | -1.1 | +4.7 | +4.5 |
| Rousseau (Black) | -1.2 | +2.9 | +4.2 |
| Stafford (Black) | -1.5 | +6.3 | +3.8 |
| Benko (Black) | -0.7 | +4.8 | +3.7 |
| Englund with 2...d6 (Black) | -1.4 | +4.0 | +2.2 |

Maia gets all of them about right but the Halloween Gambit, which the adjusted score also missed. It sees that the
Benko is good, which the adjusted score did not.

## Does your rating matter?

Results of players of each level, explained by Stockfish and by Maia's score as well:

| Rating | Stockfish | With Maia, all ratings | With Maia, this rating |
|---|---:|---:|---:|
| Below 1400 | 28% | 69% | 68% |
| 1400 to 1799 | 9% | 58% | 58% |
| 1800 to 2199 | 0% | 31% | **43%** |
| 2200 and up | 1% | 5% | **32%** |

Strong players should ask Maia for their own rating. Below 1800 it makes no difference. Results at 2200 and up are
from 1,555 positions, so that row is less sure.

Maia knows what people play: its first move is the most played one in 91% to 93% of these positions, and
Stockfish's in 44% to 54%. It expects people to lose more pawns than they do, by half as much again below 1400.

## How far to trust this

- **Maia may partly remember these openings.** It learned from blitz games from January 2023 to July 2025, including
  how they ended, and every position here was played then. The results tested are from later, but how good Maia is in
  a position that it never saw is not known. It does not get worse in the rarer positions here.
- **"Rare" still means 200 games in 37 million.** True novelties could not be tested.
- **It misses single traps and refutations.** It is too kind to White after 1.e4 d6 2.d4 Nf6 3.e5 (-10 in reality, and
  about 0 by Maia), for example.
- **Most of these gains are small,** as with everything about openings.

## What to use it for

1. Lines with under about 300 games, where there are no results to go by. Take its advice only when it promises
   2 points or more, and check the move with Stockfish.
2. Players rated 1800 and up, for whom there are fewer games, with Maia set to their rating. But where other players'
   results are known, those are the better guide, and Maia adds nothing to them at [2200 and up](strong.md).
3. Not for changing the published repertoires.

## Data

49,640 positions after moves 2 to 5 that had at least 200 games in a quarter of February, May, August and November 2026.
People's real mistakes and the results of 2025 are from a sixth of the players of January to September. Stockfish 19 scored
every legal move. Maia is [Maia-3](https://arxiv.org/abs/2605.19091) with 23 million parameters, asked about players
rated 1200, 1600, 2000 and 2300. Its [code](https://github.com/CSSLab/maia3) (AGPL-3.0) is used as a package, and none of it is
copied here.

The rule was set before any result: Maia counts if it explains more than Stockfish alone, and if moves chosen with it score
more, both by more than two standard errors. Both hold. A first run only had positions with 1,000 games and more; the limit was
then lowered to 200 to test rarer ones, and the answer was the same in both.

In `maia/`: `model.csv` and `added.csv` have what is explained, `choice.csv`, `choice-added.csv` and
`calibration.csv` the moves chosen, `moves.csv` each of them, `people.csv` and `levels.csv` the ratings, `weights.csv` the
models, and `scores.csv` common positions from White's side. They come from [maia.py](../scripts/maia.py) and
[maia_moves.py](../scripts/maia_moves.py), run by [the workflow](../.github/workflows/maia.yml) in about 15 minutes.
