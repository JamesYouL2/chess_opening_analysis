import { TITLES, buildReport, judge, numbered, parseGame, written } from "./report.js";

const RATING_PER_POINT = 7; // rating points that go with one more point per 100 games
const $ = (id) => document.getElementById(id);

/** An element with children. Text goes in as text, so that names cannot add HTML. */
function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

const signed = (value) => {
  const text = Math.abs(value).toFixed(1);
  if (text === "0.0") return "0.0";
  return (value < 0 ? "−" : "+") + text;
};
const count = (n) => n.toLocaleString("en");
const day = (time) =>
  new Date(time).toLocaleDateString("en", { day: "numeric", month: "short", year: "numeric" });
const byEdge = (a, b) => (b.edge?.[0] ?? -99) - (a.edge?.[0] ?? -99);

function row(cells, tag = "td") {
  return el("tr", {}, ...cells.map((cell) => (cell instanceof Node ? cell : el(tag, {}, cell))));
}

function head(...names) {
  return el("thead", {}, el("tr", {}, ...names.map((name) =>
    name instanceof Node ? name : el("th", { scope: "col" }, name))));
}

function showLists(data) {
  const body = el("tbody");
  for (const position of data.positions) {
    const cells = [data.settings, { ...data.settings, specialistFrom: 0 }].map((settings) => {
      const good = judge(position, [], settings).moves.filter((m) => m.verdict === "good");
      return el("td", {}, ...good.sort(byEdge).map((move) =>
        el("div", {}, el("b", {}, numbered(position, move.name)), " ",
          move.usual ? "the usual move" : signed(move.edge[0]))));
    });
    body.append(el("tr", {}, el("th", { scope: "row" }, TITLES[position.node]), ...cells));
  }
  $("lists").replaceChildren(head("Position", "New to the move", "30 or more games with it"), body);
}

function given(line, settings) {
  if (line.cost < settings.punishable) return "";
  return `Gives up ${(line.cost / 100).toFixed(1)} pawns after ${numbered(line, line.reply, 1)}.`;
}

function range(edge, margin) {
  return `${signed(edge[0])} (${signed(edge[1] - margin)} to ${signed(edge[2] + margin)})`;
}

const GENERAL_LINES = 12;

function showLines(data) {
  const { settings } = data;
  const body = el("tbody");
  for (const line of data.lines.slice(0, GENERAL_LINES)) {
    body.append(row([
      el("th", { scope: "row" }, written(line.prefix)),
      el("td", {}, el("b", {}, numbered(line, line.move))),
      numbered(line, line.usual),
      el("td", { class: "number" }, range(line.edge, settings.margin)),
      el("td", { class: "note" }, given(line, settings)),
    ]));
  }
  $("lines").replaceChildren(head("After", "Try", "Instead of", "Gain", "Note"), body);
}

function laterSection(later, settings) {
  const body = el("tbody");
  for (const { line, games, main } of later) {
    body.append(row([
      el("th", { scope: "row" }, written(line.prefix)),
      el("td", { class: "number" }, count(games)),
      numbered(line, main),
      el("td", {}, el("b", {}, numbered(line, line.move))),
      el("td", { class: "number" }, `${range(line.edge, settings.margin)} over ${numbered(line, line.usual)}`),
      el("td", { class: "note" }, given(line, settings)),
    ]));
  }
  return [
    el("h2", {}, "Moves 2 to 5"),
    el("p", {}, "Positions you often reach where another move did better for players new to it. The " +
      "ones that would help you most come first."),
    el("div", { class: "scroll" }, el("table", {},
      head("After", "Your games", "You mostly play", "Try", "Others’ result", "Note"), body)),
  ];
}

const VERDICTS = { good: "Good now", later: "With practice", avoid: "Avoid" };

function explain(position, move, settings) {
  const notes = [];
  if (move.usual) notes.push("The usual move.");
  if (move.verdict === "later") {
    notes.push(`${signed(move.expert[0])} for players with 30 or more games in it.`);
  }
  if (move.cost >= settings.punishable) {
    const reply = move.reply ? ` after ${numbered(position, move.reply, 1)}` : "";
    notes.push(`Gives up ${(move.cost / 100).toFixed(1)} pawns${reply}.`);
  }
  return notes.join(" ");
}

function positionSection(p, average, settings) {
  const { position } = p;
  const mean = average[position.prefix.length % 2 ? "black" : "white"];
  const shown = p.moves
    .filter((m) => m.games || m.verdict === "good" || m.verdict === "later" ||
      (m.verdict === "avoid" && m.listed))
    .sort(byEdge);
  const body = el("tbody");
  for (const move of shown) {
    const tag = move.verdict ? el("span", { class: `tag ${move.verdict}` }, VERDICTS[move.verdict]) : "";
    body.append(row([
      el("th", { scope: "row" }, numbered(position, move.name)),
      el("td", {}, tag),
      el("td", { class: "number" }, move.games ? count(move.games) : "–"),
      el("td", { class: "number" }, move.edge
        ? move.usual ? "0" : range(move.edge, settings.margin)
        : "not enough data"),
      el("td", { class: "number" }, move.own
        ? `${signed(move.own[0] - mean)} ± ${move.own[1].toFixed(1)}`
        : move.games ? "too few games" : "–"),
      el("td", { class: "note" }, explain(position, move, settings)),
    ]));
  }
  return el("section", {},
    el("h3", {}, TITLES[position.node]),
    el("div", { class: "scroll" }, el("table", {},
      head("Move", "Verdict", "Your games", "Others’ result", "Your result", "Note"), body)));
}

