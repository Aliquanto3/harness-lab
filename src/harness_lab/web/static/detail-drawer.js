// S16: the detail drawer and the hover summary shared by the pages (SPEC « Tiroir de détail »).
//
// - `openDetail(items, index, opener)`: `items` is an array, or a function returning it (read
//   again at each move and refresh). An item: `{ id, title, summary?, content?: () => Node |
//   Node[], tone?, control?: () => Node, editor?: () => Node }`, `id` stable and unique.
//   `summary` is the drawer's first line. T2: `tone` is a discipline (`prompt`, `context`, `harness`): the header takes its
//   colour (`data-discipline`, whose `--discipline*` come from app.css) and says its name, the
//   legend's; `control` is built at each draw into the header. Without them, the plain header.
//   T3: `editor`, above `content`, gives the same node at each draw, which a redraw leaves in
//   place: what is typed there, the caret, the selection and an IME's composition stay.
// - `refreshDetail(items?)`: after new data. The shown item is found by `id` (items may be added
//   or removed around it; if it is gone, its neighbour; an empty list closes), and scroll,
//   focus, unsent field values and open `<details>` are kept. Give a control of `content` or
//   `control` an `id` or a `data-focus-key` so that it keeps the focus even when its label changes.
// - `closeDetail()`; `detailItemId()`: the shown item's id, `null` when closed.
// - `onDetailChange(listener)`: called with that id once the drawer opened, moved, was
//   refreshed or closed.
// - `bindSummary(element, text)`: the summary on hover and keyboard focus (pass the focusable
//   element); call it again to change the text, with "" to silence it.

import { isComposing } from "./composer-field.js";
import { announceFloating, trapTab } from "./floating.js";
import { icon } from "./icons.js";
import { t } from "./i18n.js";

const FIELDS =
  'input, textarea, select, [contenteditable]:not([contenteditable="false"]), [role="slider"], ' +
  '[role="spinbutton"], [role="listbox"], [role="combobox"], [role="radiogroup"], ' +
  '[role="tablist"], [role="menu"], [role="grid"], [role="tree"]';
const KEYED = "input, textarea, select, button, a[href], summary, details, [tabindex]";

let panel = null;
let parts = null;
let source = [];
let index = 0;
let shownId = null;
let opener = null;
let openerKey = null;
let returning = false; // the focus given back to the opener shows no summary
// A field's value and a `<details>`' state as `content()` drew them: what differs is the user's.
const drawn = new WeakMap();

const resolve = () => (typeof source === "function" ? source() : source) ?? [];
const isOpen = () => panel !== null && !panel.hidden;
const listeners = [];
const changed = () => listeners.forEach((listener) => listener(detailItemId()));

function button(className, onClick, child) {
  const node = document.createElement("button");
  node.type = "button";
  node.className = className;
  node.append(child);
  node.addEventListener("click", onClick);
  return node;
}

function build() {
  panel = document.createElement("aside");
  panel.id = "detail-drawer";
  panel.className = "detail-drawer";
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-labelledby", "detail-drawer-title");
  panel.tabIndex = -1;
  panel.hidden = true;
  const head = document.createElement("header");
  const title = document.createElement("h2");
  title.id = "detail-drawer-title";
  title.setAttribute("aria-live", "polite");
  const tone = document.createElement("p");
  tone.className = "detail-drawer-tone";
  const heading = document.createElement("div");
  heading.className = "detail-drawer-heading";
  heading.append(title, tone);
  const slot = document.createElement("div");
  slot.className = "detail-drawer-control";
  const prev = button("detail-drawer-prev", () => move(-1), "◀");
  const next = button("detail-drawer-next", () => move(1), "▶");
  const close = button("detail-drawer-close", () => closeDetail(), icon("cross"));
  head.append(prev, next, heading, slot, close);
  const body = document.createElement("div");
  body.className = "detail-drawer-body";
  const summary = document.createElement("p");
  summary.className = "detail-drawer-summary";
  const editor = document.createElement("div");
  editor.className = "detail-drawer-editor";
  const content = document.createElement("div");
  content.className = "detail-drawer-content";
  body.append(summary, editor, content);
  panel.append(head, body);
  panel.addEventListener("keydown", (event) => trapTab(event, panel));
  document.body.append(panel);
  parts = { head, title, tone, slot, prev, next, close, body, summary, editor, content };
}

// ---------- what a redraw keeps ----------

// Where an item's own controls are: the header's slot, then the content.
const ownControl = (node) => parts.slot.contains(node) || parts.content.contains(node);

// The controls of the item by a key that survives a redraw: their id or `data-focus-key`,
// else what they are and say, numbered among their namesakes.
function keyed() {
  const seen = new Map();
  const found = new Map();
  for (const node of [parts.slot, parts.content].flatMap((zone) => [...zone.querySelectorAll(KEYED)])) {
    let key = node.id || node.dataset.focusKey;
    if (!key) {
      const said = node.matches("button, a, summary") ? node.textContent : "";
      const base = [node.tagName, node.type, node.name, node.dataset.term, said].join("|");
      const nth = seen.get(base) ?? 0;
      seen.set(base, nth + 1);
      key = `${base}|${nth}`;
    }
    found.set(key, node);
  }
  return found;
}

