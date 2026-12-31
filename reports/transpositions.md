# Move orders: which repertoire steers into good positions?

**For White, 1.d4 does best: 4.8 points per 100 games more than expected with sound moves, against
0.6 for 1.d4 as usually played.** 1.e4 follows with 4.2, 1.Nf3 with 3.4 and 1.c4 with 2.7.

**For Black, 1...e5 against 1.e4 (+5.5) and 1...c5 against 1.d4 (+4.2) do best with sound moves.**
1...e5 as usually played scores below average, so the gain is in what follows.

**Gambits add 0.1 to 0.7 points for White and up to 1.6 for Black, mostly for players who know
them.** Newcomers get much less from unsound ones.

**The gains are about half as large from 2200 up, and nearly all come by move 5 or 6.**

All results are points per 100 blitz games beyond what the rating gap and color predict. Ranges are
95%.

## How it works

The data has the rated blitz games of all Lichess players from June to September 2025: 164 million
games, between players at most 400 points apart. A position counts
as the same whatever the order of the moves. In each position the repertoire picks the move with the
best future, while opponents answer as they really do. It is chosen on half of the players and scored
on the other half. The same steps on random results give about zero, and their spread is part of the
ranges.

"Sound" means never more than half a pawn worse than the starting position, by Stockfish 19. With
gambits allowed there is no such rule, except that no move may allow a forced mate.

## White

| Start | Usual play | Sound | Gambits allowed | New players, sound | New players, gambits |
|---|---:|---:|---:|---:|---:|
| 1.d4 | +0.6 | **+4.8 ± 0.3** | +5.2 ± 0.3 | +4.7 ± 0.3 | +5.0 ± 0.4 |
| 1.e4 | -0.3 | **+4.2 ± 0.3** | +4.9 ± 0.3 | +4.1 ± 0.2 | +4.2 ± 0.3 |
| 1.Nf3 | +0.6 | **+3.4 ± 0.2** | +3.5 ± 0.3 | +3.3 ± 0.3 | +3.2 ± 0.3 |
| 1.c4 | +0.9 | **+2.7 ± 0.2** | +2.9 ± 0.2 | +2.6 ± 0.2 | +2.8 ± 0.3 |

"New players" counts only the first 10 games of each player after the same three moves of each side.
They get the same moves. Moves chosen from new players' games alone did worse for them, by 0.2 points on
average with sound moves and 0.3 with gambits, as there are fewer games to learn from. The rule was
set before seeing this: use them only if they do better.

### The main moves of the sound 1.d4 repertoire

| Black plays | Then | Share of games | Average score after it |
|---|---|---:|---:|
| 1...d5 | 2.Bf4 or 2.c4 | 44% | +1.6, +1.9 |
| ...2.Bf4 Nf6 | 3.Nc3 or 3.e3 | 11% | +2.5 for 3.Nc3 |
| ...2.Bf4 Nc6 | 3.Nc3, and 4.Nb5 after 3...Nf6 | 10% | +4.3, +12.6 |
| ...2.Bf4 e6 | 3.e3 | 8% | +1.6 |
| 1...Nf6 | 2.Nc3 | 19% | +1.3 |
| ...2.Nc3 d5 | 3.Bf4 | 7% | +2.5 |
| ...2.Nc3 g6 | 3.e4 | 5% | +3.9 |
| 1...e6 | 2.e3, and 3.Bd3 after 2...d5 | 9% | +1.4, +4.8 |
| 1...e5 | 2.dxe5 | 6% | -1.1 |
| 1...c5 | 2.c3 | 4% | +1.0 |

- **Against 1...d5, 2.Bf4 and 2.c4 are too close to call.** Of the two halves of players, one picks
  each. The first version of this report recommended 2.Bf4 alone, which was too strong. With gambits
  allowed later on, both halves pick 2.c4.
- **2.Nc3 against 1...Nf6 is clear.** With 2.Bf4 against 1...d5 it often leads to the same position,
  the Jobava London.

## Black against 1.e4

