# Is a motif worth playing for, or only a sign of a good position?

## How it is measured

Written and committed before any result from real games was seen.

[Earlier](setups.md) games with a motif, such as a knight outpost, were found to go better. That does not say that the motif helped, as it is easier to get
one when things go well already. Here Stockfish says how good the position was just *before*, and games that were equally good then are compared. Three questions:

1. **Playing it:** does it help to play a motif when it is possible, compared with another move?
2. **Allowing it:** does it cost anything to let the other side have a motif, compared with preventing it?
3. **Plan against weaker plan:** does a side that carries on with a plan do better than one that does not, and does it matter what the other side does?

**Data.** Random rated blitz games from August 2025, a month not used for motifs before, with both players' clocks. They lasted at least 10 moves and the ratings are at
most 400 apart. Stockfish 19 scores every position from after move 10 to after move 20 (100,000 nodes each). About 120,000 games are drawn.

**The expected result** of a position comes from a model of real results, always learned from other games. It knows Stockfish's score, the move number, the
ratings and both clocks. "Points" are results beyond what is expected, per 100 games.

**Each effect is split in two:**

- *What Stockfish sees:* how much the expected result changes with the move.
- *What Stockfish does not see:* how much better the results are than expected from the position *after* the move. This is the part that could make a
  plan good for people beyond being a good move.

### 1. Playing it

- All positions in moves 11 to 20 where the side to move has a legal move that makes the motif. Those who played it are compared with those who played something else.
- Held equal: Stockfish's score before the move (with bends, so that it need not be a straight line), the expected result, the ratings, both clocks, the move number, the color,
  and whether the move played takes something or gives check. For the part that Stockfish does not see, its score and the expected result after the move are used instead.
- 18 of the 23 motifs can be used. Rerouting a knight takes several moves, and trades depend on the other side's reply.
- Better players than their rating suggests may play more motifs. So the second part is also given with the average cost of the side's *other* moves held equal.

### 2. Allowing it

- All positions where the *other* side could make the motif if it were its turn. The side to move either prevents it, so that it is no longer possible on the next
  move, or allows it. Positions in check are left out.
- The same things are held equal. A positive number means that preventing it is better than allowing it.

### 3. Plan against weaker plan

- A side's motif in moves 16 to 20 is *part of a plan* if it follows one of its own motifs of moves 11 to 15 that was found to lead to it
  ([72 pairs](setups.md#do-motifs-form-plans)). Otherwise it is *on its own*. A plan is stronger if more motifs are part of it.
- The start is the position after move 15, and the games are those still going after move 20. Each side's motifs of moves 11 to 15 are held equal.
- Given are the points for each motif that is part of a plan and for each on its own, also with the kinds of motifs of moves 16 to 20 held equal. If plans matter as plans, the
  first should be worth more than the second.
- Then sides are compared directly: a plan against none, and a stronger plan against a weaker one.
- A "weak plan" can also be one that the position does not support. So motif moves are compared with other moves that cost the same by Stockfish: under 0.3 pawns, 0.3 to 1
  and more than 1.

### Tried on made-up games

The method was tried on games where the right answers are known, before it was used on real ones. At first only the expected result was held equal. A motif that
did nothing, but was played more in good positions, then seemed to be worth 3.4 points, as the expected result is only an estimate. That is why Stockfish's score, the
clocks and the ratings are now held equal directly.

Stockfish's scores are estimates too. Scores that are off by 0.2 pawns made the same motif seem worth 1.1 points, and a motif that is only a good move seem to have
0.9 to 1.3 points that Stockfish does not see. Two changes fixed this:

- One position in every sixth game is also scored with 20 times as many nodes, to see how far the scores are off. The same errors are then added once more, and what
  that changes is taken off the results. Results that are not corrected are in the tables as well.
- For the part that Stockfish does not see, only the position after the move is held equal, not the one before it as well.

In 15 sets of 12,000 made-up games with such errors, all six known answers then came out right to within 0.1 points, and the errors given were not too small.

### When does it count?

The games are divided into two halves. A motif counts as helping, or preventing it as helping, only if both halves agree in sign and the two
together pass a 5% false discovery rate. The same rule is used for the part that Stockfish does not see. For question 3 both halves must agree and the effect must be above 2
standard errors. Errors allow for several positions of one game.

- *If the first part is there and not the second,* motifs are worth playing when they are good moves, and no more.
- *If the second part is there too,* plans help people in a way that Stockfish does not show.
- *If neither is there,* the earlier results were only signs of good positions.

**What this cannot show.** A player who chooses a motif may be in better form or know the position better, so these are still comparisons. Stockfish's score
at this depth has some noise, which hides part of how good the position was before. Games that end with the move itself are left out.
