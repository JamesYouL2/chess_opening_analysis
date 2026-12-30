import json
from pathlib import Path

import pytest
from conftest import SAMPLE

from chess_opening_analysis import release
from chess_opening_analysis.config import Config

CONFIG = Config(["2025-07"], "revision", SAMPLE, "1GB", delete_raw=True, prefetch=1)


class FakeGitHub:
    """Stands in for the gh command, storing one release."""

    def __init__(self, corrupt: bool = False, unlisted_checks: int = 0) -> None:
        self.release: dict[str, object] | None = None
        self.assets: dict[str, str] = {}
        self.uploads: list[str] = []
        self.corrupt = corrupt
        self.unlisted_checks = unlisted_checks

    def __call__(self, *args: str) -> str:
        match args:
            case ["api", _, path, *_] if path.endswith("/releases"):
                if self.release and self.unlisted_checks:
                    self.unlisted_checks -= 1
                    return ""
                return json.dumps(self.release) if self.release else ""
            case ["api", *_]:
                return "\n".join(
                    json.dumps({"name": name, "digest": digest, "state": "uploaded"})
                    for name, digest in self.assets.items()
                )
            case ["release", "create", tag, *_]:
                self.release = {"id": 1, "tag_name": tag, "draft": True}
            case ["release", "upload", _, _, *paths]:
                for path in map(Path, paths):
                    self.uploads.append(path.name)
                    self.assets[path.name] = "bad" if self.corrupt else release.sha256(path)
            case ["release", "edit", *_]:
                assert self.release is not None
                self.release["draft"] = False
        return ""


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for i in range(3):
        (tmp_path / f"train-{i}.parquet").write_bytes(bytes([i]) * 100)
        (tmp_path / f"train-{i}.json").write_text('{"counts": {"player_game_rows": 7}}')
    return tmp_path


def test_publishes_after_verifying_and_uploads_only_what_is_missing(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    github = FakeGitHub()
    github.assets["train-0.parquet"] = release.sha256(folder / "train-0.parquet")
    monkeypatch.setattr(release, "gh", github)
    release.publish_month("2025-07", "tag", folder, CONFIG)
    assert github.uploads == ["train-1.parquet", "train-2.parquet", "manifest.json"]
    assert github.release == {"id": 1, "tag_name": "tag", "draft": False}
    assert not list(folder.iterdir())


def test_a_corrupt_upload_is_neither_published_nor_deleted_locally(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    github = FakeGitHub(corrupt=True)
    monkeypatch.setattr(release, "gh", github)
    with pytest.raises(RuntimeError, match="still missing"):
        release.publish_month("2025-07", "tag", folder, CONFIG)
    assert github.release is not None
    assert github.release["draft"] is True
    assert len(list(folder.glob("*.parquet"))) == 3


def test_waits_until_github_lists_a_new_release(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    github = FakeGitHub(unlisted_checks=2)
    monkeypatch.setattr(release, "gh", github)
    monkeypatch.setattr(release, "LIST_WAIT_SECONDS", 0)
    release.publish_month("2025-07", "tag", folder, CONFIG)
    assert github.release == {"id": 1, "tag_name": "tag", "draft": False}
