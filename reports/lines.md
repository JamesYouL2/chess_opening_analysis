# Are some moves better at moves 2 to 5?

**Yes, some moves are clearly better, and the results repeat. But each matters in few games.** At 71 of 250 common
positions, one move beat the usual one by a clear margin in July and August. In May, 70 of those 71
were ahead again, and 51 passed the stricter test set beforehand.

A single pick is worth more than a first move, about 2.5 points per 100 games. But each position
comes up in few games. All 51 confirmed picks together would add about 0.7 points per 100 games
with each color, going by July and August, where 1.d4 or 1.c4 instead of 1.e4 adds about 1.2.

## What was tested

- **Positions:** every order of moves reached in at least 0.25% of games with that color, at moves 2
  to 5. They were chosen by popularity alone, before looking at results.
- **Moves:** those played in at least 3% of games there, against the most common one. Players are
  compared with themselves, and only games where the move was still new to them count.
- **A pick** beats the usual move by more than half a point with 95% probability in July and August.
- **Confirmed** means that May alone puts it above the usual move, at 95%.

Differences expected from July and August came true in May almost exactly (slope 1.06, where 1 is
perfect). So the numbers here are not just lucky finds.

"Gives up" is in pawns, by Stockfish. Results are points per 100 games over the usual move.

## Confirmed picks for White

| After | Pick | Usual | Games reaching it | Jul-Aug | May | Gives up |
|---|---|---|---:|---:|---:|---:|
| 1.e4 e5 2.Nf3 Nc6 | 3.d4 | 3.Bc4 | 9.4% | +2.0 | +2.5 | 0.1 |
| 1.e4 e6 2.d4 d5 | 3.Nc3 | 3.e5 | 2.1% | +3.5 | +2.9 | 0.1 |
| 1.e4 c6 2.d4 d5 | 3.f3 | 3.e5 | 2.1% | +3.3 | +2.7 | 0.2 |
| 1.d4 e5 | 2.c3 | 2.dxe5 | 1.6% | +2.0 | +2.8 | 1.6 |
| 1.e4 e5 2.d4 exd4 | 3.c3 | 3.Qxd4 | 1.1% | +3.1 | +3.6 | 0.3 |
| 1.e4 c5 2.Nf3 Nc6 | 3.c3 | 3.d4 | 2.4% | +1.3 | +1.1 | 0.1 |
| 1.e4 c6 2.Nf3 d5 | 3.d3 | 3.exd5 | 1.3% | +2.2 | +1.9 | 0.0 |
| 1.e4 d5 2.exd5 Nf6 | 3.Nf3 | 3.Nc3 | 0.9% | +2.6 | +2.4 | 0.1 |
| 1.e4 d5 2.exd5 Qxd5 3.Nc3 Qa5 | 4.b4 | 4.Nf3 | 0.7% | +2.3 | +3.1 | 0.7 |
| 1.e4 c5 2.Nf3 d6 | 3.c3 | 3.d4 | 1.6% | +1.9 | +1.3 | 0.3 |
| 1.d4 c5 | 2.c3 | 2.d5 | 0.9% | +1.8 | +2.2 | 0.6 |
| 1.e4 d5 2.exd5 Nf6 3.Nc3 Nxd5 | 4.Bc4 | 4.Nxd5 | 0.3% | +4.6 | +7.8 | 0.1 |
| 1.d4 e5 2.dxe5 Nc6 | 3.Nc3 | 3.Nf3 | 0.4% | +3.3 | +4.6 | 0.8 |
| 1.d4 e5 2.dxe5 d6 | 3.Bf4 | 3.exd6 | 0.3% | +5.9 | +6.0 | 0.4 |
| 1.e4 c6 2.Nc3 d5 | 3.d4 | 3.exd5 | 0.3% | +3.5 | +4.9 | 0.1 |
| 1.d4 d6 | 2.Nf3 | 2.c4 | 0.9% | +1.5 | +1.8 | 0.1 |
| 1.e4 e5 2.Bc4 Bc5 | 3.Qh5 | 3.Nf3 | 0.3% | +3.7 | +5.1 | 0.3 |
| 1.e4 c5 2.Nf3 e6 | 3.c3 | 3.d4 | 1.0% | +2.0 | +1.5 | 0.1 |
| 1.e4 e5 2.Nf3 Nc6 3.Nc3 Nf6 | 4.d4 | 4.Bc4 | 0.5% | +3.7 | +3.1 | 0.0 |
| 1.d4 f5 | 2.Bg5 | 2.c4 | 0.5% | +2.9 | +2.8 | 0.0 |
| 1.d4 d5 2.c4 Nf6 | 3.cxd5 | 3.Nc3 | 0.6% | +1.4 | +2.4 | 0.0 |
| 1.e4 c6 2.d4 d5 3.exd5 cxd5 | 4.c4 | 4.Nf3 | 0.6% | +2.3 | +2.2 | 0.1 |
| 1.e4 e5 2.Nc3 Nc6 | 3.f4 | 3.Nf3 | 0.7% | +2.1 | +1.7 | 0.5 |
| 1.e4 e5 2.Nf3 d5 | 3.d4 | 3.exd5 | 0.4% | +1.7 | +2.3 | 0.7 |

