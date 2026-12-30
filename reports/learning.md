# Which openings teach the most?

**The test did not show that any opening teaches more than another.** Players who took up 1...c6
did slightly better afterwards in their other games, but they were already doing better before they
switched. Between 1.d4 and 1.c4 there was no clear difference.

## What was tested

An opening's own results say how good it is, not what it teaches. So this follows players who took
up a move they had hardly played before (June and July 2025, rated blitz), and measures only games
the move cannot reach: games with the other color, and against other first moves.

Players who change openings may also study more, so they are compared only with others who took up
something new at the same point. The comparison allows for rating, recent progress, the usual move
before, the month and the number of games. Results are in rating points, over the 60 days after the
switch. The rules were fixed before any result was seen.

## The two main questions

| Question | Month before the switch | 60 days after | 97.5% interval | Answer |
|---|---:|---:|---:|---|
| 1...c6 against the average of 1...e5, c5, e6 and d5 | +9.6 | +7.5 | +2.4 to +12.6 | Differed already before the change |
| 1.d4 against 1.c4 | -1.9 | -5.3 | -11.2 to +0.6 | No clear difference |

The test was sensitive enough to find differences of 7 to 8 rating points, so large differences
between these openings are unlikely.

## By move taken up

Each number compares a move with the average of the moves in its group.

| Position | Move | Players | Month before | 60 days after | Standard error (after) |
|---|---|---:|---:|---:|---:|
| Against 1.e4 | 1...c6 | 1,797 | +7.7 | +6.0 | 1.8 |
| | 1...c5 | 2,537 | +5.4 | +5.1 | 1.6 |
| | 1...e6 | 2,263 | -0.3 | -0.4 | 1.7 |
| | 1...e5 | 2,194 | -5.0 | -4.3 | 1.7 |
| | 1...d5 | 1,923 | -7.7 | -6.4 | 1.8 |
| First move | 1.c4 | 1,955 | +3.3 | +5.1 | 1.7 |
| | 1.Nf3 | 2,160 | +1.6 | +1.3 | 1.7 |
| | 1.d4 | 4,367 | +1.4 | -0.3 | 1.7 |
| | 1.e4 | 2,765 | -6.2 | -6.1 | 2.0 |

Against 1.e4 the order is the same before and after the switch. That is what one would see if the
move says something about the player, and not if it teaches them something.

Against 1.d4 (a secondary question), 1...d5 did not differ clearly from the average of the other
replies: +0.4, with a standard error of 2.6. 1...c5 was +1.2, with a standard error of 3.2.

## Limits

- These are comparisons between players who chose for themselves, not an experiment.
- Two months is short. An opening could teach something that takes longer to show.
- Only 30% to 46% of later games at that point still had the new move, so many players hardly kept
  it up. Lasting use could matter more than this shows.
- The check on the month before is strict. Stronger players choose different moves, which by itself
  creates a gap there (about 3.5 points in a simulation). So a gap is held against an opening only
  if it is significant and at least half as large as the gap afterwards. That second condition was
  added after the simulation and before any real result. The gap for 1...c6 is larger than the one
  afterwards, so the answer does not depend on it.
- The later games run into September 2025, the holdout month of the main plan. This is a different
  question, and the rules of Phase 5 were already fixed.

Full numbers: [answers.json](learning/answers.json) and [moves.csv](learning/moves.csv). To repeat
it: [learning.yml](../.github/workflows/learning.yml).
