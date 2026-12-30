# Phase 2: Elo-only model

## Answer

Compared with themselves, players score a little better with several less common moves than with
the most common one. The differences are small, mostly 1 to 3 points, where one point is 0.01 of
score. For White's first move and for Black, they are smallest at the top.

- **White's first move:** 1.d4, 1.c4 and 1.Nf3 score about 1.2 to 1.8 points more than 1.e4
  below 2200, and 0.6 to 0.9 more at 2200+.
- **Black against 1.e4:** below 1800, 1...c5, 1...c6 and 1...e6 score about 2 to 3 points more
  than 1...e5. By 2200 the gap is gone.
- **Black against 1.d4:** 1...c5 and 1...e5 score about 3 points more than 1...d5 from 1000 to
  1999.
- **White's second moves:** after 1.e4 e5, 2.d4 is ahead of 2.Nf3 from 1200 to 2199 by 1 to 2
  points. After 1.e4 c5, 2.c3 is ahead of 2.Nf3 by 1.0 to 1.5 from 1200 up, and 2.Bc4 is
  behind at most levels. After 1.d4 d5, nothing is clearly better than 2.c4. After 1.d4 Nf6,
  2.Nc3 is ahead of 2.c4 by about 2 from 1200 up.

These are observational estimates, not proof that changing openings would help. Players who
switched and stayed with the new move did no better later on than before (see "Switchers").

## What was run

Every player's rated blitz games from July and August 2025: 170,391,326 player-games. June only
counts earlier games. September has not been read. The run took 4 minutes on GitHub Actions.

For each node and Elo band: score minus expected score, on choice, log(1 + prior games with that
choice), and an effect for each player, with errors clustered by player. Only players who made
2+ choices count. A player's band is their median Elo over the two months.

The estimates are then shrunk with empirical Bayes: towards each choice's average over bands, and
from there towards no difference. The intervals include uncertainty about how much to shrink.
In simulations they covered the truth 94% to 99% of the time.

Two deviations from the plan: bands are modelled separately, so the practice term can differ
between them, and each node uses one reference move in every band.

58 of 63 node and band combinations have enough data for at least one choice. Enough means that a
2-point effect would be found with 80% power. That covers 299 of 366 estimates, and 224 of those
299 have a 95% interval that excludes zero.

## Estimates

Points above or below the reference move, shrunk, with 95% intervals. "?" means not enough data.
Blank means under 2% of games in that band. Bands are labelled by their lower end.

### White move 1, against 1.e4

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| d4 | 1.6 ±0.4 | 1.2 ±0.2 | 1.3 ±0.2 | 1.3 ±0.2 | 1.4 ±0.2 | 1.3 ±0.1 | 1.4 ±0.2 | 1.2 ±0.2 | 0.9 ±0.2 |
| Nf3 | 1.8 ±0.6 | 1.3 ±0.4 | 1.3 ±0.3 | 1.3 ±0.3 | 1.4 ±0.3 | 1.4 ±0.3 | 1.4 ±0.3 | 1.3 ±0.3 | 0.6 ±0.4 |
| c4 |  |  |  | 1.6 ±0.3 | 1.8 ±0.3 | 1.8 ±0.3 | 1.7 ±0.3 | 1.6 ±0.3 | 0.9 ±0.4 |
| e3 | 0.8 ±0.7 | 0.2 ±0.4 | -0.2 ±0.4 | -0.3 ±0.3 |  |  |  |  |  |

### Black vs 1.e4, against 1...e5

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| c5 | 2.6 ±0.8 | 2.9 ±0.5 | 3.0 ±0.4 | 2.7 ±0.3 | 2.3 ±0.2 | 1.9 ±0.2 | 1.2 ±0.2 | 0.4 ±0.3 | -0.1 ±0.4 |
| d5 | 2.1 ±0.6 | 1.6 ±0.3 | 1.8 ±0.3 | 1.8 ±0.2 | 2.1 ±0.2 | 2.0 ±0.2 | 2.0 ±0.3 | 1.7 ±0.4 | 0.7 ±0.6 |
| e6 | 3.0 ±0.7 | 2.8 ±0.4 | 2.8 ±0.3 | 2.6 ±0.3 | 2.8 ±0.2 | 2.5 ±0.2 | 2.0 ±0.3 | 1.0 ±0.3 | 0.1 ±0.5 |
| c6 | 2.9 ±0.9 | 2.9 ±0.6 | 3.0 ±0.4 | 2.8 ±0.4 | 3.1 ±0.3 | 2.5 ±0.3 | 1.9 ±0.3 | 0.6 ±0.4 | -0.1 ±0.5 |
| d6 | 2.3 ±0.8 | 2.2 ±0.5 | 1.8 ±0.4 | 1.5 ±0.4 | 1.6 ±0.3 | 1.1 ±0.3 | 1.4 ±0.3 | 0.7 ±0.4 | 0.3 ±0.6 |
| g6 |  |  | 3.0 ±0.5 | 2.9 ±0.4 | 2.5 ±0.3 | 2.0 ±0.3 | 1.9 ±0.4 | 1.3 ±0.5 | 0.4 ±0.7 |
| b6 |  |  |  | 1.9 ±0.4 | 1.9 ±0.4 | 1.4 ±0.4 |  |  |  |
| Nf6 | 3.8 ±0.8 | 2.9 ±0.6 |  |  |  |  |  | 1.9 ±0.5 | 0.9 ±0.7 |
| Nc6 | 3.6 ±0.9 |  |  |  |  |  |  |  |  |

