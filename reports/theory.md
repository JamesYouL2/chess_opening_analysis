# Do openings with less theory score better?

**Not by themselves.** Among 45 common moves, how much theory a move has says almost nothing about
how well it scores. For specialists, less *popular* moves do score better.

This was a quick look at results that were already known, not a planned test.

## What was compared

- **Theory:** the number of named lines after a move in
  [Lichess's list of openings](https://github.com/lichess-org/chess-openings), from 0 to about
  2,000.
- **Results:** points per 100 games over the usual move at the same position, from the
  [lists of best moves](repertoire.md). New is fewer than 10 earlier games with the move, and
  specialist is 30 or more.
- **Moves:** those played in at least 2% of games at the seven positions.

## Results

Change in points per 100 games, with 95% intervals:

| | New, Jul-Aug | New, May | Specialist, Jul-Aug | Specialist, May |
|---|---:|---:|---:|---:|
| Half the theory | -0.05 ± 0.12 | -0.04 ± 0.11 | +0.05 ± 0.11 | +0.03 ± 0.11 |
| Half the theory, same popularity | -0.11 ± 0.21 | -0.07 ± 0.17 | -0.10 ± 0.13 | -0.16 ± 0.14 |
| Half the popularity, same theory | +0.13 ± 0.39 | +0.06 ± 0.34 | **+0.36 ± 0.22** | **+0.46 ± 0.24** |

At the same popularity, less theory tends to go with slightly *worse* results. That is clear in
only one of the four columns.

## Why it can look true

The usual moves (1.e4, 1...e5, 1...d5) have the most theory, and many others beat them. But moves
with little theory go both ways:

| Move | Named lines | New | Specialist |
|---|---:|---:|---:|
| 1.d4 Nf6 2.Nc3 | 13 | +2.0 | +1.4 |
| 1.d4 Nf6 2.Bf4 | 1 | +1.1 | +1.1 |
| 1.e4 c5 2.c3 | 13 | +1.1 | +1.1 |
| 1.d4 d5 2.e3 | 3 | -1.2 | -1.1 |
| 1.d4 d5 2.Nc3 | 11 | -1.1 | -0.9 |
| 1.e4 c5 2.Bc4 | 1 | -1.2 | -0.6 |

And 1.e4 c5, with 410 named lines, scores +1.9 for new players.

A player can still avoid a lot of theory without losing points, by choosing the right moves.
1...c6 has 110 named lines against 1,033 for 1...e5, and scores 2.0 points better for new players.

## Limits

- Named lines are a rough measure. They follow one move order, and do not show how much a player
  must know to survive.
- Good moves attract theory, so little theory can be a sign of a weaker move.
- 45 moves are few, and they are not independent.

[moves.csv](theory/moves.csv) has every move and [slopes.csv](theory/slopes.csv) the table above. To
repeat it: `uv run chess-opening-theory`.
