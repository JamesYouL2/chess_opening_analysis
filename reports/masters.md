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

## Which moves do masters punish?

Moves that do clearly worse than the others in the same position: in both eras, and by more than 3 standard
errors. That is 166 of the 1,727 moves that masters played in at least 400 games. These are well-known ones:

| Move | Masters | Blitz | Cost by Stockfish | Its best reply | Masters find it | Blitz players find it |
|---|---:|---:|---:|---|---:|---:|
| 1.e4 **b6** | -6.2 ± 1.5 | -0.1 | 0.8 | 2.d4 | 92% | 41% |
| King's Gambit, 1.e4 e5 2.**f4** | -5.5 ± 1.0 | +0.3 | 0.8 | 2...exf4 | 67% | 41% |
| 1.**b4** | -5.3 ± 1.4 | +1.3 | 0.5 | 1...e5 | 53% | 37% |
| 1.**f4** | -5.2 ± 0.8 | +0.2 | 0.6 | 1...d5 | 53% | 38% |
| 1.e4 e5 2.**d4** | -4.1 ± 1.6 | +1.3 | 0.4 | 2...exd4 | 95% | 66% |
| Closed Sicilian, 2.Nc3 Nc6 3.**g3** | -3.7 ± 0.9 | +2.1 | 0.3 | 3...g6 | 94% | 46% |
| French Exchange, 3.**exd5** | -3.0 ± 0.8 | +0.7 | 0.3 | 3...exd5 | 99% | 93% |
| 1.d4 Nf6 2.**Nc3** | -2.9 ± 0.8 | +1.3 | 0.2 | 2...d5 | 83% | 35% |
| 1.**b3** | -2.7 ± 0.6 | -0.1 | 0.5 | 1...e5 | 44% | 33% |
| Budapest, 1.d4 Nf6 2.c4 **e5** | -2.4 ± 1.2 | +1.1 | 0.3 | 3.dxe5 | 97% | 59% |
| Philidor, 1.e4 e5 2.Nf3 **d6** | -2.3 ± 0.9 | 0.0 | 0.5 | 3.d4 | 89% | 31% |
| 1.d4 **c5** | -2.1 ± 0.7 | +1.9 | 0.4 | 2.d5 | 76% | 35% |
| Pirc, 1.e4 **d6** | -2.0 ± 0.3 | +0.1 | 0.3 | 2.d4 | 95% | 49% |
| Scandinavian, 1.e4 **d5** | -1.8 ± 0.4 | +0.8 | 0.5 | 2.exd5 | 97% | 69% |

**Blitz hardly tells what masters punish.** Over 1,501 moves that are common in both, results correlate at only
0.11. Stockfish's opinion does better, at 0.46. One reason: masters find the best reply far
more often than blitz players.

**They also punish tame moves that Stockfish hardly minds.** It gives these a cost of only 0.1 to 0.2 pawns:

| Move | Masters | Blitz |
|---|---:|---:|
| 1.e4 c5 2.c4 | -5.5 ± 1.8 | -0.2 |
| 1.d4 d5 2.Nc3 | -3.1 ± 1.3 | -0.7 |
| 1.e4 e6 2.Nf3 | -2.8 ± 1.4 | -0.1 |
| The Colle, 1.d4 d5 2.Nf3 Nf6 3.e3 | -2.2 ± 0.9 | +0.1 |

Still, a small cost usually goes unpunished. The more a move costs, the more often masters' results show it:

| Cost in pawns | Moves | Punished |
|---|---:|---:|
| Less than 0.1 | 1,051 | 3% |
| 0.1 to 0.2 | 322 | 11% |
| 0.2 to 0.3 | 185 | 24% |
| 0.3 to 0.5 | 145 | 27% |
| 0.5 and more | 24 | 62% |

**In the recommended repertoires:** the blitz one has 1.d4 Nf6 2.Nc3, and 1.d4 c5 and then 2.c3 (-5.0 ± 2.7),
which are all punished. The [hybrid](hybrid.md) replaces them. Of its common moves, only 2...c5 after 1.d4 Nf6 2.c4 is punished,
and mildly (-1.0 ± 0.4). The Schliemann is not clearly punished (-0.8 ± 1.0).

### Which gambits do they not punish?

