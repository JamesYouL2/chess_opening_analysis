import chess
import motifs
import numpy as np
import polars as pl
import pytest

# Each position comes with moves from there, and what the side to move first has done by then.
CASES = {
    "central break": ("4k3/8/8/3p4/8/8/2P5/4K3 w - - 0 1", "c4"),
    "queenside break": ("4k3/8/2p5/8/1P6/8/8/4K3 w - - 0 1", "b5"),
    "kingside break": ("4k3/8/6p1/8/5P2/8/8/4K3 w - - 0 1", "f5"),
    "minority attack": ("6k1/pp6/2p5/3p4/8/3PP3/PP6/6K1 w - - 0 1", "b4"),
    "queenside expansion": ("6k1/p7/8/8/8/8/PP6/6K1 w - - 0 1", "b4"),
    "pawn storm": ("6k1/5ppp/8/8/8/8/6P1/2K5 w - - 0 1", "g4"),
    "advance in front of the king": ("2k5/5ppp/8/8/8/8/6P1/6K1 w - - 0 1", "g4"),
    "passed pawn": ("4k3/8/4p3/3P4/8/8/8/4K3 w - - 0 1", "dxe6"),
    "knight outpost": ("4k3/8/8/8/4P3/2N5/8/4K3 w - - 0 1", "Nd5"),
    "knight rerouted": ("4k3/8/8/8/8/5N2/8/4K3 w - - 0 1", "Nd2 Kd8 Nf1"),
    "rook to an open file": ("4k3/8/8/8/8/8/P7/R5K1 w - - 0 1", "Rd1"),
    "rook to a half-open file": ("4k3/3p4/8/8/8/8/P7/R5K1 w - - 0 1", "Rd1"),
    "rook to the 7th": ("4k3/8/8/8/8/8/8/1R4K1 w - - 0 1", "Rb7"),
    "rook lift": ("4k3/8/8/8/8/8/8/1R4K1 w - - 0 1", "Rb3"),
    "heavy pieces doubled": ("4k3/8/8/8/8/8/3R4/R5K1 w - - 0 1", "Rad1"),
    "fianchetto": ("4k3/8/8/8/8/1P6/8/2B1K3 w - - 0 1", "Bb2"),
    "battery at the king": ("6k1/5ppp/8/8/8/3B4/8/3QK3 w - - 0 1", "Qc2"),
    "three pieces at the king": ("6k1/5ppp/8/6N1/8/3B4/8/3QK3 w - - 0 1", "Qh5"),
    "castling": ("4k3/8/8/8/8/8/8/4K2R w K - 0 1", "O-O"),
    "queens traded": ("3qk3/8/8/8/8/8/8/3QK3 w - - 0 1", "Qxd8+ Kxd8"),
    "bishop for knight": ("4k3/1p6/2n5/8/8/5B2/8/4K3 w - - 0 1", "Bxc6+ bxc6"),
    "knight for bishop": ("4k3/6p1/5b2/8/4N3/8/8/4K3 w - - 0 1", "Nxf6+ gxf6"),
    "pawns doubled": ("4k3/ppp5/2n5/8/8/5B2/8/4K3 w - - 0 1", "Bxc6+ bxc6"),
}


@pytest.mark.parametrize("name", motifs.NAMES)
def test_each_motif_is_found_for_both_colors(name: str) -> None:
    fen, line = CASES[name]
    moves = line.split()
    board = chess.Board(fen)
    found = motifs.motifs(board.copy(), moves)
    assert found[0] & motifs.BIT[name] and not found[1]
    mirrored = [x.translate(str.maketrans("12345678", "87654321")) for x in moves]
    other = motifs.motifs(board.mirror(), mirrored)
    assert other == (found[2], found[3], found[0], found[1])


@pytest.mark.parametrize(
    ("name", "fen", "move"),
    [
        ("knight outpost", "4k3/2p5/8/8/4P3/2N5/8/4K3 w - - 0 1", "Nd5"),  # c6 drives it away
        ("knight outpost", "4k3/8/8/8/8/2N5/8/4K3 w - - 0 1", "Nd5"),  # nothing holds it
        ("minority attack", "6k1/pp6/8/3p4/8/8/PP6/6K1 w - - 0 1", "b4"),  # as many pawns
        ("pawn storm", "6k1/5ppp/8/8/8/8/6P1/6K1 w - - 0 1", "g4"),  # both kings there
        ("rook to an open file", "4k3/8/8/8/8/8/8/R5K1 w - - 0 1", "Rd1"),  # from an open one
        ("battery at the king", "6k1/5ppp/8/8/8/8/2B5/3QK3 w - - 0 1", "Qe2"),
        ("queens traded", "3qk3/8/8/8/8/8/8/3RK3 w - - 0 1", "Rxd8+"),
        ("passed pawn", "4k3/4p3/8/3P4/8/8/8/4K3 w - - 0 1", "d6"),
    ],
)
def test_what_only_looks_like_a_motif_is_not_one(name: str, fen: str, move: str) -> None:
    assert not motifs.motifs(chess.Board(fen), [move])[0] & motifs.BIT[name]