const stateOf = (node) => {
  if (node.tagName === "DETAILS") return node.open;
  if (node.matches("textarea, select") || (node.tagName === "INPUT" && !["checkbox", "radio", "file"].includes(node.type))) {
    return node.value;
  }
  return undefined;
};

function restore(before, after) {
  for (const [key, old] of before) {
    const node = after.get(key);
    if (!node) continue;
    const state = stateOf(old);
    // Carried only when the data did not change under the user's own change.
    if (state === undefined || state === drawn.get(old) || stateOf(node) !== drawn.get(old)) continue;
    if (node.tagName === "DETAILS") node.open = state;
    else node.value = state;
  }
}

function render(item, keep) {
  const active = document.activeElement;
  const hadFocus = keep && ownControl(active);
  const lostFocus = !keep && (ownControl(active) || parts.editor.contains(active));
  const before = keep ? keyed() : new Map();
  const focusKey = hadFocus ? [...before].find(([, node]) => node === active)?.[0] : null;
  const caret = hadFocus && typeof active.selectionStart === "number" ? [active.selectionStart, active.selectionEnd] : null;
  const scroll = keep ? parts.body.scrollTop : 0;

  shownId = item.id;
  if (parts.title.textContent !== item.title) parts.title.textContent = item.title;
  if (item.tone) parts.head.dataset.discipline = item.tone;
  else delete parts.head.dataset.discipline;
  parts.tone.textContent = item.tone ? t(`main.disciplines.${item.tone}`) : "";
  parts.tone.hidden = !item.tone;
  const own = item.control?.();
  parts.slot.replaceChildren(...(own ? [own] : []));
  parts.slot.hidden = !own;
  parts.summary.textContent = item.summary ?? "";
  parts.summary.hidden = !item.summary;
  const editor = item.editor?.() ?? null;
  if (parts.editor.firstChild !== editor) parts.editor.replaceChildren(...(editor ? [editor] : []));
  parts.editor.hidden = !editor;
  const made = item.content?.() ?? [];
  parts.content.replaceChildren(...(Array.isArray(made) ? made : [made]).filter(Boolean));
  const after = keyed();
  for (const node of after.values()) drawn.set(node, stateOf(node));
  restore(before, after);
  parts.body.scrollTop = scroll;

  if (lostFocus) panel.focus();
  if (!hadFocus) return;
  const refocus = () => {
    const node = keyed().get(focusKey);
    if (!node || node.disabled) return false;
    node.focus({ preventScroll: true });
    if (caret) {
      try {
        node.setSelectionRange(...caret);
      } catch {
        // A field type without a caret (number, email).
      }
    }
    return true;
  };
  if (refocus()) return;
  panel.focus({ preventScroll: true });
  // A control added by an observer of the page (a glossary citation) exists a moment later.
  queueMicrotask(() => document.activeElement === panel && refocus());
}

function show(items, keep) {
  render(items[index], keep);
  parts.prev.setAttribute("aria-disabled", String(index === 0));
  parts.next.setAttribute("aria-disabled", String(index === items.length - 1));
  changed();
}

function move(step) {
  const items = resolve();
  const at = items.findIndex((item) => item.id === shownId);
  const to = (at < 0 ? index : at) + step;
  if (to < 0 || to >= items.length) return;
  index = to;
  show(items, false);
}

// ---------- the drawer's life ----------

export function openDetail(items, at, from = document.activeElement) {
  source = items;
  const list = resolve();
  if (!list.length) return;
  if (!panel) build();
  index = Math.min(Math.max(at, 0), list.length - 1);
  // Called from the drawer itself (a link to another item): the page's opener stays the one to
  // give the focus back to, the caller goes with the content.
  if (!isOpen() || !panel.contains(from)) {
    opener = from;
    openerKey = { id: from?.id, focusKey: from?.dataset?.focusKey };
  }
  hideSummary();
  announceFloating("detail-drawer");
  parts.prev.setAttribute("aria-label", t("common.detail_drawer.prev"));
  parts.next.setAttribute("aria-label", t("common.detail_drawer.next"));
  parts.close.setAttribute("aria-label", t("common.detail_drawer.close"));
  panel.hidden = false;
  show(list, false);
  parts.close.focus();
}

export function refreshDetail(items) {
  if (items !== undefined) source = items;
  if (!isOpen()) return;
  const list = resolve();
  if (!list.length) {
    closeDetail();
    return;
  }
  const at = list.findIndex((item) => item.id === shownId);
  index = at >= 0 ? at : Math.min(index, list.length - 1);
  show(list, at >= 0);
}

export function detailItemId() {
  return isOpen() ? shownId : null;
}

