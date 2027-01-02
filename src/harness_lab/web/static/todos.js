// P2: « Tâches de l'agent », the conversation's to-do list above the latest answer, and the
// list of each `write_todos` step in Orchestration. The model's texts go in `textContent`.
//
// The list on screen is the session's own: `todo_updated` while it is written; « Rejouer » and
// « Annuler » change it with no event, so it is read back (`/api/todos`) at each of those
// moments and at the load, and shows nothing when it cannot be read.

import { t } from "./i18n.js";
import { icon } from "./icons.js";

const ICONS = { pending: "box", in_progress: "box-doing", done: "box-done" };

let items = [];
let version = 0; // a read overtaken by an event or a later read is dropped
let changed = () => {};
let panel = null;
let live = null;
let drawn = "";

const make = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};

const doneOf = (list) => list.filter((i) => i.status === "done").length;
const counted = (key, list) => t(key, { done: String(doneOf(list)), total: String(list.length) });

function rows(list) {
  return list.map((item) => {
    const row = make("li", `todos-item is-${item.status}`);
    const state = make("span", "todos-state", t(`main.todos.status.${item.status}`));
    row.append(icon(ICONS[item.status]), state, make("span", "todos-text", item.text));
    return row;
  });
}

// The list of one call, in its Orchestration step.
export function todoList(list) {
  const node = make("ol", "todos-list");
  node.append(...rows(list));
  return node;
}

// What a screen reader hears: the tasks whose state changed, then the count; never the list
// again at each tick.
function announce(before, after) {
  const known = new Map(before.map((i) => [i.text, i.status]));
  const same = before.length === after.length && after.every((i) => known.has(i.text));
  const moved = same ? after.filter((i) => known.get(i.text) !== i.status) : [];
  if (same && !moved.length) return;
  const parts = same
    ? moved.map((i) => t("main.todos.announce_item", { state: t(`main.todos.status.${i.status}`), text: i.text }))
    : [t("main.todos.announce_list", { count: String(after.length) })];
  live.textContent = [...parts, counted("main.todos.announce_progress", after)].join(" ");
}

function show(next) {
  items = next;
  changed();
}

async function read() {
  const asked = ++version;
  let next = [];
  try {
    const response = await fetch("/api/todos");
    if (response.ok) next = (await response.json()).items;
  } catch {
    // No answer: nothing rather than a stale list.
  }
  if (asked === version) show(next);
}

export function initTodos(render) {
  changed = render;
  live = make("div", "sr-only todos-live");
  live.setAttribute("aria-live", "polite");
  document.body.appendChild(live);
  read();
}

// Each envelope of the stream; `isLive`: newer than what the page loaded from.
export function todosEnvelope(envelope, isLive) {
  if (!isLive || envelope.context_id?.startsWith("sub")) return;
  const { kind, payload } = envelope;
  if (kind === "todo_updated") {
    version++;
    announce(items, payload.items);
    show(payload.items);
  } else if (kind === "conversation_cleared" || kind === "harness_reset") {
    version++;
    live.textContent = "";
    show([]);
  } else if (kind === "clear_undone" || kind === "turn_ended") {
    read();
  } else if (kind === "turn_started") {
    if (payload.replay_of) show([]); // the replayed turn's list leaves at once
    read();
  }
}

// A long list scrolls in its own box, then reached by the keyboard. In a short conversation it
// takes 40 % of it at most (two rows at least): the answer under it stays on screen.
function markScroll(list) {
  const chat = list.closest("#chat");
  if (chat) list.style.setProperty("--todos-room", `${Math.max(48, Math.round(chat.clientHeight * 0.4))}px`);
  const over = list.scrollHeight > list.clientHeight + 1;
  if (over) list.tabIndex = 0;
  else list.removeAttribute("tabindex");
}

// The panel of the Vue humain, the same node from one render to the next (its scroll and
// focus are kept); `null` without a list: no room taken.
export function todoPanel() {
  if (!items.length) {
    drawn = "";
    return null;
  }
  if (!panel) {
    panel = make("section", "todos");
    const title = make("p", "todos-title");
    title.id = "todos-title";
    title.append(make("b"), " ", make("span", "todos-count"));
    const list = make("ol", "todos-list");
    list.setAttribute("aria-labelledby", "todos-title");
    panel.setAttribute("aria-labelledby", "todos-title");
    panel.append(title, list);
    const sizes = new ResizeObserver(() => markScroll(list));
    sizes.observe(list);
    sizes.observe(document.getElementById("chat"));
  }
  const [title, list] = panel.children;
  const signature = JSON.stringify([items, t("main.todos.title")]);
  if (signature !== drawn) {
    drawn = signature;
    title.firstChild.textContent = t("main.todos.title");
    title.lastChild.textContent = counted("main.todos.count", items);
    const top = list.scrollTop;
    list.replaceChildren(...rows(items));
    list.scrollTop = top;
    requestAnimationFrame(() => {
      markScroll(list);
      // The running task stays in sight, the page and the conversation unmoved.
      const row = list.querySelector(".is-in_progress");
      if (!row) return;
      const offset = row.getBoundingClientRect().top - list.getBoundingClientRect().top;
      if (offset < 0 || offset + row.offsetHeight > list.clientHeight) list.scrollTop += offset;
    });
  }
  return panel;
}
