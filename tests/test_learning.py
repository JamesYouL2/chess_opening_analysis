import json
import math
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from chess_opening_analysis.config import Learning
from chess_opening_analysis.learning import compare, contrast, estimate, events

ARMS = {"black_vs_e4": ["c6", "e5", "c5"], "white_move_1": ["d4", "c4", "e4"]}
SETTINGS = Learning(
    "", "2025-06-01", "2025-08-01", ARMS, 6, 0.5, 1, 5, 3, 30, 60, 4, 50.0, 0.975, 0.8, 10.0
)  # fmt: skip


@pytest.fixture(scope="module")
def played(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, pl.DataFrame, Learning]:
    """Games from April to September, where players' habits change during June and July."""
    folder = tmp_path_factory.mktemp("learning")
    rng = np.random.default_rng(1)
    rows = []
    for player in range(120):
        habit = {"e4": rng.choice(["e5", "c5", "c6"]), "white": rng.choice(["e4", "d4", "c4"])}
        change = datetime(2025, 6, 1) + timedelta(days=int(rng.integers(0, 70)))
        new = {"e4": rng.choice(["e5", "c5", "c6"]), "white": rng.choice(["e4", "d4", "c4"])}
        for _ in range(260):
            at = datetime(2025, 4, 1) + timedelta(minutes=int(rng.integers(0, 183 * 24 * 60)))
            now, white = new if at > change else habit, rng.random() < 0.5
            loyal = rng.random() < 0.8
            first = str(now["white"] if white and loyal else rng.choice(["e4", "d4", "c4"]))
            reply = str(now["e4"] if loyal else rng.choice(["e5", "c5", "c6"]))
            rows.append(
                {
                    "player": f"p{player:03}",
                    "color": "white" if white else "black",
                    "player_elo": 1500 + int(rng.integers(-60, 60)),
                    "opp_elo": 1500 + int(rng.integers(-300, 300)),
                    "time_control": str(rng.choice(["180+0", "420+0"])),
                    "score": float(rng.choice([0, 0.5, 1])),
                    "timestamp": at,
                    "plies": [first, reply, "Nf3"],
                }
            )
    games = pl.DataFrame(rows).unique(["player", "timestamp"], maintain_order=True)
    games.write_parquet(folder / "games.parquet")
    curve = [
        {"color": c, "control": t, "diff": d, "expected": 0.5 + d / 1500 + (d / 1500) ** 3 / 2}
        for c in ("white", "black")
        for t in ("180+0", "other")
        for d in range(-600, 601)
    ]
    pl.DataFrame(curve).write_parquet(folder / "expected.parquet")
    return folder, games, replace(SETTINGS, model=str(folder))


def expected(diff: float) -> float:
    d = max(-600, min(600, diff))
    return 0.5 + d / 1500 + (d / 1500) ** 3 / 2


@pytest.mark.parametrize("node", ["black_vs_e4", "white_move_1"])
def test_events_match_a_direct_count(
    played: tuple[Path, pl.DataFrame, Learning], tmp_path: Path, node: str
) -> None:
    folder, games, settings = played
    events([folder / "games.parquet"], node, tmp_path / "out.parquet", settings, "1GB")
    found = {r["player"]: r for r in pl.read_parquet(tmp_path / "out.parquet").to_dicts()}

    def move(g: dict) -> str | None:
        if node == "white_move_1":
            return g["plies"][0] if g["color"] == "white" else None
        return g["plies"][1] if g["color"] == "black" and g["plies"][0] == "e4" else None

    def progress(own: list[dict], rating: float) -> float:
        # Halves go away from zero, as in DuckDB.
        gaps = [rating - g["opp_elo"] for g in own]
        diffs = [int(math.copysign(math.floor(abs(d) + 0.5), d)) for d in gaps]
        gain = sum(g["score"] - expected(d) for g, d in zip(own, diffs, strict=True))
        slope = 0.0
        for d in diffs:
            d = max(-600, min(600, d))
            low, high = max(-600, d - 10), min(600, d + 10)
            slope += (expected(high) - expected(low)) / (high - low)
        return gain / slope

    start, end = datetime(2025, 6, 1), datetime(2025, 8, 1)
    month = timedelta(days=30)
    direct = 0
    for (player,), own in games.sort("timestamp").group_by("player"):
        own = own.to_dicts()
        node_games = [(g["timestamp"], m) for g in own if (m := move(g))]
        old = [m for at, m in node_games if at < start]
        usual = max(sorted(set(old)), key=old.count) if old else None
        later = [(at, m) for at, m in node_games if at >= start]
        event = None
        if usual and len(old) >= 6 and old.count(usual) / len(old) >= 0.5:
            for i in range(len(later) - 4):
                m = later[i][1]
                same = sum(x == m for _, x in later[i : i + 5])
                if m != usual and old.count(m) <= 1 and same >= 3 and later[i + 4][0] < end:
                    event = (later[i][0], later[i + 4][0], m)
                    break
        assert (event is not None) == (player in found)
        if event is None:
            continue
        direct += 1
        began, done, adopted = event
        row = found[str(player)]
        assert (row["began"], row["done"]) == (began, done)
        assert (row["usual"], row["adopted"]) == (usual, adopted)
        recent = [g["player_elo"] for g in own if began - month <= g["timestamp"] < began]
        early = [
            g["player_elo"] for g in own if began - 2 * month <= g["timestamp"] < began - month
        ]
        assert row["elo"] == pytest.approx(np.mean(recent))
        assert (row["games"], row["early_games"]) == (len(recent), len(early))
        others = [g for g in own if not move(g)]
        before = [g for g in others if began - month <= g["timestamp"] < began]
        after = [g for g in others if done < g["timestamp"] <= done + 2 * month]
        late = [g for g in after if g["timestamp"] > done + month]
        for name, some, rating in (
            ("before", before, row["elo"]),
            ("placebo", before, row["early_elo"]),
            ("after", after, row["elo"]),
            ("late", late, row["elo"]),
        ):
            assert row[f"{name}_games"] == len(some)
            assert row[name] == pytest.approx(progress(some, rating), abs=1e-6)
        kept = [m == adopted for at, m in node_games if done < at <= done + 2 * month]
        assert row["kept"] == pytest.approx(np.mean(kept))
    assert direct > 5


