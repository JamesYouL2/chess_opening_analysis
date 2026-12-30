"""Locate and download monthly parquet shards from Hugging Face."""

from dataclasses import dataclass
from pathlib import Path

from huggingface_hub import HfApi, RepoFile, hf_hub_download

REPO = "Lichess/standard-chess-games"


@dataclass(frozen=True)
class Shard:
    month: str
    path: str
    size: int

    @property
    def name(self) -> str:
        return Path(self.path).stem


def list_shards(month: str, revision: str) -> list[Shard]:
    """Every shard of a month given as YYYY-MM, in file order."""
    year, mon = month.split("-")
    tree = HfApi().list_repo_tree(
        REPO, f"data/year={year}/month={mon}", repo_type="dataset", revision=revision
    )
    files = (entry for entry in tree if isinstance(entry, RepoFile))
    shards = [Shard(month, f.path, f.size) for f in files if f.path.endswith(".parquet")]
    return sorted(shards, key=lambda shard: shard.path)


def download(shard: Shard, revision: str, raw_dir: Path) -> Path:
    """Fetch one whole shard. Skips a completed download and resumes a partial one.

    Whole files, not remote range reads: DuckDB resolves the URL again for every range
    request, which exhausts Hugging Face's anonymous rate limit within minutes.
    """
    return Path(
        hf_hub_download(REPO, shard.path, repo_type="dataset", revision=revision, local_dir=raw_dir)
    )