| Reply | Usual play | Sound | Gambits allowed | New players, sound | New players, gambits |
|---|---:|---:|---:|---:|---:|
| 1...e5 | -0.6 | **+5.5 ± 0.2** | +6.8 ± 0.5 | +5.3 ± 0.2 | +6.0 ± 0.4 |
| 1...Nc6 | +0.4 | **+5.3 ± 0.3** | +6.0 ± 0.3 | +4.9 ± 0.3 | +5.4 ± 0.4 |
| 1...d5 | +1.0 | **+5.1 ± 0.3** | +6.7 ± 1.0 | +4.8 ± 0.3 | +5.9 ± 0.9 |
| 1...e6 | +1.2 | **+4.5 ± 0.3** | +4.4 ± 0.4 | +4.1 ± 0.3 | +4.0 ± 0.4 |
| 1...c5 | +0.8 | **+4.2 ± 0.4** | +4.2 ± 0.4 | +3.6 ± 0.4 | +3.6 ± 0.5 |
| 1...c6 | +1.3 | **+3.7 ± 0.2** | +3.8 ± 0.5 | +3.7 ± 0.3 | +3.7 ± 0.5 |
| 1...d6 | +0.4 | **+3.0 ± 0.3** | +3.8 ± 0.4 | +2.4 ± 0.3 | +3.1 ± 0.4 |
| 1...g6 | +0.6 | **+2.9 ± 0.3** | +2.9 ± 0.6 | +2.9 ± 0.3 | +2.9 ± 0.4 |
| 1...Nf6 | +1.0 | not sound | +4.7 ± 0.4 | | +4.3 ± 0.3 |
| 1...b6 | +0.1 | not sound | +1.8 ± 0.5 | | +1.7 ± 0.5 |

- **1...e5 (sound):** 2.Nf3 Nc6, then 3.Bc4 Nf6, 3.Bb5 f5 (Schliemann), and 3.d4 exd4 4.Nxd4 Qh4.
  Against 4.Ng5 it plays 4...d5 5.exd5 Nd4 (Fritz). Sound by the half-pawn rule, but sharp.
- **1...Nc6** mostly reaches the same positions, by 2...e5.
- **1...d5 (sound):** 2.exd5 Nf6, and against 3.c4 c6.
- **1...c6** has the best result as usually played, but a repertoire adds only 2.4 points.

## Black against 1.d4

| Reply | Usual play | Sound | Gambits allowed | New players, sound | New players, gambits |
|---|---:|---:|---:|---:|---:|
| 1...c5 | +1.2 | **+4.2 ± 0.3** | +4.2 ± 0.4 | +4.2 ± 0.3 | +4.2 ± 0.5 |
| 1...Nf6 | -0.2 | **+3.1 ± 0.3** | +3.1 ± 0.4 | +2.8 ± 0.4 | +2.8 ± 0.4 |
| 1...d6 | +0.6 | **+2.9 ± 0.3** | +3.3 ± 0.3 | +2.7 ± 0.4 | +3.0 ± 0.4 |
| 1...d5 | -1.5 | **+2.6 ± 0.3** | +2.6 ± 0.4 | +2.6 ± 0.3 | +2.5 ± 0.4 |
| 1...e6 | -0.8 | **+2.2 ± 0.3** | +2.1 ± 0.4 | +1.9 ± 0.3 | +1.9 ± 0.3 |
| 1...g6 | +0.6 | **+2.1 ± 0.3** | +2.2 ± 0.4 | +2.0 ± 0.3 | +2.0 ± 0.3 |
| 1...c6 | -0.8 | **+1.3 ± 0.3** | +1.9 ± 0.3 | +1.3 ± 0.3 | +1.9 ± 0.3 |
| 1...f5 | -0.4 | **+0.6 ± 0.2** | +0.6 ± 0.3 | +0.4 ± 0.3 | +0.4 ± 0.3 |
| 1...e5 | +1.4 | not sound | +5.5 ± 0.6 | | +4.9 ± 0.6 |
| 1...b6 | +0.1 | not sound | +1.8 ± 0.4 | | +1.5 ± 0.3 |