def people(rng: np.random.Generator, taught: float, head_start: float, n: int) -> pl.DataFrame:
    """Players who took up a move. Stronger players prefer c6, and progress less."""
    elo = rng.normal(1500, 250, n)
    arms = ARMS["black_vs_e4"]
    usual = rng.integers(0, 3, n)
    lean = np.stack([(elo - 1500) / 250, np.zeros(n), np.zeros(n)], axis=1)
    lean[np.arange(n), usual] = -np.inf
    adopted = (lean + rng.gumbel(size=(n, 3))).argmax(axis=1)
    trend = rng.normal(0, 30, n) + head_start * (adopted == 0)
    games = rng.integers(20, 200, n)
    noise = rng.normal(size=(3, n)) * 335 / np.sqrt(games)
    after = 10 - (elo - 1500) / 25 + 0.5 * trend + 4 * (usual == 1) + taught * (adopted == 0)
    after += rng.normal(0, 40, n)
    return pl.DataFrame(
        {
            "node": "black_vs_e4",
            "adopted": [arms[i] for i in adopted],
            "usual": [arms[i] for i in usual],
            "began": [datetime(2025, 6 + int(m), 5) for m in rng.integers(0, 2, n)],
            "elo": elo,
            "early_elo": elo - trend,
            "games": games,
            "early_games": games,
            "before_games": games,
            "before": noise[0],
            "placebo_games": games,
            "placebo": trend + noise[0],
            "after_games": games,
            "after": after + noise[1],
            "late_games": games,
            "late": after + noise[2],
            "kept": 0.6,
        }
    )


@pytest.mark.parametrize("taught", [0.0, 12.0])
def test_finds_only_real_teaching(taught: float) -> None:
    errors = []
    for seed in range(20):
        frame = people(np.random.default_rng(seed), taught, 0.0, 6000)
        value, cov, _ = compare(frame, ARMS["black_vs_e4"], "after", SETTINGS)
        weights = contrast("black_vs_e4", ARMS["black_vs_e4"])
        errors.append((weights @ value - taught) / np.sqrt(weights @ cov @ weights))
    assert abs(np.mean(errors)) < 0.7
    assert 0.6 < np.std(errors) < 1.5


def test_answers(tmp_path: Path) -> None:
    def answer(taught: float, head_start: float, n: int) -> str:
        frame = people(np.random.default_rng(3), taught, head_start, n)
        frame.write_parquet(tmp_path / "black_vs_e4-000.parquet")
        only = replace(SETTINGS, arms={"black_vs_e4": ARMS["black_vs_e4"]})
        estimate(tmp_path, tmp_path / "out", only, 1)
        return json.loads((tmp_path / "out/answers.json").read_text())[0]["answer"]

    assert answer(15, 0, 8000) == "teaches more"
    assert answer(-15, 0, 8000) == "teaches less"
    assert answer(0, 0, 8000) == "no clear difference"
    assert answer(15, 20, 8000) == "differed already before the change"
    assert answer(15, 0, 300) == "not enough data"


def test_the_second_question_compares_two_moves() -> None:
    assert contrast("white_move_1", ["d4", "c4", "e4"]).tolist() == [1, -1, 0]
    assert contrast("black_vs_e4", ["c6", "e5", "c5"]).tolist() == [1, -0.5, -0.5]
