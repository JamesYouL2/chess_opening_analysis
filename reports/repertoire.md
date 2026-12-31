# The best opening moves, in two short lists

Points per 100 games over the usual move at each position, comparing players with themselves, at
all ratings together. "New" is fewer than 10 earlier games with the move since the start of the
data, "specialist" is 30 or more. The search used July and August 2025. May 2025, which nothing
else used, shows whether it holds.

| Position | New: move | Search | May | Specialist: move | Search | May |
|---|---|---|---|---|---|---|
| White, move 1 | 1.c4 | +1.3 | +1.2 | **1.b4** | +3.3 | +2.8 |
| | | | | or 1.c4 | +1.6 | +1.3 |
| White after 1.e4 e5 | 2.d4 | +0.6 | +0.4 | 2.d4 | +1.7 | +2.0 |
| White after 1.e4 c5 | 2.c3 | +1.1 | +0.6 | 2.c3 | +1.1 | +0.8 |
| White after 1.d4 Nf6 | 2.Nc3 | +2.0 | +1.0 | 2.Nc3 | +1.4 | +0.7 |
| White after 1.d4 d5 | 2.c4, the usual move | | | 2.c4, the usual move | | |
| Black against 1.e4 | 1...c6 | +2.0 | +1.6 | 1...c6 | +2.3 | +2.4 |
| Black against 1.d4 | 1...c5 | +2.6 | +2.4 | 1...e5 | +3.4 | +3.5 |

The usual moves are 1.e4, 1...e5, 1...d5, 2.Nf3 after 1.e4, and 2.c4 after 1.d4.

- **Near ties.** When new, 1.d4 is as good as 1.c4, and 1...c5 as good as 1...c6 against 1.e4. For
  specialists against 1.e4, 1...e6 and several others are close to 1...c6.
- **2.Nc3 after 1.d4 Nf6 is the least certain.** Its edge halved in May. For specialists the 95%
  interval there includes zero (-0.1 to 1.6).

These were checked again with nine months and 2026: see [specialists](specialists.md).

## Rare moves

27 different moves played in 0.2% to 2% of games were tested. Rarer moves needed more evidence: 99%
probability of beating the best common move in the search, then 95% from May alone.

- **1.b4 is the only one that passed, and only for specialists.** May gives it a 99.95% probability
  of beating 1.c4 (interval of its edge: 2.0 to 3.6).
- **For players new to it, 1.b4 is worth nothing:** 0.0 in the search and -0.4 in May.
- **No rare move is better for new players.** Several are clearly worse, such as 1.g4 (-2.1) and
  1.f4 (-1.2).

## How far to trust this

- **The specialist list is not a forecast of what practice brings.** People stay with moves that
  suit them. About 2,000 players are behind the 1.b4 result, and some of the same people play in
  May, so it shows that their results last, not that others would match them. Phase 2 found that
  players who switched and kept a new move did no better later.
- **"New" is not always new.** Games before the data starts are unknown.
- **The lists are not one plan.** White's later moves only matter after 1.e4 or 1.d4.
- **Ratings matter little:** see the split at 1600 in [punishable.md](punishable.md), which also says
  which of these moves can be punished.

## Method

A Bayesian model per position and list: each move's edge is the average for moves other than the
usual one, plus a part for its popularity, the rating band, and the move itself. Noisy results are
pulled towards that average, so rare moves need stronger results to stand out. The rules were set
in `config.every.toml` before any result for rare moves, except that May replaced October 2025,
which the dataset does not have. That was changed before the search had results.

`repertoire/moves.csv` has the search, `repertoire/confirm/` the May results, and
`below_1600.csv` and `from_1600.csv` the split.
