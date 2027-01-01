# Move orders: which repertoire steers into good positions?

**For White, 1.d4 does best: 5.6 points per 100 games more than expected with sound moves, against
0.6 for 1.d4 as usually played.** 1.e4 follows with 4.9, 1.Nf3 with 4.2 and 1.c4 with 3.5.

**For Black, 1...e5 against 1.e4 (+5.9) and 1...c5 against 1.d4 (+4.8) do best with sound moves.**
1...e5 as usually played scores below average, so the gain is in what follows.
Against 1.e4, 1...d5 is as good (+5.8).

**The gains hold in 2026,** in games that no move was chosen from.

**They are gains against ordinary blitz opponents, not better chess.** They shrink as ratings rise, and
among masters they are gone.

**Gambits add up to 1.6 points,** mostly for players who know them.

All results are points per 100 blitz games beyond what the rating gap and color predict. Ranges are
95%.

**The page now has more common moves in some places,** where a rare one is [not clearly better](common.md#what-changed-on-the-page).
This report has the repertoires from before that.

## How it works

The data has the rated blitz games of all Lichess players from January to September 2025: 378
million games, between players at most 400 points apart. A position counts
as the same whatever the order of the moves. In each position the repertoire picks the move with the
best future, while opponents answer as they really do. It is chosen on half of the players and scored
on the other half. The same steps on random results give about zero, and their spread is part of the
ranges.

"Sound" means never more than half a pawn worse than the starting position, by Stockfish 19. With
gambits allowed, no move may be 1.5 pawns or more behind, as such moves work only while opponents miss the reply.

Stockfish first takes a quick look at each position, with 150,000 nodes. Where that is within half a pawn of a
limit, or missing, it takes a longer one, with 5 million. That was 52,600 positions.

## Does it hold in later months?

The moves were tested on 37 million games from February, May, August and November 2026, from the first quarter of
each month's file. As before, no move is scored on the players it was chosen from.

| Repertoires | Gain over usual play in 2026 | Average score, months chosen from | Average score, 2026 |
|---|---:|---:|---:|
| From June to September 2025 | +3.4 | +3.6 | +3.6 |
| From January to September 2025 | +3.9 | +4.2 | +4.1 |
| The same, with a longer look by Stockfish (now) | **+3.8** | +4.0 | +4.0 |

- **More data helped.** The moves from nine months do better in 50 of the 52 repertoires than those from four, by 0.5
  points on average.
- **Little was lost to luck or time,** except in a few lines. 1...d5 against 1.d4 fell the most, from
  +3.8 to +3.1.

### What the longer look changed

**The first moves recommended stay the same, and sound moves cost nothing.** In 2026 the 26 sound repertoires score the
same on average as with the quick look (-0.01). Those with gambits lose 0.2, as they no longer have blunders. It was
decided before seeing this that the new moves replace the old ones.

- **Most moves stay.** About one sound move in nine changed, and 3% of those with gambits allowed.
- **Stockfish's scores moved by 0.07 pawns** typically, and by more than 0.3 in 3% of positions. The starting position
  itself went from +0.34 to +0.27. So sound now means no lower than -0.23 for White and -0.77 for Black, where it was
  -0.16 and -0.84.
- **White gains a little:** +0.2 with 1.d4 and +0.1 with 1.e4 in 2026. The Vienna Gambit is now sound.
- **Black loses a few sharp lines.** 1...Nc6 against 1.e4 falls by 1.0, as 2.d4 e5 is not sound, and 1...d6 by 0.5.
- **1...e5 against 1.d4 drops from +6.0 to +3.0 with gambits allowed.** The Englund's 2.dxe5 d6 is 1.7 pawns behind.

## White

| Start | Usual play | Sound | Gambits allowed | New players, sound | New players, gambits | 2026, sound | 2026, gambits |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.d4 | +0.6 | **+5.6 ± 0.2** | +6.1 ± 0.3 | +5.3 ± 0.2 | +5.7 ± 0.3 | +5.5 ± 0.3 | +6.3 ± 0.3 |
| 1.e4 | -0.3 | **+4.9 ± 0.3** | +5.5 ± 0.3 | +4.9 ± 0.2 | +4.8 ± 0.3 | +5.0 ± 0.2 | +5.5 ± 0.3 |
| 1.Nf3 | +0.6 | **+4.2 ± 0.2** | +4.3 ± 0.3 | +4.1 ± 0.2 | +4.1 ± 0.3 | +4.1 ± 0.3 | +4.2 ± 0.3 |
| 1.c4 | +0.9 | **+3.5 ± 0.2** | +3.7 ± 0.4 | +3.4 ± 0.2 | +3.4 ± 0.5 | +3.5 ± 0.2 | +3.9 ± 0.3 |

"New players" counts only the first 10 games of each player after the same three moves of each side.
They get the same moves. Moves chosen from new players' games alone did worse for them, by 0.2 points on
average, as there are fewer games to learn from. The rule was
set before seeing this: use them only if they do better.

### The main moves of the sound 1.d4 repertoire

| Black plays | Then | Share of games | Average score after it |
|---|---|---:|---:|
| 1...d5 | 2.c4 | 44% | +1.9 |
| ...2.c4 e6 | 3.Nc3, and 4.a3 or 4.Bf4 after 3...Nf6 | 12% | +1.2, +1.5 or +2.2 |
| ...2.c4 dxc4 | 3.e3 | 10% | +4.6 |
| ...2.c4 c6 | 3.Nc3, and 4.Bf4 after 3...Nf6 | 12% | +1.3, +2.6 |
| ...2.c4 Nf6 | 3.cxd5, and 4.e4 after 3...Nxd5 | 7% | +4.5, +5.4 |
| 1...Nf6 | 2.Nc3 | 19% | +1.3 |
| ...2.Nc3 d5 | 3.Bf4 | 7% | +2.5 |
| ...2.Nc3 g6 | 3.e4 | 5% | +3.8 |
| 1...e6 | 2.e3, and 3.Bd3 after 2...d5 | 9% | +1.3, +4.6 |
| 1...e5 | 2.dxe5 | 6% | -1.0 |
| 1...c5 | 2.c3 | 4% | +0.8 |

- **Against 1...d5 it is now 2.c4.** Both halves of the players pick it. 2.Bf4, recommended before, is
  close: in 2026 the whole line scored +5.0 ± 0.5 with 2.Bf4 and +5.8 ± 0.4 with 2.c4.
- **2.Nc3 against 1...Nf6 is clear.** After 2...d5 3.Bf4 it is the Jobava London.
- **With 1.e4, the move against 1...e5 is unclear.** 2.Nc3, for the Vienna Gambit, and 2.d4 are about as good.
- **With gambits allowed, the move against 1...d5 is unclear.** The full data gives 2.e4, the
  Blackmar-Diemer, but neither half of the players would choose it alone.

## Black against 1.e4

| Reply | Usual play | Sound | Gambits allowed | New players, sound | New players, gambits | 2026, sound | 2026, gambits |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1...e5 | -0.6 | **+5.9 ± 0.2** | +6.9 ± 0.3 | +5.8 ± 0.2 | +6.5 ± 0.2 | +5.8 ± 0.2 | +6.8 ± 0.3 |
| 1...d5 | +1.0 | **+5.8 ± 0.3** | +5.9 ± 0.4 | +5.6 ± 0.3 | +5.7 ± 0.3 | +5.9 ± 0.5 | +6.0 ± 0.6 |
| 1...Nc6 | +0.4 | **+5.0 ± 0.2** | +6.6 ± 0.3 | +4.9 ± 0.2 | +6.0 ± 0.4 | +4.9 ± 0.3 | +6.5 ± 0.3 |
| 1...e6 | +1.2 | **+4.8 ± 0.3** | +4.7 ± 0.4 | +4.5 ± 0.3 | +4.3 ± 0.3 | +4.7 ± 0.5 | +4.6 ± 0.6 |
| 1...c5 | +0.8 | **+4.5 ± 0.3** | +4.5 ± 0.4 | +3.9 ± 0.2 | +3.9 ± 0.4 | +4.3 ± 0.7 | +4.3 ± 0.7 |
| 1...c6 | +1.3 | **+4.0 ± 0.2** | +4.0 ± 0.5 | +4.1 ± 0.2 | +4.1 ± 0.4 | +4.3 ± 0.4 | +4.5 ± 0.6 |
| 1...g6 | +0.7 | **+3.3 ± 0.2** | +3.5 ± 0.3 | +3.2 ± 0.2 | +3.4 ± 0.3 | +3.1 ± 0.4 | +3.2 ± 0.5 |
| 1...d6 | +0.4 | **+2.9 ± 0.3** | +4.2 ± 0.5 | +2.4 ± 0.2 | +3.3 ± 0.5 | +2.8 ± 0.3 | +4.0 ± 0.6 |
| 1...Nf6 | +1.0 | not sound | +4.3 ± 0.3 |  | +4.3 ± 0.2 |  | +4.3 ± 0.4 |
| 1...b6 | +0.2 | not sound | +2.1 ± 0.3 |  | +1.9 ± 0.3 |  | +2.5 ± 0.8 |

- **1...e5 (sound):** 2.Nf3 Nc6, then 3.Bc4 Nf6, 3.Bb5 f5 (Schliemann), and 3.d4 exd4 4.Nxd4 Qh4.
  Against 4.Ng5 it plays 4...d5 5.exd5 Nd4 (Fritz). Sound by the half-pawn rule, but sharp.
- **1...Nc6** mostly reaches the same positions, by 2...e5.
- **1...d5 (sound):** 2.exd5 Nf6, then 3.c4 c6, 3.d4 Bg4 (Portuguese) and 3.Nc3 Nxd5.
- **1...c6** has the best result as usually played, but a repertoire adds only 2.7 points.

## Black against 1.d4

| Reply | Usual play | Sound | Gambits allowed | New players, sound | New players, gambits | 2026, sound | 2026, gambits |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1...c5 | +1.2 | **+4.8 ± 0.3** | +4.6 ± 0.4 | +4.9 ± 0.2 | +4.7 ± 0.4 | +5.0 ± 0.4 | +5.4 ± 0.5 |
| 1...d5 | -1.5 | **+3.8 ± 0.2** | +4.4 ± 0.3 | +3.6 ± 0.3 | +4.3 ± 0.3 | +3.1 ± 0.5 | +3.6 ± 0.7 |
| 1...Nf6 | -0.2 | **+3.6 ± 0.3** | +3.5 ± 0.4 | +3.4 ± 0.3 | +3.4 ± 0.4 | +3.6 ± 0.6 | +4.0 ± 0.8 |
| 1...e6 | -0.8 | **+3.0 ± 0.3** | +3.0 ± 0.4 | +2.7 ± 0.3 | +2.6 ± 0.3 | +2.9 ± 0.5 | +3.3 ± 1.1 |
| 1...d6 | +0.6 | **+2.9 ± 0.3** | +3.4 ± 0.4 | +2.4 ± 0.2 | +2.9 ± 0.4 | +3.0 ± 0.4 | +2.9 ± 0.7 |
| 1...g6 | +0.6 | **+2.4 ± 0.2** | +2.6 ± 0.3 | +2.4 ± 0.2 | +2.6 ± 0.3 | +2.3 ± 0.4 | +2.6 ± 0.5 |
| 1...c6 | -0.8 | **+2.3 ± 0.3** | +2.4 ± 0.4 | +2.0 ± 0.3 | +2.2 ± 0.4 | +2.4 ± 0.6 | +2.2 ± 0.8 |
| 1...f5 | -0.4 | **+1.2 ± 0.2** | +1.3 ± 0.3 | +1.0 ± 0.3 | +1.0 ± 0.3 | +1.1 ± 0.5 | +1.2 ± 0.6 |
| 1...e5 | +1.3 | not sound | +3.0 ± 0.1 |  | +2.8 ± 0.2 |  | +3.0 ± 0.3 |
| 1...b6 | +0.1 | not sound | +2.0 ± 0.4 |  | +1.5 ± 0.4 |  | +2.1 ± 0.6 |

- **1...c5:** 2.d5 Nf6 3.c4 b5 is a Benko Gambit (sound, despite its name), 2.dxc5 e6, and 2.Nf3 cxd4.
- **1...Nf6** aims for the same Benko: 2.c4 c5 3.d5 b5.
- **1...e5** is the Englund Gambit. Stockfish has Black 1.5 pawns down, and after 2.dxe5 no reply is allowed here.

Against 1.c4 a sound repertoire scores +2.6 ± 0.5, and against 1.Nf3 +2.8 ± 0.3.

## Do gambits work?

**A gambit here gives up more than half a pawn from the starting position, by Stockfish 19.** White starts
at +0.27, so that is below -0.23 for White or -0.77 for Black. By this rule 16 of the 29 openings tested
are gambits. The other 13, such as the Queen's Gambit and the Benko, are gambits in name only.

The tables show the score of the side that offers it, whatever follows. "All moves there" is the
average in the same position.

| Gambit | Score | All moves there | New players | Below 1400 | 2200 and up | Stockfish |
|---|---:|---:|---:|---:|---:|---:|
| **White** | | | | | | |
| Danish | +3.5 ± 0.1 | +1.3 | +1.4 ± 0.1 | +3.7 ± 0.2 | -1.0 ± 0.9 | -0.3 |
| Halloween | +2.4 ± 0.4 | +0.5 | +1.0 ± 0.4 | +2.7 ± 0.5 | -1.7 ± 1.3 | -1.9 |
| Alapin (French) | +2.1 ± 0.5 | -1.3 | +1.4 ± 0.6 | +0.4 ± 1.8 | +1.1 ± 1.6 | -0.4 |
| Blackmar-Diemer | +1.0 ± 0.1 | +1.5 | -0.1 ± 0.1 | -0.5 ± 0.2 | +0.4 ± 0.6 | -0.7 |
| King's | +0.9 ± 0.0 | +0.6 | +0.8 ± 0.0 | +2.4 ± 0.1 | -1.7 ± 0.5 | -0.5 |
| Tennison | -0.4 ± 0.1 | -1.5 | -1.7 ± 0.1 | -1.2 ± 0.2 | -2.4 ± 1.4 | -1.2 |
| Wing (Sicilian) | -0.9 ± 0.2 | -0.8 | -1.5 ± 0.2 | -3.0 ± 0.6 | -0.2 ± 0.7 | -0.2 |
| Cochrane | -1.0 ± 0.4 | 0.0 | -1.1 ± 0.4 | -0.2 ± 1.0 | -1.7 ± 1.7 | -1.0 |
| **Black** | | | | | | |
| Rousseau | +4.2 ± 0.2 | -0.2 | +2.9 ± 0.2 | +4.2 ± 0.3 | +2.7 ± 1.7 | -1.5 |
| Stafford | +3.9 ± 0.2 | +0.7 | +2.9 ± 0.3 | +5.3 ± 0.2 | +2.9 ± 1.1 | -2.1 |
| Englund with 2...d6 | +2.5 ± 0.1 | +1.0 | +0.5 ± 0.1 | +2.3 ± 0.2 | -0.8 ± 0.8 | -1.7 |
| Elephant | +2.2 ± 0.1 | -0.6 | +0.2 ± 0.2 | -0.1 ± 0.2 | +4.3 ± 0.6 | -1.1 |
| Scandinavian with 2...c6 | +1.9 ± 0.1 | +0.7 | +0.2 ± 0.1 | +0.3 ± 0.3 | +1.6 ± 0.6 | -1.0 |
| Englund | +1.3 ± 0.0 | -0.6 | +0.8 ± 0.0 | +1.2 ± 0.1 | -0.3 ± 0.4 | -1.5 |
| Budapest | +1.3 ± 0.1 | +0.3 | +1.4 ± 0.2 | +1.6 ± 0.6 | +0.1 ± 0.3 | -0.8 |
| Latvian | +1.0 ± 0.2 | -0.6 | -0.7 ± 0.2 | -0.6 ± 0.3 | +3.3 ± 1.3 | -1.6 |

- **Most beat the usual moves.** The Blackmar-Diemer, the Cochrane and the Wing do not.
- **The King's works at once:** it scores about the same for newcomers.
- **Others need study:** newcomers lose more than half of the Danish's score, most of the Elephant's, and
  all of the Latvian's.
- **White's fade as ratings rise.** From 2200 up none clearly gains. The Elephant and the Latvian do
  better there, probably because only players who know them well play them at that level.
- **The repertoires with gambits assume the follow-up too.** Their figures for new players count
  only newcomers who also found the later moves.

### Gambits in name only

| Opening | Score | All moves there | New players | Below 1400 | 2200 and up | Stockfish |
|---|---:|---:|---:|---:|---:|---:|
| **White** | | | | | | |
| Vienna | +5.2 ± 0.1 | +1.7 | +4.9 ± 0.1 | +6.6 ± 0.2 | +1.5 ± 0.6 | -0.1 |
| Göring | +4.1 ± 0.2 | +2.5 | +3.0 ± 0.3 | +4.7 ± 0.5 | +0.1 ± 0.9 | -0.1 |
| Staunton | +3.2 ± 0.3 | +0.4 | +3.2 ± 0.3 | +0.1 ± 0.9 | +1.6 ± 0.8 | 0.0 |
| Scotch | +2.8 ± 0.1 | +2.5 | +2.4 ± 0.2 | +4.2 ± 0.2 | +0.2 ± 0.5 | +0.1 |
| Queen's | +1.9 ± 0.0 | +1.5 | +1.9 ± 0.0 | +2.6 ± 0.1 | +0.3 ± 0.1 | +0.3 |
| Evans | +1.2 ± 0.2 | -0.4 | +1.1 ± 0.2 | +2.3 ± 0.3 | -2.1 ± 0.9 | 0.0 |
| Smith-Morra | +0.5 ± 0.1 | -0.8 | -0.2 ± 0.1 | +0.6 ± 0.3 | -0.5 ± 0.4 | -0.1 |
| **Black** | | | | | | |
| Icelandic | +5.5 ± 0.2 | +4.6 | +4.6 ± 0.3 | +6.2 ± 0.5 | +5.0 ± 1.6 | -0.4 |
| Portuguese | +4.4 ± 0.3 | +0.7 | +3.8 ± 0.8 | +1.1 ± 2.1 | +4.2 ± 0.5 | -0.7 |
| Benko | +3.7 ± 0.2 | +2.4 | +3.6 ± 0.2 | +2.7 ± 1.2 | +1.5 ± 0.4 | -0.7 |
| Schliemann | +3.7 ± 0.2 | -0.9 | +2.3 ± 0.3 | +1.9 ± 0.7 | +4.8 ± 0.5 | -0.6 |
| Albin | +0.4 ± 0.1 | -1.9 | -0.1 ± 0.2 | -0.7 ± 0.3 | +1.4 ± 0.7 | -0.7 |
| From's | +0.4 ± 0.2 | -0.2 | +0.4 ± 0.2 | +1.1 ± 0.5 | -2.1 ± 0.5 | -0.3 |

- **All 13 beat the usual moves.** The Vienna does best of White's, also for newcomers and from 2200 up.
- **Some are close to the line.** The Budapest, a gambit above, gives up 0.52 pawns and the Wing 0.51. The Benko gives up
  0.44 and the Vienna 0.40. With the quick look the Vienna, the Smith-Morra and the Portuguese were just past it.

## Does it depend on rating?

The same sound repertoires, by the player's rating:

| Start | Below 1400 | 1400 to 1799 | 1800 to 2199 | 2200 and up |
|---|---:|---:|---:|---:|
| White 1.d4 | +6.5 ± 0.3 | +6.4 ± 0.1 | +4.9 ± 0.1 | +2.3 ± 0.4 |
| White 1.e4 | +6.5 ± 0.2 | +5.3 ± 0.1 | +4.0 ± 0.2 | +1.6 ± 0.4 |
| 1.e4 e5 | +7.0 ± 0.1 | +6.2 ± 0.1 | +4.8 ± 0.1 | +3.1 ± 0.5 |
| 1.e4 d5 | +6.4 ± 0.5 | +6.0 ± 0.3 | +5.4 ± 0.3 | +3.4 ± 0.6 |
| 1.e4 c6 | +4.6 ± 0.2 | +4.4 ± 0.2 | +3.5 ± 0.2 | +2.2 ± 0.5 |
| 1.d4 c5 | +5.9 ± 0.6 | +6.0 ± 0.3 | +4.5 ± 0.3 | +2.0 ± 0.5 |

**A repertoire of one's own level is no better.** Choosing moves from games at one level alone scored
lower in most cases, because there are fewer games to learn from.

## What about masters?

This uses 194,000 broadcast games. For all three million of the masters database, see [masters](masters.md).

These are 193,662 games between players rated 2200 to 2899, from Lichess's broadcasts of 2020 to 2025. Most
were played over the board. Results count both players' ratings.

**The repertoires' moves are about average there.** This part is for the moves chosen with the quick
look. Of the moves that come up in at least 3% of a sound
repertoire's games, 76 have 100 or more master games. White's score +0.1 ± 0.5 against the other moves in the same
position, and Black's -0.5 ± 0.5. The other 374 moves have too few games to say.

| Position | Move | Master games | Share | Against the other moves |
|---|---|---:|---:|---:|
| 1.d4 d5 | 2.c4 | 13,843 | 75% | **+1.9 ± 1.2** |
| 1.d4 Nf6 | 2.Nc3 | 695 | 2% | -1.0 ± 3.0 |
| 1.e4 c5 | 2.c3 | 1,736 | 5% | -1.6 ± 1.7 |
| 1.e4 | 1...e5 | 30,498 | 34% | +0.1 ± 0.5 |
| 1.e4 e5 2.Nf3 Nc6 3.Bb5 | 3...f5 | 174 | 1% | +1.3 ± 5.5 |
| 1.d4 | 1...c5 | 165 | 0.3% | -2.2 ± 5.4 |
| 1.d4 Nf6 2.c4 c5 3.d5 | 3...b5 | 436 | 44% | -0.9 ± 4.6 |

**Ratings matter here.** Without them 2.Nc3 looks worse, at -3.6. Those who play it are weaker compared with their
opponents than other masters in that position, by 25 rating points.

**Whole repertoires gain nothing among masters.** Of the 18 sound ones with at least 1,000 master games, 2 are clearly
better than usual play and 2 are clearly worse. They average 1.0 points below usual play, but each one is
only known to about ±4 points. White's four average 0.7 above usual play, and
Black's 1.4 below it.

### Do masters just follow Stockfish?

**In what they play, nearly. In who wins, its score says little.** This compares 1,071 moves with at least 100
master games each, with the other such moves in the same position.

| Pawns behind the best common move | Moves | Points |
|---|---:|---:|
| up to 0.1 | 347 | -0.1 ± 0.2 |
| 0.1 to 0.2 | 182 | -0.5 ± 0.3 |
| 0.2 to 0.3 | 95 | -0.1 ± 0.3 |
| 0.3 to 0.4 | 39 | -0.5 ± 0.8 |
| 0.4 to 0.5 | 13 | -0.6 ± 1.0 |

- **Masters rarely leave the engine's favorites.** In 98.6% of games the move is within 0.3 pawns of the
  best common one, and in 84% within 0.1.
- **What is left hardly matters.** The common moves in a position really differ by about half a point. And the
  engine is unsure about such small gaps: a shorter and a longer search agree on them only in part
  (correlation 0.78).
- **Blitz is no guide to masters.** A move that gains one point in blitz gains masters 0.0 (-0.2 to +0.2).

A few moves stand out, by far more than Stockfish's scores suggest:

| Position | Move | Against the other moves | Stockfish, against the others |
|---|---|---:|---:|
| 1.e4 e6 2.d4 d5 | 3.Nc3 | +3.5 ± 1.6 | +0.14 |
| | 3.Nd2 | -3.6 ± 1.8 | -0.07 |
| 1.d4 Nf6 | 2.c4 | +1.8 ± 0.8 | 0.00 |
| | 2.Nf3 | -1.7 ± 0.9 | +0.07 |
| 1.d4 Nf6 2.Nf3 e6 3.Bf4 | 3...d5 | +11.5 ± 5.8 | +0.02 |

All five hold in both halves of the players. The last has only 227 games. At this level of certainty up to 7% of finds are
chance.

## How much to learn

Sound repertoires that stop after each move and then play as people usually do, in June's games:

| Known to move | White 1.d4 | White 1.e4 | 1.e4 e5 | 1.d4 c5 |
|---:|---:|---:|---:|---:|
| 1 | +0.6 | -0.3 | -0.6 | +1.2 |
| 2 | +1.6 | +1.1 | +0.3 | +2.2 |
| 3 | +2.9 | +2.3 | +1.9 | +3.1 |
| 4 | +3.7 | +3.2 | +3.3 | +3.3 |
| 5 | +4.1 | +3.7 | +4.3 | +3.5 |
| 6 | +4.2 | +3.9 | +4.6 | +3.5 |
| 8 | +4.2 | +4.0 | +4.7 | +3.5 |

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
| 1.d4 Nf6 2.c4 e6 | 3.Nc3 (allows the Nimzo) | +0.5 ± 0.1 | +0.16 |
| | 3.Nf3 | +0.9 ± 0.1 | +0.19 |
| | 3.g3 | **+1.9 ± 0.3** | +0.21 |
| | 3.a3 | +0.8 ± 0.4 | +0.00 |
| 1.d4 Nf6 2.c4 c5 | 3.d5 | **-2.7 ± 0.1** | **+0.61** |
| | 3.Nf3 | -0.2 ± 0.4 | +0.08 |
| | 3.e3 | -0.4 ± 0.4 | +0.24 |
| | 3.dxc5 | +0.2 ± 0.6 | +0.02 |
| ...3.d5 e6 (modern Benoni) | 4.Nc3 | 0.0 ± 0.2 | +0.81 |
| 1.d4 Nf6 2.c4 e6 3.Nf3 c5 | 4.d5 | +1.1 ± 0.5 | +0.65 |
| 1.d4 c5 | 2.d5 | -0.5 ± 0.1 | +0.66 |
| | 2.c3 | **+0.8 ± 0.2** | +0.09 |
| 1.d4 c5 2.d5 e5 (old Benoni) | 3.e4 | -0.3 ± 0.5 | +1.28 |
| | 3.c4 | -1.5 ± 0.4 | +0.98 |
| | 3.Nc3 | +2.1 ± 1.0 | +1.43 |
| 1.d4 Nf6 2.c4 g6 (King's Indian) | 3.Nc3 | -0.7 ± 0.1 | +0.27 |
| | 3.g3 | +0.3 ± 0.4 | +0.22 |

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

So at move 10 a repertoire can only aim for a type of position, not a position. In the full data, 39%
of games are in a position with at least 1,000 games after move 5. If orders are kept apart, 34% are.

Merging the orders raises the score of a repertoire by 1.3 points on average over the eight first
moves.

## Limits

- **Not proof of cause, but two checks hold.** Compared with the same players' results with the other
  color, the gains are nearly as large: 4.8 instead of 5.0 points for 1.d4, 6.0 instead of 6.5 for
  1.e4 e5. And the order that led to a position explains only about a tenth of the differences
  between positions.
- **Some rare lines rest on a few players.** The scores of new players are safer there, as each player counts for at
  most 10 games in a line.
- **Games that ended before move 5 are missing.** So lines where a quick loss is common look a little
  better than they are. An earlier version even recommended 1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 with gambits allowed,
  which allows 4.Qxf7 mate: only the opponents who missed it were counted. Moves that are
  1.5 pawns or more behind are now left out.
- **"New" players** may have known a line before January 2025.
- **Small next to blunders.** Going from usual play to one of the best repertoires gains about 3 to 6
  points per 100 games. That is worth avoiding one average blunder every 3 to 7 games.
- **Masters are not all of them.** The broadcasts miss many games, and a few are online or from engines rated below
  2900. Moves with fewer than 100 games were not compared, so rare surprises are not covered.
- **Blitz only.** With more time, opponents may handle gambits better.
- **Changed along the way.** The first version used 5% of players and found smaller gains (3.1 for
  1.d4), because it could follow and choose fewer lines. The second used every player from June to September 2025,
  and the third a quick look by Stockfish alone. The first's results also depended slightly on the
  order in which positions were visited, by at most 0.9 points, which is fixed. The defences, gambits,
  levels and depths were set before seeing their results on the full data.
- **Many comparisons.** The tables of gambits, openings and sidesteps were not tested on a second
  half.

The tables are in [transpositions/](transpositions/), from
[scripts/transpositions.py](../scripts/transpositions.py), [scripts/fresh.py](../scripts/fresh.py) and
[scripts/masters.py](../scripts/masters.py), run by
[transpositions.yml](../.github/workflows/transpositions.yml).
