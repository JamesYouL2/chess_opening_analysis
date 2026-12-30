# Phase 5: does style change which choices are best?

## Answer

**Phase 5 does not pass.** Style has a real effect on which opening choices score best, but it is
far too small to matter. Letting style change the recommendation is predicted to add 0.015 points
per 100 games. The rule asked for at least 0.5.

So the player report in Phase 6 uses the same list of moves for every style.

## The four rules

All four had to hold. They were fixed before September was read for this test.

| Rule | Result | Holds |
| --- | --- | --- |
| Lower error on September than Elo alone, 95% interval above zero | +0.0032 points² per game (0.0009 to 0.0056) | yes |
| Better than 95% of 200 placebos, with styles swapped between players of similar Elo | better than all 200 | yes |
| The top pick gains at least 0.5 points per 100 games over the pick from Elo alone | **0.015** | **no** |
| Predicted effects have the right size (slope near 1) | 0.89 (0.60 to 1.18) | yes |

For scale, choices and Elo together lower the squared error by 0.192. Style adds 0.003 to that,
which is under 2% more.

The style model picks a different move in 12% of games. Even there, the move it picks is hardly
better than the other one.

## Why this is not just too little data

The test was simulated on the training months first. With style effects large enough to be worth
0.5 points or more, it found them in all 20 simulations. With no style effects, it reported some in
1 of 20. The effects it did find on September are about the size the model predicted, so the small
gain is a measurement and not a failure to see something larger.

## By position

| Position | Players | Lower error (points²) | Standard error | Gain of the top pick, points per 100 games |
| --- | ---: | ---: | ---: | ---: |
| Black against 1.e4 | 125,519 | +0.0074 | 0.0026 | 0.022 |
| Black against 1.d4 | 117,720 | +0.0001 | 0.0038 | 0.023 |
| White, first move | 87,707 | +0.0013 | 0.0013 | 0.009 |
| White after 1.e4 e5 | 74,116 | +0.0003 | 0.0042 | 0.010 |
| White after 1.e4 c5 | 65,741 | +0.0112 | 0.0073 | 0.011 |
| White after 1.d4 d5 | 35,861 | -0.0020 | 0.0036 | 0.001 |
| White after 1.d4 Nf6 | 25,115 | +0.0008 | 0.0044 | 0.000 |

Only the replies to 1.e4 show a clear effect by themselves. The clearest pattern there is that
players with a forcing style (axis 1 of [Phase 4](phase_4.md)) do slightly better with 1...e5 than
with the alternatives: by 0.1 to 0.3 points per 100 games for each standard deviation of style.

## Method

- **Style** comes from June's games with the other color, so that it describes the player and not
  the opening.
- **Model:** the effects by Elo band from Phase 2, plus an effect of each of the four style axes on
  each choice, pulled towards zero. Cross-validation over players on July and August chose how
  strongly. Both models were fitted to the same 318,578 players with a style score.
- **September** was used once before, in Phase 3. This was its last planned use for comparing
  models.
- **One rerun:** the first run crashed while saving its verdict, before any September result was
  shown or kept. The second used the same rules, seed and models, and its training results were
  identical.

## Limits

- This covers four broad style axes from the first 15 moves of blitz games. A different description
  of style could matter more.
- It says which choices score best for whom, not which ones a player will enjoy or keep playing.
- Players chose their own openings, so these are comparisons and not proof of cause.

Full numbers: [holdout.json](phase_5/holdout.json), [nodes.csv](phase_5/nodes.csv),
[effects.csv](phase_5/effects.csv), [train.json](phase_5/train.json) and
[power.csv](phase_5/power.csv). To repeat it: [phase-5.yml](../.github/workflows/phase-5.yml).
