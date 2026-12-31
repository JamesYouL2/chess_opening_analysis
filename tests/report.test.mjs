import assert from "node:assert/strict";
import { test } from "node:test";
import { buildReport, judge, laterMoves, numbered, parseGame, written } from "../docs/report.js";

const settings = {
  ratingGames: 3, minGames: 10, ownGames: 30, specialistFrom: 30, punishable: 60, margin: 0, topRating: 2200,
};
const curve = Array.from({ length: 1201 }, (_, i) => i / 1200);
const expected = { white: { "180+0": curve, other: curve.map(() => 0.5) }, black: { other: curve } };
const both = (edge) => ({ new: { edge, listed: true }, specialist: { edge, listed: true } });
const first = {
  node: "white_move_1",
  prefix: [],
  usual: "e4",
  moves: {
    e4: both([0, 0, 0]),
    c4: { new: { edge: [1.2, 1, 1.4], listed: true }, specialist: { edge: [1.5, 1.4, 1.6], listed: true } },
    d4: { new: { edge: [1.1, 0.9, 1.3], listed: true }, specialist: { edge: [1.3, 1.2, 1.4], listed: true } },
    b4: { new: { edge: [2, -1, 5], listed: false }, specialist: { edge: [3, 2.5, 3.5], listed: true } },
    f4: both([-1, -1.5, -0.5]),
  },
};
const reply = {
  node: "black_vs_e4", prefix: ["e4"], usual: "e5",
  moves: { e5: both([0, 0, 0]), c6: both([2, 1.8, 2.2]) },
};
const line = (prefix, move, edge) => ({ prefix, move, usual: "Bc4", edge: [edge, 1, 3] });
const lines = [
  line(["e4", "e5", "Nf3", "Nc6"], "d4", 2),
  line(["e4", "c6", "d4", "d5"], "Nc3", 3),
  line(["e4", "e5", "Nf3"], "Nc6", 1),
];
const data = { settings, expected, positions: [first, reply], lines };

const played = (n, plies, color = "white", over = 0) =>
  Array.from({ length: n }, (_, i) => ({ color, rating: 1500 + i, time: i, over, plies }));
const verdicts = (moves) => Object.fromEntries(moves.map((m) => [m.name, m.verdict]));

const game = (change = {}) => ({
  variant: "standard", speed: "blitz", rated: true, createdAt: 5, winner: "white",
  clock: { initial: 180, increment: 0 }, moves: "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7",
  players: {
    white: { user: { id: "someone", name: "SomeOne" }, rating: 1600 },
    black: { user: { id: "other" }, rating: 1300 },
  },
  ...change,
});

test("a game is read from the player's side", () => {
  const white = parseGame(game(), "SomeOne", expected);
  assert.deepEqual(white.plies, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O".split(" "));
  assert.equal(white.color, "white");
  assert.equal(white.over, 1 - 900 / 1200);
  const black = parseGame(game(), "other", expected);
  assert.equal(black.color, "black");
  assert.equal(black.over, 0 - 300 / 1200);
  assert.equal(parseGame(game({ winner: undefined }), "other", expected).over, 0.5 - 300 / 1200);
  // Another time control.
  assert.equal(parseGame(game({ clock: { initial: 420, increment: 0 } }), "someone", expected).over, 0.5);
});

test("games that the lists do not cover are left out", () => {
  const bot = game();
  bot.players.black.user.title = "BOT";
  const others = [
    game({ variant: "chess960" }), game({ speed: "rapid" }), game({ rated: false }),
    game({ moves: "e4 e5" }), game({ moves: undefined }), bot,
  ];
  for (const one of others) assert.equal(parseGame(one, "someone", expected), null);
});

test("moves are judged as new, until the player knows them", () => {
  const start = judge(first, [], settings).moves;
  assert.deepEqual(verdicts(start), { e4: null, c4: "good", d4: "good", b4: "later", f4: "avoid" });
  // Only specialists get the rare move, once they are ones themselves.
  const expert = judge(first, played(30, ["b4"]), settings).moves;
  assert.deepEqual(verdicts(expert), { e4: null, c4: null, d4: null, b4: "good", f4: "avoid" });
  assert.equal(judge(first, played(29, ["b4"]), settings).moves.find((m) => m.name === "b4").verdict, "later");
});

test("a move with little data does not make bad moves look good", () => {
  const moves = { e4: both([0, 0, 0]), a3: both([0.1, -1, 1.2]), h3: both([-0.8, -1.2, -0.4]) };
  const { best, moves: judged } = judge({ ...first, moves }, [], settings);
  assert.equal(best.name, "e4");
  assert.deepEqual(verdicts(judged), { e4: "good", a3: "good", h3: "avoid" });
});

test("differences within the margin count as none", () => {
  const moves = { e4: both([0, 0, 0]), c4: both([1.5, 1.4, 1.6]), d4: both([1, 0.9, 1.1]), h3: both([-0.5, -0.6, -0.4]) };
  const judged = (margin) => verdicts(judge({ ...first, moves }, [], { ...settings, margin }).moves);
  assert.deepEqual(judged(0), { e4: null, c4: "good", d4: null, h3: "avoid" });
  assert.deepEqual(judged(0.5), { e4: null, c4: "good", d4: "good", h3: null });
});

test("the report adds up what the main moves could gain", () => {
  const games = [...played(60, ["e4", "c5"]), ...played(20, ["f4", "d5"]), ...played(20, ["e4", "e5"], "black")];
  const report = buildReport(games, data);
  const [white, black] = report.positions;
  assert.equal(white.main.name, "e4");
  assert.equal(white.gain, 1.2);
  assert.equal(black.gain, 2);
  assert.ok(Math.abs(report.total - (1.2 * 60 + 2 * 20) / 100) < 1e-9);
  assert.equal(report.rating, 1501);
  assert.equal(report.missing.length, 0);
});

test("little data is said to be so", () => {
  const report = buildReport([...played(40, ["a4", "e5"]), ...played(9, ["e4", "e5"], "black")], data);
  assert.equal(report.positions[0].gain, null);
  assert.deepEqual(report.missing.map((p) => p.node), ["black_vs_e4"]);
  const few = judge(first, played(29, ["e4"]), settings).moves.find((m) => m.name === "e4");
  assert.equal(few.own, null);
});

test("later moves show positions where the player mostly plays something else", () => {
  const italian = ["e4", "e5", "Nf3", "Nc6", "Bc4"];
  const games = [
    ...played(12, italian),
    ...played(3, ["e4", "e5", "Nf3", "Nc6", "d4"]),
    ...played(20, ["e4", "c6", "d4", "d5", "Nc3"]), // already plays it
    ...played(9, ["e4", "e5", "Nf3", "d6"], "black"), // too few
  ];
  const found = laterMoves(games, data);
  assert.deepEqual(found.map((f) => [f.line.move, f.games, f.main]), [["d4", 15, "Bc4"]]);
  assert.equal(written(italian), "1.e4 e5 2.Nf3 Nc6 3.Bc4");
});

test("moves get their number", () => {
  assert.equal(numbered(first, "e4"), "1.e4");
  assert.equal(numbered(reply, "e5"), "1...e5");
  assert.equal(numbered(reply, "Nf3", 1), "2.Nf3");
});
