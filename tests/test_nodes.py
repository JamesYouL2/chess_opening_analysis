import random
from collections.abc import Callable
from pathlib import Path

import polars as pl
import pytest
from conftest import OTHERS, SAMPLE, SAMPLED, Game, game

from chess_opening_analysis import checks
from chess_opening_analysis.extract import extract_shard
from chess_opening_analysis.nodes import build_decisions

ME = SAMPLED[0]
OPP = OTHERS[0]
TAIL = " Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7"
WriteRaw = Callable[..., Path]


def build(write_raw: WriteRaw, *shards: list[Game]) -> tuple[Path, pl.DataFrame]:
    outs = []
    for i, games in enumerate(shards):
        raw = write_raw(games, f"raw{i}.parquet")
        outs.append(raw.with_name(f"out{i}.parquet"))
        extract_shard(raw, outs[-1], SAMPLE)
    decisions = outs[0].with_name("decisions")
    build_decisions(outs, decisions)
    table = decisions / "*/*.parquet"
    return table, pl.read_parquet(table)


def priors(frame: pl.DataFrame, node: str = "white_move_1") -> dict[str, int]:
    rows = frame.filter(node=node).select("game_id", "prior_games_with_choice")
    return dict(rows.iter_rows())


@pytest.mark.parametrize(
    ("color", "moves", "expected"),
    [
        ("white", "c4 e5", {"white_move_1": "c4"}),
        ("white", "e4 e6", {"white_move_1": "e4"}),
        ("white", "e4 e5", {"white_move_1": "e4", "white_vs_e4_e5": "Nf3"}),
        ("white", "e4 c5", {"white_move_1": "e4", "white_vs_e4_c5": "Nf3"}),
        ("white", "d4 d5", {"white_move_1": "d4", "white_vs_d4_d5": "Nf3"}),
        ("white", "d4 Nf6", {"white_move_1": "d4", "white_vs_d4_Nf6": "Nf3"}),
        ("black", "e4 c5", {"black_vs_e4": "c5"}),
        ("black", "d4 Nf6", {"black_vs_d4": "Nf6"}),
        ("black", "c4 e5", {}),
    ],
)
def test_nodes(write_raw: WriteRaw, color: str, moves: str, expected: dict[str, str]) -> None:
    white, black = (ME, OPP) if color == "white" else (OPP, ME)
    # The second game keeps the table non-empty when the first has no node.
    filler = game("filler", SAMPLED[1], OPP)
    _, frame = build(write_raw, [game("g", white, black, moves=moves + TAIL), filler])
    nodes = frame.filter(game_id="g").select("node", "choice")
    assert dict(nodes.iter_rows()) == expected


def test_priors_count_only_earlier_games_with_the_same_choice(write_raw: WriteRaw) -> None:
    _, frame = build(
        write_raw,
        # Shards and rows are deliberately out of time order.
        [
            game("t3", ME, OPP, seconds=30, moves="e4 e5" + TAIL),
            game("t1", ME, OPP, seconds=10, moves="e4 e5" + TAIL),
        ],
        [
            game("t0", ME, OPP, seconds=0, moves="e4 e5" + TAIL),
            game("t2", ME, OPP, seconds=20, moves="d4 d5" + TAIL),
            game("as_black", OPP, ME, seconds=5, moves="e4 e5" + TAIL),
        ],
    )
    assert priors(frame) == {"t0": 0, "t1": 1, "t2": 0, "t3": 2}
    assert priors(frame, "white_vs_e4_e5") == {"t0": 0, "t1": 1, "t3": 2}
    assert priors(frame, "black_vs_e4") == {"as_black": 0}


def test_simultaneous_games_do_not_count_each_other(write_raw: WriteRaw) -> None:
    _, frame = build(
        write_raw,
        [game("a", ME, OPP), game("b", ME, OPP), game("later", ME, OPP, seconds=1)],
    )
    assert priors(frame) == {"a": 0, "b": 0, "later": 2}


def test_priors_match_brute_force_on_random_games(write_raw: WriteRaw) -> None:
    rng = random.Random(0)
    games = []
    for i in range(400):
        white, black = rng.sample([*SAMPLED, OPP], 2)
        opening = rng.choice(["e4 e5", "e4 c5", "d4 d5", "d4 Nf6", "c4 e5"])
        # 400 games in 150 distinct seconds forces many timestamp ties.
        games.append(game(f"g{i}", white, black, seconds=rng.randrange(150), moves=opening + TAIL))
    table, frame = build(write_raw, games[:200], games[200:])

    rows = frame.select("player", "node", "choice", "timestamp", "prior_games_with_choice").rows()
    for player, node, choice, when, prior in rows:
        earlier = sum(r[:3] == (player, node, choice) and r[3] < when for r in rows)
        assert prior == earlier
    assert checks.wrong_priors(table) == 0
    assert checks.duplicate_decisions(table) == 0

    # The same table when players are split into ranges that are built separately.
    outs = sorted(table.parents[1].parent.glob("out*.parquet"))
    split = table.parents[1].with_name("split")
    ranges = build_decisions(outs, split, rows_per_bucket=200)
    assert len(ranges) > 1
    assert (ranges[0][0], ranges[-1][1]) == ("", "~")
    keys = ["player", "timestamp", "game_id", "node"]
    assert pl.read_parquet(split / "*/*.parquet").sort(keys).equals(frame.sort(keys))
    assert len(list(split.glob("*/bucket_*.parquet"))) > 1
    assert checks.duplicate_player_games(outs, ranges) == 0
    assert checks.lost_first_moves(outs, split / "*/*.parquet") == 0
    assert checks.lost_first_moves(outs[:1], split / "*/*.parquet") > 0


def test_checks_catch_corrupted_data(write_raw: WriteRaw, tmp_path: Path) -> None:
    raw = write_raw([game("a", ME, OPP), game("b", ME, OPP, seconds=5)])
    out, bad = raw.with_name("out.parquet"), raw.with_name("bad.parquet")
    extract_shard(raw, out, SAMPLE)
    games = pl.read_parquet(out)
    pl.concat([games, games[:1]]).write_parquet(bad)
    assert checks.duplicate_player_games(bad) == 1
    games.with_columns(score=1 - pl.col("score")).write_parquet(bad)
    assert checks.wrong_scores(bad, raw) == 2
    games.with_columns(color=pl.lit("black")).write_parquet(bad)
    assert checks.wrong_scores(bad, raw) == 2

    build_decisions([out], tmp_path / "decisions")
    decisions = pl.read_parquet(tmp_path / "decisions/*/*.parquet")
    pl.concat([decisions, decisions[:1]]).write_parquet(bad)
    assert checks.duplicate_decisions(bad) == 1
    decisions.with_columns(pl.col("prior_games_with_choice") + 1).write_parquet(bad)
    assert checks.wrong_priors(bad) == decisions.height
