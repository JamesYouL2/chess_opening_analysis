"""Which openings teach the most? Progress in other games after taking one up.

An opening's own results say how good it is, not what it teaches. So this follows players who
took up a new move, and measures their games that the move cannot reach: games with the other
color, and against other first moves. They are compared only with players who took up something
else at the same node, because people who change openings may also study more.

    events --bucket 3    who took up what, and their other games before and after
    estimate             progress by move taken up, allowing for where players started
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import polars as pl
from sklearn.preprocessing import SplineTransformer

from chess_opening_analysis import config
from chess_opening_analysis.db import connect
from chess_opening_analysis.expected import CONTROL, MAX_DIFF
from chess_opening_analysis.nodes import NODES

# The two moves of the second main question. The first compares the first arm with the others.
MAIN = {"black_vs_e4": ("c6", None), "white_move_1": ("d4", "c4")}
STEP = 10  # rating points either side, for the slope of the expected score


def _progress(name: str, days: str) -> str:
    """Rating points that a player did better than a rating, over their other games.

    The sum of score minus expected score, divided by how much one point would add to it. As
    opponents are matched by rating, this counts progress that shows up in tougher opponents.
    """
    return f"""count(*) FILTER ({days}) AS {name}_games,
        sum(score - expected) FILTER ({days}) / sum(slope) FILTER ({days}) AS {name}"""


def events(
    files: Sequence[Path], node: str, out: Path, settings: config.Learning, memory: str
) -> None:
    """One row per player who took up a move at `node`: the first time they did."""
    prefix = list(NODES[node])
    color = "white" if len(prefix) % 2 == 0 else "black"
    here = f"color = '{color}' AND plies[1:{len(prefix)}] = {prefix}::VARCHAR[]"
    span = f"ROWS BETWEEN CURRENT ROW AND {settings.window - 1} FOLLOWING"
    before = settings.before_days
    with connect(memory) as con:
        con.execute(
            f"""CREATE VIEW games AS
            SELECT player, color, player_elo::DOUBLE AS elo, opp_elo, {CONTROL} AS control, score,
                timestamp AS moment, plies
            FROM read_parquet({[str(f) for f in files]}, hive_partitioning = false)"""
        )
        con.execute(
            f"""CREATE TABLE choices AS
            SELECT player, moment, plies[{len(prefix) + 1}] AS choice FROM games WHERE {here}"""
        )
        con.execute(
            """CREATE TABLE earlier AS
            SELECT *, sum(n) OVER (PARTITION BY player) AS total FROM (
                SELECT player, choice, count(*) AS n FROM choices
                WHERE moment < $start::TIMESTAMP GROUP BY ALL
            )""",
            {"start": settings.start},
        )
        con.execute(
            """CREATE TABLE usual AS
            SELECT player, choice AS usual FROM earlier
            WHERE total >= $games AND n / total >= $share
            QUALIFY row_number() OVER (PARTITION BY player ORDER BY n DESC, choice) = 1""",
            {"games": settings.min_before, "share": settings.usual_share},
        )
        con.execute(
            f"""CREATE TABLE changes AS
            SELECT player, usual, choice AS adopted, moment AS began, done FROM (
                SELECT player, usual, choice, moment, last_value(moment) OVER ahead AS done,
                    count(*) OVER ahead AS ahead_games,
                    len(list_filter(list(choice) OVER ahead, lambda c: c = choice)) AS same
                FROM choices JOIN usual USING (player)
                WHERE moment >= $start::TIMESTAMP
                WINDOW ahead AS (PARTITION BY player ORDER BY moment, choice {span})
            ) LEFT JOIN earlier USING (player, choice)
            WHERE choice IN {tuple(settings.arms[node])} AND choice <> usual
                AND usual IN {tuple(settings.arms[node])}
                AND coalesce(n, 0) <= $max_before AND ahead_games = $window
                AND same >= $window_games AND done < $end::TIMESTAMP
            QUALIFY row_number() OVER (PARTITION BY player ORDER BY moment, choice) = 1""",
            {
                "start": settings.start,
                "end": settings.end,
                "max_before": settings.max_before,
                "window": settings.window,
                "window_games": settings.window_games,
            },
        )
        # Ratings in the month before the change, and in the one before that.
        con.execute(
            f"""CREATE TABLE people AS
            SELECT c.*, avg(elo) FILTER (moment >= began - INTERVAL {before} DAY) AS elo,
                count(*) FILTER (moment >= began - INTERVAL {before} DAY) AS games,
                avg(elo) FILTER (moment < began - INTERVAL {before} DAY) AS early_elo,
                count(*) FILTER (moment < began - INTERVAL {before} DAY) AS early_games
            FROM changes c JOIN games g ON g.player = c.player
                AND moment < began AND moment >= began - INTERVAL {2 * before} DAY
            GROUP BY ALL"""
        )
        con.execute(
            f"""CREATE TABLE curves AS
            SELECT a.color, a.control, a.diff, a.expected,
                (high.expected - low.expected) / (high.diff - low.diff) AS slope
            FROM read_parquet($expected) a
            JOIN read_parquet($expected) low ON low.color = a.color AND low.control = a.control
                AND low.diff = greatest(a.diff - {STEP}, -{MAX_DIFF})
            JOIN read_parquet($expected) high ON high.color = a.color AND high.control = a.control
                AND high.diff = least(a.diff + {STEP}, {MAX_DIFF})""",
            {"expected": str(Path(settings.model) / "expected.parquet")},
        )
        after = settings.after_days
        con.execute(
            f"""CREATE TABLE others AS
            SELECT p.player, p.began, p.done, moment, score, opp_elo, g.color, g.control,
                p.elo, p.early_elo
            FROM people p JOIN games g ON g.player = p.player
                AND moment >= began - INTERVAL {before} DAY
                AND moment <= done + INTERVAL {after} DAY
            WHERE NOT ({here}) AND (moment < began OR moment > done)"""
        )

        def against(rating: str, columns: str) -> str:
            return f"""SELECT player, {columns} FROM others o JOIN curves c
                ON c.color = o.color AND c.control = o.control
                AND c.diff = greatest(least(round({rating} - opp_elo), {MAX_DIFF}), -{MAX_DIFF})
                GROUP BY player"""

        recent = ", ".join(
            [
                _progress("before", "moment < began"),
                _progress("after", "moment > done"),
                _progress("late", f"moment > done + INTERVAL {after // 2} DAY"),
            ]
        )
        con.execute(
            f"""COPY (
                SELECT '{node}' AS node, p.*, r.* EXCLUDE (player), e.* EXCLUDE (player),
                    kept.kept
                FROM people p
                LEFT JOIN ({against("o.elo", recent)}) r USING (player)
                LEFT JOIN ({against("o.early_elo", _progress("placebo", "moment < began"))}) e
                    USING (player)
                LEFT JOIN (
                    SELECT player, avg((choice = adopted)::INT) AS kept
                    FROM people JOIN choices USING (player) WHERE moment > done
                        AND moment <= done + INTERVAL {after} DAY GROUP BY player
                ) kept USING (player)
                ORDER BY player
            ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)"""
        )


def _dummies(values: pl.Series, names: Sequence[str]) -> np.ndarray:
    return np.column_stack([(values == name).to_numpy() for name in names]).astype(float)


def compare(
    people: pl.DataFrame, arms: list[str], outcome: str, settings: config.Learning
) -> tuple[np.ndarray, np.ndarray, pl.DataFrame]:
    """Progress by move taken up, against their average; its covariance; and who was used.

    Regression on the move taken up, the usual move before, the month, and where the player
    stood before the change. Only with things known before the outcome.
    """
    placebo = outcome == "placebo"
    needed = ["elo", "early_elo", outcome] + ([] if placebo else ["before"])
    used = people.filter(
        pl.all_horizontal(pl.col(c).is_not_null() & pl.col(c).is_finite() for c in needed),
        pl.col(f"{outcome}_games") >= settings.min_games,
        pl.col("adopted").is_in(arms),
    )
    arm = _dummies(used["adopted"], arms)
    level = used["early_elo" if placebo else "elo"].to_numpy().reshape(-1, 1)
    spline = SplineTransformer(n_knots=5, knots="quantile", include_bias=False)
    columns = [
        arm,
        _dummies(used["usual"], sorted(used["usual"].unique())[1:]),
        (used["began"].dt.month() == 7).to_numpy().astype(float)[:, None],
        spline.fit_transform(level)[:, 1:],
        np.log(used["early_games" if placebo else "games"].to_numpy())[:, None],
    ]
    if not placebo:
        # How they were already moving, and how other games went against their overall rating.
        # Few games make the latter noisy, so it counts for less.
        n = used["before_games"].to_numpy()
        trust = n / (n + 40)
        columns += [
            (used["elo"] - used["early_elo"]).to_numpy()[:, None] / 100,
            (used["before"].to_numpy() * trust)[:, None] / 100,
            trust[:, None],
        ]
    x = np.column_stack(columns)
    y = used[outcome].to_numpy()
    # A score of one game is worth about 0.47 / 0.0014 rating points of noise.
    noise = (0.47 / 0.0014) ** 2 / used[f"{outcome}_games"].to_numpy()
    w = 1 / (settings.player_sd**2 + noise)
    bread = np.linalg.pinv((x.T * w) @ x)
    beta = bread @ (x.T @ (w * y))
    influence = (x * (w * (y - x @ beta))[:, None]) @ bread
    covariance = influence.T @ influence * len(y) / (len(y) - x.shape[1])
    k = len(arms)
    center = np.eye(k) - 1 / k
    return center @ beta[:k], center @ covariance[:k, :k] @ center, used


def contrast(node: str, arms: list[str]) -> np.ndarray:
    """Weights of the main question: the first arm against one other, or all others."""
    first, second = MAIN.get(node, (arms[0], None))
    weights = np.zeros(len(arms))
    others = [i for i, arm in enumerate(arms) if arm != first and second in (None, arm)]
    weights[others] = -1 / len(others)
    weights[arms.index(first)] = 1
    return weights


def estimate(folder: Path, out: Path, settings: config.Learning, buckets: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    normal = NormalDist()
    wide = normal.inv_cdf(0.5 + settings.confidence / 2)
    rows, questions = [], []
    for node, arms in settings.arms.items():
        files = sorted(folder.glob(f"{node}-*.parquet"))
        if len(files) != buckets:
            raise ValueError(f"{len(files)} of {buckets} buckets of {node} in {folder}")
        people = pl.read_parquet(files)
        table: dict[str, dict[str, Any]] = {arm: {"node": node, "move": arm} for arm in arms}
        for (arm,), own in people.group_by("adopted"):
            enough = own["after_games"].fill_null(0) >= settings.min_games
            table[str(arm)] |= {
                "players": len(own),
                "with_other_games": enough.sum(),
                "kept_playing_it": own["kept"].mean(),
                "elo": own["elo"].mean(),
            }
        question: dict[str, Any] = {"node": node, "main": node in MAIN}
        weights = contrast(node, arms)
        for outcome in ("placebo", "after", "late"):
            value, cov, _ = compare(people, arms, outcome, settings)
            for i, arm in enumerate(arms):
                table[arm] |= {outcome: value[i], f"{outcome}_se": np.sqrt(cov[i, i])}
            question |= {
                outcome: float(weights @ value),
                f"{outcome}_se": float(np.sqrt(weights @ cov @ weights)),
            }
        detectable = (wide + normal.inv_cdf(settings.power)) * question["after_se"]
        clear = abs(question["after"]) > wide * question["after_se"]
        before = abs(question["placebo"]) > max(
            1.96 * question["placebo_se"], abs(question["after"]) / 2
        )
        if detectable > settings.max_detectable:
            answer = "not enough data"
        elif not clear:
            answer = "no clear difference"
        elif before:
            answer = "differed already before the change"
        else:
            answer = "teaches more" if question["after"] > 0 else "teaches less"
        questions.append(question | {"detectable": detectable, "answer": answer})
        rows += table.values()
    pl.DataFrame(rows).write_csv(out / "moves.csv", float_precision=4)
    (out / "answers.json").write_text(json.dumps(questions, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["events", "estimate"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--buckets", type=int, default=12)
    parser.add_argument("--bucket", type=int)
    parser.add_argument("--memory-limit", help="instead of the one in the config")
    args = parser.parse_args()
    cfg = config.load(args.config)
    settings = cfg.learning
    assert settings is not None
    folder = args.data_dir / "learning"
    if args.step == "events":
        files = sorted(folder.glob(f"split/*/bucket={args.bucket}/*.parquet"))
        (folder / "events").mkdir(parents=True, exist_ok=True)
        for node in settings.arms:
            out = folder / "events" / f"{node}-{args.bucket:03}.parquet"
            events(files, node, out, settings, args.memory_limit or cfg.memory_limit)
    else:
        estimate(folder / "events", folder / "results", settings, args.buckets)


if __name__ == "__main__":
    main()
