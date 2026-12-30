"""Style features of one game from its move list, without setting up a board.

The piece captured on a square is whatever last arrived there, so tracking arrivals is enough
to follow material and queens. This is about 20 times faster than a chess library, which
matters for 80 million games.
"""

VALUES = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 0}
START = {f"{file}{rank}": "P" for file in "abcdefgh" for rank in "27"} | {
    f"{file}{rank}": piece
    for file, piece in zip("abcdefgh", "RNBQKBNR", strict=True)
    for rank in "18"
}
FEATURES = (
    "queens_off",
    "castle_move",
    "castled_queenside",
    "pawn_moves",
    "pawns_far",
    "captures",
    "checks",
    "material_down",
    "length",
)


def game_features(moves: str, white: bool, horizon: int) -> tuple[float | None, ...]:
    """FEATURES for one side of a game that lasted at least `horizon` full moves.

    All but the length cover the first `horizon` moves:
    queens_off: 1 if both queens are gone.
    castle_move: the move on which the player castled, or horizon + 1.
    castled_queenside: 1 or 0, or None if the player did not castle.
    pawn_moves, captures, checks: how many the player made.
    pawns_far: pawn moves to the fifth rank or beyond, from the player's side.
    material_down: the most the player was behind, in pawns, at the end of two moves running.
        This includes blunders, which move lists cannot tell from sacrifices.
    length: full moves in the game.
    """
    tokens = moves.split(" ")
    pieces = START.copy()
    mine = 0 if white else 1
    far = "5678" if white else "4321"
    queens = 2
    castle_move, queenside = horizon + 1, None
    pawn_moves = pawns_far = captures = checks = 0
    balance, previous, down = 0, 0, 0
    before = ""
    for ply, token in enumerate(tokens[: 2 * horizon]):
        own = ply % 2 == mine
        last = token[-1]
        if last in "+#":
            token = token[:-1]
            checks += own
        if token[0] == "O":
            rank = "1" if ply % 2 == 0 else "8"
            long = len(token) == 5
            pieces[("c" if long else "g") + rank] = "K"
            pieces[("d" if long else "f") + rank] = "R"
            if own:
                castle_move, queenside = ply // 2 + 1, float(long)
        else:
            piece = token[0] if token[0] in "NBRQK" else "P"
            gain = 0
            placed = piece
            if token[-2] == "=":
                placed = token[-1]
                gain = VALUES[placed] - 1
                queens += placed == "Q"
                token = token[:-2]
            square = token[-2:]
            if "x" in token:
                # En passant: the pawn that just passed this square stands beyond it, and
                # whatever stood on the square itself has left.
                passed = square[0] + ("5" if ply % 2 == 0 else "4")
                en_passant = piece == "P" and square[1] in "36" and before == passed
                taken = "P" if en_passant else pieces[square]
                gain += VALUES[taken]
                queens -= taken == "Q"
                captures += own
            pieces[square] = placed
            if own and piece == "P":
                pawn_moves += 1
                pawns_far += square[1] in far
            balance += gain if own else -gain
        before = token
        if ply % 2 == 1:
            down = max(down, min(-balance, -previous))
            previous = balance
    return (
        float(queens == 0),
        float(castle_move),
        queenside,
        float(pawn_moves),
        float(pawns_far),
        float(captures),
        float(checks),
        float(down),
        float((len(tokens) + 1) // 2),
    )
