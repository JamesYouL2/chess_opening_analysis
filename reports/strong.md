# Repertoires for players rated 2200 and up, with Maia

**Strong players can keep the published repertoires.** Maia, asked about players rated 2300, adds nothing to what
results already say. Moves chosen for this level do score more, but only through lines that hardly anyone plays.

**One change is worth making: 1...d5 instead of 1...c5 against 1.d4.** It scores 0.9 ± 0.2 points more at this level.

## Did moves chosen for this level do better?

Results at 2200 and up are few, so each position started from a guess, which their own games then corrected. Scores are
points per 100 games, for the average of 24 sound repertoires, in their games of 2026, which no move was chosen from.

| Moves chosen from | Score |
|---|---:|
| Usual play | +0.2 |
| Everyone's results: the published repertoires | +1.5 |
| Their own results alone | +1.4 |
| Their results, starting from Stockfish and Maia | +2.3 |
| Their results, starting from Stockfish and everyone else's results | +2.7 |
| Their results, starting from all of these | +2.7 |

The last is 1.4 ± 0.3 points better than the published moves. By the rule set before, that is enough to replace them.

**But it should not,** because of what it is made of. These repertoires could have any move with 50 games in each half
of the players. With stricter limits the gain disappears:

| Games a move needs, in each half of the players | Gain over the published moves | Part due to Maia |
|---:|---:|---:|
| 50 | +1.4 ± 0.3 | +0.1 ± 0.1 |
| 500 | +0.6 ± 0.3 | -0.1 ± 0.1 |
| 2,000 | 0.0 ± 0.2 | 0.0 ± 0.0 |

The gain comes from lines such as 3.Be2 after 1.e4 e5 2.Nf3 Nc6, which 0.2% play. Those who do probably know it
well, so others may not score the same. This check was added after the first results, so the decision not to follow
the rule is a judgment.

## What does Maia add?

Share of the real differences between positions at this level that each explains, in 2026:

| From | White | Black |
|---|---:|---:|
| Stockfish | 0% | 0% |
| Stockfish, Maia | 30% | 28% |
| Stockfish, everyone else's results | 43% | 44% |
| Stockfish, everyone else's results, Maia | 48% | 49% |
| Stockfish, everyone else's and their own results | 95% | 94% |
| All of these | 96% | 94% |

- **Maia knows something about strong players** that Stockfish does not, and a little that weaker players' results do not.
- **It does not lead to better moves** once those results are known, at any of the three limits.
- **Without other results it is useful:** starting from Maia beats using their own games alone by 1.1 ± 0.4 points. That
  includes the gain from rarely played lines.

## The close calls

Some published moves had looked about equal to another at this level. This counts only follow-ups with at least 2,000 games in
each half, and games from both 2025 and 2026. Gains are for the other move, in the games that reach the position.

| After | Published | Other | Gain of the other | Maia prefers | Verdict |
|---|---|---|---:|---|---|
| 1.d4 | 1...c5 | **1...d5** | **+0.9 ± 0.2** | published | **change** |
| 1.d4 d5 2.c4 e6 | 3.Nc3 | 3.Nf3 | +0.8 ± 0.3 | other | change, less sure |
| 1.d4 | 1...c5 | 1...Nf6 | +0.3 ± 0.3 | published | equal |
| 1.e4 c5 2.Nf3 | 2...e6 | 2...d6 | +0.3 ± 0.3 | published | equal |
| 1.d4 c5 | 2.c3 | 2.d5 | +0.1 ± 0.2 | other | equal |
| 1.d4 d5 | 2.c4 | 2.Bf4 | -0.3 ± 0.3 | about equal | equal |
| 1.e4 | 1...e5 | 1...c5 | -0.8 ± 0.2 | published | keep |
| 1.d4 Nf6 | 2.Nc3 | 2.c4 | -1.2 ± 0.2 | published | keep |
| 1.e4 e5 | 2.Nc3 | 2.Nf3 | -1.3 ± 0.3 | published | keep |
| 1.d4 Nf6 2.c4 | 2...c5 | 2...e6 | -1.3 ± 0.2 | published | keep |
| 1.e4 e5 2.Nf3 Nc6 3.Bb5 | 3...f5 | 3...Nf6 | -4.8 ± 0.4 | published | keep |

- **1...d5 is better with every limit,** and in both years. Here strong players differ from everyone else, and Maia did not see it.
- **3.Nf3 is less sure:** with looser limits it is about equal.
- **The Schliemann (3...f5), 2.Nc3 against 1...Nf6 and the Vienna (2.Nc3) all hold up** at this level.

Of the seven that are not equal, Maia was right about six.

## How far to trust this

- **2026 has few games at this level,** 1.8 million. It can test the average of many repertoires, but not most single moves.
- **The gains are small.** Openings matter less here than for weaker players.
- **Who plays a move still matters.** Common moves are less affected, but not free of it.
- **The close calls were picked by hand** from [an earlier report](masters.md) and from the first results here, so the smaller ones
  may be luck.

## Data

17 million games by players rated 2200 and up from January to September 2025, and a quarter of four months of 2026. Maia-3 with 23
million parameters rated 47,013 positions, for two players rated 2300. Stockfish 19 scored the 15,613 that had no score yet,
with 1 million nodes each.

In `strong/`: `gains.csv` has the averages and `ways.csv` every repertoire, `explained.csv` how good the guesses are, and
`guesses.csv` how many games they count for (about 550 with all parts). `calls.csv` has the close calls with each limit.
`changed.csv` and `lines.csv` have the moves chosen with the loosest limit, which are **not** recommended. They come from
[strong.py](../scripts/strong.py), run by [the workflow](../.github/workflows/strong.yml) in about 20 minutes.
