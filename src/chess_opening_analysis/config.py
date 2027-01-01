"""Settings, loaded from config.toml."""

import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path


@dataclass(frozen=True)
class Sample:
    """Everything that changes which rows and columns an extracted shard holds."""

    pct: float = 5.0
    salt: str = "opening-v1"
    min_plies: int = 10
    # Bump when the extraction SQL changes, so that old shards are not reused.
    version: int = 1


@dataclass(frozen=True)
class Phase1:
    month: str
    seed: int
    simulations: int
    min_share: float
    min_games: int
    effects: list[float]
    player_spreads: list[float]


@dataclass(frozen=True)
class Phase2:
    history: str
    train: list[str]
    min_share: float
    power: float
    max_detectable: float
    disagreement: float
    switch_before: int
    switch_after: int
    switch_window: int


@dataclass(frozen=True)
class Phase3:
    holdout: str
    model: str
    seed: int
    resamples: int
    calibration_edges: list[float]


@dataclass(frozen=True)
class Phase4:
    month: str
    horizon: int
    min_games: int
    family_share: float
    max_axes: int
    min_reliability: float


@dataclass(frozen=True)
class Phase5:
    model: str
    folds: int
    spreads: list[float]
    simulated: list[float]
    simulations: int
    player_spread: float
    min_power: float
    min_gain: float
    calibrated: float
    placebos: int
    resamples: int
    seed: int


@dataclass(frozen=True)
class Familiarity:
    model: str
    levels: list[int]
    min_level_games: int


@dataclass(frozen=True)
class Repertoire:
    model: str
    min_share: float
    common_share: float
    new_below: int
    specialist_from: int
    min_players: int
    beats_usual: float
    beats_common: float
    confirm_history: list[str]
    confirm_month: str
    confirm: float
    draws: int
    seed: int


@dataclass(frozen=True)
class Learning:
    model: str
    start: str
    end: str
    arms: dict[str, list[str]]
    min_before: int
    usual_share: float
    max_before: int
    window: int
    window_games: int
    before_days: int
    after_days: int
    min_games: int
    player_sd: float
    confidence: float
    power: float
    max_detectable: float


@dataclass(frozen=True)
class Lines:
    model: str
    positions: str
    min_plies: int
    max_plies: int
    position_share: float
    move_share: float
    search: list[str]
    confirm: list[str]
    new_below: int
    min_players: int
    margin: float
    beats: float
    confirm_beats: float


@dataclass(frozen=True)
class Critical:
    month: str
    jobs: int
    games: int
    nodes: int
    opening_nodes: int
    bands: list[int]
    lists: str
    lines: str
    move_share: float
    seed: int


@dataclass(frozen=True)
class Page:
    model: str
    lists: str
    lines: str
    repertoires: str
    masters: str
    rating_games: int
    min_games: int
    own_games: int
    punishable: int
    margin: float
    top_rating: int


@dataclass(frozen=True)
class Config:
    months: list[str]
    revision: str
    sample: Sample
    memory_limit: str
    delete_raw: bool
    prefetch: int
    full_moves: list[str] = field(default_factory=list)
    phase1: Phase1 | None = None
    phase2: Phase2 | None = None
    phase3: Phase3 | None = None
    phase4: Phase4 | None = None
    phase5: Phase5 | None = None
    familiarity: Familiarity | None = None
    repertoire: Repertoire | None = None
    learning: Learning | None = None
    lines: Lines | None = None
    critical: Critical | None = None
    page: Page | None = None


__all__ = [
    "Config",
    "Critical",
    "Familiarity",
    "Learning",
    "Lines",
    "Page",
    "Phase1",
    "Phase2",
    "Phase3",
    "Phase4",
    "Phase5",
    "Repertoire",
    "Sample",
    "load",
    "replace",
]


def load(path: Path) -> Config:
    raw = tomllib.loads(path.read_text())
    return Config(
        **raw["source"],
        sample=Sample(**raw["sample"]),
        **raw["run"],
        phase1=Phase1(**raw["phase1"]) if "phase1" in raw else None,
        phase2=Phase2(**raw["phase2"]) if "phase2" in raw else None,
        phase3=Phase3(**raw["phase3"]) if "phase3" in raw else None,
        phase4=Phase4(**raw["phase4"]) if "phase4" in raw else None,
        phase5=Phase5(**raw["phase5"]) if "phase5" in raw else None,
        familiarity=Familiarity(**raw["familiarity"]) if "familiarity" in raw else None,
        repertoire=Repertoire(**raw["repertoire"]) if "repertoire" in raw else None,
        learning=Learning(**raw["learning"]) if "learning" in raw else None,
        lines=Lines(**raw["lines"]) if "lines" in raw else None,
        critical=Critical(**raw["critical"]) if "critical" in raw else None,
        page=Page(**raw["page"]) if "page" in raw else None,
    )
