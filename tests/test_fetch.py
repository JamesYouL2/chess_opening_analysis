import json
import shutil
from collections.abc import Callable
from pathlib import Path

import polars as pl
import pytest
from conftest import OTHERS, SAMPLE, SAMPLED, game

from chess_opening_analysis import fetch
from chess_opening_analysis.config import Config
from chess_opening_analysis.extract import extract_shard, read_sidecar
from chess_opening_analysis.release import write_manifest

CONFIG = Config(["2025-06"], "revision", SAMPLE, "1GB", delete_raw=True, prefetch=1)


@pytest.fixture
def published(
    write_raw: Callable[..., Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """A release with two files that have full moves, served from a folder."""
    folder = tmp_path / "release"
    for i in range(2):
        games = [game(f"g{i}{j}", SAMPLED[j], OTHERS[0], seconds=j) for j in range(3)]
        raw = write_raw(games, f"raw{i}.parquet")
        extract_shard(raw, folder / f"train-{i}.parquet", SAMPLE, full_moves=True)
    write_manifest(folder)
    monkeypatch.setattr(
        fetch, "download", lambda url, out: shutil.copy(folder / url.rsplit("/", 1)[1], out)
    )
    return folder


def test_fetches_once_and_drops_moves_only_when_asked(published: Path, tmp_path: Path) -> None:
    out = tmp_path / "games/month=2025-06/train-1.parquet"
    fetch.fetch_month("2025-06", CONFIG, tmp_path, keep_moves=False)
    original, slim = pl.read_parquet(published / out.name), pl.read_parquet(out)
    assert original["moves"].null_count() == 0
    assert slim["moves"].null_count() == slim.height
    assert slim.drop("moves").equals(original.drop("moves"))
    assert read_sidecar(out, SAMPLE)
    assert read_sidecar(out, SAMPLE, full_moves=True) is None
    assert {path.suffix for path in out.parent.iterdir()} == {".parquet", ".json"}

    before = out.stat().st_mtime_ns
    fetch.fetch_month("2025-06", CONFIG, tmp_path, keep_moves=False)
    assert out.stat().st_mtime_ns == before
    fetch.fetch_month("2025-06", CONFIG, tmp_path, keep_moves=True)
    assert pl.read_parquet(out).equals(original)


def test_a_file_with_the_wrong_checksum_is_not_accepted(published: Path, tmp_path: Path) -> None:
    manifest = json.loads((published / "manifest.json").read_text())
    manifest["train-0.parquet"]["sha256"] = "sha256:other"
    (published / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="checksum"):
        fetch.fetch_month("2025-06", CONFIG, tmp_path, keep_moves=False)
    assert not (tmp_path / "games/month=2025-06/train-0.parquet").exists()


def test_parts_of_a_month_cover_every_file_once(published: Path, tmp_path: Path) -> None:
    folder = tmp_path / "games/month=2025-06"
    fetch.fetch_month("2025-06", CONFIG, tmp_path, keep_moves=False, part=(1, 2))
    assert [path.name for path in folder.glob("*.parquet")] == ["train-0.parquet"]
    fetch.fetch_month("2025-06", CONFIG, tmp_path, keep_moves=False, part=(2, 2))
    assert len(list(folder.glob("*.parquet"))) == 2
