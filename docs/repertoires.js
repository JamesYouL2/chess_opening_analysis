// The tabs with whole repertoires to move 5, from repertoires.json.

import { count, el, head, row, signed } from "./html.js";
import { numbered, written } from "./report.js";

const COMMON = 0.03; // share of games from which a line is always shown
const MATE = 100; // pawns that stand for a forced mate
const PUNISHABLE = -1.5; // pawns from which a move only works if the opponent misses the reply
const UNCLEAR = "Another move may really be better: neither half of the players gave this one";
const KINDS = { sound: "Sound moves only", any: "Gambits allowed" };
const PLAYERS = { blitz: "Blitz players", both: "Masters as well" };
const LEVELS = ["Below 1400", "1400–1799", "1800–2199", "2200 and up"];
const split = (line) => line.split(" ").filter(Boolean);
const range = ([value, error]) => `${signed(value)} ± ${error.toFixed(1)}`;
const pawns = (score) => (Math.abs(score) >= MATE ? "Mate" : signed(score));
const number = (...children) => el("td", { class: "number" }, ...children);
const value = (start, { kind, players }) => start[kind]?.[players].score[0] ?? -99;

/** The own move that a repertoire starts with: "1.d4", or "1...c5". */
const name = (start) => numbered({ prefix: start.start.slice(0, -1) }, start.start.at(-1));

function startsTable(group, state, redraw) {
  const body = el("tbody");
  const { kind, players } = state;
  for (const start of [...group.starts].sort((a, b) => value(b, state) - value(a, state))) {
    const chosen = start === state.start;
    const button = el("button", { type: "button", class: "pick", "aria-pressed": chosen }, name(start));
    button.addEventListener("click", () => redraw({ start, focus: true }));
    const line = row([
      el("th", { scope: "row" }, button),
      number(signed(start.usual)),
      number(start.sound ? range(start.sound[players].score) : "–"),
      number(range(start.any[players].score)),
      number(start[kind] ? signed(start[kind][players].pawns) : "–"),
      number(start[kind] ? range(start[kind][players].masters) : "–"),
    ]);
    if (chosen) line.className = "chosen";
    body.append(line);
  }
  return el("div", { class: "scroll" }, el("table", {},
    head("Start with", "Usual play", "Sound repertoire", "Gambits allowed", "Stockfish", "Among masters"),
    body));
}

function levelsTable(levels) {
  const body = el("tbody");
  body.append(row([el("th", { scope: "row" }, "Score"), ...levels.map((level) => number(range(level)))]));
  return el("div", { class: "scroll" }, el("table", {}, head("Your rating", ...LEVELS), body));
}

/** What masters score after a move, and the move that they clearly do better with, if any. */
function masters(found, position) {
  if (!found) return number("–");
  const { score, better, betterScore } = found;
  return number(range(score), ...(better
    ? [el("div", { class: "note" }, `${numbered(position, better)}: ${signed(betterScore)}`)] : []));
}

function linesTable(lines, start) {
  const body = el("tbody");
  const shown = new Set([start.start.join(" ")]); // lines whose next moves may be listed below them
  for (const line of lines) {
    const prefix = split(line.after);
    const position = { prefix };
    const depth = Math.max(0, Math.floor((prefix.length - start.start.length - 1) / 2));
    const whole = written(prefix);
    // Below the line that it continues, the opponent's move is enough.
    const text = shown.has(prefix.slice(0, -1).join(" "))
      ? numbered({ prefix: prefix.slice(0, -1) }, prefix.at(-1)) : whole;
    const after = el("th", { scope: "row", class: "line", style: `--depth: ${depth}`, title: whole }, text);
    shown.add([...prefix, line.move ?? ""].join(" ").trim());
    const share = number(`${Math.max(1, Math.round(100 * line.share))}%`);
    const joins = line.joins ? `Same position as ${written(split(line.joins))}.` : "";
    if (!line.move) {
      body.append(row([after, el("td", { colspan: 2, class: "note" }, joins), share, "", number(pawns(line.pawns)), ""]));
      continue;
    }
    const also = line.also.flatMap(([move, score], i) => [i ? ", " : "",
      el("span", { title: `Stockfish: ${pawns(score)}` }, numbered(position, move))]);
    body.append(row([
      after,
      el("td", {}, el("b", {}, numbered(position, line.move)),
        ...(line.instead ? [el("div", { class: "note" }, `Blitz alone: ${numbered(position, line.instead)}`)] : []),
        ...(line.pawns <= PUNISHABLE ? [" ", el("span", { class: "tag avoid" }, "Punishable")] : []),
        ...(line.unsure ? [" ", el("span", { class: "tag later", title: UNCLEAR }, "Unclear")] : []),
        ...(joins ? [el("div", { class: "note" }, joins)] : [])),
      el("td", {}, ...also),
      share,
      number(range(line.score)),
      number(pawns(line.pawns)),
      masters(line.masters, position),
    ]));
  }
  return el("div", { class: "scroll" }, el("table", {},
    head("If they play", "Play", "About as good", "How often", "Average score", "Stockfish", "Among masters"), body));
}

/** A set of radio buttons for `name`, one of the settings in `state`. */
function selector(name, title, options, state, redraw) {
  const choice = el("fieldset", { class: "choice" }, el("legend", {}, title));
  for (const [option, label] of Object.entries(options)) {
    const input = el("input", { type: "radio", name, value: option });
    input.checked = option === state[name];
    input.addEventListener("change", () => redraw({ [name]: option }));
    choice.append(el("label", {}, input, label));
  }
  return choice;
}

