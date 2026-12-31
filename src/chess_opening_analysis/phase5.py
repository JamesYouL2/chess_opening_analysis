"""Phase 5: does a player's style change which choices score best, beyond Elo?

Style comes from June's games with the other color, so it describes the player and not the
opening. The model adds an effect of each style axis on each choice to effects by Elo band, and
pulls the style effects towards zero. Both models are fitted to the same players.

    train      choose the pull by cross-validation, and simulate the power of the holdout test
    holdout    score both models on the holdout month, if `train` allows it

Reads the stored summaries of Phases 2 and 3 and the style scores of Phase 4.
"""

import argparse
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from chess_opening_analysis import config
from chess_opening_analysis.feasibility import BANDS, FIRST_EDGE, WIDTH
from chess_opening_analysis.phase3 import PRODUCTS, resample, statistics, with_predictions

GAME_VARIANCE = 0.22  # of a score around its expected value
# Prior spreads of a choice's effect at every Elo, and of its differences between bands. Both are
# as in Phase 2, and hardly matter with this much data.
CHOICE_SD, BAND_SD = 0.02, 0.006


@dataclass
class Panel:
    """Players who made 2+ choices at one node."""

    node: str
    names: list[str]  # choices, the usual move first
    offered: np.ndarray  # band x choice: whether there is enough data to recommend it
    prior: np.ndarray  # band x choice: Phase 2 effects
    player: np.ndarray  # row in the style table
    band: np.ndarray
    fold: np.ndarray
    games: np.ndarray  # player x choice
    residual: np.ndarray  # player x choice: sum of score minus expected score and practice


