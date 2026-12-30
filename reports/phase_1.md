# Phase 1: full data and feasibility

## Answer

With every player and one training month, 52 of 63 node and Elo band combinations can detect a
2-point effect, and 32 can detect a 1-point effect. That is enough to start Phase 2.

Usable means at least one choice reaches 80% power at the 5% level. One point is 0.01 of score.
The 2-point rule was set before any results were seen. The first run, on 5% of players, found
only 6 usable combinations, so the sample was raised to everyone.

| Node | Usable for 2 points | Usable for 1 point |
| --- | --- | --- |
| White move 1 | all bands | all bands |
| Black vs 1.e4 | all bands | 800 and up |
| Black vs 1.d4 | 800 and up | 1000 and up |
| White after 1.e4 e5 | under 2200 | 800 to 1999 |
| White after 1.e4 c5 | 1000 and up | 1400 to 1799, 2.Bc4 only |
| White after 1.d4 d5 | 1000 and up | none |
| White after 1.d4 Nf6 | 1600 and up | none |

These are statements about precision only. No estimated effect of any opening has been looked at.

## Data

Rated blitz games from June to September 2025, without bots or games under 5 full moves.

| Month | Role | Games | Player-games |
| --- | --- | ---: | ---: |
| June | H, history | 41,756,532 | 83,513,064 |
| July | T1, train | 42,807,197 | 85,614,394 |
| August | T2, train | 42,388,466 | 84,776,932 |
| September | V, holdout | 40,126,532 | 80,253,064 |

This phase uses July results, with June only to count each player's earlier games. September
has only been counted; no result by choice has been looked at in any month.

June and July together have 1,578,917 players and 200,676,187 decisions. There are no duplicate
rows, no wrong prior counts and no lost first moves. For the players in the 5% sample, July decisions
are identical in both data sets.

## Players with 2+ choices, 10+ games each, July

| Node | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 925 | 2,378 | 3,941 | 5,645 | 6,555 | 7,961 | 8,300 | 5,733 | 3,595 |
| Black vs 1.e4 | 670 | 2,410 | 4,126 | 6,644 | 8,612 | 9,894 | 8,206 | 4,980 | 2,390 |
| Black vs 1.d4 | 95 | 465 | 966 | 1,932 | 3,186 | 4,518 | 4,680 | 3,139 | 1,550 |
| White after 1.e4 e5 | 410 | 1,423 | 2,554 | 3,250 | 3,599 | 3,280 | 2,042 | 722 | 186 |
| White after 1.e4 c5 | 0 | 7 | 52 | 234 | 713 | 1,453 | 1,732 | 876 | 310 |
| White after 1.d4 d5 | 91 | 327 | 633 | 844 | 1,023 | 1,213 | 1,010 | 545 | 265 |
| White after 1.d4 Nf6 | 2 | 4 | 22 | 63 | 138 | 294 | 517 | 539 | 401 |

Bands are 200 points wide and labelled by their lower end. A player's band is their median July
Elo. Choices under 2% share in a band are grouped as "other" and not counted.

## Choices with 80% power for 2 points

Choices that pass, out of those compared with the most common choice in the band.

| Node | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 3/3 | 3/3 | 3/3 | 4/4 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Black vs 1.e4 | 3/7 | 7/7 | 6/6 | 7/7 | 7/7 | 7/7 | 6/6 | 7/7 | 7/7 |
| Black vs 1.d4 | 0/6 | 5/7 | 6/6 | 8/8 | 8/8 | 9/9 | 8/8 | 8/8 | 6/7 |
| White after 1.e4 e5 | 4/6 | 6/7 | 7/7 | 6/6 | 5/5 | 5/5 | 4/4 | 4/4 | 0/4 |
| White after 1.e4 c5 | 0/8 | 0/10 | 2/9 | 4/6 | 5/6 | 6/6 | 5/5 | 5/5 | 1/3 |
| White after 1.d4 d5 | 0/7 | 0/6 | 4/5 | 4/5 | 4/5 | 4/6 | 4/6 | 2/6 | 1/4 |
| White after 1.d4 Nf6 | 0/9 | 0/9 | 0/7 | 0/5 | 0/5 | 3/5 | 3/5 | 2/5 | 1/4 |

## Smallest detectable effect, in points

The typical (median) choice in each cell, at 80% power. Smaller is better.

| Node | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 1.5 | 1.0 | 0.8 | 0.8 | 0.7 | 0.6 | 0.6 | 0.7 | 0.7 |
| Black vs 1.e4 | 2.0 | 1.2 | 0.8 | 0.8 | 0.7 | 0.6 | 0.6 | 0.8 | 1.3 |
| Black vs 1.d4 | 2.6 | 1.7 | 1.2 | 1.1 | 1.0 | 0.9 | 0.9 | 1.2 | 1.6 |
| White after 1.e4 e5 | 2.0 | 1.3 | 1.2 | 1.0 | 0.8 | 0.8 | 0.9 | 1.5 | 2.7 |
| White after 1.e4 c5 | 9.1 | 5.3 | 3.3 | 1.8 | 1.3 | 1.1 | 1.0 | 1.6 | 2.1 |
| White after 1.d4 d5 | 4.4 | 2.5 | 1.7 | 1.5 | 1.4 | 1.5 | 1.8 | 2.7 | 3.1 |
| White after 1.d4 Nf6 | 14.5 | 8.6 | 4.7 | 2.9 | 2.2 | 1.9 | 1.9 | 2.2 | 2.6 |

## How the simulation was done

It keeps July's real players, choices, game order and prior counts, and draws made-up results
from a fitted expected score plus a known effect. The Phase 2 regression then tries to find that
effect. 200 simulations for each of 366 choices, 5% two-sided tests.

| Injected effect | Average estimate | How often found | Choices with 80% power |
| ---: | ---: | ---: | ---: |
| 0 points | 0.0 | 5% | 0 of 366 |
| 1 point | 1.0 | 53% | 108 of 366 |
| 2 points | 2.0 | 79% | 244 of 366 |

These assume players differ by 3 points (standard deviation) in how much a choice suits them.
Without that spread, 247 choices pass at 2 points instead of 244, and 121 at 1 point instead
of 108.

The simulation looks realistic: its standard errors are typically within 1% of those from the
real July results. The regression code gives the same answers as pyfixest. The fitted expected
score is within about 0.1 points of the actual score in every tenth of its range.

## Adding August

Projected by assuming standard errors shrink with the square root of the number of games.
"Cells" are node and band combinations with at least one choice that passes, out of 63.

| Training data | Cells at 2 points | Cells at 1 point | Cells at 0.5 points |
| --- | ---: | ---: | ---: |
| July (now) | 53 | 31 | 9 |
| July and August | 57 | 45 | 21 |

The first row is by the same formula, so it differs slightly from the simulated 52 and 32.

## Recommendation

Go on to Phase 2 with every player, training on July and August.

Limits to keep in mind:

- White after 1.d4 Nf6 is weak below 1600, and all three nodes after 1.e4 c5, 1.d4 d5 and
  1.d4 Nf6 are weak below 1000. Phase 2 should say "not enough data" there.
- 5% of absent effects are still flagged, as expected from a 5% test. Across 366 choices that is
  about 18 false alarms, so the shrinkage planned for Phase 2 is still needed.
- Phase 5 asks for a 0.5-point gain from style. Few single choices can be measured that finely.
  The test averages over many players, so it may still work, but its power should be simulated
  before it is run.
- Power says how small an effect can be detected, not whether it is caused by the opening. The
  estimates in Phase 2 are observational.
