# Phase 6: a report for one player

The report is a web page:
[jamesyoul2.github.io/chess_opening_analysis](https://jamesyoul2.github.io/chess_opening_analysis/).
Enter a Lichess username, and it compares that player's recent blitz games with the best moves at
the seven positions.

## What it shows

- **By position:** what the player mostly plays, which moves are good now, and the possible gain.
- **By move:** how others do with it, with a 95% range, the player's own result, and the number of
  games. Moves with too little data are marked as such.
- **Good now, With practice, and Avoid** are kept apart, as is what Stockfish says a move gives up.
- **For everyone:** the two lists of best moves, without a username.

## Rules

- **One list for all ratings and styles.** Phases 3 and 5 found that these change the best choice
  too little to matter. From 2200 the page warns that the gains are smaller.
- **Experience decides which results count.** With 30 or more games with a move, among those
  downloaded, the player is compared with specialists in it. Otherwise with players new to it.
- **Numbers** combine July and August with May 2025. The range is wider where the two disagree.
- **Rare moves** are only recommended if May confirmed them: 1.b4, for specialists.
- **Ties:** moves whose ranges overlap with the best move's are shown as equal. The best is the one
  with the highest lower end, so that a move with little data does not tie with everything. That
  was changed after the first version called 2.e3 after 1.d4 d5 good, though it is clearly worse
  than 2.c4.
- **Possible gain** replaces only the player's most common move. For White it counts either a new
  first move or new second moves, whichever gains more.

## Checks

- The page gave the same answers as a separate Python version on 509 real games. That was before
  the change to ties, which has its own test.
- It was tried in a normal browser: a full report, stopping early, and an unknown name.

## Limits

- The gains are small: about 1 point per 100 games for the player it was tried on. They are not
  proof that changing openings would help.
- A player's own result is too uncertain to choose an opening by. With 200 games its range is about
  4 points either way, and most differences between moves are 1 to 3.
- Lichess sends about 25 games a second, so 2,000 games take 80 seconds. It refuses automated
  browsers.