- **1...c5:** 2.d5 Nf6 3.c4 b5 is a Benko Gambit (sound, despite its name), 2.dxc5 e6, and 2.Nf3 cxd4.
- **1...Nf6** aims for the same Benko: 2.c4 c5 3.d5 b5.
- **1...e5** is the Englund Gambit with 2.dxe5 d6. Stockfish has Black 1.7 pawns down.

Against 1.c4 a sound repertoire scores +1.2 ± 0.6, and against 1.Nf3 +2.2 ± 0.5.

## Do gambits work?

**A gambit here gives up more than half a pawn from the starting position, by Stockfish 19.** White starts
at +0.34, so that is below -0.16 for White or -0.84 for Black. By this rule 17 of the 29 openings tested
are gambits. The other 12, such as the Queen's Gambit and the Benko, are gambits in name only.

The tables show the score of the side that offers it, whatever follows. "All moves there" is the
average in the same position.

| Gambit | Score | All moves there | New players | Below 1400 | 2200 and up | Stockfish |
|---|---:|---:|---:|---:|---:|---:|
| **White** | | | | | | |
| Vienna | +5.2 ± 0.2 | +1.7 | +4.9 ± 0.2 | +6.6 ± 0.3 | +2.0 ± 1.0 | -0.2 |
| Danish | +3.5 ± 0.1 | +1.3 | +1.9 ± 0.1 | +3.7 ± 0.3 | -1.2 ± 0.9 | -0.5 |
| Halloween | +2.8 ± 0.6 | +0.5 | +2.0 ± 0.7 | +3.4 ± 0.7 | -2.4 ± 1.4 | -1.7 |
| Alapin (French) | +2.1 ± 0.6 | -1.3 | +1.7 ± 0.8 | +0.5 ± 2.4 | +1.9 ± 3.2 | -0.5 |
| Blackmar-Diemer | +1.1 ± 0.2 | +1.5 | +0.2 ± 0.2 | -0.3 ± 0.2 | -0.1 ± 0.9 | -0.6 |
| King's | +0.9 ± 0.1 | +0.6 | +0.8 ± 0.1 | +2.4 ± 0.1 | -1.8 ± 0.6 | -0.4 |
| Smith-Morra | +0.5 ± 0.1 | -0.8 | 0.0 ± 0.2 | +0.7 ± 0.6 | -0.5 ± 0.6 | -0.2 |
| Tennison | -0.2 ± 0.2 | -1.4 | -1.2 ± 0.2 | -1.1 ± 0.4 | -2.1 ± 1.9 | -0.8 |
| Cochrane | -0.7 ± 0.7 | 0.0 | -0.6 ± 0.7 | -0.6 ± 1.7 | -1.7 ± 2.3 | -0.7 |
| Wing (Sicilian) | -0.9 ± 0.3 | -0.8 | -1.4 ± 0.3 | -2.6 ± 0.8 | -0.5 ± 0.7 | -0.3 |
| **Black** | | | | | | |
| Portuguese | +4.3 ± 0.5 | +0.7 | +4.1 ± 0.7 | +0.4 ± 3.3 | +3.7 ± 0.9 | -0.9 |
| Rousseau | +4.2 ± 0.2 | -0.1 | +3.3 ± 0.3 | +4.2 ± 0.4 | +1.5 ± 2.5 | -1.4 |
| Stafford | +3.8 ± 0.2 | +0.7 | +3.1 ± 0.3 | +5.3 ± 0.3 | +2.0 ± 1.4 | -1.8 |
| Englund with 2...d6 | +2.5 ± 0.1 | +1.1 | +1.1 ± 0.2 | +2.5 ± 0.3 | -0.5 ± 1.2 | -1.7 |
| Elephant | +2.2 ± 0.2 | -0.6 | +0.6 ± 0.2 | +0.1 ± 0.3 | +4.2 ± 0.5 | -0.9 |
| Englund | +1.4 ± 0.1 | -0.6 | +1.0 ± 0.1 | +1.3 ± 0.1 | -0.1 ± 0.6 | -1.5 |
| Latvian | +0.9 ± 0.3 | -0.6 | -0.3 ± 0.2 | -0.5 ± 0.5 | +2.8 ± 1.9 | -1.7 |

