// T3: the editors of the system prompt and of the global memory, the first content of these two
// bricks' detail drawer (`editor` of detail-drawer.js).
//
// - Each editor is one element, kept for the page's life and updated in place: a redraw of the
//   drawer (an answer under way, an event) never touches the field being typed in, so its caret,
//   selection, scroll and composition (IME) stay. `editorOf(brick)` updates and returns it.
// - A draft is a text that differs from the one the session holds: `{ text, base }`, `base`
//   being the session's text when the typing began. Drafts live in app.js's `store`
//   (`promptDraft`, `memoryDrafts` by entry id) and in the tab's `sessionStorage`, since a change
//   of language reloads the page. They leave by « Enregistrer », « Abandonner », the entry's own
//   « Supprimer », « Tout effacer » or the harness's « Réinitialiser » (whose « Annuler » puts
//   them back), never by themselves; what the session changed meanwhile (the guided tour,
//   another tab) is said, not merged.
// - The learner's texts and the memory's are set as `value` or `textContent`, never as HTML.

import { el } from "./dom.js";
import { dateTimeFormat, section, t } from "./i18n.js";

const STORAGE_KEY = "harness-lab.brick-drafts";
const PROMPT = "system_prompt";
const MEMORY = "global_memory";

let store = null; // app.js's
let post = null;
let redraw = null;
let offerUndo = null;
let isOff = null;

let shown = null; // the brick the drawer shows
const byId = (id) => document.getElementById(id);
// A text as a textarea's `value` gives it back.
const lines = (text) => (text ?? "").replace(/\r\n?/g, "\n");

// ---------- the drafts ----------

const promptSaved = () => lines(store.bricks?.system_prompt.text);
const entries = () => store.memory?.entries ?? [];
const entryOf = (id) => entries().find((entry) => entry.id === id);

const drafts = () => JSON.stringify({ prompt: store.promptDraft, memory: [...store.memoryDrafts] });

let kept = null; // what the tab's storage holds
let keptAt = 0; // and since when
function keepDrafts() {
  const said = drafts();
  if (said === kept) return;
  kept = said;
  keptAt = Date.now();
  try {
    if (!store.promptDraft && !store.memoryDrafts.size) sessionStorage.removeItem(STORAGE_KEY);
    else sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ ...JSON.parse(said), at: keptAt }));
  } catch {
    // storage unavailable: the drafts last as long as the page
  }
}

function readDrafts() {
  const isDraft = (draft) => typeof draft?.text === "string" && typeof draft.base === "string";
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "{}");
    if (isDraft(saved.prompt)) store.promptDraft = saved.prompt;
    for (const [id, draft] of saved.memory ?? []) if (isDraft(draft)) store.memoryDrafts.set(id, draft);
    kept = drafts();
    keptAt = Number(saved.at) || 0;
  } catch {
    // unreadable: no draft
  }
}

let forgotten = null; // the drafts the last « Réinitialiser » took away
/** The harness was reset at `ts`: the drafts typed before it go too, from the tab's storage as
 * well. A page that loads replays the reset (`live` false): a draft typed since then stays. Live,
 * they all go, whatever the gap between this browser's clock and the server's. */
export function forgetDrafts(ts, live) {
  forgotten = null;
  if (!live && keptAt > Date.parse(ts)) return;
  forgotten = { prompt: store.promptDraft, memory: [...store.memoryDrafts] };
  store.promptDraft = null;
  store.memoryDrafts.clear();
  promptNote = promptAlert = memoryAlert = null;
  confirming = false;
  keepDrafts();
}

/** The reset is undone: its drafts are back, unless a newer one took their place. */
export function draftsBack() {
  store.promptDraft ??= forgotten?.prompt ?? null;
  for (const [id, draft] of forgotten?.memory ?? []) {
    if (!store.memoryDrafts.has(id)) store.memoryDrafts.set(id, draft);
  }
  forgotten = null;
}