def test_early_and_late_moves_are_kept_apart() -> None:
    start = "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 Nbd2 a6 Bb3 Ba7 h3 h6 Nf1 Be6 Bc2 d5"
    early = "Qe2 Qd7 Ng3 O-O-O O-O g5 a3 h5 b4 g4"
    late = "hxg4 hxg4 Nh2 dxe4 dxe4 Qe7 Be3 Bxe3 Qxe3 Nh7"
    game = f"{start} {early} {late}"
    first, same = motifs.follow([game, game + " Nxg4"])
    assert first == same
    assert first[0] & motifs.BIT["castling"] and not first[1] & motifs.BIT["castling"]
    assert first[2] & motifs.BIT["pawn storm"] and first[2] & motifs.BIT["castling"]
    assert not first[3] & motifs.BIT["pawn storm"]


def test_what_is_put_into_made_up_games_is_found(tmp_path) -> None:
    rng = np.random.default_rng(0)
    n = 60_000
    player, black = rng.integers(0, 1500, n), rng.random(n) < 0.5
    rating, half = player % 4, player // 4 % 2
    pawns = rng.integers(0, 3, n)
    at = {name: i for i, name in enumerate(motifs.NAMES)}
    early, late = rng.random((n, 23)) < 0.1, rng.random((n, 23)) < 0.1
    early[:, at["fianchetto"]] |= (pawns == 1) & (rng.random(n) < 0.8)  # from the position
    fond = rng.random(1500)[player] < 0.3
    early[:, at["rook lift"]] |= fond & (rng.random(n) < 0.6)  # from the player
    late[:, at["passed pawn"]] |= (rating == 3) & (rng.random(n) < 0.3)  # from the rating
    late[:, at["rook to the 7th"]] |= early[:, at["rook to an open file"]] & (rng.random(n) < 0.5)
    did = early | late
    points = 6.0 * did[:, at["minority attack"]] + rng.normal(0, 30, n)
    theirs = rng.random((n, 23)) < 0.1
    bits = {
        name: (x << np.arange(23)).sum(axis=1).astype(np.uint32)
        for name, x in (("early", early), ("late", late), ("none", theirs))
    }
    columns = {
        f"{color} {when}": np.where(black == (color == "black"), bits[when], bits["none"])
        for color in ("white", "black")
        for when in ("early", "late")
    }
    square = np.uint64(1) << (pawns + 18).astype(np.uint64)  # c3, d3 or e3
    square = np.where(black, square.byteswap(), square)
    zero = np.zeros(n, np.uint64)
    table = pl.DataFrame(
        {"player": player.astype(np.uint64) * 2, "black": black, "half": half, "points": points}
        | {"opening2": zero, "named": "it", "first": "e4", "level": rating, "rating": rating}
        | {"exact": zero, "ahead": 0, "ahead20": 0, "pawns10": square}
        | {"white10": np.where(black, zero, square), "black10": np.where(black, square, zero)}
        | columns
    )
    motifs.measure(table, tmp_path)
    found = pl.read_csv(tmp_path / "motifs.csv").rows_by_key("motif", named=True, unique=True)
    told = {name: row["own pawns, 24"] for name, row in found.items()}
    assert told["fianchetto"] == pytest.approx(0.38, abs=0.02)  # 84% against 19%
    assert max(x for k, x in told.items() if k != "fianchetto") < 0.01
    habit = {name: row["own both"] for name, row in found.items()}
    assert habit["rook lift"] > 0.2 and abs(habit["castling"]) < 0.01
    assert [name for name, row in found.items() if row["better clear"]] == ["passed pawn"]
    assert [name for name, row in found.items() if row["worth clear"]] == ["minority attack"]
    assert found["minority attack"]["worth both"] == pytest.approx(6, abs=1.5)
    follows = pl.read_csv(tmp_path / "follow.csv").filter("holds")
    assert follows.select("first", "then").rows() == [("rook to an open file", "rook to the 7th")]


def test_blocks_of_players_are_averaged(tmp_path) -> None:
    for i, value in enumerate((1.0, 3.0)):
        (tmp_path / str(i)).mkdir()
        pl.DataFrame({"motif": ["a", "b"], "worth": [value, 5.0]}).write_csv(
            tmp_path / str(i) / "x.csv"
        )
    motifs.combine([tmp_path / "0", tmp_path / "1"], tmp_path, {"x.csv": ["motif"]})
    found = pl.read_csv(tmp_path / "x.csv")
    assert found["worth"].to_list() == [2, 5]
    assert found["worth spread"].to_list() == [1, 0]


def test_an_opening_that_only_leads_to_a_structure_adds_nothing() -> None:
    rng = np.random.default_rng(0)
    n = 200_000
    opening = rng.integers(0, 4, n)
    pawns = np.where(rng.random(n) < 0.7, opening, rng.integers(0, 4, n))
    motif = (rng.random((n, 2)) < 0.3).astype(np.float32)
    points = 4.0 * (pawns == 1) + 4.0 * motif[:, 0] + rng.normal(0, 20, n)
    player = rng.integers(0, 5000, n).astype(np.uint64) * 2
    table = pl.DataFrame(
        {"player": player, "half": player // 2 % 2, "black": rng.random(n) < 0.5, "points": points}
    )
    found = motifs.proxy(table, {"opening": opening, "pawns": pawns}, motif)
    by = {(x["what"], x["kind"]): x for x in found.to_dicts()}
    assert by["opening", "alone"]["explained"] > 0.002  # as a proxy
    assert abs(by["opening", "adds to the others"]["explained"]) < 0.0001
    assert by["pawns", "adds to the others"]["explained"] > 0.003
    assert by["motifs", "adds to the others"]["explained"] == pytest.approx(0.0083, abs=0.002)
    gap = by["the difference", ""]
    assert gap["explained"] > 2 * gap["error"]
