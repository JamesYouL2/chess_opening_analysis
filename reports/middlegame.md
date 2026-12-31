# What decides middlegames: blunders or strategy?

**Mostly blunders, at every level.** At moves 11 to 30, which settle more of the result than any
other stage, single moves that lose two pawns or more account for 25% of who wins. All smaller
losses together, where most planning and strategy would show, account for 12%.

**Strategy matters a little more for stronger players, but still comes second.** The ratio is 2.3 to
1 under 1200 and 1.6 to 1 at 2000 and above. What separates the levels is almost only how much they
blunder: small losses are the same size for all of them.

**Pawn structure on its own says very little** about who wins.

The games are the 19,741 rated blitz games of [critical.md](critical.md), scored by Stockfish 19.
Ranges are 95%.

## What settles the result

| Part of the game | All | Under 1200 | 1200-1599 | 1600-1999 | 2000+ |
|---|---:|---:|---:|---:|---:|
| Ratings, before the game | 3% | 2% | 2% | 3% | 4% |
| Moves 1-10 | 7% | 12% | 8% | 5% | 3% |
| **Moves 11-30: moves losing 2 pawns or more** | **25%** | **24%** | **27%** | **25%** | **22%** |
| **Moves 11-30: all other moves** | **12%** | **10%** | **12%** | **12%** | **13%** |
| Moves 11-30: the clock | 6% | 7% | 6% | 6% | 6% |
| Moves 31 on | 23% | 15% | 21% | 26% | 30% |
| The end itself: resigning, mate or time | 24% | 31% | 25% | 23% | 21% |

These are shares of the differences between results. They count the ending separately, so they are
lower than the ones for the same moves in critical.md.

## What separates the levels

Per 20 moves of one player at moves 11 to 30, while the game is still open:

| | Under 1200 | 1200-1599 | 1600-1999 | 2000+ |
|---|---:|---:|---:|---:|
| Moves losing 2 pawns or more | 3.7 | 2.9 | 2.4 | 1.8 |
| Pawns lost by those moves | 19.0 | 13.2 | 10.1 | 7.0 |
| Pawns lost by moves losing 1 to 2 | 3.3 | 3.3 | 3.1 | 2.7 |
| Pawns lost by smaller losses | 3.0 | 3.2 | 3.2 | 3.2 |

About 95% of the difference between the lowest and the highest group is in the first kind.

## Are the blunders tactical?

About half clearly are. For one set of 988 games, Stockfish played out the best line after the move
and after the best move instead, for at least six half-moves and until no capture came next. A move
counts as tactical if it ends with less material, or allows a forced mate.

| Move loses | Moves | All | Under 1200 | 1200-1599 | 1600-1999 | 2000+ |
|---|---:|---:|---:|---:|---:|---:|
| 2 pawns or more | 1,968 | 54% ± 2 | 58% ± 5 | 58% ± 4 | 52% ± 4 | 46% ± 6 |
| 1 to 2 pawns | 1,780 | 20% ± 2 | 19% ± 6 | 22% ± 4 | 20% ± 3 | 18% ± 5 |
| Less than half a pawn | 1,500 | 6% ± 1 | 8% ± 4 | 7% ± 3 | 6% ± 2 | 4% ± 2 |

The other half of the blunders win nothing within that line: attacks on the king, longer
combinations, and serious positional mistakes. This test cannot tell those apart, so 54% is a lower
limit for tactics.

## Pawn structure

Before move 22, in 47,791 games of the same month:

| Known about the result from | Share |
|---|---:|
| The ratings | 2.5% |
| and the material | 10.4% |
| and isolated, doubled and passed pawns | 10.4% |

- **An extra isolated pawn** costs 1.3 ± 0.4 points per 100 games with equal material.
- **An extra passed pawn** is worth 0.9 ± 0.8 points.
- **Doubled pawns** make no measurable difference (0.2 ± 0.8).
- No level stands out: structure adds about 0.1 points of explained share in each.
- **The position does matter beyond material.** Stockfish's score, with the ratings, explains 20% at
  the same point. The rest of that is activity, king safety and tactics about to happen, not these
  three pawn features.

## Does strategy work by causing blunders?

Partly, perhaps. Players who are half a pawn to one and a half behind throw away a tenth of a win or
more on 6.0% of moves, against 4.4% in level positions. The difference appears at every level (10%
against 8% under 1200, 4.5% against 3.2% at 2000 and above). Harder positions are one explanation;
that the same players were already having a bad game is another.

## Material at move 22

Big mistakes are most common around move 22, which is still a middlegame. Points count a pawn as 1,
a knight or bishop as 3, a rook as 5 and a queen as 9. Each side starts with 39.

| Before move | Points per side | Pawns | Knights and bishops | Rooks | Queens | No queens left | Material level |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 11 | 35.6 | 7.1 | 3.4 | 2.0 | 0.9 | 5% | 64% |
| 16 | 31.8 | 6.6 | 2.6 | 1.9 | 0.9 | 12% | 45% |
| 22 | 26.7 | 5.9 | 1.8 | 1.8 | 0.7 | 23% | 28% |
| 31 | 18.8 | 4.9 | 1.1 | 1.3 | 0.5 | 46% | 17% |

At move 22, one side is ahead by 3 points or more in 32% of games: 54% under 1200, and 19% at 2000
and above.

## Limits

- **Small losses are only a stand-in for strategy.** They also hold minor tactics and the noise in
  Stockfish's scores. A bad plan that ends in a blunder counts as a blunder.
- **Stockfish punishes what people may not.** Its two pawns can be a line that nobody at that level
  would find.
- **Only three pawn features were tested.** Space, weak squares and pawn breaks were not.
- **Blitz only.** With more time there should be fewer blunders, so strategy may count for more.
- **Added after the first results:** the start and the end in the first table, and winning chances
  in the test of worse positions. In pawns that effect looked larger (15% against 8%), partly because
  scores grow faster in bad positions.

The tables are in [middlegame/](middlegame/), from
[scripts/middlegame.py](../scripts/middlegame.py).