// A draft that says what the session now holds is no draft any more.
function settle() {
  if (store.bricks && store.promptDraft?.text === promptSaved()) store.promptDraft = null;
  for (const entry of entries()) {
    if (store.memoryDrafts.get(entry.id)?.text === lines(entry.text)) store.memoryDrafts.delete(entry.id);
  }
  keepDrafts();
}

export function hasDraft(brickId) {
  if (brickId === PROMPT) return store.promptDraft !== null;
  return brickId === MEMORY && store.memoryDrafts.size > 0;
}

let drawnKey = "";
/** The bricks with a draft, as the page draws them: it draws its rows again when it changes. */
export function draftsKey() {
  settle();
  drawnKey = [PROMPT, MEMORY].filter(hasDraft).join(" ");
  return drawnKey;
}

function changed() {
  settle();
  sync();
  if ([PROMPT, MEMORY].filter(hasDraft).join(" ") !== drawnKey) redraw();
}

// ---------- shared pieces ----------

function button(id, className, onClick) {
  const node = el("button", className);
  node.type = "button";
  if (id) node.id = id;
  node.addEventListener("click", onClick);
  return node;
}

function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

// Only when it differs: setting a value moves the caret.
function setValue(field, value) {
  if (field.value === value) return;
  const { selectionStart, selectionEnd } = field;
  field.value = value;
  if (document.activeElement === field) field.setSelectionRange(selectionStart, selectionEnd);
}

// A focused button that goes away or greys out would drop the keyboard's focus to the page.
function setGone(node, property, gone, fallback) {
  const focused = gone && document.activeElement === node;
  node[property] = gone;
  if (focused) fallback.focus();
}

// `kind`: `is-saved` (a tick), `is-draft` or `is-changed`; no text, silent.
function setStatus(node, kind, text) {
  node.className = `drawer-status${kind ? ` ${kind}` : ""}`;
  setText(node, text);
}

function draftStatus(node, draft, saved, saving) {
  if (draft.base !== saved && !saving) setStatus(node, "is-changed", t("main.drawer.changed"));
  else setStatus(node, "is-draft", t("main.drawer.unsaved"));
}

function setAlert(node, text) {
  node.hidden = !text;
  setText(node, text ?? "");
}

// When the content takes effect; off, that the model does not get it; unavailable, the brick's
// reason is just below.
function setHelp(node, brick, text) {
  node.hidden = !brick.available;
  setText(node, isOff(brick) ? t("main.drawer.brick_off") : text);
}

// ---------- the system prompt ----------

let prompt = null; // the editor's nodes
let promptSaving = false;
// The confirmation of a save, `{ text, of }`, until the next keystroke or the leaving, and as
// long as the session's text is the one saved.
let promptNote = null;
let promptAlert = null;

function buildPrompt() {
  const root = el("section", "brick-editor");
  const title = el("h3", "brick-editor-title");
  const label = el("label");
  label.htmlFor = "system-prompt-text";
  title.append(label);
  const help = el("p", "drawer-help");
  help.id = "system-prompt-help";
  const text = el("textarea");
  text.id = "system-prompt-text";
  text.rows = 6;
  text.spellcheck = false;
  text.setAttribute("aria-describedby", "system-prompt-help system-prompt-status");
  text.addEventListener("input", () => {
    store.promptDraft = { text: text.value, base: store.promptDraft?.base ?? promptSaved() };
    promptNote = null;
    changed();
  });
  const status = el("p", "drawer-status");
  status.id = "system-prompt-status";
  status.setAttribute("role", "status");
  const alert = el("p", "drawer-alert");
  alert.id = "system-prompt-alert";
  alert.setAttribute("role", "alert");
  const save = button("system-prompt-save", "primary", () => savePrompt(text.value));
  const discard = button("system-prompt-discard", "", () => {
    store.promptDraft = null;
    promptNote = promptAlert = null;
    changed();
  });
  const reset = button("system-prompt-reset", "", () => savePrompt(null));
  const actions = el("div", "drawer-actions");
  actions.append(save, discard, reset);
  root.append(title, help, text, status, alert, actions);
  return { root, label, help, text, status, alert, save, discard, reset };
}

