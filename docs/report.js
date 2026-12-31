// What a player plays at each position, and what does well there. No page code here, so that it
// can be tested alone: tests/report.test.mjs.

const MIN_PLIES = 10; // as in the data behind the lists
const MAX_DIFF = 600;

export const TITLES = {
  white_move_1: "White, first move",
  white_vs_e4_e5: "White after 1.e4 e5",
  white_vs_e4_c5: "White after 1.e4 c5",
  white_vs_d4_d5: "White after 1.d4 d5",
  white_vs_d4_Nf6: "White after 1.d4 Nf6",
  black_vs_e4: "Black against 1.e4",
  black_vs_d4: "Black against 1.d4",
};

/** A game as Lichess sends it, from the player's side. Null if the lists do not cover such games. */
export function parseGame(game, player, expected) {
  const moves = (game.moves ?? "").split(" ").filter(Boolean);
  const { white, black } = game.players;
  if (
    game.variant !== "standard" || game.speed !== "blitz" || !game.rated ||
    moves.length < MIN_PLIES || white.user?.title === "BOT" || black.user?.title === "BOT" ||
    white.rating === undefined || black.rating === undefined
  ) return null;
  const color = white.user?.id === player.toLowerCase() ? "white" : "black";
  const [own, other] = color === "white" ? [white, black] : [black, white];
  const curves = expected[color];
  const curve = curves[`${game.clock?.initial}+${game.clock?.increment}`] ?? curves.other;
  const diff = Math.max(-MAX_DIFF, Math.min(MAX_DIFF, own.rating - other.rating));
  const score = game.winner === undefined ? 0.5 : Number(game.winner === color);
  return {
    color,
    rating: own.rating,
    time: game.createdAt,
    over: score - curve[diff + MAX_DIFF],
    plies: moves.slice(0, 9),
  };
}

/** "2...Nf6": a move with its number, `later` half-moves after the position. */
export function numbered(position, move, later = 0) {
  const ply = position.prefix.length + later;
  return `${Math.floor(ply / 2) + 1}${ply % 2 ? "..." : "."}${move}`;
}

const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length;
const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  const half = sorted.length / 2;
  return (sorted[Math.floor(half)] + sorted[Math.ceil(half) - 1]) / 2;
};
const overlap = (a, b, margin) => a[1] <= b[2] + margin && b[1] <= a[2] + margin;

/**
 * Judge every move at a position, for a player with these games (none for the general lists).
 *
 * A move is judged by the results of specialists if the player has played it often, and by those
 * of players new to it otherwise. `verdict`: "avoid" if clearly worse than the usual move, "good"
 * for the best move now and all whose intervals overlap with it, "later" if specialists do clearly
 * better than that. The best is the one with the highest lower bound, so that a move with little
 * data cannot tie with everything. Differences below `settings.margin` count as none, as the
 * ranges cover chance but not hidden biases.
 */
export function judge(position, games, settings) {
  const { margin } = settings;
  const own = new Map();
  for (const game of games) {
    const move = game.plies[position.prefix.length];
    own.set(move, [...(own.get(move) ?? []), 100 * game.over]);
  }
  const moves = [...new Set([...own.keys(), ...Object.keys(position.moves)])].map((name) => {
    const played = own.get(name) ?? [];
    const facts = position.moves[name] ?? {};
    const known = played.length >= settings.specialistFrom;
    const now = facts[known ? "specialist" : "new"];
    const move = {
      name,
      games: played.length,
      known,
      edge: now?.edge ?? null,
      listed: now?.listed ?? false,
      expert: facts.specialist?.listed ? facts.specialist.edge : null,
      cost: facts.cost ?? 0,
      reply: facts.replies?.[0] ?? null,
      usual: name === position.usual,
      own: null,
      verdict: null,
    };
    if (played.length >= settings.ownGames) {
      const average = mean(played);
      const variance = mean(played.map((v) => (v - average) ** 2));
      move.own = [average, 1.96 * Math.sqrt(variance / played.length)];
    }
    return move;
  });
  const best = moves.filter((m) => m.listed).sort((a, b) => b.edge[1] - a.edge[1])[0];
  for (const move of moves) {
    const worse = move.edge && move.edge[2] < -margin;
    if (move.listed && !worse && overlap(move.edge, best.edge, margin)) move.verdict = "good";
    else if (!move.known && move.expert && move.expert[1] > best.edge[2] + margin) {
      move.verdict = "later";
    } else if (worse) move.verdict = "avoid";
  }
  return { moves, best };
}

/** "1.e4 e5 2.Nf3": the moves of a position. */
export function written(prefix) {
  return prefix.map((move, i) => (i % 2 ? move : `${i / 2 + 1}.${move}`)).join(" ");
}

/** Positions at moves 2 to 5 that the player reaches, and mostly does not play the best move. */
export function laterMoves(games, data) {
  const found = [];
  for (const line of data.lines) {
    const { prefix } = line;
    const color = prefix.length % 2 ? "black" : "white";
    const counts = new Map();
    let total = 0;
    for (const { color: own, plies } of games) {
      if (own !== color || !prefix.every((move, i) => plies[i] === move)) continue;
      const move = plies[prefix.length];
      counts.set(move, (counts.get(move) ?? 0) + 1);
      total += 1;
    }
    if (total < data.settings.minGames) continue;
    const [main] = [...counts].sort((a, b) => b[1] - a[1])[0];
    if (main !== line.move) found.push({ line, games: total, main });
  }
  return found.sort((a, b) => b.games * b.line.edge[0] - a.games * a.line.edge[0]);
}

/** The whole report. `games` come from parseGame, newest first. */
export function buildReport(games, data) {
  const { settings } = data;
  const positions = [];
  const missing = [];
  for (const position of data.positions) {
    const { prefix } = position;
    const color = prefix.length % 2 ? "black" : "white";
    const here = games.filter(
      (g) => g.color === color && prefix.every((move, i) => g.plies[i] === move),
    );
    if (here.length < settings.minGames) {
      missing.push(position);
      continue;
    }
    const { moves, best } = judge(position, here, settings);
    const main = moves.reduce((a, b) => (b.games > a.games ? b : a));
    let gain = null;
    if (main.verdict === "good") gain = 0;
    else if (main.edge) gain = best.edge[0] - main.edge[0];
    positions.push({ position, games: here.length, moves, main, gain });
  }
  // Points per 100 of all games, from replacing the main moves. White either changes the first
  // move or the later ones, whichever gains more.
  const gained = (test) =>
    positions
      .filter((p) => test(p.position.node))
      .reduce((sum, p) => sum + ((p.gain ?? 0) * p.main.games) / games.length, 0);
  const total =
    Math.max(gained((n) => n === "white_move_1"), gained((n) => n.startsWith("white_vs"))) +
    gained((n) => n.startsWith("black"));
  const times = games.map((g) => g.time);
  const average = {};
  for (const color of ["white", "black"]) {
    const over = games.filter((g) => g.color === color).map((g) => 100 * g.over);
    average[color] = over.length ? mean(over) : 0;
  }
  return {
    games: games.length,
    rating: Math.round(median(games.slice(0, settings.ratingGames).map((g) => g.rating))),
    first: Math.min(...times),
    last: Math.max(...times),
    average, // points per 100 games over what the ratings predict, by color
    positions,
    missing,
    total,
    later: laterMoves(games, data),
  };
}
