// Corrections of 2026-09-30, story 2: the navigation bar shared by the five pages
// (`nav.site-nav`, the same static HTML in each), and its « Affichage » menu: the theme
// (theme.js), the language and the projection mode. One implementation for the seven pages,
// loaded after i18n.js; app.js and mcp.js import it.
//
// - The menu: opened and closed by its face, closed by a click outside it and by Escape (the
//   focus back on its face); `setDisplayMenu(open, returnFocus)` for the page's own chain.
// - The language picker: locked while the conversation is not empty (`language_locked`) or
//   outside `idle`, with the reason written under its row; a choice is an intention
//   (`POST /api/intentions/language`), the page reloads in the new language on success, and a
//   refusal is said under the picker.
// - The projection mode (story 34, lot C C3): every text a notch larger (the ramp × 9/7, in
//   pages.css), on the seven pages, remembered by the browser under `harness_lab.projection`
//   (theme.js applies it before the first render): switched once, every page follows. The reset
//   leaves it, like the panes' layout. A page that lays itself out again on a change
//   (the schemas' wires, the Harnais's stage) listens with `onProjectionChange`.
// - Its state: from `/api/state` (read at load and at each opening of the menu), unless the
//   page gives it itself (`useSessionState()` then `renderLanguagePicker(info)`, app.js: the
//   main screen follows the session's events).

import { announceFloating, closeWhenOtherOpens, trapTab } from "./floating.js";
import { language, ready, t } from "./i18n.js";
import "./nav-fit.js"; // V4: what the bar gives up when its texts do not fit
import { isUnavailable, setUnavailable } from "./reasons.js";

let changing = false; // the intention is on its way: the page reloads on success
let external = false; // the page gives the picker's state (app.js)
let info = null; // {language, language_locked, idle, busy_text}, null while unknown
let onOpen = null;
let offered = false; // unlocked and idle at the last render: a refusal said is then cleared

const $ = (id) => document.getElementById(id);

export const languageChanging = () => changing;

// ---------- the projection mode ----------

const PROJECTION_STORAGE_KEY = "harness_lab.projection";
const projectionListeners = new Set();

export const projectionOn = () => document.documentElement.classList.contains("projection");

function setProjection(on) {
  document.documentElement.classList.toggle("projection", on);
  $("projection-toggle")?.setAttribute("aria-pressed", String(on));
  for (const listener of projectionListeners) listener(on);
}

// `listener(on)` at each change of the mode; called once at once with the current one.
export function onProjectionChange(listener) {
  projectionListeners.add(listener);
  listener(projectionOn());
}

export function toggleProjection() {
  const next = !projectionOn();
  setProjection(next);
  try {
    localStorage.setItem(PROJECTION_STORAGE_KEY, next ? "1" : "0");
  } catch {
    // No storage: the mode lasts until the page is reloaded.
  }
}

function bindProjection() {
  let on = false;
  try {
    on = localStorage.getItem(PROJECTION_STORAGE_KEY) === "1";
  } catch {
    // No storage: the default size.
  }
  setProjection(on);
  $("projection-toggle")?.addEventListener("click", toggleProjection);
}

// The page gives the state (`renderLanguagePicker`); `opened` runs at each opening of the menu
// (the main screen closes its « Volets ▾ » list).
export function useSessionState({ opened = null } = {}) {
  external = true;
  onOpen = opened;
}

export function setDisplayMenu(open, returnFocus = false) {
  const panel = $("display-menu-panel");
  const toggle = $("display-menu-toggle");
  if (!panel || panel.hidden === !open) return;
  panel.hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
  if (open) {
    announceFloating("display-menu"); // D3: one floating panel at a time
    onOpen?.();
    if (!external) refreshState();
    (panel.querySelector("select:not(:disabled), button") ?? toggle).focus();
  } else {
    sayRefusal(null); // said once, in the open menu
    if (returnFocus) toggle.focus();
  }
}

