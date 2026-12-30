# Phase 3: Elo-only holdout test

## Answer

Yes, Elo-specific advice beats one effect per choice on September's games, but only slightly.
Most of the value is in knowing which choices score better at all.

- **Main test: passed.** Effects that vary by Elo band lower the squared error more than one effect
  per choice does. The 95% interval excludes zero. This was the only decision rule, and it was
  committed with the frozen model in `b1d7a4f` before September was read.
- **The choice effects are real in new data.** Predicted differences between a player's choices came
  true on average: the slope of actual on predicted is 1.01 (0.97 to 1.04), where 1 is ideal.
- **In practice the two give almost the same advice.** Their top picks differ in 12 of 58 node and band combinations.
  Averaged over all games, the Elo-specific pick is only 0.07 points better (±0.05), where one
  point is 0.01 of score.
- **A choice a player rarely makes does worse than predicted.** Expect less than the full predicted
  gain from a new move (see "Calibration").

## What was tested

September 2025: 80,253,064 player-games by every player. Earlier months only count prior games.
The comparison uses the 45,095,193 decisions by players who made 2+ choices at a node, and
choices that Phase 2 estimated.

Three predictions of how a player's score differs between their own choices:

1. No difference: expected score only.
2. One effect per choice, the same at every Elo.
3. An effect per choice and Elo band.

All three use the frozen expected scores and practice slopes. The second and third are the same
shrunken model from Phase 2, without and with differences between bands. Intervals come from
drawing players at random 1,000 times.

## Main result

Reduction in squared error per game compared with predicting no difference, in points squared.
Higher is better.

| | Games | One effect | Elo-specific | Elo-specific minus one effect |
| --- | ---: | ---: | ---: | ---: |
| **All positions** | 45.1M | 0.197 | 0.219 | 0.022 (0.018 to 0.026) |
| White move 1 | 16.0M | 0.131 | 0.136 | 0.005 (0.002 to 0.007) |
| Black vs 1.e4 | 13.7M | 0.298 | 0.339 | 0.041 (0.031 to 0.051) |
| Black vs 1.d4 | 5.8M | 0.339 | 0.363 | 0.024 (0.012 to 0.034) |
| White after 1.e4 e5 | 4.9M | 0.073 | 0.101 | 0.028 (0.014 to 0.041) |
| White after 1.e4 c5 | 1.9M | 0.093 | 0.106 | 0.012 (-0.001 to 0.026) |
| White after 1.d4 d5 | 2.0M | 0.049 | 0.072 | 0.023 (0.003 to 0.046) |
| White after 1.d4 Nf6 | 0.7M | 0.127 | 0.124 | -0.003 (-0.019 to 0.015) |
| New players only | 2.4M | 0.196 | 0.223 | 0.027 (0.008 to 0.045) |
| Without the practice term | 45.1M | 0.151 | 0.167 | 0.017 (0.012 to 0.020) |

- Allowing for Elo adds about 11% to what one effect per choice already gains.
- The part that Elo adds is about the right size: its slope is 1.06 (0.95 to 1.16).
- It helps most for Black against 1.e4, where 1...c5, 1...c6 and 1...e6 lose their edge as Elo
  rises. For White after 1.e4 c5 and 1.d4 Nf6, no gain is shown.
- It also holds for players with no games from June to August, whose results could not have
  influenced the model.
- These reductions are tiny next to the randomness of a single game. The model describes averages
  over many games and cannot predict one game.

## Following the advice

Each model's top pick in every band, from choices with enough training data. Effects are measured
within players in September, against the most common choice, and weighted by games.

| | Points above the reference |
| --- | ---: |
| Elo-specific pick, predicted | 1.9 |
| Elo-specific pick, actual | 2.1 ±0.1 |
| One-effect pick, actual | 2.0 ±0.1 |
| Difference between the picks | 0.07 ±0.05 |

Every band's picks are in [advice.csv](phase_3/advice.csv). Single bands are noisy: some picks
after 1.e4 c5 and 1.d4 d5 did no better than the reference.

## Calibration

Each choice's predicted and actual difference from the same player's own average, in points.

| Predicted | Games | Average predicted | Average actual (95% interval) |
| --- | ---: | ---: | ---: |
| below -2.0 | 122,037 | -2.3 | -3.9 (-4.1 to -3.6) |
| -2.0 to -1.0 | 1,096,253 | -1.3 | -2.0 (-2.1 to -1.9) |
| -1.0 to -0.5 | 2,329,469 | -0.7 | -0.8 (-0.9 to -0.8) |
| -0.5 to 0.0 | 22,266,926 | -0.1 | 0.0 (-0.1 to 0.0) |
| 0.0 to 0.5 | 15,406,782 | 0.1 | 0.2 (0.2 to 0.2) |
| 0.5 to 1.0 | 2,293,463 | 0.7 | 0.6 (0.6 to 0.7) |
| 1.0 to 2.0 | 1,378,329 | 1.3 | 0.8 (0.7 to 0.8) |
| above 2.0 | 201,934 | 2.4 | 1.7 (1.5 to 1.8) |

The slope over all games is right, but the ends of the table are not. Choices predicted to be well
below a player's average did even worse, and those predicted well above it gained less: 0.8
instead of 1.3, and 1.7 instead of 2.4.

A choice can only be far from a player's own average if they rarely make it. So both ends say the
same thing: rarely made choices do worse than the model predicts, by about 0.6 to 1.5 points.
Two explanations fit, and this test can't separate them:

- **Familiarity.** Prior games are only counted from June 2025, so years of practice with a main
  move are missing from the model.
- **Stopping after losses.** Players drop a move that starts badly, which leaves rarely made
  choices with worse results.

The Phase 6 report should therefore show the gain from a new move as smaller at first, and not as
the full estimate.

## Limits

- One holdout month, right after the training months. It says nothing about later years.
- September has now been used for the Elo-only model. Phase 5 plans to use it once more, for style.
  Nothing about the model should be changed because of the results above, or that test is weaker.
- These are still observational comparisons. They show that differences between a player's choices
  repeat in new data, not that switching causes the gain.

## Next

Phase 4: measure playing style from June's full games, and keep only the style axes that are
reliable. If none reaches 0.6 split-half reliability, the project ends with the Elo-only model.
