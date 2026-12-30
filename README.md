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
