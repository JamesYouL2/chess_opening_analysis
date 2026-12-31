import masters
import numpy as np
import polars as pl


def table(rng: np.random.Generator, n: int) -> pl.DataFrame:
    """The stronger players choose 1.d4, which is no better than 1.e4."""
    d4 = rng.random(n) < 0.5
    white = 2300 + 200 * d4 + rng.integers(-50, 50, n)
    black = np.full(n, 2400)
    expected = 1 / (1 + 10 ** ((black - white) / 400))
    won = (rng.random(n) < expected).astype(float)
    game = [f"g{i:06}" for i in range(n)]
    line = [["d4" if x else "e4", "d5"] for x in d4]
    sides = []
    for color, own, other, score in (
        ("white", white, black, won),
        ("black", black, white, 1 - won),
    ):
        player = [f"{color}{i % 500}" for i in range(n)]
        sides.append(
            pl.DataFrame(
                {"game_id": game, "player": player, "color": color, "player_elo": own,
                 "opp_elo": other, "score": score, "plies": line}
            )
        )  # fmt: skip
    return pl.concat(sides)


def test_a_move_gets_no_credit_for_who_plays_it(tmp_path) -> None:
    table(np.random.default_rng(1), 20_000).write_parquet(tmp_path / "games.parquet")
    games = masters.games(tmp_path / "games.parquet")
    raw = games.group_by(pl.col("plies").list.first()).agg(pl.col("raw").mean()).sort("plies")
    assert raw["raw"][0] - raw["raw"][1] > 20
    found = masters.results(masters.moves(games, 1))
    first = {x["move"]: x for x in found.filter(ply=0).iter_rows(named=True)}
    assert abs(first["d4"]["points"] - first["e4"]["points"]) < 4 * first["d4"]["error"]
    assert first["d4"]["n"] + first["e4"]["n"] == 20_000
    replies = found.filter(ply=1)
    assert replies["n"].sum() == 20_000
    # Black's points are White's, turned around.
    assert abs((replies["n"] * replies["points"]).sum()) < 1


def test_moves_are_compared_with_the_others_in_their_position() -> None:
    rng = np.random.default_rng(2)
    rows, pawns = [], []
    for i in range(300):
        for j in range(3):  # the engine is right, except about one move
            loss, extra = 0.1 * j, 10 * (i == j == 0)
            halves = [2000 * (extra - 10 * loss) + rng.normal(0, 35 * 2000**0.5) for _ in range(2)]
            rows.append((f"p{i}", f"m{j}", f"p{i}m{j}", 0, 4000, *halves, 2000, 2000))
            pawns.append((f"p{i}m{j}", 0.2 - loss))
    columns = ["before", "move", "after", "ply", "n", "points0", "points1", "n0", "n1"]
    found = pl.DataFrame(rows, schema=columns, orient="row").with_columns(
        points=(pl.col("points0") + pl.col("points1")) / 4000, error=35 / 4000**0.5
    )
    table = masters.compare(found, pl.DataFrame(pawns, schema=["epd", "pawns"], orient="row"))
    odd = table.sort("chance").row(0, named=True)
    assert (odd["before"], odd["move"]) == ("p0", "m0")
    assert odd["edge0"] > 5
    assert odd["edge1"] > 5
    loss = masters.by_loss(table)
    assert loss["up_to"].to_list() == [0.1, 0.2]
    assert np.allclose(loss["points"], [-1, -2], atol=0.3)
