# A repertoire for blitz and for strong opponents

What to play if you want one repertoire that scores in blitz and also holds up among masters. All scores are
points per 100 games beyond what the ratings predict. Ranges are 95%.

## The recommendation

| Playing | Hybrid | Blitz | Among masters | Blitz repertoire, blitz | The same, among masters |
|---|---|---:|---:|---:|---:|
| **White** | **1.d4 with 2.c4** | +4.7 ± 0.3 | +0.5 ± 0.4 | +5.4 | -0.8 |
| **Black against 1.e4** | **1...e5 with the Schliemann** | +5.8 ± 0.2 | -0.1 ± 0.8 | +6.0 | -0.2 |
| **Black against 1.d4** | **1...Nf6 with the Benko** | +3.6 ± 0.4 | +0.1 ± 0.5 | +4.8 | -0.8 |

**White gives up little and gains most.** The hybrid keeps 4.7 of 5.4 points in blitz, and goes from below to above
what masters usually score with 1.d4 (0.0).

**For Black, the blitz repertoires already hold up.** Only one common move changes against 1.e4. Against 1.d4 it is a
choice: 1...Nf6 is steadier among masters, and 1...c5 scores 1.2 more in blitz. Both aim for the Benko.

### White: 1.d4

| After | Play | Instead of |
|---|---|---|
| 1...d5 | 2.c4 | |
| 1...d5 2.c4 e6 | 3.Nf3 | 3.Nc3 |
| 1...d5 2.c4 c6 | 3.Nc3 | |
| 1...d5 2.c4 dxc4 | 3.e3 | |
| 1...Nf6 | 2.c4 | 2.Nc3 |
| 1...Nf6 2.c4 e6 | 3.Nc3, and 4.f3 or 4.Qc2 against 3...Bb4 | |
| 1...Nf6 2.c4 g6 | 3.g3 | |
| 1...c5 | 2.d5 | 2.c3 |
| 1...e6, 1...c6 | 2.e3 and 3.Bd3 | |
| 1...g6, 1...d6 | 2.e4 | |

The cost is mostly 2.c4 against 1...Nf6: blitz players do 2.6 better with 2.Nc3, and masters 3.3 better with 2.c4.

1.e4 is further behind as a hybrid: +4.2 in blitz and -0.5 among masters. It needs 2.Nf3 in place of 2.d4 against
1...e5.

### Black against 1.e4: 1...e5

| After | Play | Instead of |
|---|---|---|
| 2.Nf3 | 2...Nc6 | |
| 3.Bc4 | 3...Nf6 | |
| 3.Bb5 | 3...f5, the Schliemann | |
| 3.d4 | 3...exd4, and 4...Qh4 after 4.Nxd4 | |
| 2.Nc3 | 2...Nf6 | |
| 2.f4 | 2...exf4 | 2...d5 |

The Schliemann stays by a small margin: masters gain 1.9 ± 1.1 by the Berlin (3...Nf6), and blitz players lose
2.3 ± 0.3. Switch to the Berlin if results against strong players matter more to you.

### Black against 1.d4: 1...Nf6

| After | Play |
|---|---|
| 2.c4 | 2...c5, and 3...b5 after 3.d5 |
| 2.Nf3, 2.Bf4, 2.Bg5 | 2...c5 |
| 2.Nc3 | 2...d5 |

## How it was made

The rule was set before seeing any result. Start from the sound blitz repertoire. Where masters clearly do better
with another move (in both eras, and by more than 3 standard errors), take it if they gain more by it than blitz
players lose, in the games that get there. Then find new moves for the rest.

Blitz scores are tested: the moves were chosen on half of the players and scored on the other half, in all games from
January to September 2025.

- **Both count equally, and that is a choice.** With more weight on blitz, White's 2.Nc3 comes back. With more
  on masters, the Berlin and 2...e6 in place of the Benko come in.
- **The masters' gains are a little too high,** as the moves were picked from the same games.
- **The hybrid still loses to the blitz repertoire at most ratings.** For White the gap is 0.0 below 1400, 1.0 at 1800
  to 2199, and too small to tell at 2200 and up (0.4 ± 0.5).

The [page](https://jamesyoul2.github.io/chess_opening_analysis/) has every start and all the moves, under "Masters as
well". The data is in `masters/hybrid.csv`, `hybrid-moves.csv` (each move that was considered) and `hybrid-lines.csv`.
It comes from [masters_switch.py](../scripts/masters_switch.py), run by [masters.yml](../.github/workflows/masters.yml).
