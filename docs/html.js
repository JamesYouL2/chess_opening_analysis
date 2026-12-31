// Small helpers to build the page.

/** An element with children. Text goes in as text, so that names cannot add HTML. */
export function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

export const signed = (value, digits = 1) => {
  const text = Math.abs(value).toFixed(digits);
  if (Number(text) === 0) return text;
  return (value < 0 ? "−" : "+") + text;
};

export const count = (n) => n.toLocaleString("en");

export function row(cells, tag = "td") {
  return el("tr", {}, ...cells.map((cell) => (cell instanceof Node ? cell : el(tag, {}, cell))));
}

export function head(...names) {
  return el("thead", {}, el("tr", {}, ...names.map((name) =>
    name instanceof Node ? name : el("th", { scope: "col" }, name))));
}
