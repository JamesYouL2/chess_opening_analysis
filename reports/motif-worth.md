# Is a motif worth playing for, or only a sign of a good position?

## The answer

**Motifs are worth playing for, but only about half as much as they seemed to be.** Between equally good positions, playing one of the nine best motifs gives 0.7 to 1.9 points more per 100
games than the other moves people chose. Much of the rest of the earlier gains came from positions that were good already.

- **Rooks on open files and castling are simply good moves.** Stockfish sees all of their gain.
- **Attacking motifs help people more than Stockfish says.** A kingside break, a rook on the 7th and a battery at the king are no better than other moves, or hardly, by
  Stockfish's score, but do 1.5 to 1.9 points better. A knight outpost has some of both.
- **Allowing a motif costs almost nothing through the motif itself.** The other side plays it at once in only 2% to 21% of cases. What does help is a move that stops pawn breaks and
  advances on the wings (0.8 to 1.1 points).
- **A plan is worth no more than its motifs.** A motif that follows up an earlier one does as well as the same motif on its own (+0.0 ± 0.2). Having a plan
  against an opponent without one was not clearly better either (+0.6 ± 0.3).

So: play the motif when the position offers it and the move is sound. Nothing here says that it must belong to a longer plan.

## Results

113,197 games from August 2025 and 2.2 million positions. "±" is one standard error. Judged by [the rules](#when-does-it-count), which were set first.

### Does it help to play a motif?

Points for playing it when it is possible, against other moves from equally good positions. Bold passes the rule.

| Motif | Played when possible | Points | What Stockfish sees | What it does not |
| --- | ---: | ---: | ---: | ---: |
| knight outpost | 17% | **+1.9 ± 0.4** | +0.9 ± <0.1 | **+1.0 ± 0.4** |
| rook to the 7th | 4% | **+1.8 ± 0.5** | -0.1 ± 0.1 | **+1.9 ± 0.5** |
| battery at the king | 8% | **+1.7 ± 0.4** | +0.2 ± 0.1 | **+1.5 ± 0.4** |
| kingside break | 3% | **+1.5 ± 0.4** | -0.4 ± 0.1 | **+1.9 ± 0.4** |
| castling | 21% | **+1.2 ± 0.2** | +1.6 ± <0.1 | -0.2 ± 0.2 |
| rook to an open file | 11% | **+1.1 ± 0.2** | +1.3 ± <0.1 | -0.2 ± 0.2 |
| three pieces at the king | 16% | **+1.1 ± 0.4** | +0.2 ± 0.1 | +0.9 ± 0.4 |
| fianchetto | 11% | +0.9 ± 0.4 | +1.4 ± <0.1 | -0.4 ± 0.4 |
| rook to a half-open file | 6% | **+0.8 ± 0.2** | +0.9 ± <0.1 | -0.1 ± 0.2 |
| heavy pieces doubled | 7% | **+0.7 ± 0.3** | +0.3 ± <0.1 | +0.4 ± 0.3 |
| pawn storm | 8% | +0.6 ± 0.3 | +0.2 ± <0.1 | +0.4 ± 0.3 |
| central break | 4% | +0.2 ± 0.2 | -0.7 ± <0.1 | **+0.9 ± 0.2** |
| queenside break | 3% | +0.2 ± 0.4 | 0.0 ± <0.1 | +0.2 ± 0.4 |
| queenside expansion | 3% | -0.1 ± 0.3 | +0.4 ± <0.1 | -0.5 ± 0.3 |
| rook lift | 3% | -0.3 ± 0.3 | -0.3 ± <0.1 | 0.0 ± 0.3 |
| passed pawn | 12% | -0.3 ± 0.3 | -0.6 ± <0.1 | +0.3 ± 0.3 |
| advance in front of the king | 3% | -0.4 ± 0.3 | -0.6 ± <0.1 | +0.2 ± 0.3 |
| minority attack | 2% | -0.4 ± 0.8 | +0.2 ± 0.1 | -0.6 ± 0.8 |

- **Nine of 18 motifs help,** and five have something that Stockfish does not see. Four have both: the kingside break, the knight outpost, the rook to the 7th and the battery.
- **A central break is odd:** it costs a little by Stockfish, people do better than that, and it comes out even.
- The part that Stockfish does not see is about the same with the average cost of the side's other moves held equal, so it is not only that better players choose
  these moves. The outpost is the weakest there (+0.7 ± 0.4).
- All nine also pass when only quiet moves are compared, without captures and checks. What Stockfish does not see also stays, except that the outpost then just misses the rule (+0.9 ± 0.4).
  This check was added after the results were seen.
- **These are smaller than the [earlier numbers](setups.md#which-motifs-go-with-better-results),** most of all for three pieces at the king (+5.8 then, +1.1 now). The two are not
  quite the same: those compared whole games, these compare single moves. So "about half" is rough.

### Does it matter to allow one?

Points for preventing a motif that the other side could play next, against allowing it.

| Motif of the other side | Prevented | Played at once if allowed | Points for preventing | What Stockfish sees | What it does not | Points, quiet moves only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| heavy pieces doubled | 9% | 7% | **+1.8 ± 0.2** | +1.6 ± <0.1 | +0.1 ± 0.2 | -0.4 ± 1.0 |
| queenside break | 8% | 3% | **+1.1 ± 0.3** | -0.1 ± <0.1 | **+1.2 ± 0.3** | **+1.5 ± 0.4** |
| battery at the king | 24% | 8% | **+1.1 ± 0.3** | +1.4 ± <0.1 | -0.3 ± 0.3 | +0.5 ± 0.4 |
| rook to an open file | 7% | 11% | +0.9 ± 0.5 | +0.5 ± 0.1 | +0.3 ± 0.5 | +2.9 ± 3.2 |
| queenside expansion | 7% | 3% | **+0.8 ± 0.2** | 0.0 ± <0.1 | **+0.9 ± 0.2** | **+1.3 ± 0.3** |
| kingside break | 11% | 3% | **+0.8 ± 0.3** | -0.2 ± <0.1 | **+1.0 ± 0.3** | **+1.1 ± 0.4** |
| fianchetto | 13% | 11% | +0.7 ± 0.5 | +0.7 ± 0.1 | +0.1 ± 0.5 | +2.2 ± 2.5 |
| knight outpost | 18% | 16% | +0.7 ± 0.5 | +0.4 ± 0.1 | +0.4 ± 0.5 | +4.4 ± 2.6 |
| rook lift | 5% | 2% | +0.6 ± 0.4 | +0.5 ± 0.1 | +0.1 ± 0.4 | -1.0 ± 2.4 |
| passed pawn | 26% | 10% | **+0.6 ± 0.2** | +0.7 ± <0.1 | -0.1 ± 0.2 | +0.8 ± 0.4 |
| advance in front of the king | 4% | 3% | +0.6 ± 0.5 | -0.7 ± 0.1 | **+1.3 ± 0.5** | -0.2 ± 0.6 |
| castling | 9% | 21% | +0.5 ± 0.5 | -0.5 ± 0.1 | +0.9 ± 0.5 | +1.4 ± 1.0 |
| central break | 9% | 4% | +0.1 ± 0.2 | -0.5 ± <0.1 | **+0.6 ± 0.2** | +0.2 ± 0.2 |
| three pieces at the king | 43% | 15% | +0.1 ± 0.3 | +1.8 ± 0.1 | **-1.5 ± 0.3** | -0.2 ± 0.4 |
| rook to a half-open file | 8% | 6% | 0.0 ± 0.3 | +0.4 ± <0.1 | -0.3 ± 0.3 | -2.1 ± 2.5 |
| rook to the 7th | 17% | 3% | -0.1 ± 0.3 | +0.5 ± <0.1 | -0.6 ± 0.3 | -0.4 ± 0.4 |
| pawn storm | 8% | 8% | -0.4 ± 0.6 | -1.1 ± 0.1 | +0.7 ± 0.6 | +0.1 ± 0.8 |
| minority attack | 12% | 2% | -0.5 ± 0.5 | +0.1 ± 0.1 | -0.7 ± 0.4 | +0.2 ± 0.6 |

- **Six of 18 pass, but hardly because of the motif.** If a battery at the king is allowed, it comes at once in 8% of cases, and is worth 1.7 points when it does. That is about 0.1
  points, and preventing it gave 1.1. By the same sum no motif costs more than 0.3 points, though it may also come later.
- **Three do not pass without captures and checks:** doubled heavy pieces, the battery and the passed pawn. Either the capture or check did the good, or too few positions are left to tell.
  This check was added after the results were seen.
- **Stopping pawn moves on the wings holds up,** both breaks and queenside expansion, and Stockfish sees none of it. The likely reason is less room for the other side, not the one pawn move that was
  stopped, but this was not tested.
- **Chasing away three attackers is overrated by Stockfish:** it sees 1.8 points in it, and people get 0.1.

### Does a plan beat a weaker plan?

From equally good positions after move 15, in 96,498 games still going after move 20.

| Comparison | Games | Points | What Stockfish sees | What it does not | Passes |
| --- | ---: | ---: | ---: | ---: | --- |
| a motif that is part of a plan | 96,498 | +0.9 ± 0.2 | +0.8 ± 0.1 | 0.0 ± 0.2 | yes |
| a motif on its own | 96,498 | +0.3 ± 0.1 | +0.2 ± <0.1 | +0.1 ± 0.1 | yes |
| a motif that is part of a plan, against the same motif on its own | 96,498 | 0.0 ± 0.2 | +0.2 ± 0.1 | -0.2 ± 0.2 | no |
| a plan against none | 36,317 | +0.6 ± 0.3 | +0.8 ± 0.1 | -0.3 ± 0.3 | no |
| a stronger plan against a weaker one | 2,226 | +2.0 ± 1.1 | +1.5 ± 0.4 | +0.5 ± 1.0 | no |

- **Motifs in a plan look better than those on their own, but only because they are other motifs.** Comparing the same motif, nothing is left.
- **A plan against none, and a stronger against a weaker one, both point the right way but miss the rule.** Only 2,226 games have two plans of different strength, so an effect of
  up to about 4 points cannot be ruled out there.
- In all of these, what there is can be seen by Stockfish. So these games give no sign that following a plan helps people beyond the moves themselves.

### Is a motif that the position does not support a mistake?

Motif moves against other moves that cost as much by Stockfish.

| Cost of the move | Everyone | Below 1600 | 1600 and above |
| --- | ---: | ---: | ---: |
| under 0.3 pawns | **+0.4 ± 0.1** | **+0.5 ± 0.2** | **+0.3 ± 0.1** |
| 0.3 to 1 pawn | +0.2 ± 0.2 | +0.2 ± 0.2 | +0.1 ± 0.2 |
| more than 1 pawn | **+1.2 ± 0.2** | **+1.2 ± 0.2** | **+1.2 ± 0.2** |

**A bad motif is still a bad move, but less bad than other mistakes of that size.** This is the same for weaker and stronger players. Part
of it is that, among moves that cost more than a pawn, motif moves cost less (0.4 of the 1.2 points).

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
With more time Stockfish might see some of what it does not see here.

**One change after the run.** The first try at the estimates stopped with an error, before any result was shown. In 17 of the 113,214 games the players started with no time but an increment,
so the share of the clock left could not be worked out. Those games are left out.