export function onDetailChange(listener) {
  listeners.push(listener);
}

export function closeDetail({ returnFocus = true } = {}) {
  if (!isOpen()) return;
  panel.hidden = true;
  shownId = null;
  parts.slot.replaceChildren();
  parts.editor.replaceChildren();
  parts.content.replaceChildren();
  if (returnFocus && opener && opener !== document.body) {
    // A redraw of the page may have replaced the opener: its twin by id or focus key.
    const { id, focusKey } = openerKey;
    const target = opener.isConnected
      ? opener
      : (id && document.getElementById(id)) ||
        (focusKey && document.querySelector(`[data-focus-key="${CSS.escape(focusKey)}"]`));
    returning = true;
    target?.focus();
    returning = false;
  }
  opener = null;
  changed();
}

// ---------- the summary ----------

const summaries = new WeakMap();
let tip = null;
let tipFor = null;
// The page redrawn under the pointer takes the element away without any `mouseleave`.
const gone = new MutationObserver(() => {
  if (!tipFor?.isConnected) hideSummary();
});

function hideSummary() {
  if (!tipFor) return;
  tip.hidden = true;
  tipFor = null;
  gone.disconnect();
}

function showSummary(element) {
  const text = summaries.get(element);
  if (!text) return;
  if (!tip) {
    tip = document.createElement("div");
    tip.id = "detail-summary";
    tip.className = "detail-summary";
    tip.setAttribute("role", "tooltip");
    document.body.append(tip);
  }
  tip.textContent = text;
  tip.hidden = false;
  tipFor = element;
  gone.observe(document.body, { childList: true, subtree: true });
  placeSummary();
}

function placeSummary() {
  // Over the page (fixed): beside an element of the left column, else under it, else above.
  const box = tipFor.getBoundingClientRect();
  const { offsetWidth: width, offsetHeight: height } = tip;
  const beside = box.left < innerWidth / 4 && box.right + 8 + width <= innerWidth - 8;
  const left = beside ? box.right + 8 : Math.max(8, Math.min(box.left, innerWidth - width - 8));
  let top = beside ? box.top : box.bottom + 8;
  if (top + height > innerHeight - 8) top = Math.max(8, (beside ? innerHeight : box.top) - height - 8);
  tip.style.left = `${left}px`;
  tip.style.top = `${top}px`;
}

export function bindSummary(element, text) {
  const bound = summaries.has(element);
  summaries.set(element, text);
  if (text) element.setAttribute("aria-description", text);
  else element.removeAttribute("aria-description");
  if (tipFor === element) {
    if (text) tip.textContent = text;
    else hideSummary();
  }
  if (bound) return;
  element.addEventListener("mouseenter", () => showSummary(element));
  element.addEventListener("focusin", (event) => {
    if (!returning && event.target.matches(":focus-visible")) showSummary(element);
  });
  for (const type of ["mouseleave", "focusout", "click"]) {
    element.addEventListener(type, () => tipFor === element && hideSummary());
  }
}

// ---------- the page's keys ----------

// What may open over the drawer and closes by its own Escape, first. A `manual` popover (« ⋯ »,
// the quizzes) is not here: it stops the key itself when the focus is inside.
const OVER =
  "dialog[open], .glossary-panel:not([hidden]), .display-menu-panel:not([hidden]), " +
  ".bar-flyout:not([hidden]), .pane-menu-list:not([hidden]), .window-panel:not([hidden]), " +
  '.candidates-popover:not([hidden]), [popover=""]:popover-open, [popover="auto"]:popover-open';
let covered = false; // read before any other listener closes it, whatever the import order

// Listens from the module's load, so before the pages' own Escape chains, which skip a key
// already handled (`defaultPrevented`).
function onKey(event) {
  if (isComposing(event)) return; // an IME's Escape drops its characters, not the drawer
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (event.key === "Escape") {
    if (tipFor) {
      event.preventDefault();
      hideSummary();
      return;
    }
    if (!isOpen() || covered) return;
    event.preventDefault();
    closeDetail();
    return;
  }
  if ((event.key !== "ArrowLeft" && event.key !== "ArrowRight") || !isOpen()) return;
  const target = event.target;
  const ours = panel.contains(target) || target === document.body || target === document.documentElement;
  if (!ours || target.closest(FIELDS) || document.querySelector("dialog[open]")) return;
  event.preventDefault();
  move(event.key === "ArrowLeft" ? -1 : 1);
}

addEventListener(
  "keydown",
  (event) => {
    if (event.key === "Escape") covered = isOpen() && document.querySelector(OVER) !== null;
  },
  true,
);
document.addEventListener("keydown", onKey);
addEventListener("resize", hideSummary);
// Tab scrolls the element it reaches into view: its summary follows it. Any other scroll hides it.
document.addEventListener(
  "scroll",
  () => {
    if (tipFor?.contains(document.activeElement) && document.activeElement.matches(":focus-visible")) placeSummary();
    else hideSummary();
  },
  true,
);
