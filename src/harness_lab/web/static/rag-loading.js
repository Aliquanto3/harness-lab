// F6 (R-07): « Chargement… » while the workshop waits for the session's answer. A line with
// `role="status"` (read by a screen reader) opens the box and the box says `aria-busy`, so a
// frame is never left empty or stale while a computation runs. Several requests may overlap:
// the line stays until the last one has answered (`finally`). No import from `rag.js`.

import { t } from "./i18n.js";

const MARK = "data-f6-loading";

export function loadingLine() {
  const line = document.createElement("p");
  line.className = "rag-note rag-loading";
  line.setAttribute("role", "status");
  line.setAttribute(MARK, "");
  line.textContent = t("rag.f6_loading");
  return line;
}

// A box emptied for its answer: the line alone (not announced again at each redraw).
export function showLoading(box) {
  box.setAttribute("aria-busy", "true");
  if (!box.querySelector(`:scope > [${MARK}]`)) box.replaceChildren(loadingLine());
}

export function clearBusy(box) {
  box.removeAttribute("aria-busy");
}

// The line goes first in `host`; `host` is aria-busy until every request started on it ended.
export function startLoading(host) {
  if (!host) return;
  const pending = Number(host.dataset.f6Pending || 0) + 1;
  host.dataset.f6Pending = String(pending);
  host.setAttribute("aria-busy", "true");
  if (host.querySelector(`:scope > [${MARK}]`)) return;
  host.prepend(loadingLine());
}

export function stopLoading(host) {
  if (!host) return;
  const pending = Math.max(0, Number(host.dataset.f6Pending || 0) - 1);
  host.dataset.f6Pending = String(pending);
  if (pending) return;
  host.removeAttribute("aria-busy");
  host.querySelector(`:scope > [${MARK}]`)?.remove();
}

// `work()` run under a loading line in `host`, whatever its end.
export async function whileLoading(host, work) {
  startLoading(host);
  try {
    return await work();
  } finally {
    stopLoading(host);
  }
}
