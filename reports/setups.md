# Which setups and plans are worth the most?

## How setups and plans are measured

Written and committed before any result was seen.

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
