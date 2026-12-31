# Critical moves: where games are won, and whether Stockfish agrees

**Blitz games are mostly decided at moves 11 to 30, not in the opening.** After move 5, 3% of what decides
the result is known; after move 10, 10%; after move 25, half. The biggest single mistake of a game
typically comes at move 20.

**Stockfish agrees with results during games, but only weakly about opening moves.** Losing one to
two pawns costs about 5 points per 100 games, just as its scores predict. Among opening moves the
correlation is 0.36, and a pawn is worth about 1 point.

## Data

19,741 random rated blitz games from July 2025, with 1.37 million positions, each scored by
Stockfish 19 (40,000 nodes). A model of real results turns the score, the rating and both clocks
into an expected result, always learned from other games. "Points" are per 100 games: a win is 1, a
draw half.

For openings: 1,060 moves with a measured edge over the most common move, for players new to them
([first moves](repertoire.md), [moves 2 to 5](lines.md)), scored by Stockfish at 2 million nodes.

## Where games are decided

| After move | Games still going | Result known | Without the clocks |
|---:|---:|---:|---:|
| 5 | 100% | 3% | 3% |
| 10 | 97% | 10% | 9% |
| 15 | 92% | 21% | 19% |
| 20 | 83% | 36% | 33% |
| 25 | 70% | 51% | 47% |
| 30 | 57% | 65% | 60% |
| 40 | 32% | 84% | 79% |

"Known" is the share of the variance of results that is explained. Games that are over count as
known. About 2% is known before the first move, from the ratings.

How much of the result each stage settles:

| Moves | All | Under 1200 | 1200-1599 | 1600-1999 | 2000+ |
|---|---:|---:|---:|---:|---:|
| 1-5 | 2% | 4% | 2% | 2% | 2% |
| 6-10 | 7% | 12% | 8% | 5% | 3% |
| 11-20 | 25% | 30% | 27% | 23% | 19% |
| 21-30 | 28% | 24% | 28% | 29% | 28% |
| 31-40 | 16% | 11% | 14% | 19% | 20% |
| 41 on | 11% | 5% | 9% | 13% | 18% |
| Half of the result known after move | 25 | 22 | 24 | 26 | 28 |

The rest, about 11%, is settled only at the end: by resigning, running out of time or mate from a
position that was not yet certain.

- **Single moves matter most around moves 20 to 30.** A move there changes the expected result by
  about 8 points, against 3.5 at move 5.
- **Big mistakes** (10 points or more at once) are 4% of moves at move 10 and peak at 7% at move 22.
  Under 1200 they are already 9% at move 10.
- **The turning point** is often late. In 41% of the games with a winner, that player was still level
  or behind at some point after move 20. In 18% the winner was never level or behind.
- **The clock matters more as games go on.** Among games still going at move 20, the position
  explains 18% of results, and 22% with the clocks. At move 40 it is 30% and 45%. 24% of the games
  ended on time.

Whether that is blunders or strategy is in [middlegame.md](middlegame.md).

## Does Stockfish match real results?

### During games: yes

Players who lost pawns with one move from a level position (within a pawn), compared with players
who lost less than 0.3. The cost is measured from what was expected before the move.

| Pawns lost | How often | Real cost | Expected from Stockfish |
|---|---:|---:|---:|
| 0.3-0.6 | 16% | 1.4 ± 0.3 | 1.7 |
| 0.6-1 | 9% | 2.5 ± 0.5 | 3.1 |
| 1-2 | 7% | 5.2 ± 0.5 | 5.2 |
| 2-3 | 2% | 6.8 ± 0.9 | 8.0 |
| 3-5 | 2% | 10.3 ± 0.9 | 12.4 |
| 5 or more | 3% | 18.8 ± 0.8 | 25.0 |

- **Every step down costs more**, in the order that Stockfish says.
- **Big blunders cost about a quarter less than expected.** The expectation comes from all positions
  with that score. Right after a blunder the opponent still has to find the reply, which may be why.
