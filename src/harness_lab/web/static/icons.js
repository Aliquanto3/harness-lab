// C6: pictograms of the interface. A drawing is a `<symbol>` of `/static/icons.svg` (stroke
// only, `currentColor`, local); it is always `aria-hidden` and always next to a written label:
// the screen reader reads the label, never the pictogram. `.ico` (pages.css) gives it the size
// of the line (1.1em), so a line keeps its height.

const NS = "http://www.w3.org/2000/svg";
const SPRITE = "/static/icons.svg";

// `icon("globe")`: the `<svg>` of the pictogram (`extra`: another class, for a colour).
export function icon(name, extra = "") {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("class", extra ? `ico ${extra}` : "ico");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  const use = document.createElementNS(NS, "use");
  use.setAttribute("href", `${SPRITE}#i-${name}`);
  svg.appendChild(use);
  return svg;
}

// Puts the pictogram `name` before the content of `node` (the gap is CSS, `.ico`'s margin, so
// the text read by a test or a screen reader has no extra space); returns `node`.
export function prependIcon(node, name, extra = "") {
  node.prepend(icon(name, extra));
  return node;
}

// `<tag class>`: the pictogram, then the text.
export function iconEl(tag, className, name, text, extra = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(icon(name, extra), text);
  return node;
}
