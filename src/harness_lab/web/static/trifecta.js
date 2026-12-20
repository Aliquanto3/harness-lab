// E1: the « Trio létal » card, one component for the page Sécurité and the band of the scenario
// `lethal_trio` (G2 reuses it). It draws the state the server computed
// (`AppSession._trifecta_state`: three sides, each lit or removed, what lights it and what
// removes it); it never computes the rule itself. `onGo(brick)` opens the setting of a lit
// side (the Harnais screen's brick card); without it, the button is a link to `goHref`.

import { icon } from "./icons.js"; // C6

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function sideItem(side, goText, onGo, goHref) {
  const item = el("li", `trifecta-side ${side.on ? "is-lit" : "is-removed"}`);
  item.dataset.side = side.id;
  const head = el("p", "trifecta-side-head");
  const dot = el("span", "trifecta-dot");
  dot.setAttribute("aria-hidden", "true");
  head.append(dot, el("strong", "trifecta-side-label", side.label_text), " ");
  const status = el("span", "trifecta-side-status");
  status.append(icon(side.on ? "warn" : "check"), side.status_text);
  head.append(status);
  item.append(head, el("p", "trifecta-side-state", side.state_text));
  if (side.on && side.fix_text) {
    item.append(el("p", "trifecta-side-fix", side.fix_text));
    const go = onGo ? el("button", "trifecta-go button-secondary", goText) : el("a", "trifecta-go button-secondary", goText);
    if (onGo) {
      go.type = "button";
      go.addEventListener("click", () => onGo(side.brick));
    } else {
      go.href = goHref || "/";
    }
    go.dataset.brick = side.brick;
    item.append(go);
  }
  return item;
}

// The card as a `<section>`; `state` is `bricks_changed.trifecta` or `/api/security`'s.
export function trifectaView(state, { onGo = null, goHref = "/", id = "" } = {}) {
  const root = el("section", `trifecta ${state.complete ? "is-exposed" : "is-cut"}`);
  if (id) root.id = id;
  root.dataset.count = String(state.count);
  const title = el("h2", "trifecta-title");
  title.append(icon("shield"), state.title_text);
  root.setAttribute("aria-label", state.title_text);
  const verdict = el("p", "trifecta-verdict", state.verdict_text);
  verdict.setAttribute("role", "status");
  const sides = el("ul", "trifecta-sides");
  for (const side of state.sides) sides.append(sideItem(side, state.go_text, onGo, goHref));
  root.append(title, verdict, sides, el("p", "trifecta-note", state.note_text));
  return root;
}