Each gambit against the other moves in the same position. We looked at the 29 on the
[page](https://jamesyoul2.github.io/chess_opening_analysis/) and 21 more that masters are known for. This table has
the most interesting ones, and `gambits.csv` has all 50:

| Gambit | Offered by | Games | Masters | Blitz | Stockfish |
|---|---|---:|---:|---:|---:|
| **Clearly good** | | | | | |
| Icelandic, 1.e4 d5 2.exd5 Nf6 3.c4 e6 | Black | 410 | +10.6 ± 4.6 | +1.5 | -0.4 |
| Marshall Attack in the Ruy Lopez | Black | 6,241 | +5.1 ± 1.3 | | -0.4 |
| Poisoned Pawn in the Najdorf, 8.Qd2 | White | 6,695 | +4.7 ± 1.6 | | +0.4 |
| Marshall Gambit in the Semi-Slav, 4.e4 | White | 2,553 | +3.9 ± 1.5 | +2.3 | +0.5 |
| Benko, 3...b5 | Black | 17,139 | +2.2 ± 0.7 | +2.7 | -0.7 |
| Anti-Moscow, 6.Bh4 | White | 11,276 | +1.5 ± 1.1 | | +0.2 |
| Queen's Gambit | White | 215,703 | +1.3 ± 0.3 | +0.7 | +0.2 |
| **About level** | | | | | |
| Scandinavian with 2...Nf6 | Black | 7,094 | +0.3 ± 1.0 | +1.9 | -0.6 |
| Reti, 1.Nf3 d5 2.c4 | White | 18,120 | -0.1 ± 0.6 | +1.4 | -0.1 |
| Schliemann | Black | 4,490 | -0.8 ± 1.0 | +4.8 | -0.7 |
| **Not clearly punished, but few games** | | | | | |
| Portuguese, 2...Nf6 3.d4 Bg4 | Black | 1,158 | +1.6 ± 2.5 | +4.5 | -0.9 |
| Hennig-Schara | Black | 890 | +1.5 ± 2.6 | +3.7 | -0.5 |
| Blumenfeld | Black | 2,103 | +0.8 ± 1.6 | +0.4 | -0.6 |
| Urusov | White | 467 | +0.8 ± 3.3 | +3.0 | -0.2 |
| Göring | White | 751 | +0.1 ± 2.6 | +1.8 | -0.1 |
| Vienna | White | 1,262 | -0.9 ± 2.1 | +5.3 | -0.2 |
| Albin | Black | 1,504 | -1.3 ± 1.8 | +2.5 | -0.6 |
| **Punished** | | | | | |
| Scotch Gambit | White | 3,010 | -2.5 ± 1.3 | +0.5 | 0.0 |
| Evans | White | 1,767 | -3.2 ± 1.7 | +1.8 | -0.1 |
| Staunton | White | 923 | -3.5 ± 2.3 | +3.4 | 0.0 |
| Wing Gambit in the Sicilian | White | 709 | -4.8 ± 2.6 | 0.0 | -0.4 |
| Danish | White | 209 | -7.6 ± 5.0 | +3.4 | -0.3 |
| Blackmar-Diemer | White | 231 | -9.5 ± 3.9 | +0.4 | -0.7 |
| Englund | Black | 121 | -9.6 ± 6.2 | +2.1 | -1.3 |
| Latvian | Black | 375 | -18.1 ± 3.5 | +1.6 | -1.6 |

- **The Benko and the Marshall Gambit in the Semi-Slav work for both,** masters and blitz. Stockfish likes the
  second and not the first.
- **A gambit is compared with its alternatives,** so it can look good because those are worse. Masters score -0.7 with
  the Benko overall, as 2...c5 had already cost them something.
- **Stockfish's minus is not the point.** It gives the Evans -0.1 and the Benko -0.7, and masters punish the Evans.
- **With 50 gambits, one or two can look good or bad by chance,** above all those with few games.

## Would it change the blitz repertoires?

**Not for blitz.** The [page](https://jamesyoul2.github.io/chess_opening_analysis/) now shows what masters score
with each blitz repertoire. With 1.d4 they do 0.8 worse than with their own moves. With the
others the results are close to even:

| Sound repertoire | Blitz | Masters | Masters, all moves |
|---|---:|---:|---:|
| 1.d4 | +5.6 | -0.7 ± 0.5 | 0.0 |
| 1.e4 | +4.9 | 0.0 ± 0.5 | -0.1 |
| 1...e5 against 1.e4 | +5.9 | -0.1 ± 0.7 | +0.3 |
| 1...c5 against 1.d4 | +4.8 | -0.6 ± 1.0 | -2.3 |

To see whether masters know better, each repertoire was switched to the masters' move wherever they clearly do
better with another one: in both eras, and by more than 3 standard errors. The rest was then chosen again from
blitz. That gains masters points and costs blitz players some:

| Sound repertoire | Moves switched | Masters gain | Blitz players lose |
|---|---:|---:|---:|
| 1.d4 | 10 | 1.3 ± 0.6 | 0.8 ± 0.1 |
| 1.e4 | 2 | 0.4 ± 0.6 | 0.6 ± 0.0 |
| 1...e5 against 1.e4 | 2 | 0.2 ± 0.7 | 0.4 ± 0.1 |
| 1...Nf6 against 1.d4 | 3 | 0.4 ± 0.4 | 1.0 ± 0.1 |

Of 35 moves switched one at a time, 26 clearly cost blitz players points, and none clearly gains any. These
matter in most games. All numbers count only the games that reach the position:

| After | Blitz plays | Masters do better with | Masters | Blitz | Blitz, 2200 and up |
|---|---|---|---:|---:|---:|
| 1.e4 e5 | 2.Nc3 | 2.Nf3 | +1.7 ± 0.8 | -1.3 ± 0.2 | -2.8 ± 1.0 |
| 1.d4 Nf6 | 2.Nc3 | 2.c4 | +3.3 ± 0.8 | -2.6 ± 0.3 | -0.8 ± 0.9 |
| 1.d4 c5 | 2.c3 | 2.d5 | +5.2 ± 2.7 | -1.6 ± 0.3 | 0.0 ± 1.3 |
| 1.d4 d5 2.c4 e6 | 3.Nc3 | 3.Nf3 | +0.7 ± 0.5 | -0.7 ± 0.4 | -0.6 ± 1.4 |
| 1.e4 e5 2.Nf3 Nc6 3.Bb5 | 3...f5 | 3...Nf6 | +1.9 ± 1.1 | -2.4 ± 0.4 | -3.9 ± 1.7 |
| 1.e4 c5 2.Nf3 | 2...e6 | 2...d6 | +0.9 ± 0.2 | -2.3 ± 0.5 | -0.7 ± 1.2 |
| 1.d4 | 1...c5 | 1...Nf6 | +2.2 ± 0.7 | -1.3 ± 0.3 | +0.2 ± 0.5 |
| 1.d4 Nf6 2.c4 | 2...c5 | 2...e6 | +1.4 ± 0.4 | -2.5 ± 0.3 | -2.3 ± 0.7 |

- **3.Nf3 instead of 3.Nc3** in the Queen's Gambit Declined costs the least in blitz.
- **At 2200 and up, a few become too close to call:** 2.c4 against 1...Nf6, 2.d5 against 1...c5, 1...Nf6
  against 1.d4, and 2...d6 in the Sicilian. For players that strong, either move is a fair choice there.
  [With more games](strong.md), 2.c4 is 1.2 ± 0.2 points worse there, and the other three stay close.
- **Others still cost points at 2200 and up:** 2.Nf3 in place of 2.Nc3 against 1...e5, the Berlin in place of the Schliemann, and
  2...e6 in place of 2...c5.

The masters' gains are a little too high, as the moves were picked from the same games.

For one repertoire that suits both, see [hybrid](hybrid.md).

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
others, and `behind.csv` the cost of leaving Stockfish's first choice. `blitz-moves.csv` has
what masters score with the moves of the blitz repertoires, and `switch.csv` and `switch-moves.csv`
what switching to their moves changes. `punished.csv` has every move with its cost and best reply,
and `gambits.csv` the gambits, from [punished.py](../scripts/punished.py). The others come from
[masters_database.py](../scripts/masters_database.py) and
[masters_switch.py](../scripts/masters_switch.py), run by
[masters.yml](../.github/workflows/masters.yml). An earlier look at 194,000 broadcast games is in
[transpositions](transpositions.md#what-about-masters).