function syncPrompt(brick) {
  const { label, help, text, status, alert, save, discard, reset } = prompt;
  const draft = store.promptDraft;
  setText(label, t("main.drawer.text_label"));
  setHelp(help, brick, t("main.drawer.help"));
  setValue(text, draft?.text ?? promptSaved());
  text.readOnly = !brick.available;
  if (draft) draftStatus(status, draft, promptSaved(), promptSaving);
  else if (promptNote?.of === promptSaved()) setStatus(status, "is-saved", promptNote.text);
  else setStatus(status, "", "");
  setAlert(alert, promptAlert);
  setText(save, t("common.save"));
  setText(discard, t("main.drawer.discard"));
  setText(reset, t("main.drawer.reset"));
  setGone(save, "disabled", !draft || !brick.available, text);
  setGone(discard, "hidden", !draft, text);
  setGone(reset, "disabled", !brick.available, text);
}

// `text` null or blank: the default one, whose undo puts back the draft it replaced too,
// unless that draft is the emptied field.
async function savePrompt(text) {
  const sent = store.promptDraft;
  let failure = t("main.drawer.save_no_answer");
  promptSaving = true;
  try {
    const response = await post("/api/intentions/system_prompt", { text });
    if (!response.ok) {
      const answer = await response.json().catch(() => ({}));
      failure = typeof answer.detail === "string" ? answer.detail : t("common.action_refused");
      throw new Error();
    }
    const saved = await response.json();
    // The session's answer, before its event.
    if (store.bricks) store.bricks.system_prompt = saved;
    if (store.promptDraft === sent) store.promptDraft = null;
    else if (store.promptDraft) store.promptDraft.base = lines(saved.text); // typed on meanwhile
    promptAlert = null;
    // `is_default` too: what counts as blank is the session's say.
    const restored = text === null || (saved.is_default && !text.trim());
    const note = restored ? t("main.drawer.default_restored") : t("main.drawer.saved");
    promptNote = shown === PROMPT ? { text: note, of: lines(saved.text) } : null;
    if (restored && saved.undo) {
      offerUndo("default_prompt", () => {
        if (!sent?.text.trim() || store.promptDraft) return;
        store.promptDraft = sent;
        promptNote = null;
        changed();
      });
    }
  } catch {
    promptNote = null;
    promptAlert = failure;
  }
  promptSaving = false;
  changed();
}

// ---------- the global memory (story 14, FR-12, AD-23) ----------

let memory = null; // the editor's nodes
const items = new Map(); // entry id -> the nodes of its line
const lost = new Map(); // entry id -> the nodes of a draft whose entry is gone
const memorySaving = new Set();
const removing = new Set(); // entries whose removal was asked here: their draft goes with them
let confirming = false; // « Tout effacer » waits for its « Oui »
let memoryAlert = null; // { text, at }: the last refusal, beside its entry or « Tout effacer »

