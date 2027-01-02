# Which setups and plans are worth the most?

## The answer

**Plans can be measured, but they are faint.** Players have plans of their own, better players have clearer ones, and some plans go with better
results. In games that stay level, the opening tells nothing measurable about who wins. Motifs tell a little: 0.45% of the
differences between results, and only 0.07% for the motifs of moves 11 to 15.

Everything was first measured on June 2025 (5% of players, 4.0 million games) and then on all players' games from about the first week of
November 2026 (20.2 million). A game counts once for each of its players who is in the sample. Five of the six [predictions for November](#what-should-show-up-again-in-november-2026) held. The one about
following the usual plan did not.

| Prediction | November | Held |
| --- | --- | --- |
| 1. Players have plans of their own, and better players have clearer ones | 0.094 alike against 0.074 for different players; coherence 0.015 at 2200 and above, 0.009 below 1400 | yes |
| 2. What motifs are worth | all 16 keep their sign and pass; the six best are worth 1.9 to 5.8 points, bishop for knight -1.8 | yes |
| 3. Motifs of better players | all 8 differences have the predicted sign | yes |
| 4. Motifs that follow each other | 71 of 72 pairs | yes |
| 5. Pawns and motifs add more than the opening | by 0.47% ± 0.01 of the variance, and by 0.08% ± 0.004 in the harder version | yes |
| 6. Following the usual plan does not pay | it does, by +0.52 ± 0.04 points | **no** |

## Results

### Which motifs go with better results?

Points per 100 games with a motif in moves 11 to 20, against the same player's other games with the same pawns, in games with level material after moves 10
and 20. The last column is how much more often players rated 2200 and above use it than those below 1400, in November.

| Motif | June 2025 | November 2026 | 2200+ against below 1400 |
| --- | ---: | ---: | ---: |
| three pieces aimed at the king | +5.6 ± 0.3 | +5.8 ± 0.1 | -2.5% |
| rook to the 7th | +3.3 ± 0.4 | +3.1 ± 0.1 | -1.1% |
| knight outpost | +2.8 ± 0.2 | +2.7 ± 0.1 | +3.3% |
| kingside break | +2.4 ± 0.2 | +2.7 ± 0.1 | +1.4% |
| rook to an open file | +2.3 ± 0.2 | +2.5 ± 0.1 | +1.8% |
| heavy pieces doubled | +1.9 ± 0.2 | +1.9 ± 0.1 | +5.1% |
| castling | +1.5 ± 0.1 | +1.5 ± 0.1 | -4.5% |
| pawn storm | +1.6 ± 0.2 | +1.5 ± 0.1 | -1.8% |
| queen and bishop battery at the king | +1.7 ± 0.3 | +1.4 ± 0.1 | -0.2% |
| doubling the other side's pawns | +1.0 ± 0.2 | +1.4 ± 0.1 | -0.6% |
| central break | +0.8 ± 0.1 | +1.2 ± 0.1 | +1.7% |
| knight for bishop | +1.1 ± 0.2 | +1.2 ± 0.1 | -0.8% |
| rook to a half-open file | +0.9 ± 0.2 | +1.1 ± 0.1 | +3.3% |
| queenside break | +0.8 ± 0.2 | +0.7 ± 0.1 | +1.5% |
| knight rerouted | +0.3 ± 0.1 | +0.4 ± 0.02 | +4.8% |
| bishop for knight | -1.5 ± 0.2 | -1.8 ± 0.1 | -0.6% |

- **These are not what a player would gain.** From equally good positions [about half is left](motif-worth.md), and only a fifth for three pieces at the king. Three pieces at the king or a rook on the 7th often show that things were already going well. Motifs that better
  players also use more, such as outposts and rooks on open files, are the safer advice.
- Minority attack (+1.4 ± 0.3), rook lift (-0.6 ± 0.05) and trading queens (-0.5 ± 0.1) were not clear in June but are beyond 2 errors in November. Nothing was predicted for
  them, so they still need a test.

### Do motifs form plans?

**Some clearly follow each other.** Given the pawns and the rating, in June and with nearly the same numbers in November:

| In moves 11 to 15 | In moves 16 to 20 | Times as often as expected |
| --- | --- | ---: |
| pawn storm | pawn storm | 4.4 |
| battery at the king | battery at the king | 3.8 |
| three pieces at the king | three pieces at the king | 3.8 |
| pawn storm | kingside break | 3.1 |
| rook to an open file | rook to the 7th | 2.2 |
| rook lift | heavy pieces doubled | 2.0 |

Where the kings stand was not held equal, and a storm needs kings on opposite sides. That explains part of the first and fourth rows.

**The position suggests less than books say.** The pawns after move 10 explain more than 5% of whether a motif comes up for only three of them: the central break (7%), the minority attack (6%)
and a rook to an open file (6%). The average is about 2%, and about 1% for the first two moves. Where the pieces go is even harder to tell: own pawns explain
0.7% of it, and every piece of both sides 6%.

### Are openings only a proxy for plans?

**The results fit that idea but do not prove it.** Share of the variance of results explained in other players' games:

| Known | June 2025 | November 2026 | Only early motifs, 24 openings (November) |
| --- | ---: | ---: | ---: |
| opening | -0.07% | -0.08% | -0.00% |
| both sides' pawns | -0.04% | -0.05% | 0.00% |
| motifs of both sides | +0.45% | +0.45% | +0.07% |

- Below zero means that it predicts worse than knowing nothing.
- Most of what motifs tell comes from moves 16 to 20, so much of it may be news of how the game went rather than the worth of a plan.
- Only games that were level after moves 10 and 20 count. An opening that wins or loses material earlier gets no credit here, and the [best
  repertoires](transpositions.md) were chosen on whole lines, not on the first two moves.

Openings do lead to different motifs, [mostly by making them possible](paths.md), and that repeats almost exactly (correlation 0.996 between the months). Against other openings of the same kind:

| Opening | More often, in June |
| --- | --- |
| Queen's Gambit | minority attack (1.8 times), battery at the king (1.3) |
| London | pawn storm (1.2), castling (1.2) |
| Jobava London | kingside break (2.3), pawn storm (1.8), three pieces at the king (1.3) |
| Catalan | fianchetto (2.1), minority attack (1.7), rook to an open file (1.3) |
| 1...e5 | three pieces at the king (1.3) |
| Caro-Kann | minority attack (3.0), battery at the king (1.7), rook to a half-open file (1.3) |
| French | battery at the king (1.6) |
| Sicilian | minority attack (2.2), fianchetto (1.8), knight outpost (1.3) |
| King's Indian | advance in front of the own king (1.6), queenside break (1.4) |
| Benko | heavy pieces doubled (2.5), rook to the 7th (2.0), rook to a half-open file (1.8) |

### Does it help to play the same plan every time?

**Perhaps a little, but this is the least certain result.**

- *Following the usual plan of a setup* was worth +0.13 ± 0.10 points in June (not clear) and +0.52 ± 0.04 in November, for one standard deviation closer to it. The
  months differ by more than chance. November has only one week of games, but that is not the reason: June's first week alone gives -0.12 ± 0.22. Nor does June show a clear
  pattern by number of games or rating (`scripts/usual_plan.py`, run after seeing both). The cause is unknown. An opponent who defends badly also makes a plan easier to follow.
- *Repeating a setup* still has opposite answers, in both months. Twice as many earlier games with a setup go with +0.6 points if players are compared with all
  their games, and with -0.5 (June) or -0.6 (November) if compared only with their games in the same setup. So it is not known whether repeating helps.

### Which openings lead to one setup?

"Setups" is how many equally common pawn structures would give the same variety, so lower means seeing the same one more often. The points are as people
play them, each player compared with themselves, which is not the same as the best lines.

| Opening | Setups | Points, June 2025 | Points, November 2026 |
| --- | ---: | ---: | ---: |
| *White* 1.d4 | 31 | +0.8 | +0.9 |
| 1.e4 | 33 | -0.3 | -0.4 |
| 1.c4 | 37 | +1.0 | +0.7 |
| 1.Nf3 | 58 | +0.8 | +0.5 |
| *With 1.d4* London | 8 | +0.6 | +0.5 |
| Catalan | 11 | +0.8 | +0.3 |
| Jobava London | 12 | +0.4 | +0.7 |
| Queen's Gambit | 17 | -0.2 | +0.1 |
| *Against 1.e4* Caro-Kann | 7 | +0.6 | +0.7 |
| Scandinavian | 14 | +0.3 | +0.8 |
| 1...e5 | 22 | -0.6 | -0.9 |
| French | 24 | +0.4 | +1.0 |
| Sicilian | 33 | +0.2 | +0.4 |
| *Against 1.d4* Benko | 3 | +4.5 | +3.4 |
| Slav | 8 | -0.6 | -0.7 |
| Queen's Gambit Accepted | 11 | -1.9 | -1.9 |
| Queen's Gambit Declined | 18 | -0.2 | -0.7 |
| Benoni | 23 | +1.4 | +1.8 |
| King's Indian | 24 | +0.9 | +0.7 |

- For calm games with one familiar structure, the London and the Caro-Kann stand out. The Caro-Kann also has the most coherent plans of all these openings.
- The Benko has the fewest setups and the most points, but it needs White to allow it.
- The best single structure in June that also has a clear plan is pawns on e3, d4 and f2 with the c-pawn gone (+1.3 ± 0.1). It comes mostly from the Queen's Gambit and,
  for Black, the Caro-Kann. This was not repeated in November.
- Differences of a few tenths of a point are not worth changing an opening for.

Tables: [June](setups/), [November](setups/2026-11/). Background: [what others have found](../literature/plans.md).

---

What follows are the rules, written before the results they are about.

## How setups and plans are measured

Written and committed before any result was seen. The grouping below did not work and was replaced, see [the change](#the-change).

**Data.** June 2025 games of the 5% of players in the local sample, rated at most 400 points apart, that lasted at least 10 moves.
The players are divided into two halves, A and B.

**A setup is where a side's own pawns, knights, bishops and queen stand after move 10,** seen from that side, so both colors share
the same setups. Kings and rooks are left out, as they mostly say who has castled already. No opening names are used.

1. K-means groups these positions, without knowing results, on each half of the players alone.
2. Both groupings are applied to the same other games. The number of groups is the largest of 8, 12, 16, 24, 32 and 48 where they agree with an
   adjusted Rand index of at least 0.7. If none does, it is the one that agrees best. The groups are then those of half A.
3. Names are given afterwards, from the typical squares, for reading only.

**Is it really a setup?** It should be the player's choice and last for a while:

- *Choice:* how much more often two games have the same setup if they have the same player, or the same setup of the opponent, than
  two games at random (0 is chance, 1 is always).
- *Persistence:* how often a side is still closest to the same group after move 15, against chance.

**A plan is where the pieces go next:** the squares that a side's pawns and pieces stand on after move 20 but not after move 10. The
*coherence* of a setup's plan is the average cosine similarity of these between two games of different players with that setup, minus
the same for any two games. Higher means that one plan fits most games.

**Value** is in points per 100 games beyond what the rating gap and color predict.

- Main estimate: each player compared with themselves in the same color, with the setup of the opponent held equal. Errors allow for
  several games of one player.
- It is estimated in A and B separately. A setup is called better or worse than average only if both halves agree in sign and the two
  together pass a 5% false discovery rate.
- The same is repeated for games with level material after move 10, to separate the setup from material won or lost on the way.

**Does seeing the same setup again help?** In the same comparison of players with themselves, the number of earlier games in June with the
same setup, with the same opening (the first two moves of each side) and in total, each as a doubling. The hunch that "the same plan"
matters is supported if the effect of the setup is above zero in both halves. It matters more than the opening if it is also larger.

**What this cannot show.** Players choose setups, and results are observed, not assigned. A setup after move 10 also reflects what the
opponent allowed. So these are comparisons, not proof that changing setups would help.

## The change

Also written before any points were computed for any setup or plan. Two things had been seen by then:

- *The groups of step 1 do not hold up.* On two of the 65 files, the halves agreed on them with an index of about 0.35, and 0.7 was asked
  for. Two games with the same group hardly had more similar plans than any two games (0.01). Averages of piece squares are a poor
  measure of a setup.
- *Pawns tell where the pieces go next.* A decision tree that could use every pawn and piece of a side after move 10 to predict its board after
  move 20 split on pawns only.

The results of the named openings for Black (`setups.py`, a separate question) had been seen too. They do not bear on the choice below.

This is also what chess books and research on chess players would suggest. Books sort middlegames by pawn structure, each with its
usual plans (Soltis; Flores Rios). Template theory (Gobet and Simon) describes what players remember as a fixed core with slots that
vary, and when Linhares and Brum asked experts which positions are alike, they did not go by the squares of the pieces.

**A setup is now one of these, whichever tells most about the plan:**

| Definition | Two games have the same setup if they share |
| --- | --- |
| opening, 2 moves | the first 2 moves of each side |
| opening, 4 moves | the first 4 moves of each side |
| own pawns | the squares of the side's own pawns on the c to f files after move 10 |
| own pawns and bishops | the same, and the squares of its bishops |
| own pieces | the same k-means group (24 groups), as first planned |
| both sides' pawns | the squares of both sides' pawns on the c to f files |

- Each definition gets its 24 most common setups in half A, and one group for the rest, so that none wins by having more groups. 48 and 96 are
  shown as well.
- The plan is what it was: the squares that a side's pawns and pieces stand on after move 20 but not after move 10.
- The average plan of each setup in half A predicts the plans in half B. The share of the variance explained is the score.
- The best of the definitions is used, except "both sides' pawns", which is not one side's choice and is only there to show how much
  the opponent's pawns add.

- A trial on three files, again without points, had "own pieces" ahead of "own pawns", and no definition above about 1%. So two
  things were added: the same share for a linear model that sees every piece of both sides, to tell how much could be explained at all;
  and all results are given for "own pawns" too, as these setups can be read and do not depend on how a program draws the groups.

Choice, persistence, coherence, value and the test of repeated setups stay as written above, with these setups in place of the groups. The
group for the rest is left out of the list of setups.

**The named openings** are then described by the same measures, among games of the same kind (all with White, White's games with 1.d4, Black's
against 1.e4, Black's against 1.d4): how many setups each leads to (one over the chance that two of its games have the same setup), how coherent
its plan is, and its value as people play it, for each player compared with themselves. An opening is recognized by its side's own first
moves. Against 1.d4, whether White played c4 in the first three moves is held equal.

## What is a plan, and is there such a thing?

Also written before any points were computed, and before the measures below were tried on any games.

"Plan" is used in two senses. One is how many moves ahead someone calculates. That has been measured, for instance by van Opheusden and
others, who found that it grows with expertise in a simpler board game. The other is the one of chess books: a longer-term idea of where the
pieces belong, which the position suggests. Nobody seems to have measured that one on many games. (This was a short search, so there may
be work that it missed.)

A plan in the second sense cannot be seen in the moves, as it is in the player's head. What can be seen is whether games behave *as if* there
were plans. If there are, four things should hold, and each can fail:

| Claim | Measure | It holds if |
| --- | --- | --- |
| 1. The position suggests the plan | How much of where the pieces go the setup explains in other players' games | the share is above zero; its size is what matters |
| 2. Players have plans of their own | How alike two games of one player with the same setup are, against two games of different players with that setup and the same rating (in steps of 200) | the first is higher in both halves |
| 3. Better players have clearer plans | The coherence of the plans for ratings below 1400, 1400 to 1800, 1800 to 2200 and above | it is higher in the top group than in the bottom one, in both halves |
| 4. Following the usual plan pays | How a player's points depend on how close the game is to the usual plan of the setup (from the other half's players), compared with the same player's other games, with the setup and the number of moved pieces held equal | the effect is above zero in both halves and by 2 standard errors together |

- "Where the pieces go" are the squares that a side stands on after move 20 but not after move 10, and "alike" is the cosine similarity of
  these, as above.
- Claim 4 uses games with level material after both moves, as a side that wins material can more easily do what it wants. That does not make it
  causal: a side whose opponent defends badly also gets to follow its plan more often.
- Claim 2 first compared with players of any rating. A test on made-up games showed that this mistakes a rating for a habit, so it was
  changed before it was used on real ones. It is also given for games where the side's own pieces and pawns stand on exactly the same
  squares after move 10, so that a habit in the opening is not taken for one in the plan.
- Games that were over by move 20 are not used for the plans.

## Plans as motifs

Written before any motif was counted, and before the results of the four claims above had been looked at.

Squares may be the wrong thing to compare, as the same idea can be carried out on other squares. So plans are also measured as *motifs*: things
that a side does and that chess books have names for. Each is a rule in `scripts/motifs.py` that is met or not by a move. The list follows the
themes of the Strategic Test Suite (undermining, open files, outposts, advancing the pawns of either wing, simplification) and
common books. It was not chosen by results.

| Kind | Motifs |
| --- | --- |
| Pawns | break in the center, on the queenside, on the kingside; minority attack; queenside expansion; pawn storm against a king on the other side; advance in front of the own king; new passed pawn |
| Pieces | knight outpost; knight rerouted; rook to an open file, to a half-open file, to the 7th rank; rook lift; heavy pieces doubled; fianchetto; queen and bishop battery at the king; three pieces aimed at the king; castling |
| Trades | queens; bishop for knight; knight for bishop; doubling the other side's pawns |

Each side's moves 11 to 20 are checked. A *plan* is then a set of motifs that the position suggests and that follow each other. The claims are the same,
and two more can be asked:

| Claim | Measure | It holds if |
| --- | --- | --- |
| 1. The position suggests the motif | Share of the variance explained in the other half's games, by the first moves, by a side's own pawns and by both sides' pawns (the 24 and the 500 most common) | it is above 5% for a motif; the average is what matters |
| 2. Players have motifs of their own | How much more alike two games of one player are than two games of others with the same pawns, rating and color | it is above zero in both halves |
| 3. Better players use other motifs | How often players rated 2200 and above use each, against those below 1400, with the same pawns | both halves agree and the 5% false discovery rate is met |
| 4. Motifs pay | Points with a motif against the same player's games without it, all motifs of both sides at once, with both sides' pawns held equal | the same |
| 5. Motifs follow each other | How often a motif comes in moves 16 to 20 if another came in moves 11 to 15, against what the pawns and the rating suggest | at least 1.25 times as often, in both halves |
| 6. Openings have motifs | How often each named opening leads to each motif, against the other openings of the same kind | described only |

- Claims 1 to 4 and 6 use games that lasted 20 moves, and claim 4 only those with level material after moves 10 and 20, as above. It has the same weakness: a
  motif may show that things were going well already.
- Motifs are found by rules, so some are missed and some are accidents. That makes all the differences look smaller than they are.

### Are openings only a proxy for plans?

The user's idea after seeing claims 1 to 4 of the first version, written before any motif result. If openings matter because of the structures and plans they
lead to, an opening should tell little about results once those are known, while structures and motifs should still tell something once the
opening is known.

- Results (points beyond the rating) are predicted for half B from half A, in games with level material after moves 10 and 20, from the opening (first
  two moves of each side, 500 most common), both sides' pawns after move 10 (500 most common) and both sides' motifs, alone and together.
- What one of them adds is the explained variance of all three minus that without it. The errors come from 50 groups of players.
- The idea holds if the opening adds less than the pawns and motifs together do, by 2 standard errors.
- The comparison is not quite fair, and favors the idea: motifs happen later than the opening, so they also carry news of how the game went.

## What should show up again in November 2026

Written after the results for June 2025 and before any from November were opened. The test uses every player's rated blitz games from about the
first week of November 2026, in 6 blocks of players. None of these games was used above. Errors come from the differences between the blocks.

(The text was written before the test was run, but was left out of the commit by mistake and only committed after it, unchanged.)

1. *Plans:* two games of one player with the same setup are more alike than two of different players with the same rating. Plans are more
   coherent at 2200 and above than below 1400.
2. *What motifs are worth:* the 16 motifs that passed in June keep their sign, and at least 14 of them pass 2 standard errors. The six best in
   June (three pieces at the king, rook to the 7th, knight outpost, kingside break, rook to an open file, heavy pieces doubled) are all worth at
   least 1 point, and giving a bishop for a knight costs at least half a point.
3. *Better players:* doubled heavy pieces, outposts, rerouted knights, rooks on half-open files and pawns advanced in front of the own king are more common at
   2200 and above. Three pieces at the king, new passed pawns and pawn storms are less common.
4. *Motifs that follow each other:* at least 65 of the 72 pairs that passed in June do so again.
5. *Openings as a proxy:* pawns and motifs add more to the opening than the opening adds to them, by 2 standard errors. This should also hold in a harder
   version that was added after June and not yet run: only 24 openings, which costs the opening less, and only motifs of moves 11 to 15.
6. *Following the usual plan* does not pay by 2 standard errors and at least 0.3 points.

Repeating a setup gave opposite answers in June, depending on the comparison, so nothing is predicted for it.
