from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import OTHERS, SAMPLE, SAMPLED, game

from chess_opening_analysis import cli
from chess_opening_analysis.config import Config
from chess_opening_analysis.extract import read_sidecar
from chess_opening_analysis.source import Shard


def test_every_shard_is_extracted_once_and_raw_files_stay_bounded(
    write_raw: Callable[..., Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = Config(["2025-09"], "rev", SAMPLE, "1GB", delete_raw=True, prefetch=2)
    shards = [Shard("2025-09", f"raw{i}.parquet", 1) for i in range(6)]
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    downloads: list[str] = []
    most_raw = 0

    def fake_download(shard: Shard, *_: object) -> Path:
        nonlocal most_raw
        downloads.append(shard.path)
        path = write_raw([game(shard.name, SAMPLED[0], OTHERS[0])], f"raw/{shard.path}")
        most_raw = max(most_raw, len(list(raw_dir.glob("*.parquet"))))
        return path

    monkeypatch.setattr(cli, "download", fake_download)
    cli.extract_all(shards[:3], config, tmp_path)
    cli.extract_all(shards, config, tmp_path)

    assert sorted(downloads) == [shard.path for shard in shards]
    outs = [tmp_path / "games/month=2025-09" / shard.path for shard in shards]
    assert all(read_sidecar(out, SAMPLE) for out in outs)
    assert not list(raw_dir.glob("*.parquet"))
    assert most_raw <= config.prefetch + 1