function showReport(player, games, data) {
  const report = buildReport(games, data);
  const { settings } = data;
  const summary = el("tbody");
  for (const p of report.positions) {
    const good = p.moves.filter((m) => m.verdict === "good").sort(byEdge);
    const gain = p.gain === null ? "not enough data" : p.gain ? signed(p.gain) : "already good";
    summary.append(row([
      el("th", { scope: "row" }, TITLES[p.position.node]),
      el("td", { class: "number extra" }, count(p.games)),
      `${numbered(p.position, p.main.name)} (${Math.round((100 * p.main.games) / p.games)}%)`,
      good.map((m) => numbered(p.position, m.name)).join(", "),
      el("td", { class: "number" }, gain),
    ]));
  }
  const parts = [
    el("h2", {}, `Opening report for ${player}`),
    el("p", {}, `Blitz rating ${report.rating}. Based on ${count(report.games)} rated blitz games, ` +
      `${day(report.first)} to ${day(report.last)}.`),
  ];
  if (report.positions.length) {
    parts.push(
      el("p", { class: "total" }, el("b", {}, `${signed(report.total)} points per 100 games`),
        ` is what the best moves would add in all, or roughly ` +
        `${Math.round(RATING_PER_POINT * report.total)} rating points, if other players’ results ` +
        `held for you. This is a rough figure.`),
      el("div", { class: "scroll" }, el("table", {},
        head("Position", el("th", { scope: "col", class: "extra" }, "Games"), "You mostly play", "Good now", "Gain"), summary)),
    );
  }
  if (report.missing.length) {
    parts.push(el("p", { class: "note" }, `Fewer than ${settings.minGames} games, so no advice: ` +
      `${report.missing.map((p) => TITLES[p.node]).join("; ")}.`));
  }
  if (report.rating >= settings.topRating) {
    parts.push(el("p", { class: "note" }, `From ${settings.topRating} up, most of Black’s gains ` +
      "against 1.e4 are gone and the others are smaller, so expect less than this says."));
  }
  if (report.positions.length) {
    parts.push(
      el("h2", {}, "Position by position"),
      el("p", {}, "Moves you have played 30 or more times are judged by the results of players who " +
        "also know them well, and other moves by those of players new to them."),
      el("p", {}, el("b", {}, "Others’ result"), " is points per 100 games over the usual move. The " +
        "range allows for chance, and for half a point of bias that we cannot rule out. ", el("b", {}, "Your result"), " compares your games with your own average with " +
        "that color, allowing for the opponents’ ratings. Do not choose an opening by it: showing " +
        "that one move is 2 points better for you would take about 17,000 games."),
      ...report.positions.map((p) => positionSection(p, report.average, settings)),
    );
  }
  if (report.later.length) parts.push(...laterSection(report.later.slice(0, 10), settings));
  $("report").replaceChildren(...parts);
}

/** The newest `limit` games, newest first. Stopping early returns those so far. */
async function download(player, limit, expected, signal, progress) {
  const query = new URLSearchParams({ perfType: "blitz", rated: "true", tags: "false", max: limit });
  const reply = await fetch(`https://lichess.org/api/games/user/${player}?${query}`, {
    headers: { Accept: "application/x-ndjson" },
    signal,
  });
  if (reply.status === 404) throw new Error(`Lichess found no games: check the name “${player}”. It also refuses automated browsers.`);
  if (reply.status === 429) throw new Error("Lichess is busy. Please try again in a minute.");
  if (!reply.ok) throw new Error(`Lichess answered with error ${reply.status}. Please try again.`);
  const reader = reply.body.pipeThrough(new TextDecoderStream()).getReader();
  const games = [];
  let rest = "";
  let read = 0;
  const add = (line) => {
    if (!line.trim() || read >= limit) return;
    read += 1;
    const game = parseGame(JSON.parse(line), player, expected);
    if (game) games.push(game);
  };
  try {
    while (read < limit) {
      const { done, value } = await reader.read();
      const lines = (rest + (value ?? "")).split("\n");
      rest = done ? "" : lines.pop();
      lines.forEach(add);
      progress(read);
      if (done) break;
    }
  } catch (error) {
    if (error.name !== "AbortError") throw error;
  }
  reader.cancel().catch(() => {});
  return games;
}

async function run(data) {
  const player = $("player").value.trim();
  const limit = Number($("games").value);
  const stopper = new AbortController();
  const stop = () => stopper.abort();
  $("stop").addEventListener("click", stop);
  $("go").disabled = true;
  $("stop").hidden = $("progress").hidden = false;
  $("progress").max = limit;
  $("progress").value = 0;
  $("status").textContent = "Asking Lichess for your games…";
  $("report").replaceChildren();
  history.replaceState(null, "", `?${new URLSearchParams({ player, games: limit })}`);
  try {
    const games = await download(player, limit, data.expected, stopper.signal, (n) => {
      $("progress").value = n;
      $("status").textContent = `${count(n)} games so far…`;
    });
    if (games.length) showReport(player, games, data);
    $("status").textContent = games.length ? "" : "No rated blitz games to use.";
  } catch (error) {
    const lost = error instanceof TypeError; // what fetch throws without a connection
    $("status").textContent = error.name === "AbortError" ? "Stopped before any games arrived."
      : lost ? "Could not reach Lichess. Please try again." : error.message;
  } finally {
    $("stop").removeEventListener("click", stop);
    $("go").disabled = false;
    $("stop").hidden = $("progress").hidden = true;
  }
}

const data = await (await fetch("data.json")).json();
showLists(data);
showLines(data);
$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  run(data);
});
// A link to a report fills in the form, but does not start on its own.
const asked = new URLSearchParams(location.search);
$("player").value = asked.get("player") ?? "";
if ([...$("games").options].some((o) => o.value === asked.get("games"))) {
  $("games").value = asked.get("games");
}
