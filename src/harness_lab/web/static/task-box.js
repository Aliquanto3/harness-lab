// S25: the « À faire / À retenir » box which opens an exercise (maquette of 2026-12-29).
// Common to every page: no import of a page's module.
//
// API
// - `fillTaskBox(host, { todo, keep })`: `host` becomes the box. `todo` and `keep` are the
//   two bodies, a string or a list of nodes and strings (e.g. `withTabLinks`, tab-chip.js);
//   two short sentences at most on each side. The headings are `common.task_box.*` of
//   content/ui.yaml. Safe to call again (new data, another language).

import { ready, t } from "./i18n.js";

function side(heading, body) {
  const block = document.createElement("p");
  const title = document.createElement("b");
  title.textContent = heading;
  block.append(title, ...[body].flat());
  return block;
}

const boxes = new WeakMap(); // host -> its last two bodies; one wait for the texts per box

export function fillTaskBox(host, { todo, keep }) {
  host.classList.add("task-box");
  const first = !boxes.has(host);
  boxes.set(host, { todo, keep });
  const draw = () => {
    const box = boxes.get(host);
    host.replaceChildren(side(t("common.task_box.todo"), box.todo), side(t("common.task_box.keep"), box.keep));
  };
  draw();
  if (first) ready.then(draw); // a box filled before the interface's texts arrived
}