def load_style(path: Path) -> tuple[pl.Series, dict[str, np.ndarray], np.ndarray]:
    """Players, their standardised style with each color, and their Elo band."""
    scores = pl.read_parquet(path)
    axes = [c for c in scores.columns if c.startswith("axis_")]
    parts = {}
    white = scores.filter(color="white").sort("player")
    for color in ("white", "black"):
        own = scores.filter(color=color).sort("player")
        assert own["player"].equals(white["player"])
        values = own.select(axes).to_numpy()
        parts[color] = (values - values.mean(axis=0)) / values.std(axis=0)
    band = np.clip((white["elo"].to_numpy() - FIRST_EDGE) // WIDTH + 1, 0, len(BANDS) - 1)
    return white["player"], parts, band.astype(int)


def other_color(node: str) -> str:
    return "black" if node.startswith("white") else "white"


def load_panels(
    sums: Path, model: pl.DataFrame, players: pl.Series, settings: config.Phase5
) -> list[Panel]:
    """The choices of Phase 2, for players with a style. Games with other choices are left out."""
    rows = with_predictions(
        pl.scan_parquet(sums / "*.parquet")
        .join(pl.LazyFrame({"player": players}), on="player", how="semi")
        .collect(),
        model,
    )
    rng = np.random.default_rng(settings.seed)
    folds = rng.integers(0, settings.folds, len(players))
    panels = []
    for (node,), own in rows.group_by("node", maintain_order=True):
        frozen = model.filter(node=node)
        names = [frozen["reference"][0], *frozen["choice"].unique().sort()]
        offered, prior = np.zeros((2, len(BANDS), len(names)))
        for r in frozen.iter_rows(named=True):
            offered[BANDS.index(r["band"]), names.index(r["choice"])] = r["enough_data"]
            prior[BANDS.index(r["band"]), names.index(r["choice"])] = r["shrunk"]
        offered[:, 0] = 1
        keys = own["player"].unique().sort()
        shape = (len(keys), len(names))
        place = (
            keys.search_sorted(own["player"]).to_numpy() * shape[1]
            + own["choice"]
            .replace_strict({n: i for i, n in enumerate(names)}, return_dtype=pl.Int64)
            .to_numpy()
        )
        value = own.select(pl.col("residual") - pl.col("practice") * pl.col("prior")).to_series()
        games = np.bincount(place, own["games"].to_numpy(), shape[0] * shape[1]).reshape(shape)
        residual = np.bincount(place, value.to_numpy(), shape[0] * shape[1]).reshape(shape)
        band = np.zeros(len(keys), int)
        band[keys.search_sorted(own["player"]).to_numpy()] = own["band"].to_numpy()
        player = players.search_sorted(keys).to_numpy()
        used = (games > 0).sum(axis=1) > 1
        panels.append(
            Panel(
                str(node),
                names,
                offered.astype(bool),
                prior,
                player[used],
                band[used],
                folds[player[used]],
                games[used],
                residual[used],
            )
        )
    return sorted(panels, key=lambda p: p.node)


def factors(panel: Panel, style: np.ndarray) -> np.ndarray:
    """What each choice effect is multiplied by: one column per band, then per style axis."""
    return np.column_stack([np.eye(len(BANDS))[panel.band], style])


def cross_products(games: np.ndarray, factor: np.ndarray) -> np.ndarray:
    """X'X with player effects removed, for columns of factor x choice, weighted by games."""
    f, k = factor.shape[1], games.shape[1]
    share = games / games.sum(axis=1, keepdims=True)
    out = np.zeros((f, k, f, k))
    diagonal = np.arange(k)
    for i in range(f):
        for j in range(i, f):
            weight = factor[:, i] * factor[:, j]
            if not weight.any():
                continue
            block = -(games * weight[:, None]).T @ share
            block[diagonal, diagonal] += weight @ games
            out[i, :, j] = block
            out[j, :, i] = block.T
    return out.reshape(f * k, f * k)


def moments(games: np.ndarray, residual: np.ndarray, factor: np.ndarray) -> np.ndarray:
    """X'y with player effects removed."""
    mean = residual.sum(axis=1, keepdims=True) / games.sum(axis=1, keepdims=True)
    return (factor.T @ (residual - games * mean)).ravel()


def solve(cross: np.ndarray, moment: np.ndarray, choices: int, spread: float) -> np.ndarray:
    """Effects as factor x choice. With a spread of 0 there are none of style."""
    bands, factor = len(BANDS), len(moment) // choices
    used = bands if spread == 0 else factor
    block = np.linalg.inv(CHOICE_SD**2 + BAND_SD**2 * np.eye(bands))
    pull = np.zeros((used, used))
    pull[:bands, :bands] = block
    pull[range(bands, used), range(bands, used)] = 1 / spread**2 if spread else 0
    n = used * choices
    left = cross[:n, :n] / GAME_VARIANCE + np.kron(pull, np.eye(choices))
    beta = np.zeros((factor, choices))
    beta[:used] = np.linalg.solve(left, moment[:n] / GAME_VARIANCE).reshape(used, choices)
    return beta


@dataclass
class Fold:
    """X'X of one node for each fold of players. These do not depend on scores."""

    cross: np.ndarray
    factor: np.ndarray


def prepare(panel: Panel, style: np.ndarray, folds: int) -> Fold:
    factor = factors(panel, style[panel.player])
    return Fold(
        np.stack(
            [
                cross_products(panel.games[panel.fold == i], factor[panel.fold == i])
                for i in range(folds)
            ]
        ),
        factor,
    )


def cross_validate(
    panels: list[Panel], prepared: list[Fold], spreads: list[float]
) -> tuple[np.ndarray, list[np.ndarray]]:
    """Out-of-fold gain in squared error per game (points squared) of each spread, and X'y."""
    gains, games, totals = np.zeros(len(spreads)), 0.0, []
    for panel, ready in zip(panels, prepared, strict=True):
        parts = np.stack(
            [
                moments(
                    panel.games[panel.fold == i],
                    panel.residual[panel.fold == i],
                    ready.factor[panel.fold == i],
                )
                for i in range(len(ready.cross))
            ]
        )
        cross, moment, choices = ready.cross.sum(axis=0), parts.sum(axis=0), len(panel.names)
        for i, part in enumerate(parts):
            for j, spread in enumerate(spreads):
                beta = solve(cross - ready.cross[i], moment - part, choices, spread).ravel()
                gains[j] += 2 * beta @ part - beta @ ready.cross[i] @ beta
        games += panel.games.sum()
        totals.append(moment)
    return 1e4 * gains / games, totals


def fit(
    panels: list[Panel], prepared: list[Fold], totals: list[np.ndarray], spread: float
) -> list[np.ndarray]:
    return [
        solve(ready.cross.sum(axis=0), moment, len(panel.names), spread)
        for panel, ready, moment in zip(panels, prepared, totals, strict=True)
    ]


def score(
    panels: list[Panel], style: dict[str, np.ndarray], full: list[np.ndarray], elo: list[np.ndarray]
) -> np.ndarray:
    """Per player and node: games and PRODUCTS, with e the style model and g Elo alone."""
    blocks = []
    for panel, with_style, without in zip(panels, full, elo, strict=True):
        factor = factors(panel, style[other_color(panel.node)][panel.player])
        total = panel.games.sum(axis=1, keepdims=True)

        def centered(effects: np.ndarray, panel: Panel = panel, total: np.ndarray = total):
            return effects - (effects * panel.games).sum(axis=1, keepdims=True) / total

        e, g = centered(factor @ with_style), centered(factor @ without)
        n, y = panel.games, panel.residual
        columns = {"ee": n * e * e, "gg": n * g * g, "eg": n * e * g, "ey": e * y, "gy": g * y}
        blocks.append(np.column_stack([total[:, 0], *(columns[p].sum(axis=1) for p in PRODUCTS)]))
    return np.concatenate(blocks)


def by_player(panels: list[Panel], rows: np.ndarray) -> np.ndarray:
    """Adds up a player's nodes, so that players are the unit of resampling."""
    player = np.concatenate([panel.player for panel in panels])
    _, code = np.unique(player, return_inverse=True)
    return np.column_stack([np.bincount(code, column) for column in rows.T])


def error_gain(rows: np.ndarray) -> tuple[float, float]:
    """How much style lowers the squared error per game beyond Elo, and its standard error."""
    games, ee, gg, _, ey, gy = rows.T
    gain = (2 * ey - ee) - (2 * gy - gg)
    mean = gain.sum() / games.sum()
    return 1e4 * mean, 1e4 * float(np.sqrt(np.square(gain - mean * games).sum())) / games.sum()


def picks(
    panels: list[Panel],
    style: dict[str, np.ndarray],
    full: list[np.ndarray],
    elo: list[np.ndarray],
    judge: list[np.ndarray] | None = None,
) -> tuple[float, float]:
    """Average gain of style's top pick over that of Elo, and how often they differ.

    By game. The gain is what the style model predicts, or what the effects in `judge` say.
    """
    gain = differ = games = 0.0
    judge = judge or full
    for panel, with_style, without, truth in zip(panels, full, elo, judge, strict=True):
        factor = factors(panel, style[other_color(panel.node)][panel.player])
        barred = ~panel.offered[panel.band]
        a, b = (
            np.where(barred, -np.inf, factor @ effects).argmax(axis=1)
            for effects in (with_style, without)
        )
        value, rows = factor @ truth, np.arange(len(factor))
        weight = panel.games.sum(axis=1)
        gain += weight @ (value[rows, a] - value[rows, b])
        differ += weight @ (a != b)
        games += weight.sum()
    return gain / games, differ / games


def ready(panels: list[Panel], style: dict[str, np.ndarray], folds: int) -> list[Fold]:
    return [prepare(panel, style[other_color(panel.node)], folds) for panel in panels]


def simulate(
    train: list[Panel],
    test: list[Panel],
    style: dict[str, np.ndarray],
    settings: config.Phase5,
) -> pl.DataFrame:
    """Repeat the whole test on made-up scores with known style effects.

    Uses who played what in the holdout month, but not how those games ended.
    """
    rng = np.random.default_rng(settings.seed)
    prepared = ready(train, style, settings.folds)
    people = len(next(iter(style.values())))
    axes = next(iter(style.values())).shape[1]
    later = {panel.node: panel for panel in test}
    rows = []
    for spread in settings.simulated:
        for _ in range(settings.simulations):
            truth, made, made_test = [], [], []
            for panel in train:
                choices = len(panel.names)
                effects = np.vstack([panel.prior, rng.normal(0, spread, (axes, choices))])
                own = rng.normal(0, settings.player_spread, (people, choices)).astype(np.float32)
                truth.append(effects)
                for source, target in ((panel, made), (later[panel.node], made_test)):
                    factor = factors(source, style[other_color(source.node)][source.player])
                    value = factor @ effects + own[source.player]
                    noise = rng.normal(0, 1, value.shape) * np.sqrt(GAME_VARIANCE * source.games)
                    target.append(replace(source, residual=source.games * value + noise))
            gains, totals = cross_validate(made, prepared, settings.spreads)
            chosen = settings.spreads[int(gains.argmax())]
            full, elo = (fit(made, prepared, totals, s) for s in (chosen, 0.0))
            gain, se = error_gain(by_player(made_test, score(made_test, style, full, elo)))
            none = [np.vstack([t[: len(BANDS)], np.zeros((axes, t.shape[1]))]) for t in truth]
            rows.append(
                {
                    "spread": spread,
                    "chosen": chosen,
                    "found": chosen > 0 and gain > 1.96 * se,
                    "possible_gain": picks(made_test, style, truth, none)[0],
                    "predicted_gain": picks(made_test, style, full, elo)[0],
                    "true_gain": picks(made_test, style, full, elo, truth)[0],
                }
            )
    return pl.DataFrame(rows)


def train_step(
    train: list[Panel], test: list[Panel], style: dict[str, np.ndarray], settings: config.Phase5
) -> tuple[dict[str, Any], pl.DataFrame]:
    gains, _ = cross_validate(train, ready(train, style, settings.folds), settings.spreads)
    chosen = settings.spreads[int(gains.argmax())]
    simulations = (
        simulate(train, test, style, settings)
        .group_by("spread", maintain_order=True)
        .agg(pl.exclude("spread").mean())
    )
    worthwhile = simulations.filter(pl.col("possible_gain") >= settings.min_gain)
    power = float(worthwhile["found"][0]) if len(worthwhile) else 0.0
    verdict = {
        "chosen_spread": chosen,
        "gain_by_spread": dict(zip(map(str, settings.spreads), gains.tolist(), strict=True)),
        "power": power,
        "read_holdout": chosen > 0 and power >= settings.min_power,
        "players": len(next(iter(style.values()))),
    }
    return verdict, simulations


def holdout_step(
    train: list[Panel],
    test: list[Panel],
    style: dict[str, np.ndarray],
    band: np.ndarray,
    spread: float,
    settings: config.Phase5,
) -> tuple[dict[str, Any], pl.DataFrame, pl.DataFrame]:
    """The verdict, the comparison by node, and the style effects."""
    prepared = ready(train, style, settings.folds)
    _, totals = cross_validate(train, prepared, [0.0])
    elo, full = (fit(train, prepared, totals, s) for s in (0.0, spread))
    rows = score(test, style, full, elo)
    gain, se = error_gain(by_player(test, rows))

    rng = np.random.default_rng(settings.seed)
    placebo = []
    together = [replace(panel, fold=np.zeros_like(panel.fold)) for panel in train]
    for _ in range(settings.placebos):
        # Players of the same Elo swap styles, with both colors kept together.
        order = np.lexsort((rng.random(len(band)), band))
        swap = np.empty(len(band), int)
        swap[np.argsort(band, kind="stable")] = order
        fake = {color: values[swap] for color, values in style.items()}
        again = ready(together, fake, 1)
        _, fake_totals = cross_validate(together, again, [])
        fitted = fit(together, again, fake_totals, spread)
        placebo.append(error_gain(by_player(test, score(test, fake, fitted, elo)))[0])

    total, draws = resample(by_player(test, rows), rng, settings.resamples)
    slope = float(statistics(total)["elo_part_slope"])
    low, high = np.quantile(statistics(draws)["elo_part_slope"], [0.025, 0.975]).tolist()
    predicted, differ = picks(test, style, full, elo)
    beaten = float(np.mean(gain > np.array(placebo)))
    tests = {
        "lower_error": gain - 1.96 * se > 0,
        "beats_placebo": beaten >= 0.95,
        "worthwhile": predicted >= settings.min_gain,
        "calibrated": low > 0 and (abs(slope - 1) <= settings.calibrated or low <= 1 <= high),
    }
    verdict = {
        "passes": all(tests.values()),
        "tests": {name: bool(passed) for name, passed in tests.items()},
        "gain": gain,
        "gain_se": se,
        "placebos_beaten": beaten,
        "placebo_mean": float(np.mean(placebo)),
        "placebo_95": float(np.quantile(placebo, 0.95)),
        "elo_gain": float(statistics(total)["one_effect_gain"]),
        "predicted_pick_gain": predicted,
        "picks_differ": differ,
        "style_slope": slope,
        "style_slope_interval": [low, high],
        "spread": spread,
    }
    nodes, effects, start = [], [], 0
    for panel, with_style in zip(test, full, strict=True):
        own = rows[start : start + len(panel.player)]
        start += len(panel.player)
        node_gain, node_se = error_gain(own)
        one, _ = picks([panel], style, [with_style], [elo[test.index(panel)]])
        nodes.append(
            {"node": panel.node, "players": len(own), "games": int(own[:, 0].sum())}
            | {"gain": node_gain, "gain_se": node_se, "predicted_pick_gain": one}
        )
        for name, values in zip(panel.names, with_style[len(BANDS) :].T, strict=True):
            against = values - with_style[len(BANDS) :, 0]
            effects.append(
                {"node": panel.node, "choice": name}
                | {f"axis_{i + 1}": v for i, v in enumerate(against.tolist())}
            )
    return verdict, pl.DataFrame(nodes), pl.DataFrame(effects)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["train", "holdout"])
    parser.add_argument("--config", type=Path, default=Path("config.every.toml"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    settings = config.load(args.config).phase5
    assert settings is not None
    data, out = args.data_dir, args.data_dir / "phase_5/results"
    out.mkdir(parents=True, exist_ok=True)
    before: dict[str, Any] = {}
    if args.step == "holdout":
        before = json.loads((out / "train.json").read_text())
        if not before["read_holdout"]:
            print("the training months or the power do not allow it; September stays unread")
            return
    model = pl.read_csv(Path(settings.model) / "estimates.csv")
    players, style, band = load_style(data / "phase_4/results/scores.parquet")
    # Sorted by node, so that the two lists match.
    train, test = (
        load_panels(data / f"phase_{i}/summary/sums", model, players, settings) for i in (2, 3)
    )
    assert [panel.node for panel in train] == [panel.node for panel in test]
    if args.step == "train":
        # Nothing here may depend on how September's games ended.
        test = [replace(panel, residual=np.full_like(panel.residual, np.nan)) for panel in test]
        verdict, simulations = train_step(train, test, style, settings)
        simulations.write_csv(out / "power.csv", float_precision=6)
        (out / "train.json").write_text(json.dumps(verdict, indent=1) + "\n")
    else:
        verdict, nodes, effects = holdout_step(
            train, test, style, band, before["chosen_spread"], settings
        )
        nodes.write_csv(out / "nodes.csv", float_precision=6)
        effects.write_csv(out / "effects.csv", float_precision=6)
        (out / "holdout.json").write_text(json.dumps(verdict, indent=1) + "\n")
    print(f"{args.step} done")


if __name__ == "__main__":
    main()
