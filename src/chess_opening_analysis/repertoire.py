"""One list of best moves for all ratings, including rare moves, from a Bayesian model.

There are two lists: for players new to a move, and for specialists in it. Starts from the
output of `chess-opening-phase2 split`, or for the confirmation from its own `split`.

    split --month 2025-05 [--part 1/4] --confirm   divide files among buckets of players
    summarize --bucket 3   sums per player, choice and experience with it
    estimate               every move's edge over the usual move, and the picks
Add `--confirm` to do the same with the confirmation month, for the candidates found before.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.effects import SPREADS
from chess_opening_analysis.summarize import split_month, summarize
from chess_opening_analysis.surprise import compared

LISTS = {"new": 0, "specialist": 2}  # and the level of experience; 1 is in between

# Prior standard deviations in score units, all wide next to effects of 1 or 2 points: the
# average edge of other moves over the usual one, how it differs between bands, and how it
# changes when a move is half as popular.
AVERAGE_SD, BAND_SD, RARITY_SD = 0.03, 0.02, 0.003


def edges(games: np.ndarray, residual: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """residual ~ group + player effect. Effects against group 0, and clustered covariance.

    Takes player x group sums. As `effects.within` without practice, but never holds a matrix
    for every player, so that there can be many groups.
    """
    used = (games > 0).sum(axis=1) > 1
    count, total = games[used, 1:], games[used].sum(axis=1)
    share = count / total[:, None]
    moment = residual[used, 1:] - share * residual[used].sum(axis=1)[:, None]
    bread = np.linalg.inv(np.diag(count.sum(axis=0)) - share.T @ count)
    beta = bread @ moment.sum(axis=0)
    influence = (moment - count * beta + share * (count @ beta)[:, None]) @ bread
    players, parameters = len(count), count.shape[1] + 1
    correction = players / (players - 1) * (total.sum() - 1) / (total.sum() - parameters)
    return beta, influence.T @ influence * correction


@dataclass
class Posterior:
    mean: np.ndarray  # each move's edge over the usual move, averaged over bands
    draws: np.ndarray  # draw x move
    move_sd: float  # spread between moves
    band_sd: float  # spread between bands of one move's edge


def posterior(
    beta: np.ndarray,
    cov: np.ndarray,
    move: np.ndarray,
    band: np.ndarray,
    rarity: np.ndarray,
    weight: np.ndarray,
    draws: int,
    rng: np.random.Generator,
) -> Posterior:
    """Edges of all moves at one node, given noisy estimates `beta` of a `move` in a `band`.

    edge = average + slope x rarity + band effect + move effect + move-in-band effect, all
    normal. `rarity` is per move, in halvings of popularity, and `weight` per band. A move seen
    in few bands is compared as if it had been played in all, as edges shrink with rating. The
    spreads of the last two effects are averaged over, by how well they fit.
    """
    moves, bands, n = len(rarity), len(weight), len(beta)
    weight = weight / weight.sum()
    rarity = rarity - rarity.mean()
    # Columns: average, slope, bands, moves, moves in bands.
    seen = np.zeros((n, 2 + bands + moves + moves * bands))
    wanted = np.zeros((moves, seen.shape[1]))
    rows, every = np.arange(n), np.arange(moves)
    seen[:, 0], seen[:, 1] = 1, rarity[move]
    seen[rows, 2 + band] = seen[rows, 2 + bands + move] = 1
    seen[rows, 2 + bands + moves + move * bands + band] = 1
    wanted[:, 0], wanted[:, 1], wanted[:, 2 : 2 + bands] = 1, rarity, weight
    wanted[every, 2 + bands + every] = 1
    for k in every:
        wanted[k, 2 + bands + moves + k * bands :][:bands] = weight
    fixed = [AVERAGE_SD**2, RARITY_SD**2, *[BAND_SD**2] * bands]

    log_weights, means, covs, spreads = [], [], [], []
    for move_sd in SPREADS:
        for band_sd in SPREADS:
            prior = np.array(fixed + [move_sd**2] * moves + [band_sd**2] * (moves * bands))
            total = np.linalg.inv(cov + (seen * prior) @ seen.T)
            link = (wanted * prior) @ seen.T
            fit = -np.linalg.slogdet(total)[1] + beta @ total @ beta
            # As in `effects.shrink`, every spread is equally likely beforehand.
            log_weights.append(np.log(move_sd * band_sd) - 0.5 * fit)
            means.append(link @ total @ beta)
            covs.append((wanted * prior) @ wanted.T - link @ total @ link.T)
            spreads.append((move_sd, band_sd))
    log_weight = np.array(log_weights)
    share = np.exp(log_weight - log_weight.max())
    share /= share.sum()
    parts = [
        rng.multivariate_normal(means[i], covs[i], count, method="eigh")
        for i, count in enumerate(rng.multinomial(draws, share))
        if count
    ]
    move_sd, band_sd = share @ np.array(spreads)
    return Posterior(share @ np.array(means), np.concatenate(parts), float(move_sd), float(band_sd))


def node_edges(
    node: pl.DataFrame, usual: str, choices: list[str], min_players: int
) -> tuple[pl.DataFrame, np.ndarray]:
    """Edges in every band over the usual move, by choice and level, and their covariance."""
    rows, covs = [], []
    for (band,), cell in node.group_by("band", maintain_order=True):
        cell = cell.with_columns(
            group=pl.when(pl.col("choice") == usual)
            .then(pl.lit(usual))
            .when(pl.col("choice").is_in(choices))
            .then(pl.format("{} {}", "choice", "level"))
        )
        comparing = (
            cell.filter(pl.col("group").n_unique().over("player") > 1)
            .group_by("group", "choice", "level")
            .agg(pl.col("player").n_unique().alias("players"), pl.col("games").sum())
            .filter(pl.col("group").is_not_null(), pl.col("group") != usual)
            .filter(pl.col("players") >= min_players)
            .sort("group")
        )
        if comparing.is_empty():
            continue
        # The others share the last code.
        codes = {usual: 0} | {name: i + 1 for i, name in enumerate(comparing["group"])}
        code = cell["group"].replace_strict(codes, default=len(codes), return_dtype=pl.Int64)
        player = cell["player"].rank("dense").to_numpy().astype(np.int64) - 1
        shape = (int(player.max()) + 1, int(code.max()) + 1)  # pyright: ignore[reportArgumentType]
        position = player * shape[1] + code.to_numpy()
        games, residual = (
            np.bincount(position, cell[name].to_numpy(), shape[0] * shape[1]).reshape(shape)
            for name in ("games", "residual")
        )
        beta, cov = edges(games, residual)
        named = len(comparing)
        rows.append(comparing.with_columns(band=pl.lit(band), beta=pl.Series(beta[:named])))
        covs.append(cov[:named, :named])
    table = pl.concat(rows)
    cov = np.zeros((len(table), len(table)))
    start = 0
    for block in covs:
        end = start + len(block)
        cov[start:end, start:end] = block
        start = end
    return table, cov


def choose(table: pl.DataFrame, draws: np.ndarray, settings: config.Repertoire) -> str | None:
    """The common move with the highest edge, or None if it may not beat the usual move."""
    common = table.with_row_index().filter(pl.col("share") >= settings.common_share)
    if common.is_empty():
        return None
    best = common.sort("edge")[-1]
    sure = (draws[:, best["index"].item()] > 0).mean() >= settings.beats_usual
    return best["choice"].item() if sure else None


def estimate(
    sums: Path, out: Path, settings: config.Repertoire, buckets: int, search: Path | None = None
) -> None:
    """Write `moves.csv`. With the results of the `search`, test its candidates and picks."""
    files = sorted(sums.glob("*.parquet"))
    if len(files) != buckets:
        raise ValueError(f"{len(files)} of {buckets} buckets in {sums}")
    out.mkdir(parents=True, exist_ok=True)
    found = None if search is None else pl.read_csv(search / "moves.csv")
    rng = np.random.default_rng(settings.seed)
    results, spreads = [], []
    for name, usual, _ in compared(Path(settings.model)).iter_rows():
        node = pl.scan_parquet(files).filter(node=name).collect()
        node = node.with_columns(pl.col("band").cast(pl.Int64)).sort("band")
        if found is None:
            shares = node.group_by("choice").agg(share=pl.col("games").sum() / node["games"].sum())
        else:
            shares = found.filter(node=name).select("choice", "share").unique()
        shares = shares.filter(pl.col("share") >= settings.min_share)
        table, cov = node_edges(node, usual, shares["choice"].to_list(), settings.min_players)
        weight = node.group_by("band").agg(pl.col("games").sum()).sort("band")
        for kind, level in LISTS.items():
            use = (table["level"] == level).to_numpy()
            part = table.filter(use)
            if part.is_empty():
                continue
            moves = (
                part.group_by("choice")
                .agg(pl.col("players", "games").sum(), pl.len().alias("bands"))
                .join(shares, on="choice")
                .sort("share", "choice", descending=[True, False])
            )
            position = {choice: i for i, choice in enumerate(moves["choice"])}
            band = {b: i for i, b in enumerate(weight["band"])}
            fit = posterior(
                part["beta"].to_numpy(),
                cov[np.ix_(use, use)],
                part["choice"].replace_strict(position, return_dtype=pl.Int64).to_numpy(),
                part["band"].replace_strict(band, return_dtype=pl.Int64).to_numpy(),
                -np.log2(moves["share"].to_numpy()),
                weight["games"].to_numpy().astype(float),
                settings.draws,
                rng,
            )
            low, high = np.percentile(fit.draws, [2.5, 97.5], axis=0)
            moves = moves.with_columns(
                pl.lit(name).alias("node"),
                pl.lit(kind).alias("list"),
                edge=pl.Series(fit.mean),
                low=pl.Series(low),
                high=pl.Series(high),
                beats_usual=pl.Series((fit.draws > 0).mean(axis=0)),
            )
            if found is None:
                pick = choose(moves, fit.draws, settings)
                needed = settings.beats_common
                tested = moves["share"] < settings.common_share
            else:
                before = found.filter(node=name, list=kind)
                pick = next(iter(before.filter("pick")["choice"]), None)
                needed = settings.confirm
                candidates = before.filter("candidate")["choice"].to_list()
                tested = moves["choice"].is_in(candidates)
                if pick is not None and pick not in position:
                    print(f"{name} {kind}: too few games with {pick} to confirm anything")
                    tested = tested & False
            against = fit.draws[:, position[pick]] if pick in position else np.zeros(len(fit.draws))
            beats = (fit.draws > against[:, None]).mean(axis=0)
            best = np.column_stack([np.zeros(len(fit.draws)), fit.draws]).argmax(axis=1)
            result = "candidate" if found is None else "confirmed"
            results.append(
                moves.with_columns(
                    pl.lit(usual).alias("usual"),
                    beats_pick=pl.Series(beats),
                    best=pl.Series(np.bincount(best, minlength=len(moves) + 1)[1:] / len(best)),
                    pick=pl.col("choice") == pick if pick else pl.lit(False),
                    **{result: tested & pl.Series(beats >= needed)},
                )
            )
            spreads.append({"node": name, "list": kind, "moves": fit.move_sd, "bands": fit.band_sd})
    first = ["node", "list", "usual", "choice", "share", "edge", "low", "high"]
    moves = pl.concat(results)
    moves = moves.select(*first, pl.exclude(first)).sort(
        "node", "list", "edge", descending=[False, False, True], maintain_order=True
    )
    moves.write_csv(out / "moves.csv", float_precision=6)
    pl.DataFrame(spreads).write_csv(out / "spreads.csv", float_precision=6)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["split", "summarize", "estimate"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=12)
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--month")
    parser.add_argument("--part", default="1/1", help="names the output; use as for extracting")
    parser.add_argument("--confirm", action="store_true", help="use the confirmation month")
    parser.add_argument("--search", type=Path, default=Path("reports/repertoire"))
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    training, settings = cfg.phase2, cfg.repertoire
    assert training is not None and settings is not None
    folder = args.data_dir / ("confirm" if args.confirm else "repertoire")
    memory = args.memory_limit or cfg.memory_limit
    if args.confirm:
        months = [*settings.confirm_history, settings.confirm_month]
    else:
        months = [training.history, *training.train]
    if args.step == "split":
        if not args.confirm or args.month not in months:
            parser.error("split needs --confirm and one of its months")
        split_month(args.data_dir, args.month, args.part, folder, args.buckets, False, memory)
    elif args.step == "summarize":
        summarize(
            folder / "split" if args.confirm else args.data_dir / "phase_2/split",
            args.bucket,
            folder / "summary",
            training,
            months,
            memory,
            Path(settings.model) if args.confirm else None,
            (settings.new_below, settings.specialist_from),
        )
    else:
        search = args.search if args.confirm else None
        estimate(folder / "summary/sums", folder / "results", settings, args.buckets, search)


if __name__ == "__main__":
    main()
