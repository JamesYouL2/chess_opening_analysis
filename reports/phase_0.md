# Phase 0: data layer, one file

Source: `Lichess/standard-chess-games`, September 2025, file 0 of 62, revision `de4e636`.
The files are in time order. This one covers 2025-09-01 00:00 to 13:44 UTC.

## Row counts

| Step | Games |
| --- | ---: |
| In the file | 1,404,031 |
| Rated blitz | 653,563 |
| Without bots | 651,875 |
| At least one sampled player | 64,206 |
| Finished, 5+ full moves | 63,451 |

These give 65,100 player-game rows, because both players were sampled in 1,649 games.
A 5% player sample should keep 9.75% of games; it kept 9.85%.

## Games per player

11,675 players, 5.58 games each on average.

| p25 | median | p75 | p90 | p99 | max | players with 2+ games |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 7 | 13 | 35 | 94 | 8,671 |

## Players using 2+ choices at the same node

| Node | Decisions | Players | Seen 2+ times | Used 2+ choices |
| --- | ---: | ---: | ---: | ---: |
| White move 1 | 32,618 | 9,813 | 6,169 | 864 |
| Black vs 1.e4 | 19,542 | 7,933 | 4,230 | 850 |
| Black vs 1.d4 | 8,440 | 4,894 | 1,816 | 386 |
| White after 1.e4 e5 | 8,096 | 4,163 | 1,843 | 321 |
| White after 1.e4 c5 | 3,425 | 2,228 | 640 | 120 |
| White after 1.d4 d5 | 3,575 | 1,844 | 828 | 125 |
| White after 1.d4 Nf6 | 1,555 | 953 | 311 | 59 |
| Any node | 77,251 | 11,475 | 6,840 | 1,950 |

Only players who switch inform a within-player comparison. In half a day, 14% of players seen
twice or more at White move 1 switched. A longer window should raise that, but this file
cannot show by how much.

## Cost

| | One file (measured) | September (62 files) | Four months, June to September (259 files) |
| --- | ---: | ---: | ---: |
| Download | 1.00 GB | 62.5 GB | about 260 GB |
| Download time | 33 s | about 35 min | about 2.4 h |
| Extraction time | 12 s | about 12 min | about 50 min |
| Kept on disk | 9.6 MB | about 0.6 GB | about 2.5 GB |

These were projections. The real download is in `phase_1.md`: 261.6 GB in 98 minutes.
September's size is the exact total of its files. The other projections scale up one file, and
download time depends on the connection. Peak memory was 0.5 GB. Raw files are deleted once
checked, so only one is on disk at a time.

## Checks

- On this file: no duplicate (game_id, player); every score, color and Elo matches the raw
  game; every prior count matches a separate count of strictly earlier games.
- 4,000 random games parsed again with python-chess: no differences.
- Killed during extraction and rerun: identical output.
- Nodes are tested against hand-written games.

## Things to know before Phase 1

- Swiss blitz events are labelled "Blitz swiss", without "Rated". They are rated and included.
- `prior_games_with_choice` starts from zero at the first loaded game, so it is left-censored.
  Games with the same start second do not count each other.
- Nodes match exact move order. Transpositions are not merged.
- Full move lists are kept for June only, the month Phase 4 takes style from. Other months keep
  the first 10 plies. Raw files are deleted.
- Changing `[sample]` in `config.toml` means downloading everything again.