function repertoirePanel(group, state, redraw) {
  const { start, kind, players } = state;
  const choices = el("div", { class: "choices" },
    selector("kind", "Which moves may it use?", KINDS, state, redraw),
    selector("players", "Who should it work for?", PLAYERS, state, redraw));
  if (players === "both") {
    choices.append(el("p", {}, "It takes the move that masters do better with if they gain more by it than blitz " +
      "players lose. The scores are still for blitz, and the last column is for masters."));
  }
  const parts = [choices, startsTable(group, state, redraw), el("h3", { tabindex: -1 }, `The moves after ${written(start.start)}`)];
  const found = start[kind]?.[players];
  if (!found) {
    parts.push(el("p", {}, `${name(start)} already leaves you more than half a pawn worse than the ` +
      "starting position, by Stockfish, so it has no sound repertoire. Allow gambits to see its moves."));
    return parts;
  }
  if (found.levels) parts.splice(2, 0, el("h3", {}, `${name(start)} by rating`), levelsTable(found.levels));
  const common = found.lines.filter((line) => line.share >= COMMON);
  const rare = found.lines.length - common.length;
  parts.push(linesTable(state.all ? found.lines : common, start));
  if (rare) {
    const more = el("button", { type: "button" }, state.all ? "Hide the rarer lines" : `Show ${rare} rarer lines`);
    more.addEventListener("click", () => redraw({ all: !state.all }));
    parts.push(el("p", {}, more));
  }
  return parts;
}

function gambitsTable(gambits, title) {
  const body = el("tbody");
  for (const gambit of gambits) {
    body.append(row([
      el("th", { scope: "row" }, gambit.name),
      el("td", { class: "moves" }, written(split(gambit.line))),
      number(range(gambit.score)),
      number(signed(gambit.before)),
      number(range(gambit.fresh)),
      number(range(gambit.levels[0])),
      number(range(gambit.levels[3])),
      number(signed(gambit.pawns)),
      number(count(gambit.games)),
    ]));
  }
  return el("div", { class: "scroll" }, el("table", {},
    head(title, "Moves", "Score", "All moves there", "New to it", LEVELS[0], LEVELS[3], "Stockfish", "Games"), body));
}

function gambitsPanel(gambits) {
  return [
    el("p", {}, "A gambit here gives up more than half a pawn from the starting position, by Stockfish: " +
      "below about −0.2 for White or −0.8 for Black, as White starts at +0.3."),
    el("p", {}, "The scores are for the side that offers it, whatever follows. ",
      el("b", {}, "All moves there"), " is the average in the position where it is offered. " +
      "The move does better than usual if its score is clearly higher than that."),
    ...[false, true].flatMap((sound) => [
      ...(sound ? [el("p", {}, "The openings below are called gambits, but are sound by the same rule.")] : []),
      ...["White", "Black"].flatMap((side) => [
        el("h3", {}, sound ? `Sound openings for ${side}` : `Gambits for ${side}`),
        gambitsTable(gambits.filter((x) => x.sound === sound && x.color === side.toLowerCase()),
          sound ? "Opening" : "Gambit"),
      ]),
    ]),
  ];
}

export function showRepertoires(data, root) {
  const tabs = [
    ...data.groups.map((group) => {
      const state = { kind: "sound", players: "blitz", start: null, all: false };
      return { id: group.id, title: group.title, draw: (redraw) => {
        state.start ??= [...group.starts].sort((a, b) => value(b, state) - value(a, state))[0];
        return repertoirePanel(group, state, (change) => {
          Object.assign(state, change);
          redraw(change);
        });
      } };
    }),
    { id: "gambits", title: "Gambits", draw: () => gambitsPanel(data.gambits) },
  ];
  const list = el("div", { role: "tablist", "aria-label": "Repertoires", class: "tabs" });
  const panel = el("div", { role: "tabpanel", id: "repertoire-panel", tabindex: 0 });
  const buttons = tabs.map((tab) => el("button", {
    type: "button", role: "tab", id: `tab-${tab.id}`, "aria-controls": panel.id,
  }, tab.title));

  function open(index, focus = false) {
    buttons.forEach((button, i) => {
      button.setAttribute("aria-selected", i === index);
      button.tabIndex = i === index ? 0 : -1;
    });
    if (focus) buttons[index].focus();
    panel.setAttribute("aria-labelledby", buttons[index].id);
    const draw = (change = {}) => {
      panel.replaceChildren(...tabs[index].draw(draw));
      // The control just used was replaced: keep the keyboard where it was.
      const option = change.kind ?? change.players;
      if (option) panel.querySelector(`input[value="${option}"]`).focus();
      if (change.start) panel.querySelector('.pick[aria-pressed="true"]').focus();
      if ("all" in change) panel.querySelector("p > button").focus();
    };
    draw();
  }
  buttons.forEach((button, i) => {
    button.addEventListener("click", () => {
      open(i);
      history.replaceState(null, "", `#${tabs[i].id}`);
    });
    button.addEventListener("keydown", (event) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (step) open((i + step + tabs.length) % tabs.length, true);
    });
  });
  list.append(...buttons);
  root.replaceChildren(list, panel);
  const asked = tabs.findIndex((tab) => `#${tab.id}` === location.hash);
  open(Math.max(0, asked));
  if (asked >= 0) root.closest("section").scrollIntoView();
}