- **One to two pawns cost about the same at every level:** 4.6 points under 1200 and 6.1 above 2000,
  within each other's error. By stage it ranges from 3.5 (moves 1-5) to 7.5 (moves 21-30).

### Opening moves: weakly

| Opening moves | Moves | Points per pawn | Correlation | Without noise |
|---|---:|---:|---:|---:|
| All, July and August | 1,060 | 1.1 (0.4 to 1.8) | 0.33 | 0.36 (0.14 to 0.57) |
| All, May | 1,056 | 1.2 (0.6 to 1.8) | 0.34 | 0.38 (0.19 to 0.58) |
| Half a pawn or less apart | 832 | 1.3 (0.6 to 2.0) | 0.18 | 0.20 (0.09 to 0.31) |

"Without noise" is the correlation after allowing for the uncertainty of the measured edges. Noise
is therefore not why it is low: Stockfish explains about 13% of the real differences between
opening moves (0.36 squared).

- **A pawn seems to be worth less there.** In ordinary games a pawn is worth 2.6 ± 0.9 points after
  move 5 and 4.3 ± 0.7 after move 10. That comparison is looser, because players who are ahead may
  also be playing better that day.
- **Of the 51 confirmed picks, Stockfish thinks 31 are worse than the usual move**, though typically
  by less than 0.1 pawns.
- **Real blunders do cost.** After 1.e4 e5 2.Qh5, 2...g6 loses a rook, 7.7 pawns, and 22 points. In
  the Pirc, 1.e4 d6 2.d4 Nf6 3.e5 costs 11 points.
- **Players also do worse with some moves that Stockfish likes.** In the Petroff, 3.Nxe5 scores 1.8
  points less than 3.Nc3, which Stockfish puts 0.3 pawns lower.

## Critical positions in the opening

Where the choice costs most, over all games: how much players would gain if everyone chose the best
move there, times how often the position occurs. The best move is chosen from July and August, and
its gain is measured in May.

| Position | In games | Usual | Best | Average gain | Stockfish's choice |
|---|---:|---|---|---:|---|
| 1.e4 e5 2.Nf3 Nc6 | 9.5% | 3.Bc4 | 3.d4 | 1.6 | 3.Bb5 |
| 1.e4 d5 2.exd5 | 4.4% | 2...Qxd5 | 2...Nf6 | 1.7 | 2...Qxd5 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 | 3.9% | 3...Nf6 | 3...Nd4 | 1.9 | 3...Bc5 |
| 1.d4 d5 2.c4 | 3.8% | 2...e6 | 2...e5 | 1.9 | 2...c6 |
| 1.e4 c5 2.Nf3 | 5.6% | 2...Nc6 | 2...e6 | 0.9 | 2...Nc6 |

Results and Stockfish mostly point to different positions (correlation 0.14 over 250 positions). They
agree on the best move in 30% of them; guessing would give 23%. In
half of the positions Stockfish prefers the most common move; results do in 20%.

These gains are for one position at a time and are small next to the middlegame: a typical position
costs 1 point per game that reaches it, less than one move that loses half a pawn.

## Limits

- **Changes made after the first results.** Two measures from the first run were wrong and were
  replaced. The average points lost per move is near zero by design, so it is now the size of the
  swing. The expected cost of mistakes ignored that those players were already worse off, so both
  costs now count from before the move. The cost by pawns lost, the value of a pawn in ordinary
  games and the wider ranges for openings were added then too. What is known after each move, the
  biggest mistakes, the turning points and the agreement on openings are as planned.
- **Where it ran.** Stockfish's scoring ran on GitHub Actions. The final step was rerun on another
  computer, on the same scores, after those changes.
- **Not causes.** Players who lose pawns may also be tired or short of time. The model knows the
  ratings and clocks, but nothing else.
- **"Known" depends on the model.** A better one would know a little more at every move.
- **Edges of opening moves are for players new to them,** who are often surprising their opponent.

The tables are in [critical/](critical/), from `chess-opening-critical`
([critical.yml](../.github/workflows/critical.yml)).