### Black vs 1.d4, against 1...d5

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nf6 | 1.8 ±0.9 | 2.0 ±0.6 | 1.9 ±0.4 | 1.5 ±0.4 | 1.4 ±0.3 | 1.2 ±0.3 | 1.1 ±0.3 | 0.5 ±0.3 | 0.3 ±0.4 |
| e6 | 0.5 ±0.8 | 0.8 ±0.5 | 1.3 ±0.4 | 0.8 ±0.4 | 0.9 ±0.3 | 0.6 ±0.3 | 0.2 ±0.3 | 0.0 ±0.4 | -0.2 ±0.6 |
| e5 | 1.8 ±0.8 | 2.3 ±0.5 | 2.9 ±0.4 | 2.8 ±0.4 | 3.0 ±0.3 | 2.7 ±0.4 | 2.9 ±0.4 | 1.7 ±0.5 |  |
| g6 |  | 2.4 ±0.8 | 2.4 ±0.6 | 2.5 ±0.5 | 2.1 ±0.4 | 1.8 ±0.4 | 1.5 ±0.4 | 1.0 ±0.5 | 0.9 ±0.6 |
| c6 | ? | 0.3 ±0.7 | 0.6 ±0.6 | 0.6 ±0.5 | 0.7 ±0.5 | 0.2 ±0.4 | 0.3 ±0.4 | -0.2 ±0.5 | -0.1 ±0.7 |
| d6 | ? | 1.4 ±0.6 | 1.4 ±0.5 | 1.5 ±0.5 | 1.5 ±0.4 | 1.6 ±0.4 | 1.1 ±0.4 | 0.9 ±0.5 | 0.5 ±0.6 |
| c5 |  |  | 3.2 ±0.7 | 3.3 ±0.5 | 3.2 ±0.5 | 3.0 ±0.4 | 2.9 ±0.4 | 2.5 ±0.5 | 0.9 ±0.7 |
| f5 |  |  |  |  |  | 1.1 ±0.6 | 0.8 ±0.6 | 0.3 ±0.6 | -0.5 ±0.8 |
| b6 |  |  |  | 1.2 ±0.6 | 1.3 ±0.6 | 1.2 ±0.5 |  |  |  |
| Nc6 | 1.0 ±0.9 | 1.1 ±0.7 |  |  |  |  |  |  |  |

### White after 1.e4 e5, against 2.Nf3

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bc4 | 0.0 ±0.7 | -0.2 ±0.5 | -0.3 ±0.3 | -0.1 ±0.3 | -0.1 ±0.3 | 0.2 ±0.3 | 0.4 ±0.4 | 0.8 ±0.7 | ? |
| Nc3 | 0.6 ±0.7 | 0.3 ±0.5 | 0.5 ±0.4 | 0.3 ±0.4 | 0.8 ±0.3 | 0.7 ±0.4 | 0.8 ±0.4 | 1.5 ±0.6 | 1.1 ±0.9 |
| d4 | 1.2 ±0.8 | 0.9 ±0.5 | 0.5 ±0.4 | 1.0 ±0.4 | 1.7 ±0.3 | 1.7 ±0.4 | 2.0 ±0.5 | 1.8 ±0.6 | 1.2 ±0.9 |
| f4 |  | 0.0 ±0.7 | 0.3 ±0.6 | 1.1 ±0.5 | 0.9 ±0.4 | 0.2 ±0.4 | -0.7 ±0.4 | -0.4 ±0.6 | 0.4 ±0.9 |
| d3 | -0.4 ±0.8 | -1.0 ±0.6 | -1.0 ±0.5 | -0.5 ±0.5 | -0.4 ±0.5 | -0.3 ±0.6 |  |  |  |
| Qh5 | -1.1 ±0.7 | -1.7 ±0.5 | -1.3 ±0.5 | -0.7 ±0.6 |  |  |  |  |  |
| Qf3 | ? | -0.9 ±0.7 | -0.9 ±0.7 |  |  |  |  |  |  |