## Confirmed picks for Black

| After | Pick | Usual | Games reaching it | Jul-Aug | May | Gives up |
|---|---|---|---:|---:|---:|---:|
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 | 3...Nd4 | 3...Nf6 | 3.9% | +2.6 | +2.8 | 1.1 |
| 1.e4 d5 2.exd5 | 2...Nf6 | 2...Qxd5 | 4.4% | +2.0 | +2.3 | 0.0 |
| 1.e4 c5 2.Nf3 | 2...e6 | 2...Nc6 | 5.5% | +0.9 | +1.2 | 0.1 |
| 1.e4 e5 2.Nf3 Nc6 3.d4 exd4 4.Nxd4 | 4...Nf6 | 4...Nxd4 | 0.9% | +4.6 | +6.6 | 0.0 |
| 1.d4 d5 2.c4 | 2...e5 | 2...e6 | 3.8% | +1.2 | +1.3 | 0.5 |
| 1.d4 d5 2.Bf4 | 2...c5 | 2...Nf6 | 2.2% | +1.4 | +1.8 | 0.0 |
| 1.e4 e5 2.f4 | 2...d5 | 2...exf4 | 1.5% | +2.2 | +2.2 | 0.4 |
| 1.d4 d5 2.Nc3 | 2...c5 | 2...Nf6 | 0.9% | +2.0 | +3.4 | 0.1 |
| 1.e4 e5 2.d4 exd4 3.c3 | 3...d5 | 3...dxc3 | 0.4% | +6.4 | +7.2 | 0.2 |
| 1.e4 c6 2.d4 d5 3.e5 | 3...c5 | 3...Bf5 | 0.8% | +1.9 | +2.7 | 0.1 |
| 1.e4 e5 2.Nf3 Nc6 3.c3 | 3...d5 | 3...Nf6 | 0.4% | +4.1 | +5.7 | 0.0 |
| 1.e4 c5 2.d4 cxd4 3.c3 | 3...d5 | 3...dxc3 | 0.4% | +3.8 | +5.4 | 0.3 |
| 1.e4 e5 2.Nf3 d6 3.Bc4 | 3...Be6 | 3...h6 | 1.0% | +2.0 | +1.9 | 0.2 |
| 1.d4 e6 2.c4 | 2...f5 | 2...d5 | 0.8% | +2.0 | +2.3 | 0.2 |
| 1.e4 c5 2.c3 | 2...g6 | 2...Nc6 | 0.7% | +2.5 | +2.4 | 0.3 |
| 1.e4 e5 2.Qh5 | 2...Nf6 | 2...Nc6 | 0.5% | +2.6 | +3.2 | 0.2 |
| 1.d4 d5 2.c4 e6 3.Nc3 | 3...c5 | 3...Nf6 | 0.6% | +2.3 | +2.6 | 0.0 |
| 1.d4 e6 2.Bf4 | 2...c5 | 2...d5 | 0.4% | +1.7 | +3.5 | 0.1 |
| 1.e4 e5 2.Bc4 Nc6 3.Nf3 | 3...Nd4 | 3...Nf6 | 0.3% | +4.9 | +5.1 | 1.1 |
| 1.e4 Nc6 2.Nf3 | 2...d5 | 2...e5 | 0.4% | +2.9 | +4.0 | 0.5 |
| 1.e4 e5 2.Nf3 Nc6 3.d4 | 3...d6 | 3...exd4 | 1.8% | +1.3 | +0.7 | 0.7 |
| 1.e4 e5 2.Nf3 Nf6 3.Nc3 | 3...d5 | 3...Nc6 | 0.5% | +3.2 | +2.1 | 0.7 |
| 1.d4 d5 2.Bf4 Nc6 3.e3 | 3...f6 | 3...Bf5 | 0.3% | +3.3 | +3.0 | 0.5 |
| 1.d4 d5 2.Bf4 Nf6 3.e3 | 3...Bf5 | 3...e6 | 0.4% | +1.7 | +2.1 | 0.0 |
| 1.e4 e5 2.f4 Nc6 3.Nf3 | 3...d5 | 3...d6 | 0.3% | +2.5 | +1.9 | 0.2 |
| 1.d4 d5 2.c4 Nf6 3.Nc3 | 3...Bf5 | 3...e6 | 0.3% | +1.4 | +2.1 | 0.5 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.O-O | 4...d6 | 4...Nf6 | 0.2% | +1.9 | +2.2 | 0.1 |