function buildMemory() {
  const root = el("section", "brick-editor");
  const title = el("h3", "brick-editor-title");
  title.id = "memory-title";
  const help = el("p", "drawer-help");
  help.id = "memory-help";
  const count = el("p", "drawer-help");
  count.id = "memory-count";
  const path = el("p", "drawer-help memory-path");
  path.id = "memory-path";
  const empty = el("p", "memory-empty");
  empty.id = "memory-empty";
  const list = el("ul", "memory-list");
  list.id = "memory-list";
  list.setAttribute("aria-labelledby", "memory-title");
  const gone = el("div", "memory-list");
  gone.id = "memory-lost";
  const alert = el("p", "drawer-alert");
  alert.id = "memory-alert";
  alert.setAttribute("role", "alert");
  const yes = button("memory-confirm-clear", "danger is-confirm", confirmClear);
  const no = button("memory-confirm-cancel", "", () => {
    confirming = false;
    changed();
    memory.clear.focus();
  });
  const confirm = el("div", "drawer-actions");
  confirm.id = "memory-confirm";
  confirm.append(yes, no);
  const clear = button("memory-clear", "danger", () => {
    confirming = true;
    memoryAlert = null;
    changed();
    tools.scrollIntoView({ block: "nearest" }); // the question with its buttons
    yes.focus({ preventScroll: true });
  });
  const actions = el("div", "drawer-actions");
  actions.append(clear);
  // Above the entries: at hand however many there are, as the 2.9.0's foot was.
  const tools = el("div", "memory-tools");
  tools.append(actions, alert, confirm);
  root.append(title, help, count, path, tools, empty, list, gone);
  return { root, title, help, count, path, empty, list, gone, tools, alert, yes, no, confirm, clear };
}

function buildEntry(id) {
  const root = el("li", "memory-entry");
  const head = el("div", "memory-entry-head");
  const name = el("span", "memory-entry-name");
  const source = el("span", "memory-entry-source");
  head.append(name, source);
  const text = el("textarea", "memory-entry-text");
  text.rows = 3;
  text.spellcheck = false;
  text.addEventListener("input", () => {
    const base = store.memoryDrafts.get(id)?.base ?? lines(entryOf(id)?.text);
    store.memoryDrafts.set(id, { text: text.value, base });
    changed();
  });
  const status = el("p", "drawer-status");
  status.id = `memory-status-${id}`;
  status.setAttribute("role", "status");
  text.setAttribute("aria-describedby", status.id);
  const save = button("", "memory-entry-save", () => saveEntry(id));
  const discard = button("", "memory-entry-discard", () => dropDraft(id));
  const remove = button("", "memory-entry-delete", () => editMemory({ op: "delete", entry_id: id }, [id]));
  const actions = el("div", "memory-entry-actions");
  actions.append(save, discard, remove);
  root.append(head, text, status, actions);
  return { root, name, source, text, status, save, discard, remove };
}

// D7: `created_at` (ISO 8601 with its offset, `memory.py`) as a `<time>`, its date and hour
// short in the session's language; `null` for a missing or unreadable date.
function memoryDate(createdAt) {
  const date = createdAt ? new Date(createdAt) : null;
  if (!date || Number.isNaN(date.getTime())) return null;
  const node = el("time", "memory-entry-date", dateTimeFormat({ dateStyle: "short", timeStyle: "short" }).format(date));
  node.dateTime = createdAt;
  node.title = t("main.memory.written_at");
  return node;
}

function syncEntry(nodes, entry, n) {
  const draft = store.memoryDrafts.get(entry.id);
  setText(nodes.name, t("main.memory.entry", { n }));
  const written = memoryDate(entry.created_at);
  const source = section("main.memory.sources")[entry.source] ?? entry.source;
  if (nodes.source.textContent !== (written ? `${source} · ${written.textContent}` : source)) {
    nodes.source.replaceChildren(source, ...(written ? [" · ", written] : []));
  }
  if (store.memory.max_chars) nodes.text.maxLength = store.memory.max_chars;
  nodes.text.setAttribute("aria-label", t("main.memory.entry_text", { n }));
  setValue(nodes.text, draft?.text ?? lines(entry.text));
  if (draft) draftStatus(nodes.status, draft, lines(entry.text), memorySaving.has(entry.id));
  else setStatus(nodes.status, "", "");
  setText(nodes.save, t("common.save"));
  nodes.save.setAttribute("aria-label", t("main.memory.entry_save", { n }));
  setText(nodes.discard, t("main.drawer.discard"));
  nodes.discard.setAttribute("aria-label", t("main.memory.entry_discard", { n }));
  setText(nodes.remove, t("main.memory.delete"));
  nodes.remove.setAttribute("aria-label", t("main.memory.entry_delete", { n }));
  setGone(nodes.save, "disabled", !draft, nodes.text);
  setGone(nodes.discard, "hidden", !draft, nodes.text);
}

