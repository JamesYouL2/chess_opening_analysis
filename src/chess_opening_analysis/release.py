"""Extract one month at a time and store it as a GitHub release.

Each month's files are uploaded to a draft release, compared with the local files by
SHA-256, and only then published and deleted locally. A published release means the month is
complete, so rerunning the command continues from the first unpublished month.
"""

import argparse
import hashlib
import json
import subprocess
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from chess_opening_analysis import config
from chess_opening_analysis.cli import extract_all
from chess_opening_analysis.source import REPO, list_shards

ATTEMPTS = 6
UPLOAD_BATCH = 8
LIST_CHECKS = 12
LIST_WAIT_SECONDS = 5


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def gh_list(path: str) -> list[dict[str, Any]]:
    """Every item of a paginated API list."""
    lines = gh("api", "--paginate", f"repos/{{owner}}/{{repo}}/{path}", "--jq", ".[] | @json")
    return [json.loads(line) for line in lines.splitlines()]


def tag_name(month: str, sample: config.Sample) -> str:
    return f"data-{month}-{sample.pct:g}pct"


def find_release(tag: str) -> dict[str, Any] | None:
    # Listed rather than looked up by tag, because a draft's tag does not exist yet.
    return next((r for r in gh_list("releases") if r["tag_name"] == tag), None)


def wait_for_release(tag: str) -> dict[str, Any]:
    """Find a release that was just created, which GitHub can take a moment to list."""
    for _ in range(LIST_CHECKS):
        if release := find_release(tag):
            return release
        time.sleep(LIST_WAIT_SECONDS)
    raise RuntimeError(f"{tag}: created, but GitHub does not list it")


def uploaded_digests(release_id: int) -> dict[str, str | None]:
    assets = gh_list(f"releases/{release_id}/assets?per_page=100")
    return {a["name"]: a["digest"] for a in assets if a["state"] == "uploaded"}


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return "sha256:" + hashlib.file_digest(file, "sha256").hexdigest()


def write_manifest(folder: Path) -> Path:
    """Combine the per-file records, so that a download can be checked and reused."""
    files = {
        path.name: json.loads(path.with_suffix(".json").read_text()) | {"sha256": sha256(path)}
        for path in sorted(folder.glob("*.parquet"))
    }
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps(files, indent=1))
    return manifest


def notes(month: str, cfg: config.Config, manifest: Path) -> str:
    records = json.loads(manifest.read_text()).values()
    rows = sum(record["counts"]["player_game_rows"] for record in records)
    moves = "full move lists" if month in cfg.full_moves else "the first 10 plies only"
    return (
        f"Rated blitz games from {month}, without bots or games under 5 full moves, with one row "
        f"per sampled player and game ({cfg.sample.pct:g}% of players, {rows:,} rows). "
        f"Includes {moves}.\n\n"
        f"Derived from [{REPO}](https://huggingface.co/datasets/{REPO}) (CC0), "
        f"revision `{cfg.revision[:7]}`. `manifest.json` has counts and checksums."
    )


def publish_month(month: str, tag: str, folder: Path, cfg: config.Config) -> None:
    """Upload what is missing, verify every file, publish, then delete the local copies."""
    start = time.monotonic()
    manifest = write_manifest(folder)
    files = [*sorted(folder.glob("*.parquet")), manifest]
    expected = {path.name: sha256(path) for path in files}
    release = find_release(tag)
    if release is None:
        title = f"Data: {month}, {cfg.sample.pct:g}% of players"
        body = notes(month, cfg, manifest)
        gh("release", "create", tag, "--draft", "--latest=false", "--title", title, "--notes", body)
        release = wait_for_release(tag)

    for attempt in range(1, ATTEMPTS + 1):
        present = uploaded_digests(release["id"])
        missing = [path for path in files if present.get(path.name) != expected[path.name]]
        if not missing:
            break
        print(f"{tag}: uploading {len(missing)} files, attempt {attempt}", flush=True)
        try:
            for i in range(0, len(missing), UPLOAD_BATCH):
                batch = missing[i : i + UPLOAD_BATCH]
                gh("release", "upload", tag, "--clobber", *map(str, batch))
        except subprocess.CalledProcessError as error:
            print(f"{tag}: {error.stderr.strip()}", flush=True)
            time.sleep(60)
    else:
        raise RuntimeError(f"{tag}: files still missing after {ATTEMPTS} attempts")

    gh("release", "edit", tag, "--draft=false")
    size = sum(path.stat().st_size for path in files)
    for path in files:
        path.unlink()
        path.with_suffix(".json").unlink(missing_ok=True)
    minutes = (time.monotonic() - start) / 60
    print(f"{tag}: published {size / 1e9:.2f} GB in {minutes:.1f} min", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    args = parser.parse_args()
    cfg = config.load(args.config)
    data: Path = args.data_dir

    # One month uploads while the next is extracted, so at most two are on disk.
    with ThreadPoolExecutor(max_workers=1) as pool:
        upload: Future[None] | None = None
        for month in cfg.months:
            tag = tag_name(month, cfg.sample)
            release = find_release(tag)
            if release is not None and not release["draft"]:
                print(f"{tag}: already published", flush=True)
                continue
            extract_all(list_shards(month, cfg.revision), cfg, data)
            if upload is not None:
                upload.result()
            folder = data / "games" / f"month={month}"
            upload = pool.submit(publish_month, month, tag, folder, cfg)
        if upload is not None:
            upload.result()


if __name__ == "__main__":
    main()
