# Phase 1: full data and feasibility

## Answer

With 5% of players and one training month, 6 of 63 node and Elo band combinations can detect a
2-point effect, and none can detect a 1-point effect. More data is needed before Phase 2.

Usable means at least one choice reaches 80% power for a 2-point effect at the 5% level. One
point is 0.01 of score. The rule was set before the results were seen.

| Node | Bands | Comparison |
| --- | --- | --- |
| White move 1 | 1200 to 2199 (five bands) | 1.d4 against 1.e4 |
| Black vs 1.e4 | 1600-1799 | 1...c5 and 1...d5 against 1...e5 |

Black vs 1.d4 and all four White second-move nodes have no usable band.

## Data loaded

June to September 2025: 259 files, 261.6 GB, downloaded and filtered in 98 minutes with no
failures. 2.4 GB is kept.

| Month | Role | Player-games | Players |
| --- | --- | ---: | ---: |
| June | H, history | 4,153,106 | 60,302 |
| July | T1, train | 4,274,555 | 59,143 |
| August | T2, train | 4,233,341 | 58,517 |
| September | V, holdout | 4,024,505 | 58,406 |

Together: 106,135 players and 19,763,009 decisions. No duplicate rows, and every prior count is
correct. All four months were loaded at once rather than July first. September has only been
counted; no result by choice has been looked at in any month.

## Players with 2+ choices, 10+ games each, July

| Node | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 34 | 130 | 195 | 256 | 335 | 383 | 402 | 284 | 156 |
| Black vs 1.e4 | 31 | 122 | 212 | 343 | 416 | 528 | 432 | 250 | 117 |
| Black vs 1.d4 | 5 | 25 | 40 | 96 | 176 | 248 | 238 | 162 | 59 |
| White after 1.e4 e5 | 18 | 81 | 137 | 180 | 188 | 148 | 84 | 38 | 7 |
| White after 1.e4 c5 | 0 | 1 | 4 | 10 | 51 | 56 | 82 | 44 | 17 |
| White after 1.d4 d5 | 4 | 13 | 26 | 41 | 60 | 76 | 43 | 36 | 14 |
| White after 1.d4 Nf6 | 1 | 0 | 0 | 0 | 13 | 23 | 25 | 39 | 26 |

Bands are 200 points wide and labelled by their lower end. A player's band is their median July
Elo. Choices under 2% share in a band are grouped as "other" and not counted.

## Smallest detectable effect, in points

The typical (median) choice in each cell, at 80% power. Smaller is better.

| Node | <800 | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2000 | 2200+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| White move 1 | 7.0 | 4.5 | 3.5 | 3.5 | 3.2 | 3.0 | 2.8 | 2.9 | 3.3 |
| Black vs 1.e4 | 8.6 | 5.2 | 4.3 | 3.3 | 3.0 | 2.8 | 3.1 | 3.4 | 5.4 |
| Black vs 1.d4 | 12.0 | 7.6 | 6.0 | 5.1 | 4.4 | 4.1 | 4.1 | 5.1 | 6.8 |
| White after 1.e4 e5 | 9.6 | 5.2 | 5.3 | 4.1 | 3.4 | 3.8 | 4.4 | 6.7 | 13.2 |
| White after 1.e4 c5 | 38.6 | 22.5 | 14.4 | 8.0 | 5.9 | 5.0 | 4.8 | 7.6 | 9.6 |
| White after 1.d4 d5 | 15.6 | 11.5 | 7.6 | 7.1 | 6.0 | 6.4 | 8.1 | 9.8 | 12.6 |
| White after 1.d4 Nf6 | 46.6 | 30.3 | 18.5 | 13.5 | 9.6 | 9.0 | 8.9 | 9.0 | 10.5 |

## How the simulation was done

It keeps July's real players, choices, game order and prior counts, and draws made-up results
from a fitted expected score plus a known effect. The Phase 2 regression then tries to find that
effect. 200 simulations for each of 363 choices, 5% two-sided tests.

| Injected effect | Average estimate | How often found | Choices with 80% power |
| ---: | ---: | ---: | ---: |
| 0 points | 0.0 | 6% | 0 of 363 |
| 1 point | 1.0 | 10% | 0 of 363 |
| 2 points | 2.0 | 22% | 7 of 363 |

These assume players differ by 3 points (standard deviation) in how much a choice suits them.
Without that spread, 9 choices pass instead of 7.

The simulation looks realistic: its standard errors are within 1% of those from the real July
results. The regression code gives the same answers as pyfixest. The fitted expected score is
within 0.5 points of the actual score in every tenth of its range.

## What more data would do

Projected by assuming standard errors shrink with the square root of the number of games.
"Cells" are node and band combinations with at least one choice that passes, out of 63.

| Training data | Cells at 2 points | Choices at 2 points | Cells at 1 point | Cells at 0.5 points |
| --- | ---: | ---: | ---: | ---: |
| July, 5% of players (now) | 6 | 6 | 0 | 0 |
| July and August, 5% | 17 | 28 | 0 | 0 |
| July and August, 20% | 40 | 162 | 17 | 0 |
| July and August, everyone | 59 | 296 | 46 | 22 |

The first row is by the same formula, so it differs slightly from the simulated count of 7.

## Recommendation

**Update:** decided to use every player instead of 20%. Only June keeps full move lists, and each
month is stored as a GitHub release (see the README). The feasibility check has not been rerun on
that data yet.

Raise the sample from 5% to 20% of players and extract the four months again. The sample is
nested, so today's players stay in it. Expect about 100 minutes of downloading and about 10 GB
kept. The feasibility step needs less memory per game first: it peaked at 1.9 GB on 5%.

Do this before Phase 2, because changing the sample after seeing results would weaken the test.

Even then, some limits remain:

- White after 1.d4 Nf6 and the lowest and highest bands will stay weak.
- Phase 5 asks for a 0.5-point gain from style. Differences that small are not detectable for a
  single choice at 20%. The Phase 5 test averages over many players, so it may still work, but
  its power should be simulated before it is run.
- About 6% of absent effects are still flagged. With hundreds of choices, that is many false
  alarms, so the shrinkage planned for Phase 2 is essential.
