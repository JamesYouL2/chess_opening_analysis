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


def test_parts_cover_a_month_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    months: list[str] = []
    extracted: list[str] = []

    def shards(month: str, _: str) -> list[Shard]:
        months.append(month)
        return [Shard(month, f"{i}.parquet", 1) for i in range(10)]

    monkeypatch.setattr(cli, "list_shards", shards)
    monkeypatch.setattr(cli, "extract_all", lambda part, *_: extracted.extend(s.path for s in part))
    for i in (1, 2, 3):
        options = ["--month", "2025-05", "--part", f"{i}/3", "--extract-only"]
        monkeypatch.setattr("sys.argv", ["chess-opening", "--data-dir", str(tmp_path), *options])
        cli.main()
    assert months == ["2025-05"] * 3
    assert sorted(extracted) == [f"{i}.parquet" for i in range(10)]
