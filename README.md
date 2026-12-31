# chess_opening_analysis

New uv project, Python, DuckDB + Polars, ruff + pyright.

Goal: estimate which chess opening choices score best by Elo band,
comparing each player with themselves. No style features yet.

Build only step 1, the data layer:
- Source: Lichess/standard-chess-games parquet on Hugging Face, one month
- Rated blitz only; exclude bots and games under 5 full moves
- Keep a game if hash(username) selects EITHER player (~5% of players),
  using a stable hash. Process one file at a time; must be resumable.
- Output one row per sampled player per game: game_id, player, color,
  player_elo, opp_elo, score (1/0.5/0), timestamp, first 10 plies
- Derive decision nodes the player controls:
  White move 1; Black reply to 1.e4; Black reply to 1.d4
- Add prior_games_with_choice, using only earlier games in the sample

Tests: no duplicate (game_id, player); score matches result and color;
prior counts never include the current or a later game.

Run on ONE file first. Report row counts, games per player, and how many
players used 2+ choices at the same node. Stop there.

## Running

```bash
uv sync
uv run chess-opening-analysis --files all                 # download, filter, combine, check
uv run chess-opening-analysis --files all --extract-only  # download and filter only
uv run chess-opening-feasibility                          # Phase 1 simulation, under a minute
uv run python -m chess_opening_analysis.feasibility_report
uv run pytest
```

Without `--files`, only file 0 of each month in `config.toml` is used.
Finished files are skipped, so rerun the same command after an interruption. Set `HF_TOKEN`
if Hugging Face rate-limits you. Results for each phase are in `reports/`.

| Output | One row per |
| --- | --- |
| `data/games/month=*/` | sampled player and game, with the first 10 plies (June: full moves) |
| `data/decisions/month=*/` | sampled player, game and node, with `choice` and `prior_games_with_choice` |

### Every player

Each month is a [GitHub release](https://github.com/JamesYouL2/chess_opening_analysis/releases),
made with `uv run chess-opening-release --config config.every.toml --data-dir data/every`. June
has full move lists, the other months the first 10 plies. To run Phase 1 on every player:

```bash
uv run chess-opening-fetch --months 2025-06,2025-07   # download, verify, combine, check
uv run chess-opening-feasibility --config config.every.toml --data-dir data/every
uv run python -m chess_opening_analysis.feasibility_report --data-dir data/every
```

Fetching drops June's move lists after checking the file, unless you pass `--keep-moves`.
Players are processed in ranges, so memory peaked at about 4 GB. Both steps together took 47
minutes on a 6-core machine and use about 7 GB of disk.

The decisions table for June and July is also a release, `decisions-2025-06-to-07-100pct`.

### Phase 2 on GitHub Actions

[phase-2.yml](.github/workflows/phase-2.yml) runs Phase 2 on every player without storing any
data locally. Eight jobs each download part of a month and divide its games among 12 buckets of
players, 12 jobs reduce a bucket to sums per player, node and choice, and one job fits every
model to those sums. It takes about 4 minutes. Download the results with
`gh run download --name results`; the current ones are in `reports/phase_2/`.

`uv run chess-opening-phase2 all` does the same on the local sample in under a minute.

[phase-3.yml](.github/workflows/phase-3.yml) scores the frozen model in `reports/phase_2` on
September in the same way, in about 5 minutes.

[phase-4.yml](.github/workflows/phase-4.yml) computes style features from June's full games and
measures how reliable they are.

[phase-5.yml](.github/workflows/phase-5.yml) tests whether style changes which choices are best, from the
stored results of the runs above.

[familiarity.yml](.github/workflows/familiarity.yml) tests whether less common moves score better
because opponents know them less. [surprise.yml](.github/workflows/surprise.yml) repeats that with
a placebo: the same opponents' experience in games where the usual move was played.

[repertoire.yml](.github/workflows/repertoire.yml) looks for the best moves at all ratings together,
down to moves played in 0.2% of games, with one list for players new to a move and one for
specialists. Rarer moves need more evidence, and [confirm.yml](.github/workflows/confirm.yml) tests
them again on May 2025.

[learning.yml](.github/workflows/learning.yml) tests which openings teach the most: how players do
in their other games after taking up a move, compared with players who took up a different one.

`uv run chess-opening-theory` compares how well moves score with how much theory they have.

[lines.yml](.github/workflows/lines.yml) does the same at 250 common positions at moves 2 to 5, and
tests the best moves again on May 2025. It takes about 40 minutes.

[critical.yml](.github/workflows/critical.yml) has Stockfish score every position of 20,000 games
to find where games are won and lost, and compares its opinion of opening moves with their results:
[report](reports/critical.md).

`scripts/` has quick checks on the results: [form](reports/form.md) (losing streaks),
[clock](reports/clock.md) (time) and [decided](reports/decided.md) (how much openings matter).
[middlegame](reports/middlegame.md) splits what decides games into blunders, quieter moves, the clock,
endgames, openings and more, by rating.
[transpositions](reports/transpositions.md) finds the best repertoires for
White and for Black against 1.e4 and 1.d4, with move orders merged, from every player's games
([transpositions.yml](.github/workflows/transpositions.yml)), and scores well-known gambits. It tests them
on games from 2026 and on masters, whose moves it also compares with Stockfish
([fresh.py](scripts/fresh.py), [masters.py](scripts/masters.py)).

### The page

[jamesyoul2.github.io/chess_opening_analysis](https://jamesyoul2.github.io/chess_opening_analysis/)
compares a Lichess player's openings with the best moves. It is served from `docs/`, and the
browser does all the work. After changing the lists or `[page]` in `config.every.toml`, run
`uv run chess-opening-page` to update `docs/data.json`. To try it locally:
`python3 -m http.server -d docs`. Lichess refuses headless browsers, so test in a normal one.

The nodes are defined in `src/chess_opening_analysis/nodes.py`.