// The draft of an entry that is no longer there: to read and copy, until « Abandonner ».
function buildLost(id) {
  const root = el("div", "memory-entry");
  const status = el("p", "drawer-status is-changed");
  status.setAttribute("role", "status");
  const text = el("textarea", "memory-entry-text");
  text.rows = 3;
  text.readOnly = true;
  const discard = button("", "memory-entry-discard", () => {
    dropDraft(id);
    focusClose();
  });
  const actions = el("div", "memory-entry-actions");
  actions.append(discard);
  root.append(status, text, actions);
  return { root, status, text, discard };
}

function dropDraft(id) {
  store.memoryDrafts.delete(id);
  if (memoryAlert?.at === id) memoryAlert = null;
  changed();
}

function syncMemory(brick) {
  const { root, title, help, count, path, empty, list, gone, tools, alert, yes, no, confirm, clear } = memory;
  const held = entries();
  const unreadable = Boolean(store.memory?.error_text);
  if (!held.length) confirming = false;
  setText(title, t("main.memory.list_label"));
  setHelp(help, brick, t("main.memory.help"));
  setText(count, held.length ? t("main.memory.card_count", { entries: t("common.count.entry", { count: held.length }) }) : "");
  count.hidden = !held.length;
  setText(path, store.memory ? t("main.memory.file", { path: store.memory.path }) : "");
  setText(empty, brick.empty_text ?? "");
  empty.hidden = !store.memory || unreadable || held.length > 0;

  // Line by line, in place: the one being typed in is neither rebuilt nor moved.
  const active = root.contains(document.activeElement) ? document.activeElement : null;
  let orphan = null; // the draft whose line, focused, goes away
  for (const [id, nodes] of items) {
    if (held.some((entry) => entry.id === id)) continue;
    if (nodes.root.contains(active)) orphan = id;
    nodes.root.remove();
    items.delete(id);
  }
  held.forEach((entry, i) => {
    if (!items.has(entry.id)) items.set(entry.id, buildEntry(entry.id));
    const nodes = items.get(entry.id);
    if (list.children[i] !== nodes.root) list.insertBefore(nodes.root, list.children[i] ?? null);
    syncEntry(nodes, entry, String(i + 1));
  });
  const without = store.memory ? [...store.memoryDrafts.keys()].filter((id) => !items.has(id) && !removing.has(id)) : [];
  for (const [id, nodes] of lost) {
    if (without.includes(id)) continue;
    nodes.root.remove();
    lost.delete(id);
  }
  for (const id of without) {
    if (!lost.has(id)) {
      lost.set(id, buildLost(id));
      gone.append(lost.get(id).root);
    }
    const nodes = lost.get(id);
    setText(nodes.status, t("main.memory.lost"));
    setValue(nodes.text, store.memoryDrafts.get(id).text);
    nodes.text.setAttribute("aria-label", t("main.memory.lost_text"));
    setText(nodes.discard, t("main.drawer.discard"));
  }
  gone.hidden = !without.length;

  const at = (!confirming && items.get(memoryAlert?.at)?.root) || tools;
  if (alert.parentElement !== at) at.insertBefore(alert, at === tools ? confirm : null);
  setAlert(alert, confirming ? t("main.memory.clear_question", { count: held.length }) : memoryAlert?.text);
  setText(yes, t("main.memory.confirm_clear"));
  setText(no, t("common.cancel"));
  setText(clear, t("main.memory.clear"));
  confirm.hidden = !confirming;
  // Story 22: while « Oui, tout effacer » waits, « Tout effacer » is not offered twice.
  clear.disabled = confirming || !held.length;
  if (orphan !== null) (lost.get(orphan)?.text ?? closeButton()).focus();
}