// Lot D (D3, I-16): the keyboard shortcuts' memo. A command in « Affichage » (on every page,
// reachable by keyboard like the menu) opens a modal dialog listing the shortcuts the pages
// really have; closed, the focus goes back to the menu's face. Texts: `common.d3_ui.shortcuts`.
const SHORTCUT_ROWS = 8;
const CLICKABLE_ROWS = 6; // K1: « Ce qui se clique »

function buildShortcuts() {
  const dialog = document.createElement("dialog");
  dialog.id = "shortcuts-dialog";
  dialog.className = "shortcuts-dialog";
  dialog.setAttribute("aria-labelledby", "shortcuts-title");
  const title = document.createElement("h2");
  title.id = "shortcuts-title";
  title.textContent = t("common.d3_ui.shortcuts.title");
  const intro = document.createElement("p");
  intro.className = "shortcuts-intro";
  intro.textContent = t("common.d3_ui.shortcuts.intro");
  const list = document.createElement("dl");
  list.className = "shortcuts-list";
  for (let row = 1; row <= SHORTCUT_ROWS; row += 1) {
    const keys = document.createElement("dt");
    const kbd = document.createElement("kbd");
    kbd.textContent = t(`common.d3_ui.shortcuts.r${row}_keys`);
    keys.append(kbd);
    const what = document.createElement("dd");
    what.textContent = t(`common.d3_ui.shortcuts.r${row}_what`);
    list.append(keys, what);
  }
  // K1: what can be clicked, the same on the seven pages. Texts: `common.k1_ui.clickable`.
  const clickableTitle = document.createElement("h3");
  clickableTitle.className = "clickable-title";
  clickableTitle.textContent = t("common.k1_ui.clickable.title");
  const clickable = document.createElement("dl");
  clickable.className = "shortcuts-list clickable-list";
  for (let row = 1; row <= CLICKABLE_ROWS; row += 1) {
    const name = document.createElement("dt");
    name.textContent = t(`common.k1_ui.clickable.r${row}_name`);
    const what = document.createElement("dd");
    what.textContent = t(`common.k1_ui.clickable.r${row}_what`);
    clickable.append(name, what);
  }
  const close = document.createElement("button");
  close.type = "button";
  close.id = "shortcuts-close";
  close.className = "bar-button";
  close.autofocus = true;
  close.textContent = t("common.d3_ui.shortcuts.close");
  close.addEventListener("click", () => dialog.close());
  dialog.append(title, intro, list, clickableTitle, clickable, close);
  dialog.addEventListener("keydown", (event) => trapTab(event, dialog)); // one control: Tab stays
  dialog.addEventListener("close", () => $("display-menu-toggle")?.focus());
  document.body.append(dialog);
  return dialog;
}

function openShortcuts() {
  setDisplayMenu(false);
  announceFloating("shortcuts");
  const dialog = $("shortcuts-dialog") ?? buildShortcuts();
  if (!dialog.open) dialog.showModal();
  $("shortcuts-close").focus();
}

function addShortcutsCommand() {
  const panel = $("display-menu-panel");
  if (!panel || $("shortcuts-open")) return;
  const row = document.createElement("div");
  row.className = "display-menu-row";
  const button = document.createElement("button");
  button.type = "button";
  button.id = "shortcuts-open";
  button.className = "projection-toggle shortcuts-open";
  button.setAttribute("aria-haspopup", "dialog");
  button.textContent = t("common.d3_ui.shortcuts.open");
  button.addEventListener("click", openShortcuts);
  row.append(button);
  $("display-menu-alert")?.before(row);
  if (!$("display-menu-alert")) panel.append(row);
}

export const displayMenuOpen = () => $("display-menu-panel")?.hidden === false;

function sayRefusal(text) {
  const alert = $("display-menu-alert");
  if (!alert) return;
  alert.textContent = text ?? "";
  alert.hidden = !text;
}

