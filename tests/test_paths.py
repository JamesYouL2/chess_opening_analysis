import chess
import numpy as np
import paths
import polars as pl
import pytest

N = len(paths.NAMES)
LIFT, SEVENTH = (paths.NAMES.index(x) for x in ("rook lift", "rook to the 7th"))


def test_a_move_prepares_what_it_makes_possible() -> None:
    board = chess.Board("6k1/8/8/8/8/8/8/R5K1 w - - 0 1")
    ready = paths.prepares(board, chess.Move.from_uci("g1f2"), 0)
    assert ready is not None and ready & paths.BITS[SEVENTH]  # Ra7 would come next
    now = paths.possible(board)
    again = paths.prepares(board, chess.Move.from_uci("g1f2"), now)
    assert again is not None and not again & paths.BITS[SEVENTH]  # but it was possible already
    assert paths.prepares(board, chess.Move.from_uci("a1a8"), 0) is None  # check
    assert board.fen() == "6k1/8/8/8/8/8/8/R5K1 w - - 0 1"


def table(could: np.ndarray, did: np.ndarray, threat: np.ndarray, **more: object) -> pl.DataFrame:
    """Games from what was possible, played and threatened at each half-move."""
    n = len(could)
    chance = np.random.default_rng(1)
    columns = {
        "game_id": [f"game {i}" for i in range(n)],
        "white_elo": chance.integers(1000, 2400, n),
        "black_elo": chance.integers(1000, 2400, n),
        "first": ["d4"] * n,
        "white_named": ["other"] * n,
        "black_named": ["other"] * n,
        "white_pawns": np.zeros(n, np.uint64),
        "black_pawns": np.zeros(n, np.uint64),
        "could": pl.Series(could.astype(np.uint32).tolist(), dtype=pl.List(pl.UInt32)),
        "did": pl.Series(did.astype(np.uint32).tolist(), dtype=pl.List(pl.UInt32)),
        "threat": pl.Series(threat.astype(np.uint32).tolist(), dtype=pl.List(pl.UInt32)),
        "check": [[False] * paths.SPAN] * n,
        "piece": [[chess.ROOK] * paths.SPAN] * n,
        "does": [[1, 0]] * n,
        "others": [[[0.5] * N, [0.5] * N]] * n,
    }
    return pl.DataFrame(columns | more)


def test_where_a_chance_came_from() -> None:
    could, did, threat = (np.zeros((1, paths.SPAN), int) for _ in range(3))
    could[0, [0, 2]] = 1  # White: there from the start, taken at the second turn,
    did[0, 2] = 1
    could[0, [6, 8]] = 1  # prepared by the move at 4,
    threat[0, 5] = 1
    could[0, 12] = 1  # let in by the other side,
    could[0, [7, 9]] = 1  # Black: let in and then there for two turns,
    did[0, 9] = 1
    could[0, 11] = 1  # and after playing it, prepared again by that same move
    threat[0, 10] = 1
    origin, age = paths.origins(paths.Sides(table(could, did, threat)), np.uint32(1))
    start, own, other = paths.START, paths.OWN, paths.OTHER
    assert origin[0].tolist() == [start, start, 0, own, own, 0, other, 0, 0, 0]
    assert age[0].tolist() == [0, 1, 0, 0, 1, 0, 0, 0, 0, 0]
    assert origin[1].tolist() == [0, 0, 0, other, other, own, 0, 0, 0, 0]


def made_up(possible: bool, seed: int = 2, n: int = 20_000) -> tuple[pl.DataFrame, np.ndarray]:
    """Half of White's sides have rook lifts and then a rook on the 7th twice as often.

    Either because these are possible twice as often, or because they are taken twice as often.
    """
    chance = np.random.default_rng(seed)
    special = chance.random(n) < 0.5
    could = np.zeros((n, paths.SPAN), int)
    did = np.zeros((n, paths.SPAN), int)
    for j in (LIFT, SEVENTH):
        # The second motif comes more often after the first one, and not in the opening as such.
        early = did[:, : paths.SPAN // 2 : 2] & int(paths.BITS[LIFT])
        more = (special if j == LIFT else early.any(axis=1))[:, None]
        more = more & (np.arange(paths.SPAN) % 2 == 0)  # for White only
        offer = np.where(more & possible, 0.4, 0.2)
        take = np.where(more & (not possible), 0.3, 0.15)
        some = chance.random(could.shape) < offer
        could |= some * int(paths.BITS[j])
        did |= (some & (chance.random(could.shape) < take)) * int(paths.BITS[j])
    names = np.where(special, "London: Bf4", "other").tolist()
    return table(could, did, could * 0, white_named=names), special


@pytest.mark.parametrize("possible", [True, False])
def test_tells_what_is_offered_from_what_is_taken(possible: bool) -> None:
    some, _ = made_up(possible)
    sides = paths.Sides(some)
    points = dict.fromkeys(paths.NAMES, (0.0, 0.0)) | {"rook lift": (2.0, 0.0)}
    found = paths.offered(sides, points)
    share = found["openings-share"].row(0, named=True)
    assert share["share from being possible"] == pytest.approx(float(possible), abs=0.1)
    gain = found["openings-points"].filter(pl.col("opening") == "London: Bf4")
    # 10 turns with 2 chances in 10, of which 15 in 100 are taken, twice as often as in the others
    assert gain["own motifs"].item() == pytest.approx(0.3, abs=0.04)
    assert abs(gain["other side's motifs"].item()) < 0.04
    share = paths.followed(sides, [("rook lift", "rook to the 7th")])["plans-share"]
    row = share.row(0, named=True)
    assert row["share from being possible"] == pytest.approx(float(possible), abs=0.15)


def test_measures_moves_against_others_of_their_kind() -> None:
    some, _ = made_up(possible=True, n=2000)
    found = paths.aims(paths.Sides(some))
    row = found.filter(pl.col("motif") == paths.NAMES[0]).row(0, named=True)
    assert row["moves"] == 4000 and row["times"] == pytest.approx(1)  # White always, Black never


def test_leaving_out_blocks_gives_the_error_of_a_mean() -> None:
    chance = np.random.default_rng(4)
    block = chance.integers(0, paths.BLOCKS, 40_000)
    sums = paths.by_block(block, chance.normal(size=40_000), np.ones(40_000))
    value, error = paths.leave_out(paths.ratio(sums, 0, 1))
    assert abs(value) < 0.02 and 0.003 < error < 0.0075