const closeButton = () => document.querySelector("#detail-drawer .detail-drawer-close");
const focusClose = () => shown === MEMORY && closeButton().focus();

// Every draft goes with « Tout effacer », those whose entry was already gone too.
async function confirmClear() {
  const leaving = new Set([...entries().map((entry) => entry.id), ...store.memoryDrafts.keys()]);
  if (await editMemory({ op: "clear" }, [...leaving])) focusClose();
  else if (shown === MEMORY) memory.clear.focus();
}

// Class (b): the session writes `memory.json`; `memory_changed` redraws the list (AD-23).
// `leaving`: the entries it takes away, their drafts with them once it is done.
async function editMemory(body, leaving = []) {
  let failure = null;
  for (const id of leaving) removing.add(id);
  try {
    const response = await post("/api/intentions/memory", body);
    if (!response.ok) {
      const answer = await response.json().catch(() => ({}));
      failure = typeof answer.detail === "string" ? answer.detail : t("main.memory.edit_refused");
    }
  } catch {
    failure = t("main.memory.edit_no_answer");
  }
  for (const id of leaving) {
    removing.delete(id);
    if (!failure) store.memoryDrafts.delete(id);
  }
  confirming = false;
  memoryAlert = failure && { text: failure, at: body.entry_id ?? null };
  changed();
  return !failure;
}

async function saveEntry(id) {
  const sent = store.memoryDrafts.get(id);
  const before = entryOf(id)?.text;
  if (!sent || memorySaving.has(id)) return;
  memorySaving.add(id);
  const done = await editMemory({ op: "replace", entry_id: id, text: sent.text });
  memorySaving.delete(id);
  if (done) {
    // The text as the session folds it (`memory.check_text`), until its event.
    const text = sent.text.trim().split(/\s+/).join(" ");
    if (entryOf(id)?.text === before && text !== before) {
      const update = (entry) => (entry.id === id ? { ...entry, text, source: "user" } : entry);
      store.memory = { ...store.memory, entries: entries().map(update) };
    }
    if (store.memoryDrafts.get(id) === sent) store.memoryDrafts.delete(id);
    else if (store.memoryDrafts.has(id)) store.memoryDrafts.get(id).base = lines(entryOf(id)?.text);
  }
  changed();
}

// ---------- the page's side ----------

function sync() {
  for (const brick of store.bricks?.bricks ?? []) {
    if (brick.id === PROMPT && prompt) syncPrompt(brick);
    if (brick.id === MEMORY && memory) syncMemory(brick);
  }
}

/** The brick's editor, up to date; `null` for a brick without one. */
export function editorOf(brick) {
  settle();
  if (brick.id === PROMPT) {
    prompt ??= buildPrompt();
    syncPrompt(brick);
    return prompt.root;
  }
  if (brick.id === MEMORY) {
    memory ??= buildMemory();
    syncMemory(brick);
    return memory.root;
  }
  return null;
}

/** The first field of the shown editor, if it has one. */
export function focusEditor() {
  (byId("system-prompt-text") ?? document.querySelector("#memory-list textarea"))?.focus();
}

/** The drawer shows `brickId` (`null`: closed). Left, an editor keeps its drafts only: its
 * confirmation, its last refusal and « Tout effacer » waiting for its « Oui » are over. */
export function editorShown(brickId) {
  if (brickId === shown) return;
  if (shown === PROMPT) promptNote = promptAlert = null;
  if (shown === MEMORY) {
    confirming = false;
    memoryAlert = null;
  }
  shown = brickId;
  sync();
}

export function initBrickEditors(app) {
  ({ store, post, redraw, offerUndo, isOff } = app);
  readDrafts();
}