### White after 1.e4 c5, against 2.Nf3

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nc3 | ? | ? | 0.2 ±0.6 | 0.5 ±0.5 | 0.6 ±0.5 | 0.1 ±0.4 | 0.3 ±0.4 | 0.9 ±0.5 | 1.0 ±0.7 |
| Bc4 | ? | -1.3 ±0.7 | -1.6 ±0.6 | -1.1 ±0.5 | -1.0 ±0.4 | -1.4 ±0.4 | -0.9 ±0.4 | -0.6 ±0.6 |  |
| d4 | ? | 0.2 ±0.7 | -0.4 ±0.7 | 0.2 ±0.5 | 0.6 ±0.4 | 0.3 ±0.4 | 0.6 ±0.4 | 0.8 ±0.5 | 0.8 ±0.7 |
| c3 | ? | ? | ? | 1.1 ±0.6 | 1.2 ±0.5 | 1.0 ±0.5 | 1.5 ±0.5 | 1.4 ±0.6 | 1.3 ±0.7 |
| f4 |  | ? | ? | -0.4 ±0.7 | -0.3 ±0.6 | -0.9 ±0.5 | -0.4 ±0.4 | -0.3 ±0.6 |  |
| d3 | ? | ? | ? | -1.1 ±0.7 | -1.0 ±0.7 | -1.1 ±0.6 |  |  |  |

### White after 1.d4 d5, against 2.c4

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bf4 | ? | -0.1 ±0.9 | -1.0 ±0.7 | -0.4 ±0.6 | -0.4 ±0.5 | -0.2 ±0.5 | -0.4 ±0.6 | -0.5 ±0.7 | 0.6 ±1.0 |
| Nf3 | ? | -1.0 ±0.9 | -1.7 ±0.7 | -1.3 ±0.6 | -0.9 ±0.5 | -0.7 ±0.5 | -0.3 ±0.5 | 0.3 ±0.6 | 0.0 ±0.7 |
| e3 | ? | -1.4 ±0.9 | -2.1 ±0.8 | -1.7 ±0.7 | -1.1 ±0.6 | -0.8 ±0.7 | 0.0 ±0.8 | ? | ? |
| Nc3 | ? | -0.8 ±0.9 | -1.1 ±0.7 | -1.4 ±0.7 | -1.4 ±0.6 | -1.0 ±0.6 | -0.2 ±0.7 | -0.6 ±0.9 | ? |
| e4 | ? | ? | -1.8 ±1.0 | -1.6 ±0.9 | -1.3 ±0.8 | -0.3 ±0.8 | -0.3 ±0.9 | ? |  |
| Bg5 |  |  |  |  |  | 1.2 ±1.1 | 0.7 ±1.0 | ? | ? |

### White after 1.d4 Nf6, against 2.c4

| Choice | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nf3 | ? | ? | ? | 0.8 ±0.8 | 0.9 ±0.6 | 1.1 ±0.6 | 0.9 ±0.5 | 1.5 ±0.6 | 0.9 ±0.6 |
| Bf4 | ? | ? | ? | 1.1 ±0.8 | 0.9 ±0.7 | 1.0 ±0.6 | 1.0 ±0.6 | 1.6 ±0.8 | 0.9 ±0.7 |
| Nc3 | ? | ? | ? | 1.8 ±0.8 | 1.6 ±0.8 | 2.0 ±0.7 | 1.8 ±0.6 | 2.3 ±0.8 | 1.8 ±0.8 |
| e3 | ? | ? | ? | ? | -0.1 ±0.8 | 0.2 ±0.8 | 0.1 ±0.7 | 0.4 ±0.8 |  |
| Bg5 | ? | ? | ? | ? | 1.1 ±0.8 | 1.0 ±0.7 | 1.0 ±0.7 | 1.4 ±0.8 | 0.7 ±0.8 |

Unshrunk estimates, standard errors and sample sizes are in
[estimates.csv](phase_2/estimates.csv).

## Where the three methods disagree