- **Most beat the usual moves.** The Blackmar-Diemer, the Cochrane and the Wing do not.
- **Two of White's work at once:** the Vienna and the King's score about the same for newcomers.
- **Others need study:** newcomers lose about half of the Danish's score, most of the Elephant's, and
  all of the Smith-Morra's and the Latvian's.
- **White's fade as ratings rise.** From 2200 up only the Vienna still clearly gains. The Elephant does
  better there, probably because only players who know it well play it at that level.
- **The repertoires with gambits assume the follow-up too.** Their figures for new players count
  only newcomers who also found the later moves.

### Gambits in name only

| Opening | Score | All moves there | New players | Below 1400 | 2200 and up | Stockfish |
|---|---:|---:|---:|---:|---:|---:|
| **White** | | | | | | |
| Göring | +4.3 ± 0.4 | +2.4 | +3.5 ± 0.4 | +5.2 ± 0.7 | +0.3 ± 1.0 | -0.1 |
| Staunton | +3.6 ± 0.5 | +0.4 | +3.6 ± 0.5 | +0.4 ± 1.4 | +2.3 ± 1.2 | +0.1 |
| Scotch | +2.7 ± 0.1 | +2.4 | +2.4 ± 0.2 | +4.1 ± 0.3 | +0.1 ± 0.7 | -0.1 |
| Queen's | +1.9 ± 0.0 | +1.5 | +1.9 ± 0.0 | +2.6 ± 0.1 | +0.3 ± 0.2 | +0.2 |
| Evans | +1.0 ± 0.3 | -0.4 | +0.8 ± 0.3 | +2.1 ± 0.7 | -2.2 ± 1.1 | -0.1 |
| **Black** | | | | | | |
| Icelandic | +5.5 ± 0.3 | +4.6 | +5.1 ± 0.3 | +6.5 ± 0.6 | +5.4 ± 2.3 | -0.5 |
| Schliemann | +3.7 ± 0.4 | -0.9 | +2.5 ± 0.5 | +2.1 ± 1.0 | +4.8 ± 0.7 | -0.6 |
| Benko | +3.7 ± 0.2 | +2.5 | +3.7 ± 0.3 | +1.4 ± 1.7 | +1.8 ± 0.6 | -0.4 |
| Scandinavian with 2...c6 | +2.0 ± 0.2 | +0.7 | +0.5 ± 0.2 | +0.6 ± 0.3 | +1.5 ± 0.9 | -0.8 |
| Budapest | +1.3 ± 0.2 | +0.3 | +1.5 ± 0.2 | +1.9 ± 0.9 | +0.1 ± 0.5 | -0.7 |
| From's | +0.5 ± 0.3 | -0.2 | +0.5 ± 0.3 | +1.0 ± 0.7 | -2.3 ± 0.7 | -0.2 |
| Albin | +0.4 ± 0.2 | -1.9 | +0.2 ± 0.2 | -0.3 ± 0.6 | +1.4 ± 1.0 | -0.6 |

- **All 12 beat the usual moves.**
- **Some are close to the line.** The Göring gives up 0.48 pawns, and the Smith-Morra and the Vienna,
  counted as gambits above, 0.51 and 0.54. A longer search could move them.

## Does it depend on rating?

The same sound repertoires, by the player's rating:

| Start | Below 1400 | 1400 to 1799 | 1800 to 2199 | 2200 and up |
|---|---:|---:|---:|---:|
| White 1.d4 | +5.7 ± 0.2 | +5.0 ± 0.3 | +4.3 ± 0.2 | +2.1 ± 0.6 |
| White 1.e4 | +5.5 ± 0.3 | +4.5 ± 0.2 | +3.2 ± 0.2 | +1.1 ± 0.7 |
| 1.e4 e5 | +6.4 ± 0.2 | +5.9 ± 0.2 | +4.5 ± 0.3 | +2.3 ± 0.7 |
| 1.e4 d5 | +5.9 ± 0.8 | +5.4 ± 0.5 | +4.5 ± 0.4 | +3.4 ± 1.3 |
| 1.e4 c6 | +4.2 ± 0.4 | +4.1 ± 0.2 | +3.2 ± 0.3 | +2.3 ± 0.5 |
| 1.d4 c5 | +5.4 ± 0.9 | +5.7 ± 0.3 | +3.8 ± 0.2 | +1.5 ± 0.5 |

