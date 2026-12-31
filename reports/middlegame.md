# What decides games: blunders, strategy or something else?

**Mostly blunders, at every level.** At moves 11 to 30, which settle more of the result than any
other stage, single moves that lose two pawns or more account for 25% of who wins. All smaller
losses together, where most planning and strategy would show, account for 12%.

**Strategy matters a little more for stronger players, but still comes second.** The ratio is 2.3 to
1 under 1200 and 1.6 to 1 at 2000 and above. What separates the levels is almost only how much they
blunder: small losses are the same size for all of them.

**Pawn structure on its own says very little** about who wins.

**Over the whole game, blunders settle a third of the result, quieter moves a quarter and the clock a
fifth.** Endgames matter almost as much as middlegames. The choice of opening hardly matters.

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

## Do players blunder when ahead, level or behind?

**Half of blunders come in even positions, a third when ahead and an eighth when behind.** A loss in
pawns can be harmless, such as trading down into a simpler win. So a blunder here is a move that
throws away 10 points or more of a player's expected score out of 100, in any part of the game. The
model of expected scores also knows how many pieces are left.

| Before the move, expected score | Blunders | All moves | Blunders per 100 moves | 20 points or more lost |
|---|---:|---:|---:|---:|
| Ahead (65% or more) | 36% | 23% | 6.5 | 45% |
| Even (35% to 65%) | 51% | 54% | 4.0 | 51% |
| Behind (35% or less) | 13% | 22% | 2.5 | 5% |

- **Every level looks alike.** The share made when ahead is 35% to 37% in each rating group. The
  number falls: when ahead, from 8.0 per 100 moves under 1200 to 4.9 at 2000 and above.
- **Players who are ahead have more to lose,** and those far behind have less than 10 points left.
  That alone explains part of the pattern, so it does not show that being ahead makes people careless.
- **After a blunder when ahead,** 24% are still ahead, 61% are back to even and 14% are behind.

Counting pawns would mislead. Of moves that lose two pawns or more, these cost less than 5 points:

| Before the move | Share of those moves | Harmless | Harmless captures | Average real cost |
|---|---:|---:|---:|---:|
| Ahead | 31% | 34% | 36% | 15.8 ± 0.4 |
| Even | 43% | 23% | 19% | 12.8 ± 0.4 |
| Behind | 26% | 55% | 52% | 7.0 ± 0.3 |

About a third of them are harmless overall. Captures when ahead are hardly more harmless than other
moves, and those that lose two pawns really cost 17.4 ± 0.8 points, as expected (16.7). So trading
down is not the main reason; most harmless ones are in positions already won or lost. Offering a
trade was not tested separately.

The shares of results in the first table already count only what a move changed in the expected
score. The counts of moves losing two pawns, in the second and third, do include harmless ones.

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

## The whole game

Shares of the differences between results. A blunder here loses 10 points or more of expected score
out of 100. An endgame starts with 19 pieces left, counting pawns and kings. That matches the usual
rule (at most six pieces besides pawns and kings) in 94% of positions.

| | All | Under 1200 | 1200-1599 | 1600-1999 | 2000+ | 2200+ |
|---|---:|---:|---:|---:|---:|---:|
| Rating gap before the game | 3% | 2% | 2% | 3% | 4% | 6% |
| Opening (moves 1-10): blunders | 4% | 7% | 4% | 2% | 1% | 1% |
| Opening: other moves | 2% | 4% | 2% | 2% | 1% | 2% |
| Middlegame: blunders | 18% | 17% | 19% | 18% | 16% | 15% |
| Middlegame: other moves | 13% | 11% | 13% | 14% | 15% | 15% |
| Endgame: blunders | 12% | 9% | 12% | 12% | 12% | 12% |
| Endgame: other moves | 12% | 8% | 11% | 12% | 14% | 14% |
| Clock: time used | 13% | 12% | 11% | 13% | 14% | 15% |
| Clock: losing on time | 7% | 10% | 7% | 7% | 7% | 7% |
| The end: resigning, mate or a draw | 17% | 21% | 18% | 15% | 14% | 14% |
| **All blunders** | **33%** | **33%** | **36%** | **33%** | **30%** | **28%** |

- **Endgames are not a side issue.** 67% of games reach one. In those, endgame moves settle 36% of
  the result, more than the middlegame's 21%.
- **The clock is a fifth of the result.** 24% of games end on time, and in 36% of those the player
  who ran out was level or better on the board.
- **Many blunders go unpunished.** The next move is a blunder too after 28% of blunders, against 3%
  after other moves. Of 200 such pairs, 93% held up with 25 times as much search. Missing a chance is
  as costly as giving one away.
- **A blunder costs 21 points on average,** and a game has 2.9 of them. The loser made at least one in
  83% of games, and more than the winner in 58%.
- **At 2200 and above,** blunders (28% ± 3) and other moves (31% ± 3) settle about the same.

## What is known outside the moves

From 4.2 million games of 58,750 players in July 2025. Each row is beyond the rating gap and color.

| | Share of the result |
|---|---:|
| Rating gap (up to 400 points) | 1.84% |
| Color | 0.13% |
| Opening: the first move of each side | 0.04% |
| Opening: the first three moves of each side | 0.17% |
| Form: rating against the last 100 games | 0.04% |
| Result of the previous game, within an hour | 0.02% |
| Hour of the day | 0.00% |
| The player, beyond the rating | 0.00% |

- **The opening is tiny.** Better single moves gain about 0.7 points per 100 games
  ([lines.md](lines.md)), and a whole repertoire of good moves perhaps 2 to 3.5. Avoiding one average
  blunder every 6 to 11 games is worth as much as such a repertoire.
- **That is not the same as useless.** Among things to know before the game it is about as big as
  color. It is also free once learned, while blunders are hard to stop.
- **Ratings do their job.** Opponents are matched by rating, so the gap says little, and nothing
  measurable is left that is specific to a player.

## Limits

- **Small losses are only a stand-in for strategy.** They also hold minor tactics and the noise in
  Stockfish's scores. A bad plan that ends in a blunder counts as a blunder.
- **Stockfish punishes what people may not.** Its two pawns can be a line that nobody at that level
  would find.
- **Only three pawn features were tested.** Space, weak squares and pawn breaks were not.
- **The end** is mostly positions that were already nearly decided. The model gives the winner less
  than 100% until then, so this part is not a skill of its own.
- **Openings of three moves** only count lines with at least 1,000 games, a third of all games.
- **Blitz only.** With more time there should be fewer blunders, so strategy may count for more.
- **No masters.** 854 games are at 2200 and above, and 200 at 2400 and above.
- **Added after the first results:** the start and the end in the first table, and winning chances
  in the test of worse positions. In pawns that effect looked larger (15% against 8%), partly because
  scores grow faster in bad positions.

The tables are in [middlegame/](middlegame/), from
[scripts/middlegame.py](../scripts/middlegame.py).