- **Raw:** average score with each choice.
- **No player effects:** also allows for Elo, color, time control and practice.
- **Player effects:** also compares each player only with themselves. This is the main model.

Average difference from the reference in points, over choices with enough data. Two methods
disagree if they differ significantly and by at least 1 point.

| Node | Choices | Raw | No player effects | Player effects | Raw disagrees | No player effects disagrees |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 28 | 0.3 | 0.7 | 1.2 | 10 | 1 |
| Black vs 1.e4 | 60 | 1.1 | 1.4 | 2.0 | 12 | 7 |
| Black vs 1.d4 | 66 | 1.4 | 1.6 | 1.4 | 7 | 2 |
| White after 1.e4 e5 | 46 | 0.1 | 0.2 | 0.3 | 6 | 3 |
| White after 1.e4 c5 | 36 | 0.3 | 0.3 | 0.0 | 2 | 4 |
| White after 1.d4 d5 | 36 | -0.6 | -0.4 | -0.7 | 4 | 7 |
| White after 1.d4 Nf6 | 27 | 0.9 | 1.1 | 1.2 | 5 | 3 |

- In total, raw scores disagree with the main model for 46 of 299 choices, and the model without
  player effects for 27.
- Raw scores mislead most below 1000. There 1.Nf3 looks worse than 1.e4 (-1.0 under 800), but the
  same players do better with it (+2.5). Most of that gap closes once Elo and practice are
  allowed for.
- At 2200+ it goes the other way. 1...c5 against 1.d4 looks 2.4 points better than 1...d5, but
  within players the gap is 0.1.

## Switchers

A switch is a player's first game with a move after at least 20 games at that node without it.
The table shows score minus expected score, in points, for switches where the player went on to
play the new move at least 20 times.

| Node | Switches | 11 to 20 games before | Last 10 before | First 10 after | Later |
| --- | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 10,108 | -0.5 ±0.3 | -1.3 ±0.3 | 1.6 ±0.3 | -0.6 ±0.2 |
| Black vs 1.e4 | 11,061 | 0.0 ±0.3 | -1.4 ±0.3 | 1.4 ±0.3 | -0.2 ±0.2 |
| Black vs 1.d4 | 3,706 | -0.7 ±0.5 | -1.4 ±0.5 | 0.6 ±0.5 | -0.9 ±0.3 |
| White after 1.e4 e5 | 2,645 | 0.5 ±0.6 | -1.2 ±0.6 | 1.6 ±0.6 | -0.2 ±0.4 |
| White after 1.e4 c5 | 777 | -0.5 ±1.1 | -2.7 ±1.0 | 0.1 ±1.1 | -1.7 ±0.8 |
| White after 1.d4 d5 | 1,134 | 1.4 ±0.9 | 1.8 ±0.9 | 1.0 ±0.9 | 0.9 ±0.6 |
| White after 1.d4 Nf6 | 295 | 1.3 ±1.8 | -0.4 ±1.8 | 0.5 ±1.7 | -0.7 ±1.2 |

- Players tend to switch after a bad run and then do well for 10 games. Both are partly
  selection: a bad run prompts the switch, and a good start is why they keep the move.
- Later games are the fairest comparison. They are about the same as, or below, the games well
  before the switch. So there is no sign of a lasting gain from switching in general. This mixes
  switches in every direction, including to moves that the main model rates lower.
- Most switches are not kept up: about 900,000, against 30,000 that are. Those first games score
  worse, but players also stop after losses, so that number can't be read as the cost of trying
  something new.

## Checks

- Split and summed games are complete, and on the 5% sample the sums match the separately built
  decisions table for all 533,101 player, node and choice combinations.
- All three estimators give the same answers as pyfixest.
- The 5% sample and the full data agree as closely as their standard errors predict.
- Practice: added after seeing that most alternatives beat the most common move, because players
  have far more practice with that one. Without the practice term, estimates typically move by
  0.1 points, and by 0.6 or less for 90% of them. The pattern stays.

## Limits

- Players choose when to play a side line and when to drop it, and both depend on recent results.
  Player effects do not remove that.
- A less common move may score better because opponents know it less. That gain would shrink if
  everyone played it.
- Prior games are counted from 1 June 2025 only, so practice is understated for everyone.
- With 299 estimates, some intervals will miss the truth by chance.

## Next

Phase 3 freezes these estimates and tests them on September: does advice for each Elo band beat
one overall effect per choice? The spreads suggest the gain will be modest. Choices differ by
about 1 point overall (standard deviation), while one choice varies by 0.2 to 0.5 points between
bands.
