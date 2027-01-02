# How do openings and plans lead to motifs?

## How it is measured

Written and committed before any result was seen.

[Single motifs are worth playing for](motif-worth.md), such as a knight outpost or a kingside break, and a plan is worth no more than its motifs. So the question is how players get to
them. Openings and earlier motifs are known to go with [different motifs later](setups.md#do-motifs-form-plans), but not why. A motif can come up more often for two reasons:

- **It is offered more often:** the position allows it at more turns.
- **It is taken more often:** players choose it more when it is possible.

**Data.** 300,000 rated blitz games from June 2025 that lasted at least 20 moves, with ratings at most 400 apart, and then 300,000 from the first week of November 2026. In moves 11 to 20
it is noted at each turn which of [18 motifs](motif-worth.md#1-playing-it) the side to move could make, which it made, and which the other side could make if it were to move.

### 1. Where does the chance come from?

When a motif is played, its chance began in one of three ways:

- **since move 10:** it was there from the first turn that is looked at,
- **own move:** it was not possible at the side's turn before, but was right after that move, before the other side replied,
- **other side's move:** it only became possible with the reply.

A chance that goes away and comes back counts as new. Where a check makes this unclear, it is left out. Also given is which piece made the preparing move, and whether that move was a motif itself.

### 2. Do players aim for motifs?

In every third game, one move of each side is compared with its other legal moves with the same kind of piece (captures with captures). If players aim for motifs, their moves should prepare them more often than
those others do. Many legal moves are bad, so a higher number may just show that good moves prepare more. That is why it is also given by rating.

### 3. Openings

- The named openings are compared with others of the same kind, such as all of Black's answers to 1.e4, at the same rating.
- How many times as often a motif is played is split into how many times as often it is possible, and how many times as often it is then taken. The share of the differences between openings that
  comes from the first part is worked out across two halves of the games, so that chance does not count. Only motifs played at least 50 times in each half are used.
- **In points:** how much more or less often an opening leads to each motif, times what [playing it is worth](motif-worth.md#does-it-help-to-play-a-motif). The motifs of the other side count against it.

### 4. Plans

- The [72 pairs](setups.md#do-motifs-form-plans) where a motif in moves 11 to 15 is followed by another in moves 16 to 20 more often than usual, as far as both are among the 18.
- What is usual is taken from sides with the same own pawns after move 10 (the 200 most common structures) and about the same rating. The split is the same as for openings.

### What I expect

Each counts as holding only if it does in both months.

1. **Openings work by what they offer:** more than half of the differences between openings come from motifs being possible more often, by more than 2 standard errors.
2. **Plans do too:** the same for motifs that follow others.
3. **Chances are mostly prepared:** of chances that came up after move 10, more were made by the side's own move than by the other side's, for most motifs.
4. **Players aim for motifs:** their moves prepare more of them than other moves do, and more so at 2200 and above than below 1400. Both by more than 2 standard errors.
5. **It is worth little:** no named opening gains or loses more than 0.5 points through the motifs it leads to.

Errors come from leaving out each of 20 blocks of games in turn. The method was tried on made-up games where motifs were twice as often possible, or twice as often taken, and told the two apart.

**What this cannot show.** Players who choose an opening may like its motifs, so "taken more often" can be about them and not about the opening. "Prepared" says what a move made possible, not what the player meant. The
[first week of November 2026](setups.md) was used before for other questions about motifs, though not for these.