// `next`: `{language, language_locked, idle, busy_text}`, or null when the lock is unknown
// (nothing to offer then).
export function renderLanguagePicker(next = info) {
  info = next;
  const picker = $("language-picker");
  if (!picker) return;
  const code = $("language-picker-code");
  const current = info?.language ?? language();
  if (code && code.textContent !== current.toUpperCase()) code.textContent = current.toUpperCase();
  if (!info) {
    picker.disabled = true;
    setUnavailable(picker, "", { after: picker.closest(".display-menu-row") ?? picker });
    return;
  }
  const locked = Boolean(info.language_locked);
  // A refusal stays until the picker is offered again (the lock lifted, the turn over).
  const available = !locked && info.idle;
  if (available && !offered) sayRefusal(null);
  offered = available;
  if (picker.value !== info.language) picker.value = info.language;
  const busy = info.busy_text || t("common.unavailable_outside_turn");
  const reason = locked ? t("common.language.locked") : info.idle ? "" : busy;
  // D1b: locked or busy, the picker stays focusable (aria-disabled) with its reason written
  // beside it; only the request on its way really disables it.
  picker.disabled = changing;
  setUnavailable(picker, reason, { after: picker.closest(".display-menu-row") ?? picker });
  const title = reason ? "" : t("common.language.help");
  if (!reason) picker.title = title;
  const box = $("language-picker-box");
  if (box) box.title = title;
  picker.setAttribute("aria-label", t("common.language.name"));
}

// A page that does not follow the session's events reads its state again.
async function refreshState() {
  try {
    const body = await (await fetch("/api/state")).json();
    if (external) return;
    renderLanguagePicker(
      body.language
        ? {
            language: body.language,
            language_locked: Boolean(body.language_locked),
            // No `session_state` yet (the diagnostic's pages): idle, the server refusing if not.
            idle: !body.session_state || body.session_state.state === "idle",
            busy_text: body.session_state?.reason_text ?? null,
          }
        : null
    );
  } catch {
    if (!external) renderLanguagePicker(null); // no answer: the lock is unknown
  }
}

async function changeLanguage(event) {
  if (isUnavailable(event.target)) {
    event.target.value = info?.language ?? language();
    return;
  }
  const wanted = event.target.value;
  const current = info?.language ?? language();
  event.target.value = current; // the option shown follows the session until the reload
  if (wanted === current) return;
  changing = true;
  sayRefusal(null);
  renderLanguagePicker();
  try {
    const response = await fetch("/api/intentions/language", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: wanted }),
    });
    if (response.ok) {
      location.reload(); // the page comes back in the new language
      return;
    }
    const detail = await response.json().catch(() => ({}));
    sayRefusal(typeof detail.detail === "string" ? detail.detail : t("common.language.refused"));
  } catch {
    sayRefusal(t("common.language.failed"));
  }
  changing = false;
  renderLanguagePicker();
  if (!external) refreshState(); // the lock or the turn that refused it, read again
}

// Bound at once (a module runs once the page is parsed), before the page's own listeners:
// Escape closes the menu first, and says so (`defaultPrevented`) to the page's chain.
function bind() {
  bindProjection();
  const toggle = $("display-menu-toggle");
  if (!toggle) return;
  toggle.addEventListener("click", () => setDisplayMenu($("display-menu-panel").hidden));
  closeWhenOtherOpens("display-menu", () => setDisplayMenu(false));
  ready.then(addShortcutsCommand);
  document.addEventListener("click", (event) => {
    if (!event.target.closest(".display-menu")) setDisplayMenu(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !displayMenuOpen()) return;
    event.preventDefault();
    setDisplayMenu(false, true);
  });
  $("language-picker")?.addEventListener("change", changeLanguage);
  renderLanguagePicker(null); // its code at once, the picker locked until its state is known
  ready.then(() => {
    renderLanguagePicker();
    if (!external) refreshState();
  });
}

bind();