**Below 2200 a repertoire of one's own level is no better.** Choosing moves from games at one level
alone scored lower in most cases, because there are fewer games to learn from. From 2200 up the
ranges are too wide to say.

## How much to learn

Sound repertoires that stop after each move and then play as people usually do, in June's games:

| Known to move | White 1.d4 | White 1.e4 | 1.e4 e5 | 1.d4 c5 |
|---:|---:|---:|---:|---:|
| 1 | +0.6 | -0.3 | -0.6 | +1.2 |
| 2 | +1.6 | +1.1 | +0.3 | +2.2 |
| 3 | +2.7 | +2.2 | +2.3 | +3.1 |
| 4 | +3.5 | +3.2 | +3.9 | +3.3 |
| 5 | +4.1 | +3.7 | +4.6 | +3.6 |
| 6 | +4.2 | +3.9 | +4.8 | +3.6 |
| 8 | +4.2 | +3.9 | +4.9 | +3.6 |

Ranges are at most ±0.3. Part of the levelling off is a limit of the method: a move is only
recommended in positions with at least 1,000 games in each half, and few are left after move 6.

## Where 1.d4, 1.c4 and 1.Nf3 lead

White's first two moves, and the kind of opening on the board after move 5, whatever the order. This
part uses 5% of the players.

| White's moves | Score | Queen's Gambit or Slav | King's Indian | Nimzo or Bogo | Benoni or Benko | English | No c4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.d4 2.c4 | +0.7 ± 0.1 | 56% | 14% | 5% | 4% | | |
| 1.d4 2.Nf3 | +0.9 ± 0.2 | 13% | 3% | 1% | 1% | | 74% |
| 1.d4 2.Bf4 | +1.0 ± 0.2 | 6% | 1% | 0% | 0% | | 88% |
| 1.c4 2.Nc3 | +0.7 ± 0.3 | 11% | 8% | 1% | 0% | 68% | |
| 1.c4 2.g3 | +1.6 ± 0.4 | 5% | 3% | 0% | 0% | 89% | |
| 1.Nf3 2.d4 | +0.8 ± 0.3 | 18% | 5% | 1% | 1% | | 60% |
| 1.Nf3 2.c4 | +1.1 ± 0.5 | 16% | 10% | 1% | 0% | 62% | |

| After move 5 | White's score |
|---|---:|
| Queen's Gambit Accepted | +2.6 ± 0.4 |
| Slav, Queen's Gambit Declined | +1.5 ± 0.2 |
| English without d4 | +1.3 ± 0.2 |
| Queen's pawn without c4 | +0.9 ± 0.1 |
| Modern Benoni or similar | +0.7 ± 0.7 |
| Old Benoni | +0.1 ± 1.7 |
| Gruenfeld | +0.0 ± 0.5 |
| King's Indian | -0.6 ± 0.3 |
| Nimzo or Bogo | -0.9 ± 0.5 |
| Benko | -2.9 ± 1.0 |

- **The move order does what it is meant to.** Starting with 1.c4 or 1.Nf3 cuts the Nimzo from 5% to
  1% and nearly ends the Benoni.
- **But it is worth little.** These openings are rare, so avoiding them changes the average by a few
  tenths of a point.

## Avoiding the Nimzo, the Benoni and the Benko

