from collections.abc import Callable
from pathlib import Path

import polars as pl
import pytest
from conftest import OTHERS, RUY, SAMPLE, SAMPLED, START, game

from chess_opening_analysis import checks
from chess_opening_analysis.config import Sample
from chess_opening_analysis.extract import extract_shard, is_sampled, read_sidecar

ME, YOU, _ = SAMPLED
OPP = OTHERS[0]
WriteRaw = Callable[..., Path]


def extract(raw: Path, full_moves: bool = False) -> pl.DataFrame:
    out = raw.with_name("out.parquet")
    extract_shard(raw, out, SAMPLE, full_moves)
    return pl.read_parquet(out)


def test_one_row_per_sampled_player(write_raw: WriteRaw) -> None:
    raw = write_raw(
        [
            game("both", ME, YOU),
            game("white", ME, OPP),
            game("black", OPP, ME),
            game("no", OPP, OPP),
        ]
    )
    rows = extract(raw).select("game_id", "player", "color").rows()
    assert sorted(rows) == sorted(
        [
            ("both", ME, "white"),
            ("both", YOU, "black"),
            ("white", ME, "white"),
            ("black", ME, "black"),
        ]
    )
    assert checks.duplicate_player_games(raw.with_name("out.parquet")) == 0


@pytest.mark.parametrize(
    ("result", "white_score", "black_score"), [("1-0", 1, 0), ("0-1", 0, 1), ("1/2-1/2", 0.5, 0.5)]
)
def test_score_and_elo_follow_color(
    write_raw: WriteRaw, result: str, white_score: float, black_score: float
) -> None:
    raw = write_raw([game("g", ME, YOU, Result=result)])
    rows = extract(raw).select("color", "score", "player_elo", "opp_elo").rows()
    assert sorted(rows) == [("black", black_score, 1600, 1500), ("white", white_score, 1500, 1600)]
    assert checks.wrong_scores(raw.with_name("out.parquet"), raw) == 0


def test_filters(write_raw: WriteRaw) -> None:
    nine, ten = "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O", "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7"
    raw = write_raw(
        [
            game(
                "tournament",
                ME,
                OPP,
                Event="Rated Blitz tournament https://lichess.org/tournament/x",
            ),
            game("swiss", ME, OPP, Event="Blitz swiss https://lichess.org/swiss/x"),
            game("ten", ME, OPP, moves=ten),
            game("nine", ME, OPP, moves=nine),
            game("bullet", ME, OPP, Event="Rated Bullet game"),
            game("bot", ME, OPP, BlackTitle="BOT"),
            game("master", ME, OPP, BlackTitle="GM"),
            game("unfinished", ME, OPP, Result="*"),
        ]
    )
    assert set(extract(raw)["game_id"]) == {"tournament", "swiss", "ten", "master"}


def test_moves_are_clean(write_raw: WriteRaw) -> None:
    raw = write_raw([game("g", ME, OPP)])
    row = extract(raw, full_moves=True).row(0, named=True)
    assert row["moves"] == RUY
    assert row["plies"] == RUY.split()[:10]
    assert row["n_plies"] == 12
    assert row["time_control"] == "180+0"
    assert row["timestamp"] == START

    slim = extract(raw).row(0, named=True)
    assert slim == row | {"moves": None}


def test_sql_and_python_hash_agree_and_rate_is_right(write_raw: WriteRaw) -> None:
    players = [f"User_{i}" for i in range(20_000)]
    raw = write_raw([game(f"g{i}", name, "x") for i, name in enumerate(players)])
    expected = {name for name in players if is_sampled(name, SAMPLE)}
    assert set(extract(raw).filter(color="white")["player"]) == expected
    assert 0.045 < len(expected) / len(players) < 0.055


def test_only_a_finished_shard_with_the_same_settings_is_reused(write_raw: WriteRaw) -> None:
    raw = write_raw([game("g", ME, OPP)])
    out = raw.with_name("out.parquet")
    assert read_sidecar(out, SAMPLE) is None
    record = extract_shard(raw, out, SAMPLE)
    assert read_sidecar(out, SAMPLE) == record
    assert read_sidecar(out, Sample(pct=10)) is None
    # A slim shard cannot stand in for one with full moves; the reverse is fine.
    assert read_sidecar(out, SAMPLE, full_moves=True) is None
    full = extract_shard(raw, out, SAMPLE, full_moves=True)
    assert read_sidecar(out, SAMPLE) == read_sidecar(out, SAMPLE, full_moves=True) == full
    # Killed between writing the parquet and the sidecar: treated as unfinished.
    out.with_suffix(".json").unlink()
    assert read_sidecar(out, SAMPLE) is None


def test_extraction_that_disagrees_with_raw_is_rejected(
    write_raw: WriteRaw, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = write_raw([game("g", ME, OPP)])
    out = raw.with_name("out.parquet")
    monkeypatch.setattr(checks, "wrong_scores", lambda *_: 1)
    with pytest.raises(ValueError, match="disagree"):
        extract_shard(raw, out, SAMPLE)
    assert read_sidecar(out, SAMPLE) is None
