# Which chess openings score best?

An analysis of hundreds of millions of rated Lichess blitz games: which opening moves score best, for
whom, and how much it matters.

**[Try the page](https://jamesyoul2.github.io/chess_opening_analysis/):** the best repertoires as
move trees, and a comparison of your own openings with the best moves.

## What it found

"Points" are per 100 games, beyond what the ratings and color predict.

- **Openings matter little.** After move 5, the position says almost nothing about who will win a blitz
  game. Blunders at moves 11 to 30 decide far more. ([decided](reports/decided.md),
  [critical](reports/critical.md), [middlegame](reports/middlegame.md))
- **Some moves are still better, and it repeats in new games.** Most single choices are worth 1 to 3
  points. ([repertoire](reports/repertoire.md), [lines](reports/lines.md))
- **A whole repertoire is worth more.** The best sound ones score 3 to 6 points, and held up in games
  from 2026. ([transpositions](reports/transpositions.md))

  | Playing | Best sound repertoire | Score | As usually played | Among masters |
  |---|---|---:|---:|---:|
  | White | 1.d4, with 2.c4 against 1...d5 and 2.Nc3 against 1...Nf6 | +5.5 | +0.6 | -0.7 |
  | White, with 1.e4 | 1.e4, with the Vienna (2.Nc3) against 1...e5 | +4.9 | -0.3 | +0.3 |
  | Black against 1.e4 | 1...e5, with sharp lines such as the Schliemann | +5.9 | -0.6 | -0.1 |
  | Black against 1.d4 | 1...c5, aiming for a Benko Gambit | +4.8 | +1.2 | -0.5 |

- **These gains are against ordinary blitz opponents.** They shrink as ratings rise, and among masters
  they are gone. For masters nothing beats the most popular moves, and results follow Stockfish much more
  closely. But their moves would cost blitz players points. ([masters](reports/masters.md))
- **What works in blitz says little about what masters punish.** They punish the King's Gambit, 1.b4 and 1...b6, but
  not the Benko or the Queen's Gambit. ([masters](reports/masters.md#which-moves-do-masters-punish))
- **One repertoire can suit both:** 1.d4 with 2.c4, 1...e5, and 1...Nf6 with the Benko. It costs at most
  1.3 points in blitz, and masters do as well with it as with their own moves. ([hybrid](reports/hybrid.md))
- **Your rating and style hardly change the best choice.** ([Phase 3](reports/phase_3.md),
  [Phase 5](reports/phase_5.md))
- **Experience changes the best single moves, but not the best repertoire.** Gambits and sidelines such as
  1.b4 do well for players who know them, but one repertoire is best for newcomers, specialists and all others. ([specialists](reports/specialists.md))
- **Stockfish's score can be adjusted for humans,** mostly by the mistakes that people make in a line. It
  then explains twice as much, and the Vienna Gambit comes out best of the gambits.
  ([playability](reports/playability.md))
- **Maia, a model of how people play, knows much that Stockfish does not.** Together they explain 66% of the
  differences between positions, and Stockfish alone 35%. Real results still say more, where there are a few
  hundred games. ([maia](reports/maia.md))
- **Players rated 2200 and up can use the same repertoires,** with 1...d5 instead of 1...c5 against 1.d4. Maia adds
  nothing there once results are known. ([strong](reports/strong.md))
- **Rare moves keep their gains in new games,** but in 27 places a common one is as good or safer, so
  the page now has that one. Leaving out all moves that under 5% play costs 0.2 to 0.4 points. ([common](reports/common.md))
- **Surprise explains about a fifth of the edge of less common moves,** and time saved on the clock
  perhaps a quarter. The two overlap. ([surprise](reports/surprise.md), [clock](reports/clock.md))
- **Plans can be measured, but they are faint.** Players have plans of their own, and better players have clearer
  ones. In level games the opening says nothing measurable about who wins, and motifs such as outposts and rooks on
  open files say a little. This held up in new games. ([setups](reports/setups.md))
- **Motifs are worth playing for, but not because they belong to a plan.** From equally good positions the best nine give
  0.7 to 1.9 points. Attacking ones help people more than Stockfish says. A motif that follows up an
  earlier one does no better than the same motif on its own. ([motif-worth](reports/motif-worth.md))
- **Openings and plans lead to motifs mostly by making them possible** (72%), and partly because players choose them
  more. But motifs do not explain which openings score well. ([paths](reports/paths.md))
- **Less theory is not better by itself, and no opening clearly teaches more than another.**
  ([theory](reports/theory.md), [learning](reports/learning.md))

These are comparisons of games that were played, not proof that changing openings would help you.

## How it works

- **Data:** [Lichess's open database](https://database.lichess.org/), read from
  [Hugging Face](https://huggingface.co/datasets/Lichess/standard-chess-games). Rated blitz only,
  without bots or games under five moves.
- **Single moves** are judged by comparing players with themselves, so it does not matter that stronger
  players choose other openings.
- **Repertoires** compare each result with what the ratings and color predict, and treat a position as
  the same whatever the order of the moves.
- **Moves are never scored on the games that chose them.** Whether they hold is tested on other months.
- **"Sound"** means never more than half a pawn worse than the starting position, by Stockfish 19.
- **Rules are set before results are seen,** and null results are reported.

## Reports

| Report | Question |
|---|---|
| [transpositions](reports/transpositions.md) | Which repertoires do best with move orders merged? Do gambits work? Does it hold in 2026 and among masters? |
| [masters](reports/masters.md) | Is there a repertoire tuned for masters? Do they just follow Stockfish? |
| [hybrid](reports/hybrid.md) | What to play for both blitz and strong opponents? |
| [repertoire](reports/repertoire.md) | Which first moves are best for new players and for specialists? |
| [specialists](reports/specialists.md) | Do players who know an opening well need different moves? |
| [lines](reports/lines.md) | Are some moves better at moves 2 to 5? |
| [punishable](reports/punishable.md) | Which opening moves can be punished? |
| [playability](reports/playability.md) | Which positions are easier for people than Stockfish says? |
| [maia](reports/maia.md) | Does a model of human play add anything to Stockfish? |
| [strong](reports/strong.md) | Do players rated 2200 and up need other moves? Does Maia help to find them? |
| [common](reports/common.md) | Do the repertoires rely on rare moves, and where is a common one as good? |
| [critical](reports/critical.md) | Where are games won, and does Stockfish agree? |
| [middlegame](reports/middlegame.md) | What decides games: blunders, strategy or something else? |
| [decided](reports/decided.md) | How much of a blitz game is decided in the opening? |
| [surprise](reports/surprise.md) | Do less common moves score well because they surprise? |
| [clock](reports/clock.md) | Do the better openings work by saving time? |
| [form](reports/form.md) | Do openings only look good because of when people play them? |
| [setups](reports/setups.md) | What are setups and plans, do they matter, and are openings only a proxy for them? |
| [motif-worth](reports/motif-worth.md) | Is a motif worth playing for or preventing, and does a plan beat a weaker plan? |
| [paths](reports/paths.md) | How do openings and plans lead to motifs? |
| [theory](reports/theory.md) | Do openings with less theory score better? |
| [learning](reports/learning.md) | Which openings teach the most? |

What others have found about plans, motifs and openings is in [literature](literature/README.md).

The project began as a plan in phases, each with rules fixed in advance: [0, data](reports/phase_0.md),
[1, feasibility](reports/phase_1.md), [2, rating model](reports/phase_2.md),
[3, test on a month held back](reports/phase_3.md), [4, playing style](reports/phase_4.md),
[5, does style matter](reports/phase_5.md) and [6, the page](reports/phase_6.md).

## Running it

You need [uv](https://docs.astral.sh/uv/), which installs the right Python. Start with a 5% sample of
players:

```bash
uv sync
uv run chess-opening-analysis               # the first file of each month in config.toml
uv run chess-opening-analysis --files all   # everything
uv run chess-opening-phase2 all             # the rating model, under a minute
```

Finished files are skipped, so run the same command again after an interruption. Set `HF_TOKEN` if
Hugging Face limits your downloads.

| Output | One row per |
|---|---|
| `data/games/month=*/` | sampled player and game, with the first 10 plies (June: full moves) |
| `data/decisions/month=*/` | sampled player, game and choice, with `choice` and `prior_games_with_choice` |

### Every player

June to September 2025 are [GitHub releases](https://github.com/JamesYouL2/chess_opening_analysis/releases),
one per month, made with `chess-opening-release`. June has full moves, the others the first 10 plies.

```bash
uv run chess-opening-fetch --months 2025-06,2025-07   # download, verify, combine, check
uv run chess-opening-feasibility --config config.every.toml --data-dir data/every
```

This takes about 47 minutes on 6 cores, 4 GB of memory and 7 GB of disk. June's full moves are dropped
after checking unless you pass `--keep-moves`.

### The big runs

Everything on all players runs on GitHub Actions, started by hand from the Actions tab, so nothing
large is stored locally. Get the results with `gh run download <run> --name results`; the published
ones are in `reports/`.

| Workflow | What it does |
|---|---|
| [phase-2](.github/workflows/phase-2.yml), [3](.github/workflows/phase-3.yml), [4](.github/workflows/phase-4.yml), [5](.github/workflows/phase-5.yml) | The phases above, about 5 minutes each for 2 and 3 |
| [repertoire](.github/workflows/repertoire.yml), [confirm](.github/workflows/confirm.yml) | Best first moves, then a test on May 2025 |
| [lines](.github/workflows/lines.yml) | The same at 250 positions at moves 2 to 5, about 40 minutes |
| [familiarity](.github/workflows/familiarity.yml), [surprise](.github/workflows/surprise.yml) | Whether opponents' experience explains the gains |
| [learning](.github/workflows/learning.yml) | What players gain in their other games |
| [critical](.github/workflows/critical.yml) | Stockfish on every position of 20,000 games |
| [transpositions](.github/workflows/transpositions.yml) | Whole repertoires, gambits, and the tests on 2026 and masters |
| [specialists](.github/workflows/specialists.yml) | The same for specialists, from the games of a recent run of transpositions |
| [masters](.github/workflows/masters.yml) | Repertoires from the Lichess masters database, about 2 hours |
| [maia](.github/workflows/maia.yml) | Maia and Stockfish on 60,000 positions, about 15 minutes |
| [strong](.github/workflows/strong.yml) | Repertoires for players rated 2200 and up, about 20 minutes |
| [common](.github/workflows/common.yml) | The repertoires against more common moves, about 10 minutes |
| [swap](.github/workflows/swap.yml) | The repertoires on the page, with common moves where rare ones are not clearly better, about 15 minutes |
| [setups](.github/workflows/setups.yml) | The named openings as repertoires, such as the London against the Queen's Gambit |
| [motifs](.github/workflows/motifs.yml) | Plans and motifs in a later month; reading the games takes almost 3 hours, the rest 6 minutes |
| [worth](.github/workflows/worth.yml) | Motifs from equally good positions: Stockfish on 2.2 million positions, about 2.5 hours |

### The page

The page is served from `docs/` on `main`, and the browser does all the work. After changing the lists or
`[page]` in `config.every.toml`, run `uv run chess-opening-page` to update `docs/data.json`. Try it
with `python3 -m http.server -d docs`. Lichess refuses headless browsers, so use a normal one.

### Code

| Where | What |
|---|---|
| `src/chess_opening_analysis/` | The data layer, the phases and the page. Positions studied are in `nodes.py` |
| `scripts/` | Later questions, about one file each |
| `config.toml`, `config.every.toml` | Settings for the 5% sample and for every player |
| `tests/` | Tests in Python and, for the page, JavaScript |

```bash
uv run pytest && node --test tests/*.mjs
uv run ruff check && uv run ruff format --check && uv run pyright
```
