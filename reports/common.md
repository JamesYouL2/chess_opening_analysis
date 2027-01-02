# Do the repertoires rely too much on rare moves?

**No, but 27 of their rare moves can go.** Overall the rarer moves keep their gains in new games, also for players who are new
to the lines. But in 27 places in the four main repertoires a more common move is as good or a safer bet, and using all of
these costs under 0.1 points per 100 games.

**Players rated 2200 and up should lean further towards common moves.** Their extra gains from rare ones
[could not be confirmed](strong.md).

"Common" here means played by many people in that position, and "main" is 1.e4 and 1.d4 for White, and 1...e5 and 1...c5 for Black.

The [page](https://jamesyoul2.github.io/chess_opening_analysis/) now has these common moves: see [below](#what-changed-on-the-page).

## Do moves with fewer games keep their gains?

Mostly yes. Each move of the sound repertoires was compared with the best sound one that is played at least twice as often. "Promised"
is the gain in the games that it was chosen from. The others are from other players.

| Games of the move | Moves | Promised | 2025, other players | 2026 |
|---|---:|---:|---:|---:|
| Under 10,000 | 122 | +1.8 | +2.1 ± 0.1 | +1.9 ± 0.2 |
| 10,000 to 99,999 | 131 | +1.7 | +1.6 ± 0.0 | +1.6 ± 0.1 |
| 100,000 to 999,999 | 80 | +1.6 | +1.5 ± 0.0 | +1.5 ± 0.1 |
| 1 million and more | 15 | +1.6 | +1.3 ± 0.0 | +1.4 ± 0.1 |

| Played there by | Moves | Promised | 2025, other players | 2026 |
|---|---:|---:|---:|---:|
| Under 2% | 48 | +1.9 | +1.9 ± 0.1 | +1.5 ± 0.3 |
| 2% to 5% | 61 | +1.4 | +1.5 ± 0.1 | +1.6 ± 0.2 |
| 5% to 10% | 102 | +1.6 | +1.6 ± 0.1 | +1.6 ± 0.2 |
| 10% to 20% | 109 | +1.9 | +1.9 ± 0.1 | +1.8 ± 0.2 |
| 20% and more | 28 | +1.9 | +1.9 ± 0.1 | +2.0 ± 0.3 |

That is the average. **Single moves with few games are still uncertain:** of the 122 with under 10,000, the rule below prefers the
common move in 46%, and of the 15 with a million or more in 27%.

## What if you only play common moves?

The sound repertoires, chosen again from moves that enough people play. Average score of all starts in 2026:

| Only moves played by | White | Change | Black | Change |
|---|---:|---:|---:|---:|
| Anyone (published) | +4.5 | | +3.8 | |
| 1% and more | +4.6 | 0.0 | +3.7 | -0.1 ± 0.1 |
| 2% and more | +4.5 | 0.0 | +3.6 | -0.3 ± 0.1 |
| 5% and more | +4.4 | -0.2 ± 0.0 | +3.4 | -0.4 ± 0.1 |
| 10% and more | +3.8 | -0.8 ± 0.1 | +3.0 | -0.8 ± 0.1 |
| 20% and more | +2.1 | -2.4 ± 0.1 | +2.0 | -1.9 ± 0.1 |
| 30% and more | +1.2 | -3.3 ± 0.1 | +1.5 | -2.3 ± 0.1 |
| The most played sound move | +1.2 | -3.4 ± 0.1 | +1.2 | -2.6 ± 0.1 |

- **You can skip moves that under 5% play at little cost,** if you would rather not learn oddities.
- **But always playing the usual move gives up most of the gain.** It comes largely from moves that 5% to 30% play.

## Where to lean towards the common move

The rule was set before any result: take the more common move if the rarer one gains under half a point over it, or under two standard
errors, in 2025 and 2026 together, or if players new to the line lose by it. In the main repertoires that is 27 of the 84 moves that
have a more common sound alternative. The most frequent and the clearest:

| After | Published | Played | Lean to | Played | Gain of the published move |
|---|---|---:|---|---:|---:|
| **White** | | | | | |
| 1.e4 c5 2.Nf3 d6 3.d4 cxd4 | 4.Qxd4 | 7% | **4.Nxd4** | 88% | +0.5 ± 0.3 |
| 1.e4 e5 2.Nc3 Bc5 | 3.Qh5 | 0.5% | **3.f4** | 11% | -1.0 ± 0.7 |
| 1.e4 b6 | 2.Be2 | 0.8% | **2.Nf3** | 28% | +0.5 ± 0.4 |
| 1.d4 d5 2.c4 e6 3.Nc3 Nf6 | 4.a3 | 2% | **4.Bf4** | 6% | 0.0 ± 0.3 |
| 1.d4 f5 | 2.h3 | 1% | **2.e4** | 5% | -1.0 ± 0.5 |
| 1.d4 d5 2.c4 Bf5 | 3.Qb3 | 2% | **3.Nc3** | 59% | +0.2 ± 0.5 |
| 1.d4 d5 2.c4 dxc4 3.e3 e6 | 4.Nc3 | 5% | **4.Bxc4** | 88% | +0.3 ± 0.1 |
| **Black** | | | | | |
| 1.d4 c5 2.e4 | 2...e6 | 7% | **2...cxd4** | 81% | -0.1 ± 0.2 |
| 1.d4 c5 2.Nc3 | 2...d5 | 1% | **2...cxd4** | 78% | +0.3 ± 0.3 |
| 1.d4 c5 2.e3 cxd4 3.exd4 d5 4.Nf3 | 4...Bf5 | 9% | **4...Bg4** | 22% | +0.4 ± 0.2 |
| 1.e4 e5 2.Qh5 | 2...Nf6 | 16% | **2...Nc6** | 48% | -0.4 ± 0.6 |
| 1.e4 e5 2.d3 Nc6 3.Nf3 | 3...f5 | 2% | **3...Nf6** | 39% | -0.3 ± 0.3 |

2...e6 against 2.e4 is also 0.7 pawns worse by Stockfish, and players new to the line lose 0.5 ± 0.2 by it.

All of the changes together cost 0.07 points for 1.e4, 0.03 for 1.d4 and 0.02 for 1...c5, and gain 0.01 for 1...e5. Two more, if you
play other openings: after 1.d4 d5 2.c4, 2...dxc4 is better than the Albin (2...e5) by 0.6, and after 1.Nf3 d6, 2.d4 is better than 2.e4
by 0.8.

## What changed on the page

The sound repertoires now follow this rule in every position they can reach, including the follow-ups to the new moves. All other
moves are as before. What that does to their scores:

| Repertoire | Moves changed | Before | Now | Change in 2025 | Change in 2026 |
|---|---:|---:|---:|---:|---:|
| 1.e4 | 10 | +4.9 | +4.9 | 0.0 ± 0.0 | 0.0 ± 0.1 |
| 1.d4 | 7 | +5.6 | +5.5 | -0.1 ± 0.0 | +0.1 ± 0.1 |
| 1...e5 | 3 | +5.9 | +5.9 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| 1...c5 against 1.d4 | 7 | +4.8 | +4.8 | 0.0 ± 0.0 | 0.0 ± 0.0 |

- **The other openings lose at most 0.35 points in 2025.** That is 1...e6 against 1.e4, and players new to it lose nothing. In 2026
  the largest loss is 0.5 ± 0.3, for 1...d6.
- **The version for masters as well gains among masters:** 1.d4 goes from +0.5 to +1.1 and 1.e4 from +0.4 to +0.9. It costs blitz
  players 0.1 to 0.2.

**With gambits allowed, the rule depends on how rare a move is.** The full rule costs up to 0.7 points there, and some repertoires would
score less than their sound versions. So it only applies to moves that under 5% of the players there choose. A more common move stays if
it is ahead at all. This was decided after seeing what the full rule does. It costs at most 0.14 points in 2025:

| After | Before | Played | Now |
|---|---|---:|---|
| 1.e4 e5 2.Nf3 | 2...d5 (Elephant Gambit) | 2% | 2...Nc6 |
| 1.d4 d5 | 2.e4 (Blackmar-Diemer Gambit) | 3% | 2.c4 |
| 1.e4 c5 | 2.c3 | 6% | 2.Nf3 |
| 1.d4 c5 2.d5 Nf6 3.c4 b5 4.cxb5 | 4...e6 | 2% | 4...a6 |
| 1.d4 f5 | 2.h3 | 1% | 2.e4 (Staunton Gambit) |

## Where the rare move is worth it

| After | Move | Played | Best common move | Gain |
|---|---|---:|---|---:|
| 1.d4 | 1...c5 | 4% | 1...d5 | +1.1 ± 0.1 |
| 1.e4 e5 | 2.Nc3 | 7% | 2.Nf3 | +1.3 ± 0.1 |
| 1.d4 Nf6 | 2.Nc3 | 9% | 2.Nf3 | +2.2 ± 0.1 |
| 1.e4 e5 2.Nf3 Nc6 3.Bb5 | 3...f5 (Schliemann) | 3% | 3...Nge7 | +3.5 ± 0.2 |
| 1.e4 e5 2.Nf3 Nc6 3.d4 exd4 4.Nxd4 | 4...Qh4 | 2% | 4...Qf6 | +3.2 ± 0.2 |
| 1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.Nc3 | 4...Nxe4 | 15% | 4...Bc5 | +5.4 ± 0.1 |
| 1.e4 c6 2.d4 d5 3.e5 Bf5 | 4.h4 | 11% | 4.Nf3 | +6.7 ± 0.3 |

At 2200 and up [1...d5 is better](strong.md) than 1...c5.

## How far to trust this

- **The people who play a rare move may know it well.** Players "new to the line" had played its first three moves of each side at most
  ten times. That says little about moves after that, where the rarest ones are.
- **Some moves to keep are based on few games,** such as 6.Qh5 after 1.e4 e6 2.d4 d5 3.Nc3 Nf6 4.e5 Nfd7 (2,484 games). It held up in
  2026, but with an error of 4 points.
- **Many of the 27 are ties.** The common move is preferred there because it is easier to learn and better tested, not because it scores more.
- **With 348 comparisons,** a few will be wrong by chance.

## Data

378 million games from January to September 2025, and 37 million from four months of 2026. The moves after both options are the best ones
found by the other half of the players. Ranges are one standard error.

The page's tables are in `page/`, from [swap.py](../scripts/swap.py) and [its workflow](../.github/workflows/swap.yml). There,
`judged.csv` has every changed move and `changes.csv` what the changes do to each repertoire.

In `common/`: `moves.csv` has every comparison with its verdict, `limits.csv` the repertoires of common moves, `sizes.csv` the gains by
number of games, and `costs.csv` what the changes cost. They come from [common.py](../scripts/common.py), run by
[the workflow](../.github/workflows/common.yml) in about 10 minutes.
