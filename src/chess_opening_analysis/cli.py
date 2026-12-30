"""Phase 0: download, extract, combine, check and report."""

import argparse
import time
from collections import deque
from collections.abc import Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from itertools import islice
from pathlib import Path

import polars as pl

from chess_opening_analysis import checks, config, report
from chess_opening_analysis.extract import extract_shard, read_sidecar
from chess_opening_analysis.nodes import build_decisions
from chess_opening_analysis.source import Shard, download, list_shards


def extract_all(shards: Sequence[Shard], cfg: config.Config, data: Path) -> None:
    """Filter each unfinished shard in turn while the next ones download."""

    def output(shard: Shard) -> Path:
        return data / "games" / f"month={shard.month}" / f"{shard.name}.parquet"

    todo = []
    for shard in shards:
        if read_sidecar(output(shard), cfg.sample, shard.month in cfg.full_moves) is None:
            todo.append(shard)
        elif cfg.delete_raw:
            # Left behind if a run stopped between finishing a shard and deleting its raw file.
            (data / "raw" / shard.path).unlink(missing_ok=True)
    print(f"{len(shards) - len(todo)} of {len(shards)} files already done", flush=True)

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=cfg.prefetch) as pool:
        # Submitting only `prefetch` shards ahead bounds the raw files held on disk.
        pending: deque[Future[Path]] = deque()
        queue = iter(todo)
        for shard in islice(queue, cfg.prefetch):
            pending.append(pool.submit(download, shard, cfg.revision, data / "raw"))
        for number, shard in enumerate(todo, 1):
            raw = pending.popleft().result()
            if (upcoming := next(queue, None)) is not None:
                pending.append(pool.submit(download, upcoming, cfg.revision, data / "raw"))
            full_moves = shard.month in cfg.full_moves
            record = extract_shard(raw, output(shard), cfg.sample, full_moves, cfg.memory_limit)
            if cfg.delete_raw:
                raw.unlink()
            print(
                f"{number}/{len(todo)} {shard.month} {shard.name}: "
                f"{record['counts']['player_game_rows']:,} rows, "
                f"filtered in {record['extract_seconds']} s, "
                f"{(time.monotonic() - start) / 60:.1f} min elapsed",
                flush=True,
            )


def combine(cfg: config.Config, data: Path) -> None:
    """Build the decisions table from every extracted file, then check and summarise both."""
    # Only shards made with the current sample settings; others would mix samples.
    games = [
        path
        for path in sorted((data / "games").glob("month=*/*.parquet"))
        if read_sidecar(path, cfg.sample)
    ]
    start = time.monotonic()
    ranges = build_decisions(games, data / "decisions", cfg.memory_limit)
    print(
        f"\nDecisions built from {len(games)} file(s), {len(ranges)} range(s) of players, "
        f"in {time.monotonic() - start:.1f} s",
        flush=True,
    )

    decisions = data / "decisions/*/*.parquet"
    # By range of players; a range has no files if none of its games reached a node.
    names = {path.name[: len("bucket_000")] for path in (data / "decisions").glob("*/*.parquet")}
    buckets = [data / f"decisions/*/{name}_*.parquet" for name in sorted(names)]
    problems = {
        "duplicate (game_id, player)": checks.duplicate_player_games(games, ranges),
        "duplicate (game_id, player, node)": sum(map(checks.duplicate_decisions, buckets)),
        "wrong prior counts": sum(map(checks.wrong_priors, buckets)),
        "lost first moves": checks.lost_first_moves(games, decisions),
    }
    for name, violations in problems.items():
        print(f"  {name}: {violations}", flush=True)

    with pl.Config(tbl_hide_dataframe_shape=True, tbl_hide_column_data_types=True, tbl_cols=-1):
        print("\nGames per player", report.games_per_player(games), sep="\n")
        print("\nChoices per node", report.switchers(decisions), sep="\n")
    if any(problems.values()):
        raise SystemExit("data checks failed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--month", help="instead of those in the config")
    parser.add_argument(
        "--files", default="0", help="shard numbers in each month, e.g. 0,1,2, or 'all'"
    )
    parser.add_argument("--part", help="e.g. 2/4 for the second of four parts, instead of --files")
    parser.add_argument(
        "--extract-only", action="store_true", help="stop before combining, checking and reporting"
    )
    args = parser.parse_args()
    cfg = config.load(args.config)
    data: Path = args.data_dir

    shards: list[Shard] = []
    for month in [args.month] if args.month else cfg.months:
        found = list_shards(month, cfg.revision)
        print(f"{month}: {len(found)} files, {sum(s.size for s in found) / 1e9:.1f} GB")
        if args.part:
            index, parts = map(int, args.part.split("/"))
            found = found[index - 1 :: parts]
        elif args.files != "all":
            found = [found[int(index)] for index in args.files.split(",")]
        shards += found
    extract_all(shards, cfg, data)
    if args.extract_only:
        return
    combine(cfg, data)


if __name__ == "__main__":
    main()
