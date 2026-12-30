"""Download months published by `chess-opening-release`, then build the decisions table.

Needs no GitHub login. Every file is checked against the release's manifest, and files that
are already here are skipped, so rerun the command after an interruption.
"""

import argparse
import json
import shutil
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from chess_opening_analysis import config
from chess_opening_analysis.cli import combine
from chess_opening_analysis.db import connect
from chess_opening_analysis.extract import read_sidecar
from chess_opening_analysis.release import sha256, tag_name

RELEASES = "https://github.com/JamesYouL2/chess_opening_analysis/releases/download"
DOWNLOADS = 4  # at a time


def download(url: str, out: Path) -> None:
    with urllib.request.urlopen(url, timeout=60) as response, out.open("wb") as file:
        shutil.copyfileobj(response, file)


def drop_moves(path: Path, out: Path, memory_limit: str) -> None:
    """Copy without the full move lists, which are 80% of a file that has them."""
    with connect(memory_limit) as con:
        con.execute(
            f"""COPY (
                SELECT * REPLACE (NULL::VARCHAR AS moves)
                -- Otherwise the folder name is added as a month column.
                FROM read_parquet($path, hive_partitioning = false)
                ORDER BY player, timestamp
            ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""",
            {"path": str(path)},
        )


def fetch_file(url: str, out: Path, record: dict[str, Any], keep_moves: bool) -> None:
    """Download and verify one file. Its sidecar is written last and marks it complete."""
    part = out.with_suffix(".parquet.part")
    download(url, part)
    if (found := sha256(part)) != record["sha256"]:
        raise ValueError(f"{url} has checksum {found}, expected {record['sha256']}")
    if record["full_moves"] and not keep_moves:
        slim = out.with_suffix(".parquet.tmp")
        drop_moves(part, slim, "1GB")
        part.unlink()
        slim.rename(out)
        record = record | {"full_moves": False}
    else:
        part.rename(out)
    out.with_suffix(".json").write_text(json.dumps(record, indent=2))


def fetch_month(
    month: str, cfg: config.Config, data: Path, keep_moves: bool, part: tuple[int, int] = (1, 1)
) -> None:
    """Fetch one month, or part `i` of `n` equal parts of its files."""
    base = f"{RELEASES}/{tag_name(month, cfg.sample)}"
    folder = data / "games" / f"month={month}"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "manifest.part"
    download(f"{base}/manifest.json", manifest)
    files: dict[str, dict[str, Any]] = json.loads(manifest.read_text())
    manifest.unlink()
    index, parts = part
    files = dict(list(files.items())[index - 1 :: parts])

    todo = [
        name
        for name, record in files.items()
        if read_sidecar(folder / name, cfg.sample, keep_moves and record["full_moves"]) is None
    ]
    print(f"{month}: {len(files) - len(todo)} of {len(files)} files already here", flush=True)
    with ThreadPoolExecutor(DOWNLOADS) as pool:
        list(
            pool.map(
                lambda name: fetch_file(f"{base}/{name}", folder / name, files[name], keep_moves),
                todo,
            )
        )
    print(f"{month}: all {len(files)} files downloaded and verified", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data/every"))
    parser.add_argument("--months", help="e.g. 2025-06,2025-07; all in the config by default")
    parser.add_argument("--keep-moves", action="store_true", help="keep June's full move lists")
    parser.add_argument("--part", default="1/1", help="e.g. 2/4 for the second of four parts")
    parser.add_argument("--no-combine", action="store_true", help="only download")
    args = parser.parse_args()
    index, parts = map(int, args.part.split("/"))
    cfg = config.load(args.config)
    for month in args.months.split(",") if args.months else cfg.months:
        fetch_month(month, cfg, args.data_dir, args.keep_moves, (index, parts))
    if not args.no_combine:
        combine(cfg, args.data_dir)


if __name__ == "__main__":
    main()