| Position | Move | White's score | Stockfish |
|---|---|---:|---:|
| 1.d4 Nf6 2.c4 e6 | 3.Nc3 (allows the Nimzo) | +0.5 ± 0.1 | +0.20 |
| | 3.Nf3 | +1.0 ± 0.2 | +0.26 |
| | 3.g3 | **+1.9 ± 0.4** | +0.34 |
| | 3.a3 | +0.9 ± 0.6 | +0.04 |
| 1.d4 Nf6 2.c4 c5 | 3.d5 | **-2.8 ± 0.2** | **+0.69** |
| | 3.Nf3 | -0.3 ± 0.6 | +0.23 |
| | 3.e3 | -0.6 ± 0.5 | +0.14 |
| | 3.dxc5 | +0.7 ± 1.1 | +0.01 |
| ...3.d5 e6 (modern Benoni) | 4.Nc3 | 0.0 ± 0.4 | +0.79 |
| 1.d4 Nf6 2.c4 e6 3.Nf3 c5 | 4.d5 | +1.0 ± 0.8 | +0.59 |
| 1.d4 c5 | 2.d5 | -0.5 ± 0.1 | +0.89 |
| | 2.c3 | **+1.0 ± 0.2** | +0.09 |
| 1.d4 c5 2.d5 e5 (old Benoni) | 3.e4 | -0.1 ± 0.8 | +1.23 |
| | 3.c4 | -1.5 ± 0.4 | +1.02 |
| | 3.Nc3 | +2.5 ± 1.5 | +1.29 |
| 1.d4 Nf6 2.c4 g6 (King's Indian) | 3.Nc3 | -0.8 ± 0.1 | +0.36 |
| | 3.g3 | 0.0 ± 0.7 | +0.15 |

- **The problem is the Benko, not the Benoni.** After 3.d5, 3...b5 scores 3.7 for Black, while the
  modern Benoni is even. White can avoid the Benko with 2.Nc3, or by not playing 3.d5.
- **Against the Nimzo, 3.g3 does best.** It beats 3.Nc3 by about 1.4 points. The lead of 3.a3 in the
  smaller sample did not hold.
- **In the old Benoni, keep the c-pawn back.** 3.Nc3 and 3.e4 do better than 3.c4.

## How far a repertoire reaches

Share of 400,000 random games that share their position with others among them, orders merged:

| After move | At least one other | 10 or more games | 100 or more |
|---:|---:|---:|---:|
| 5 | 65% | 35% | 10% |
| 8 | 15% | 2% | 0% |
| 10 | 3% | 0% | 0% |

So at move 10 a repertoire can only aim for a type of position, not a position. In the full data, 31%
of games are in a position with at least 1,000 games after move 5. If orders are kept apart, 27% are.

Merging the orders raises the score of a repertoire by 0.9 points on average over the eight first
moves.

## Limits

- **Not proof of cause, but two checks hold.** Compared with the same players' results with the other
  color, the gains are nearly as large: 4.1 instead of 4.2 points for 1.d4, 5.7 instead of 6.1 for
  1.e4 e5. And the order that led to a position explains only about a tenth of the differences
  between positions.
- **Some rare lines rest on a few players.** After 1.e4 d5 2.exd5 c6 3.dxc6, the repertoire with
  gambits picks 3...Qc7, two pawns down. In the 5% sample 12 players made up all 255 of its games. The
  scores of new players are safer there, as each player counts for at most 10 games in a line.
- **Games that ended before move 5 are missing.** So lines where a quick loss is common look a little
  better than they are. An earlier version even recommended 1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 with gambits allowed,
  which allows 4.Qxf7 mate: only the opponents who missed it were counted. Moves that allow a forced mate
  are now left out, which changed no score by more than 0.1 points.
- **"New" players** may have known a line before June 2025.
- **Small next to blunders.** Going from usual play to one of the best repertoires gains about 3 to 6
  points per 100 games. That is worth avoiding one average blunder every 3 to 7 games.
- **Blitz only.** With more time, opponents may handle gambits better.
- **Changed along the way.** The first version used 5% of players and found smaller gains (3.1 for
  1.d4), because it could follow and choose fewer lines. Its results also depended slightly on the
  order in which positions were visited, by at most 0.9 points, which is fixed. The defences, gambits,
  levels and depths were set before seeing their results on the full data.
- **Many comparisons.** The tables of gambits, openings and sidesteps were not tested on a second
  half.

The tables are in [transpositions/](transpositions/), from
[scripts/transpositions.py](../scripts/transpositions.py), run by
[transpositions.yml](../.github/workflows/transpositions.yml).
