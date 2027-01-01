# Is there a repertoire tuned for masters?

**No better one than what masters already play.** With three million games, moves chosen for their
results do no better than simply playing the most popular move. Both gain about half a point to one
point per 100 games over average play. In blitz, tuning gains three to seven.

**Masters' results follow Stockfish much more closely than blitz results do.** A pawn in the opening is
worth about 5 points to them, and 1 to 2 in blitz.

**What works in blitz often fails here.** 1.b4, the best first move for blitz specialists, costs masters
5.3 points.

All results are points per 100 games beyond what the ratings predict. Ranges are 95%.

## Data

All 2,997,412 games of the [Lichess masters database](https://lichess.org/analysis#explorer), up to move 5:
every position that at least 1,000 games reach. Half of the games are from before 2011, and half since.
Moves are chosen in one half and scored in the other.

The database does not give opponents' ratings, but they can be recovered. It gives the average rating of
those who made each move, and the opponents move next. Against broadcast games with known ratings, rating
gaps found this way correlate at 0.91 with the real ones.

## Three ways to choose

The rules were set before seeing results: a move needs 1,000 games in a half to be chosen from it, and the
tuned repertoire has to beat two simple ones.

| Repertoire | Most popular move | Tuned on results | Stockfish's favorite | Tuned minus popular |
|---|---:|---:|---:|---:|
| White, any first move | **+0.6 ± 0.1** | +0.3 ± 0.9 | +0.6 ± 0.3 | -0.4 ± 0.9 |
| 1.e4 | **+0.7 ± 0.1** | +0.3 ± 0.6 | +0.7 ± 0.3 | -0.4 ± 0.6 |
| 1.d4 | **+0.6 ± 0.1** | +0.5 ± 0.7 | +0.8 ± 0.3 | -0.1 ± 0.7 |
| 1.c4 | **+0.7 ± 0.1** | +0.7 ± 0.4 | +0.8 ± 0.2 | 0.0 ± 0.4 |
| 1.Nf3 | **+0.7 ± 0.1** | +1.1 ± 0.4 | +1.1 ± 0.2 | +0.4 ± 0.5 |
| Black against 1.e4 | **+1.2 ± 0.2** | +1.3 ± 1.2 | -0.5 ± 0.6 | +0.1 ± 1.2 |
| 1...e5 | -0.2 ± 0.2 | +1.0 ± 1.1 | **+1.0 ± 0.4** | +1.2 ± 1.2 |
| 1...c5 | **+0.9 ± 0.2** | +1.1 ± 0.7 | +0.2 ± 0.2 | +0.2 ± 0.7 |
| 1...e6 | +0.2 ± 0.3 | +0.8 ± 0.8 | **+0.9 ± 0.3** | +0.6 ± 0.8 |
| 1...c6 | **+0.5 ± 0.2** | +0.7 ± 0.6 | -0.5 ± 0.6 | +0.2 ± 0.7 |
| Black against 1.d4 | +0.9 ± 0.2 | +1.0 ± 1.1 | **+1.1 ± 0.3** | +0.1 ± 1.1 |
| 1...Nf6 | +0.8 ± 0.2 | +0.9 ± 1.0 | **+1.0 ± 0.3** | +0.1 ± 1.0 |
| 1...d5 | +0.8 ± 0.2 | +1.0 ± 1.0 | **+1.0 ± 0.2** | +0.2 ± 1.0 |
| Black against 1.c4 | +0.9 ± 0.4 | **+2.5 ± 0.9** | +1.1 ± 0.5 | +1.6 ± 0.9 |
| Black against 1.Nf3 | -0.3 ± 0.3 | -0.1 ± 1.0 | -0.6 ± 0.4 | +0.2 ± 1.0 |

Only against 1.c4 is tuning clearly ahead. One in fifteen could be luck, and most of that gain is in one
half of the games.

## A masters repertoire

So the advice is to play the main lines:

- **White, 1.e4:** the Ruy Lopez (3.Bb5), the Open Sicilian, the Advance (3.e5) against the Caro-Kann, and
  3.Nc3 against the French.
- **White, 1.d4:** 2.c4 against both 1...Nf6 and 1...d5.
- **Black against 1.e4:** the Najdorf Sicilian.
- **Black against 1.d4:** 1...Nf6 and 2...e6, with the Nimzo-Indian after 3.Nc3 and 3...d5 after 3.Nf3.

A few less popular moves do better in both halves, though they were picked after looking:

| After | Move | Score | Most popular | Score |
|---|---|---:|---|---:|
| 1.e4 e5 2.Nf3 Nc6 3.Bb5 | 3...Nf6, the Berlin | +1.4 | 3...a6 | -0.3 |
| 1.e4 c5 2.Nf3 Nc6 | 3.Bb5 | +0.7 | 3.d4 | -0.3 |
| 1.d4 d5 2.c4 e6 3.Nc3 Nf6 | 4.cxd5 | +1.2 | 4.Nf3 | -0.5 |
| 1.d4 d5 2.c4 e6 3.Nc3 | 3...c6 | +1.5 | 3...Nf6 | -0.7 |

## Moves to avoid

Each against the other moves in the same position:

| Move | Masters | Stockfish, pawns |
|---|---:|---:|
| 1...b6 against 1.e4 | -6.2 ± 1.5 | -0.6 |
| King's Gambit, 1.e4 e5 2.f4 | -5.5 ± 1.0 | -0.8 |
| 1.b4 | -5.3 ± 1.4 | -0.5 |
| 1.f4 | -5.2 ± 0.8 | -0.5 |
| 2.d4 after 1.e4 e5 | -4.1 ± 1.6 | -0.3 |
| French Exchange, 3.exd5 | -3.0 ± 0.8 | -0.2 |
| 2.Nc3 after 1.d4 Nf6 | -2.9 ± 0.8 | -0.2 |
| French Advance, 3.e5 | -2.2 ± 0.6 | -0.1 |
| 1...c5 against 1.d4 | -2.1 ± 0.7 | -0.4 |
| 1...d6 against 1.e4 | -2.0 ± 0.3 | -0.2 |
| 1...d5 against 1.e4 | -1.8 ± 0.4 | -0.4 |

1.b4, 2.d4, 2.Nc3 and 1...c5 are among the best blitz moves. The blitz repertoires' moves as a whole do
about as well as others here (-0.2).

## Do masters just follow Stockfish?

Mostly. The correlation between a move's results and Stockfish's opinion is 0.56 for moves with 2,000
games, and 0.72 for those with 20,000. Among opening moves in blitz it was [0.36](critical.md).

### Should they just play its first choice?

It is a good default, but small differences hardly matter. Always playing it does no better than always
playing the most popular move (see above). What matters is not to fall far behind:

| Pawns behind Stockfish's first choice | Share of games | Cost in points | Moves that do better than it |
|---|---:|---:|---:|
| First choice | 49% | | |
| Up to 0.1 | 21% | 0.4 ± 0.3 | 43% |
| 0.1 to 0.2 | 13% | 0.7 ± 0.2 | 35% |
| 0.2 to 0.3 | 10% | 1.4 ± 0.3 | 27% |
| 0.3 to 0.5 | 6% | 2.0 ± 0.3 | 16% |
| 0.5 to 1 | 2% | 3.2 ± 0.5 | 10% |

One point per 100 games is worth about 10 rating points. So up to 0.2 pawns, there is room to choose what
one knows or likes. These are moves that masters play often, so they had reasons for them.

### Where Stockfish is off

Some moves do better or worse than it expects, in both halves:

- **Better:** 2.c4 after 1.d4 Nf6 (+1.5 ± 0.2), and 2.Nf3 against the Sicilian (+1.3 ± 0.2).
- **Worse:** 2.Nf3 after 1.d4 Nf6 (-1.2 ± 0.2), and 2.Nc3 against the Sicilian (-1.4 ± 0.3). Stockfish sees
  almost no difference between these and the moves above.

## How far to trust this

- **Ratings are averages,** so a move that attracts both strong and weak players is adjusted only on average.
- **The ranges count games, not players.** One specialist can play hundreds, so the real ranges are wider.
- **The value of a rating point comes from 2020 to 2025.** It may have been different before 2011.
- **These games stop at move 5.** Masters' preparation goes much deeper.

## Files

`masters/repertoires.csv` has each repertoire, `lines.csv` its moves, `moves.csv` every move against the
others, and `behind.csv` the cost of leaving Stockfish's first choice. They come from [masters_database.py](../scripts/masters_database.py), run by
[masters.yml](../.github/workflows/masters.yml). An earlier look at 194,000 broadcast games is in
[transpositions](transpositions.md#what-about-masters).