## Common moves to avoid

These cost the most in all, counting how often they are played:

| After | Move | Usual | Played there | Jul-Aug | May |
|---|---|---|---:|---:|---:|
| 1.d4 d5 2.c4 | 2...dxc4 | 2...e6 | 23% | -1.9 | -1.8 |
| 1.e4 c6 | 2.Nf3 | 2.d4 | 28% | -0.8 | -0.8 |
| 1.e4 e5 2.Bc4 | 2...Nf6 | 2...Nc6 | 30% | -0.9 | -1.0 |
| 1.e4 e5 2.Bc4 | 2...Bc5 | 2...Nc6 | 11% | -2.4 | -2.6 |
| 1.e4 e5 2.Nf3 Nf6 | 3.Nxe5 | 3.Nc3 | 29% | -1.8 | -1.7 |
| 1.e4 d5 2.exd5 Qxd5 3.Nc3 | 3...Qe5+ | 3...Qd8 | 10% | -1.8 | -3.2 |
| 1.e4 d5 2.exd5 Qxd5 3.Nc3 | 3...Qe6+ | 3...Qd8 | 13% | -1.1 | -2.3 |
| 1.e4 Nc6 | 2.d4 | 2.Nf3 | 30% | -1.5 | -2.1 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 | 4.O-O | 4.c3 | 22% | -1.8 | -2.1 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 | 4.d3 | 4.c3 | 21% | -1.5 | -2.0 |

## Not confirmed

These were picks too, but May alone was not clear enough: 1.e4 d6 2.Nc3; 1.e4 c6 2.d4 d5 3.Nc3 dxe4 4.f3; 1.d4 Nf6 2.c4 2...e5; 1.e4 Nf6 2.e5 Nd5 3.Nc3; 1.c4 e5 2.Nc3 2...Bb4; 1.e4 e5 2.Nf3 Qf6 3.c3; 1.e4 e5 2.Nf3 Nc6 3.Nc3 3...Bb4; 1.d4 d5 2.c4 dxc4 3.e3; 1.e4 e5 2.Bc4 Nf6 3.d4; 1.d4 Nf6 2.Nc3 2...c5; 1.e4 e5 2.Bc4 Nf6 3.d3 3...c6; 1.e4 e5 2.Nf3 d6 3.d4 exd4 4.c3; 1.d4 d5 2.e4 2...Nc6; 1.e4 e5 2.Nf3 Nc6 3.d4 exd4 4.Bc4 4...d6; 1.d4 g6 2.Nf3; 1.e4 e5 2.Nf3 Bc5 3.Nxe5; 1.e4 e6 2.Nf3 d5 3.exd5 exd5 4.d4 Nf6 5.c4; 1.e4 e5 2.Nc3 Nc6 3.Nf3 3...Bc5; 1.Nf3 e6 2.g3; 1.e4 c6 2.Bc4 d5 3.Bb3.

## How far to trust this

- **Gains add up less than it seems.** They only count if the game gets there, and White's and
  Black's positions exclude each other in part.
- **Some are traps.** 3...Nd4 after 3.Bc4 gives up 1.1 pawns. It scores well until opponents know the
  answer, which is simply to take: 4.Nxd4.
- **Many of the same people played in May**, so this shows that the results last, not that everyone
  would get them.
- **They are comparisons.** A hidden bias of about half a point is possible, as for the
  [first moves](form.md). Most of these gains are larger than that.
- The same position reached by another order of moves counts separately.

[moves.csv](lines/moves.csv) has all 1,022 moves, [depths.csv](lines/depths.csv) a summary by depth, and
[cost.csv](lines/cost.csv) the Stockfish scores. To repeat it: [lines.yml](../.github/workflows/lines.yml),
then `scripts/lines_cost.py`.
