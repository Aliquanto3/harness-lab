// The « Autres modèles » tab of the Modèles page.
//
// J3: the two tabs, « LLM » and « Autres modèles ». The open tab is kept in the address
// (`#autres-modeles`; `#llm` or nothing for the LLM tab), so the browser's Back button changes
// tab. Arrow keys move the focus and open the tab (ARIA tabs pattern, as in rag.js).
//
// J4: the content of the second tab. One card per model of `GET /api/other_models`, grouped by
// category, filtered in the page (nothing asked of the server), and the central download: the
// existing `download_model` and `stop` intentions, one download at a time. The session's state
// (progress, « Arrêter ») comes from the diagnostic stream the page already opens: the page
// relays `session_state`, `harness_error` and `effect_applied` here as a `models-stream` event.
// The list is read again at each opening of the tab and when a download starts or ends.
//
// J5: « Rendre actif » on a card whose `activable` is true. A click shows what changes, written
// in the card, and « Confirmer » sends `select_other_model` `{category, id}`; the refusal of the
// server (memory, disk, not idle) is said in the card. Greyed, with its reason beside it, while
// the session is not idle.
//
// J6: an embedding's consequence comes from the server (`consequence_text`: the brick unavailable
// until the rebuild, the dimensions, the rebuild's duration). The active embedding's card offers
// « Reconstruire l'index » (`rebuild_index`, the existing `build_rag_index` intention) while its
// index does not fit; the progress and « Arrêter » follow the session's `index_build` state.
//
// J9: a cloud embedding shows the page's cloud warning instead of the confirmation in the card
// (`cloud-warning-open`, `model.warning`) before « Rendre actif » and before every
// « Reconstruire l'index »; its `consent_id` goes back with the confirmation. J10: once a
// session; what was confirmed (`model.consented`) is asked no more, in the warning or the card.
//
// S20: a card says what the model is and what can be done; its name opens the shared drawer
// (detail-drawer.js) with the rest. « Tout télécharger » (`download_all`) is the server's
// queue: the page draws the `batch` of `/api/other_models` and the `download_batch` position of
// `session_state`. The Décision card of OpenRouter takes its key (`set_provider_key`),
// which stays in the masked field only while it is not saved, and is never shown.

import { ready, t } from "/static/i18n.js";
import { bindSummary, detailItemId, openDetail, refreshDetail } from "/static/detail-drawer.js";
import { icon } from "/static/icons.js";
import { setUnavailable } from "/static/reasons.js";

const TABS = { llm: "llm", "autres-modeles": "other" };
const HASH_OF = { llm: "llm", other: "autres-modeles" };
const ANNOUNCE_EVERY_MS = 10_000; // the progress, said politely, not at each tick
const T = "diagnostic.other_models";
const KEY_CARD = "decision:openrouter"; // S20: the card with the key field
const KEY_PROVIDER = "openrouter";

function tabFromHash() {
  const id = location.hash.replace(/^#/, "");
  return TABS[id] ?? "llm";
}

const view = {
  open: false, // the tab is the one shown
  built: false,
  data: null, // the last answer of `/api/other_models`
  seq: 0, // the newest read: an older answer is dropped
  filters: { category: "", hosting: "", download: "" },
  session: null, // `session_state` of the stream: { state, reason_text, stoppable }
  launching: false, // a « Télécharger » of this page is being sent
  activeKey: null, // the card whose download is in flight (error and stop lines go there)
  notices: new Map(), // card key → { text, error }
  batchError: null, // S20: why « Tout télécharger » (or its « Arrêter ») was refused
  confirming: null, // J5: the key of the card whose « Rendre actif » waits for its confirmation
  rebuildKey: null, // J6: the card whose « Reconstruire l'index » runs (its failure goes there)
  sending: false, // J10: a « Rendre actif » or « Reconstruire » is on its way: one click, one request
  cards: new Map(), // card key → { node, model, signature }
  groups: new Map(), // category id → { section, grid, title }
  lastAnnounce: 0,
  aimed: new URLSearchParams(location.search).get("cible"), // J7: the card a link points at
  savingKey: false, // S20: the key is on its way
  keyBox: null, // S20: its field, built once so that what is typed survives a redraw
  batchSignature: null,
};
const els = {};

// ---------- the tabs (J3) ----------

export function initOtherModels() {
  const list = document.getElementById("models-tabs");
  if (!list) return;
  const buttons = [...list.querySelectorAll('[role="tab"]')];
  let current = null;

  function show(tab, { focus = false } = {}) {
    for (const button of buttons) {
      const on = button.dataset.tab === tab;
      button.setAttribute("aria-selected", String(on));
      button.tabIndex = on ? 0 : -1;
      const panel = document.getElementById(button.getAttribute("aria-controls"));
      if (panel) panel.hidden = !on;
      if (on && focus) button.focus();
    }
    const changed = tab !== current;
    current = tab;
    document.dispatchEvent(new CustomEvent("models-tab", { detail: { tab } }));
    // J4: drawn from here, not from a listener of the page (its script runs after this one).
    view.open = tab === "other";
    if (view.open && changed) refresh();
  }

  // The address is the truth: a click only writes it, `hashchange` shows the tab.
  function open(tab, options) {
    if (HASH_OF[tab] === location.hash.replace(/^#/, "")) {
      show(tab, options);
      return;
    }
    pendingFocus = Boolean(options?.focus);
    location.hash = HASH_OF[tab];
  }
  let pendingFocus = false;

  for (const button of buttons) {
    button.addEventListener("click", () => open(button.dataset.tab));
    button.addEventListener("keydown", (event) => {
      const at = buttons.indexOf(button);
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: buttons.length - 1 }[event.key];
      if (to === undefined) return;
      event.preventDefault();
      open(buttons[(to + buttons.length) % buttons.length].dataset.tab, { focus: true });
    });
  }
  window.addEventListener("hashchange", () => {
    // Another anchor (the skip link's `#main-content`) leaves the open tab as it is.
    const id = location.hash.replace(/^#/, "");
    if (id && !(id in TABS)) return;
    show(tabFromHash(), { focus: pendingFocus });
    pendingFocus = false;
  });
  show(tabFromHash());
}

// ---------- the content (J4) ----------

function node(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined) n.textContent = text;
  return n;
}

function busy() {
  return view.launching || view.session?.state === "download";
}

async function refresh() {
  const mine = ++view.seq;
  await ready;
  const root = document.getElementById("other-models-root");
  if (!root) return;
  if (!view.built) root.replaceChildren(node("p", "models-zone-note loading-note", t(`${T}.cards.loading`)));
  let data;
  try {
    const response = await fetch("/api/other_models");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    data = await response.json();
  } catch {
    if (mine === view.seq && !view.built) showLoadError(root);
    return;
  }
  if (mine !== view.seq) return;
  view.data = data;
  if (!view.built) build(root);
  apply();
}

function showLoadError(root) {
  const box = node("div", "models-zone-note");
  const text = node("p", "", t(`${T}.cards.load_failed`));
  text.setAttribute("role", "alert");
  const retry = node("button", "button-secondary", t(`${T}.cards.retry`));
  retry.type = "button";
  retry.addEventListener("click", () => refresh());
  box.append(text, retry);
  root.replaceChildren(box);
}

// The frame, built once: the filters, the groups, the section of the undeclared files.
function build(root) {
  view.built = true;
  const filters = node("div", "om-filters");
  filters.setAttribute("role", "search");
  filters.setAttribute("aria-label", t(`${T}.filters.name`));
  els.category = segmented(filters, "category", t(`${T}.filters.category`));
  els.hosting = segmented(filters, "hosting", t(`${T}.filters.hosting`), [
    ["", t(`${T}.filters.all`)],
    ["local", t(`${T}.filters.local`)],
    ["network", t(`${T}.filters.network`)],
  ]);
  els.download = segmented(filters, "download", t(`${T}.filters.download`), [
    ["", t(`${T}.filters.all`)],
    ["downloaded", t(`${T}.filters.downloaded`)],
    ["to_download", t(`${T}.filters.to_download`)],
  ]);
  els.status = node("p", "om-status");
  els.status.setAttribute("role", "status");
  els.status.setAttribute("aria-live", "polite");
  filters.append(els.status);

  els.empty = node("p", "models-zone-note", t(`${T}.filters.empty`));
  els.empty.hidden = true;
  els.groups = node("div", "om-groups");
  els.undeclared = node("details", "om-undeclared");
  els.undeclared.hidden = true;
  els.live = node("p", "visually-hidden");
  els.live.setAttribute("role", "status");
  els.live.setAttribute("aria-live", "polite");
  els.batch = node("div", "om-batch");
  root.replaceChildren(els.batch, filters, els.empty, els.groups, els.undeclared, els.live);
}

function segmented(parent, name, label, options = []) {
  const field = node("div", "field");
  field.setAttribute("role", "group");
  const caption = node("span", "", label);
  caption.id = `om-filter-${name}-label`;
  field.setAttribute("aria-labelledby", caption.id);
  const box = node("span", "segmented");
  box.dataset.filter = name;
  field.append(caption, box);
  parent.append(field);
  box.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    view.filters[name] = button.dataset.value;
    for (const other of box.querySelectorAll("button")) {
      other.setAttribute("aria-pressed", String(other === button));
    }
    applyFilters();
  });
  if (options.length) setOptions(box, options, view.filters[name]);
  return box;
}

function setOptions(box, options, value) {
  box.replaceChildren(
    ...options.map(([id, label]) => {
      const button = node("button", "", label);
      button.type = "button";
      button.dataset.value = id;
      button.setAttribute("aria-pressed", String(id === value));
      return button;
    })
  );
}

function apply() {
  const { categories, models, undeclared } = view.data;
  // The category chips, with their counts (the whole registry, not the filtered cards).
  const chip = (label, count) => t(`${T}.filters.chip`, { label, count });
  const focused = els.category.contains(document.activeElement) ? document.activeElement.dataset.value : null;
  setOptions(
    els.category,
    [["", chip(t(`${T}.filters.all_categories`), models.length)], ...categories.map((c) => [c.id, chip(c.label_text, c.count)])],
    view.filters.category
  );
  if (focused !== null) els.category.querySelector(`button[data-value="${CSS.escape(focused)}"]`)?.focus();
  // One group by category, in the registry's order.
  for (const category of categories) {
    let group = view.groups.get(category.id);
    if (!group) {
      const section = node("section", "om-group");
      const title = node("h3", "om-group-title");
      title.id = `om-group-${category.id}`;
      section.setAttribute("aria-labelledby", title.id);
      const grid = node("ul", "om-grid");
      section.append(title, grid);
      group = { section, grid, title };
      view.groups.set(category.id, group);
    }
    group.title.textContent = `${category.label_text} · ${t(`${T}.cards.group_count`, { count: category.count })}`;
    // Moved only when not in place: moving a node takes the focus out of it.
    if (group.section.parentNode !== els.groups) els.groups.append(group.section);
  }
  // The cards: one node by key, drawn again only when what it shows changed.
  const keys = new Set(models.map((m) => m.key));
  for (const [key, card] of view.cards) {
    if (!keys.has(key)) {
      card.node.remove();
      view.cards.delete(key);
    }
  }
  for (const model of models) {
    let card = view.cards.get(model.key);
    if (!card) {
      card = { node: node("li", "om-card"), model, signature: null };
      card.node.dataset.key = model.key;
      view.cards.set(model.key, card);
    }
    card.model = model;
    const grid = view.groups.get(model.category)?.grid;
    if (grid && card.node.parentNode !== grid) grid.append(card.node);
  }
  const downloading = models.find((m) => m.state === "downloading");
  if (downloading) view.activeKey = downloading.key;
  else if (!view.launching) view.activeKey = null;
  drawCards();
  renderUndeclared(undeclared);
  applyFilters();
  refreshOwnDetail();
  aimAtCard();
}

// J7: a link of a brick or of the RAG workshop (`?cible=<download target>`) opens the tab on
// its card: scrolled to, marked for the eye, its detail open (once; S20). Called after the tab
// is shown, since a change of tab closes the drawer.
function aimAtCard() {
  if (!view.aimed) return;
  const card = [...view.cards.values()].find((c) => c.model.download_target === view.aimed);
  view.aimed = null;
  if (!card) return;
  card.aimed = true;
  card.node.classList.add("is-aimed");
  card.node.scrollIntoView({ block: "center" });
  const name = card.node.querySelector(".om-open");
  name.focus({ preventScroll: true });
  openCard(card.model.key, name);
}

// ---------- the drawer (S20) ----------

function shownKeys() {
  return [...els.groups.querySelectorAll(".om-card")].filter((li) => !li.hidden).map((li) => li.dataset.key);
}

function detailItems() {
  return shownKeys().map((key) => {
    const { model } = view.cards.get(key);
    return {
      id: `om:${key}`,
      title: model.name_text,
      summary: model.role_text,
      content: () => detailBody(view.cards.get(key)),
    };
  });
}

function openCard(key, opener) {
  openDetail(detailItems, shownKeys().indexOf(key), opener);
}

function refreshOwnDetail() {
  if (detailItemId()?.startsWith("om:")) refreshDetail(detailItems);
}

function drawCards() {
  const stoppable = view.session?.stoppable === true;
  const locked = busy();
  const failed = view.data?.batch?.summary?.failed_keys ?? [];
  let drawn = false;
  for (const card of view.cards.values()) {
    const idle = view.session?.state === "idle";
    const confirming = view.confirming === card.model.key;
    const rebuilding = card.model.rebuild_index && view.session?.state === "index_build" ? view.session.reason_text ?? "" : null;
    const batchFailed = failed.includes(card.model.key);
    const keyState = card.model.key === KEY_CARD ? [view.savingKey, view.session?.state] : null;
    const signature = JSON.stringify([card.model, view.notices.get(card.model.key) ?? null, locked, stoppable, idle, confirming, rebuilding, batchFailed, keyState]);
    if (signature === card.signature) continue;
    card.signature = signature;
    drawCard(card, stoppable, locked);
    drawn = true;
  }
  drawBatch();
  if (drawn) refreshOwnDetail();
  updateProgress(false);
}

function factList(model, full) {
  const facts = node("ul", "om-facts");
  const fact = (text) => facts.append(node("li", "", text));
  if (model.price_text) fact(model.price_text); // J9: no file, a price
  else fact(model.files_mb === null ? t(`${T}.cards.size_none`) : t(`${T}.cards.size`, { size: model.files_mb }));
  if (full) {
    if (model.hosting === "local") {
      fact(
        model.ram_mb === null
          ? t(`${T}.cards.ram_none`)
          : t(model.ram_source === "target" ? `${T}.cards.ram_target` : `${T}.cards.ram_indicative`, { ram: model.ram_mb })
      );
    }
    fact(model.license ? t(`${T}.cards.license`, { license: model.license }) : t(`${T}.cards.license_none`));
  }
  const hosting = node("li", "om-hosting");
  if (model.hosting === "cloud") {
    hosting.append(icon("cloud"), t(`${T}.cards.hosting_cloud`, { provider: model.provider_text ?? "" }));
  } else {
    hosting.append(icon("laptop"), t(`${T}.cards.hosting_local`));
  }
  facts.append(hosting);
  return facts;
}

// The state, the actions and what is said about them: the same on the card and in its detail.
function fillActions(el, card, stoppable, locked) {
  const { model } = card;
  const foot = node("div", "om-foot");
  foot.append(node("span", "om-state", t(`${T}.cards.state.${model.state}`)));
  const action = `om-action:${model.key}`; // « Télécharger » and « Arrêter » keep the focus
  let downloadButton = null;
  let reason = null;
  if (model.state === "downloading") {
    if (stoppable) {
      const stop = node("button", "button-secondary om-stop", t(`${T}.cards.stop`));
      stop.type = "button";
      stop.dataset.focusKey = action;
      stop.setAttribute("aria-label", t(`${T}.cards.stop_named`, { name: model.name_text }));
      stop.addEventListener("click", () => stopDownload(model));
      foot.append(stop);
    }
  } else if ((model.state === "to_download" || model.state === "unavailable") && model.download_target) {
    downloadButton = node("button", "button-primary om-download", t(`${T}.cards.download`));
    downloadButton.type = "button";
    downloadButton.dataset.focusKey = action;
    downloadButton.setAttribute("aria-label", t(`${T}.cards.download_named`, { name: model.name_text }));
    downloadButton.addEventListener("click", () => startDownload(model));
    foot.append(downloadButton);
  } else if (model.state === "to_download") {
    // Nothing to press: the registry says how it gets there.
    reason = model.reason_text || t(`${T}.cards.no_target`);
  } else if (model.state === "unavailable") {
    reason = model.reason_text;
  }

  el.append(foot);
  if (model.state === "downloading") {
    const progress = node("p", "om-progress", progressText(model));
    progress.dataset.progress = "";
    el.append(progress);
  }
  // J5: the warning of an active card (an id removed from the configuration) and the line of a
  // model nothing serves yet are written too, not only the reason of an unavailable one.
  if (!reason && model.state !== "downloading" && model.reason_text) reason = model.reason_text;
  if (reason) el.append(node("p", "om-reason", reason));
  if (model.activable) drawActivation(card, foot, el);
  if (model.rebuild_index) drawRebuild(model, foot, el, stoppable);
  let notice = view.notices.get(model.key);
  if (!notice && view.data.batch?.summary?.failed_keys.includes(model.key)) {
    notice = { text: t(`${T}.cards.batch_failed`), error: true };
  }
  if (notice) {
    const line = node("p", `om-notice${notice.error ? " is-error" : ""}`, notice.text);
    line.setAttribute("role", notice.error ? "alert" : "status");
    el.append(line);
  }
  // « Télécharger » greyed, with its reason written beside it: the registry's (an extra or a
  // token missing), else the download already running.
  if (downloadButton && model.state === "unavailable") {
    setUnavailable(downloadButton, model.reason_text || t(`${T}.cards.no_target`));
  } else if (downloadButton && locked) {
    setUnavailable(downloadButton, t(`${T}.cards.busy`));
  }
}

function detailBody(card) {
  const { model } = card;
  const el = node("div", `om-detail is-${model.state}`);
  // The role is the drawer's first line (`summary`).
  if (model.publisher_text) el.append(node("p", "om-publisher", model.publisher_text));
  el.append(node("p", "om-used", t(`${T}.cards.used_by`, { list: model.used_by.map((u) => u.label_text).join(" ; ") })));
  el.append(factList(model, true));
  fillActions(el, card, view.session?.stoppable === true, busy());
  return el;
}

function drawCard(card, stoppable, locked) {
  const { model } = card;
  const el = card.node;
  const active = el.contains(document.activeElement) ? document.activeElement : null;
  const caret = active && typeof active.selectionStart === "number" ? [active.selectionStart, active.selectionEnd] : null;
  el.className = `om-card is-${model.state}${model.hosting === "cloud" ? " is-cloud" : ""}`;
  el.classList.toggle("is-aimed", card.aimed === true); // J7: kept through the redraws
  el.dataset.state = model.state;
  el.dataset.hosting = model.hosting;
  el.dataset.category = model.category;

  const head = node("div", "om-head");
  const title = node("h4", "om-name");
  const name = node("button", "om-open", model.name_text);
  name.type = "button";
  name.dataset.focusKey = `om:${model.key}`;
  name.setAttribute("aria-haspopup", "dialog");
  name.addEventListener("click", () => openCard(model.key, name));
  bindSummary(name, model.role_text);
  title.append(name);
  head.append(title);
  if (model.publisher_text) head.append(node("span", "om-publisher", model.publisher_text));

  el.replaceChildren(head, factList(model, false));
  fillActions(el, card, stoppable, locked);
  if (model.key === KEY_CARD) el.append(keyField(model));
  // The focus stays in the card that had it: on the same node when it is kept (the key's
  // field) or is the name; else on « Arrêter », an action, the name (decision 8).
  if (!active) return;
  const target = el.contains(active)
    ? active
    : active.classList.contains("om-open")
      ? name
      : (el.querySelector(".om-stop") ?? el.querySelector(".om-foot button, .om-confirm button") ?? name);
  target.focus({ preventScroll: true });
  if (caret && target === active) target.setSelectionRange(...caret);
}

// S20: the key of OpenRouter's decision API, the same as the LLM tab's card.
function keyField(model) {
  if (!view.keyBox) {
    const box = node("div", "om-key");
    const label = node("label", "om-key-label", t("diagnostic.key.label", { provider: "OpenRouter" }));
    label.htmlFor = "om-openrouter-key";
    const input = node("input", "field-input");
    input.id = "om-openrouter-key";
    input.type = "password";
    input.autocomplete = "off";
    const save = node("button", "button-secondary om-key-save", t("diagnostic.key.save"));
    save.type = "button";
    save.addEventListener("click", () => saveKey());
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && save.getAttribute("aria-disabled") !== "true") saveKey();
    });
    const row = node("div", "om-key-row");
    row.append(input, save);
    const source = node("p", "om-help om-key-source");
    box.append(label, row, source, node("p", "om-help", t(`${T}.cards.key_shared`)));
    view.keyBox = { box, input, save, source };
  }
  const { box, input, save, source } = view.keyBox;
  // AD-20: the variable's name only; a key typed here comes first.
  const env = model.key_env;
  input.placeholder = env
    ? t("diagnostic.key.from_env", { env })
    : t(model.state === "available" ? "diagnostic.key.saved" : "diagnostic.key.placeholder");
  source.hidden = !env;
  source.textContent = env ? t("diagnostic.key.env_source", { env }) : "";
  const state = view.session?.state;
  // The server refuses outside `idle` (and the diagnostic): said before the click.
  queueMicrotask(() =>
    setUnavailable(save, view.savingKey ? t("diagnostic.key.saving") : state && !["idle", "diagnostic"].includes(state) ? t(`${T}.cards.make_active_not_idle`) : "")
  );
  return box;
}

// J5: « Rendre actif », then the consequence written before « Confirmer ».
function drawActivation(card, foot, el) {
  const { model } = card;
  if (view.confirming === model.key) {
    const box = node("div", "om-confirm");
    box.append(node("p", "om-consequence", model.consequence_text ?? t(`${T}.cards.make_active_consequence`)));
    const ok = node("button", "button-primary om-confirm-yes", t(`${T}.cards.make_active_confirm`));
    ok.type = "button";
    ok.addEventListener("click", () => makeActive(model));
    const no = node("button", "button-secondary om-confirm-no", t(`${T}.cards.make_active_cancel`));
    no.type = "button";
    no.addEventListener("click", () => {
      view.confirming = null;
      drawCards();
    });
    box.append(ok, no);
    el.append(box);
    return;
  }
  const button = node("button", "button-secondary om-activate", t(`${T}.cards.make_active`));
  button.type = "button";
  button.setAttribute("aria-label", t(`${T}.cards.make_active_named`, { name: model.name_text }));
  button.addEventListener("click", () => {
    if (button.getAttribute("aria-disabled") === "true") return;
    if (model.consented) {
      makeActive(model);
      return;
    }
    if (model.warning) {
      askCloud(model, button, () => makeActive(model, confirmed(model)));
      return;
    }
    view.confirming = model.key;
    view.notices.delete(model.key);
    drawCards();
  });
  foot.append(button);
  // J10: nothing is asked any more, so what the click changes is read before it.
  if (model.consented && model.consequence_text) el.append(node("p", "om-reason om-consented", model.consequence_text));
  if (view.session?.state !== "idle" || busy()) {
    setUnavailable(button, t(`${T}.cards.make_active_not_idle`));
  }
}

// J9: what leaves the workstation, in the page's cloud warning; nothing is sent before it is
// confirmed.
function askCloud(model, opener, confirm) {
  document.dispatchEvent(new CustomEvent("cloud-warning-open", { detail: { warning: model.warning, opener, confirm } }));
}

const confirmed = (model) => ({ acknowledged: true, consent_id: model.warning.consent_id });

// One request at a time, whatever the clicks: a second one would be refused, and its refusal
// shown while the first goes on.
async function once(action) {
  if (view.sending) return;
  view.sending = true;
  try {
    await action();
  } finally {
    view.sending = false;
  }
}

const makeActive = (model, consent = {}) => once(() => sendActive(model, consent));
const rebuild = (model, consent = {}) => once(() => sendRebuild(model, consent));

async function sendActive(model, consent) {
  const answer = await send("/api/intentions/select_other_model", { category: model.category, id: model.key.split(":", 2)[1], ...consent });
  view.confirming = null;
  if (answer.ok) {
    view.notices.set(model.key, { text: answer.message ?? "", error: false });
  } else {
    view.notices.set(model.key, { text: answer.detail, error: true });
  }
  await refresh();
  drawCards();
}

// J6: « Reconstruire l'index » on the active embedding's card, then its progress and « Arrêter ».
function drawRebuild(model, foot, el, stoppable) {
  if (view.session?.state === "index_build") {
    if (stoppable) {
      const stop = node("button", "button-secondary om-stop", t(`${T}.cards.stop`));
      stop.type = "button";
      stop.addEventListener("click", () => stopDownload(model));
      foot.append(stop);
    }
    const progress = node("p", "om-progress om-rebuild-progress", view.session.reason_text ?? "");
    progress.setAttribute("role", "status");
    el.append(progress);
    return;
  }
  const button = node("button", "button-primary om-rebuild", t(`${T}.cards.rebuild_index`));
  button.type = "button";
  button.setAttribute("aria-label", t(`${T}.cards.rebuild_index_named`, { name: model.name_text }));
  button.addEventListener("click", () => {
    if (button.getAttribute("aria-disabled") === "true") return;
    if (model.warning) askCloud(model, button, () => rebuild(model, confirmed(model)));
    else rebuild(model);
  });
  foot.append(button);
  el.append(node("p", "om-reason", t(`${T}.cards.rebuild_index_note`)));
  if (view.session?.state !== "idle" || busy()) {
    setUnavailable(button, t(`${T}.cards.make_active_not_idle`));
  }
}

async function sendRebuild(model, consent) {
  view.notices.delete(model.key);
  view.rebuildKey = model.key;
  const answer = await send("/api/intentions/build_rag_index", consent);
  if (!answer.ok) {
    view.rebuildKey = null;
    view.notices.set(model.key, { text: answer.detail, error: true });
    await refresh(); // the warning to confirm may have changed
  }
  drawCards();
}

function progressText(model) {
  return view.session?.state === "download" && view.session.reason_text ? view.session.reason_text : (model.reason_text ?? "");
}

// The figures of the card downloading, in place; said politely at most every ten seconds.
function updateProgress(announce) {
  const card = view.activeKey && view.cards.get(view.activeKey);
  const line = card?.node.querySelector("[data-progress]");
  if (!line) return;
  const text = progressText(card.model);
  const inDrawer = detailItemId() === `om:${card.model.key}` ? document.querySelector("#detail-drawer [data-progress]") : null;
  const band = els.batch?.querySelector("[data-batch-progress]");
  for (const other of [line, inDrawer, band]) {
    if (other && other.textContent !== text) other.textContent = text;
  }
  const now = Date.now();
  if (announce && els.live && text && now - view.lastAnnounce >= ANNOUNCE_EVERY_MS) {
    view.lastAnnounce = now;
    els.live.textContent = text;
  }
}

function matches(model) {
  const f = view.filters;
  if (f.category && model.category !== f.category) return false;
  if (f.hosting === "local" && model.hosting !== "local") return false;
  if (f.hosting === "network" && model.hosting !== "cloud") return false;
  // « Téléchargés »: a local model ready to run; « À télécharger »: still to fetch or on its way.
  // An unavailable model, and a cloud one (nothing to download), appear under « Tous » only.
  const downloaded = model.hosting === "local" && (model.state === "active" || model.state === "available");
  const toDownload = model.state === "to_download" || model.state === "downloading";
  if (f.download === "downloaded" && !downloaded) return false;
  if (f.download === "to_download" && !toDownload) return false;
  return true;
}

function applyFilters() {
  if (!view.built || !view.data) return;
  let shown = 0;
  for (const card of view.cards.values()) {
    const on = matches(card.model);
    card.node.hidden = !on;
    if (on) shown += 1;
  }
  for (const group of view.groups.values()) {
    group.section.hidden = ![...group.grid.children].some((li) => !li.hidden);
  }
  els.empty.hidden = shown > 0;
  refreshOwnDetail();
  els.status.textContent = t(`${T}.filters.status`, { count: shown, total: view.data.models.length });
}

function renderUndeclared(files) {
  const box = els.undeclared;
  box.hidden = files.length === 0;
  if (!files.length) return;
  const items = node("ul", "om-undeclared-list");
  for (const file of files) {
    const li = node("li", "", `${t(`${T}.undeclared.item`, { role: file.role_text ?? file.role, size: file.size_mb })} `);
    li.append(node("code", "om-path", file.path));
    items.append(li);
  }
  const open = box.open;
  box.replaceChildren(node("summary", "", t(`${T}.undeclared.title`, { count: files.length })), node("p", "om-help", t(`${T}.undeclared.help`)), items);
  box.open = open;
}

// ---------- the actions ----------

async function send(path, body) {
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    let answer = null;
    try {
      answer = await response.json();
    } catch {
      /* no body */
    }
    const detail = typeof answer?.detail === "string" ? answer.detail : null;
    const message = typeof answer?.message_text === "string" ? answer.message_text : null;
    return { ok: response.ok, message, detail: detail ?? (response.ok ? null : t(`${T}.cards.request_refused`)) };
  } catch {
    return { ok: false, detail: t(`${T}.cards.request_failed`) };
  }
}

async function startDownload(model) {
  if (busy()) return;
  view.batchError = null;
  view.launching = true;
  view.activeKey = model.key;
  view.notices.delete(model.key);
  drawCards();
  const answer = await send("/api/intentions/download_model", { target: model.download_target });
  if (!answer.ok) {
    view.notices.set(model.key, { text: answer.detail, error: true });
    view.activeKey = null;
  } else {
    await refresh(); // the card says « Téléchargement en cours » now
  }
  view.launching = false;
  drawCards();
}

async function stopDownload(model) {
  const answer = await send("/api/intentions/stop", {});
  if (!answer.ok) {
    if (model) view.notices.set(model.key, { text: answer.detail, error: true });
    else view.batchError = answer.detail;
    drawCards();
  }
}

// ---------- « Tout télécharger » (S20) ----------

// U15: what « Arrêter » does to the file under way, said before the start and beside « Arrêter ».
const STOP_NOTE_ID = "om-batch-stop-note";

function stopNote() {
  const note = node("p", "om-batch-note", t(`${T}.cards.batch_stop_note`));
  note.id = STOP_NOTE_ID;
  return note;
}

function drawBatch() {
  const batch = view.data?.batch;
  if (!view.built || !batch) return;
  const running = view.session?.state === "download" && batch.progress;
  const stoppable = view.session?.stoppable === true;
  const signature = JSON.stringify([batch, view.batchError, Boolean(running), stoppable, busy()]);
  if (signature === view.batchSignature) return;
  view.batchSignature = signature;
  const focused = els.batch.contains(document.activeElement) ? document.activeElement : null;
  const parts = [];
  if (running) {
    const position = node("p", "om-batch-position", batch.progress.position_text);
    position.setAttribute("role", "status");
    const line = node("p", "om-progress", view.session.reason_text ?? "");
    line.dataset.batchProgress = "";
    parts.push(position, line);
    if (stoppable) {
      const stop = node("button", "button-secondary om-batch-stop", t(`${T}.cards.stop`));
      stop.type = "button";
      stop.setAttribute("aria-label", t(`${T}.cards.batch_stop_named`));
      stop.setAttribute("aria-describedby", STOP_NOTE_ID);
      stop.addEventListener("click", () => stopDownload(null));
      parts.push(stop, stopNote());
    }
  } else {
    if (batch.summary) {
      const summary = node("p", `om-notice om-batch-summary${batch.summary.failed_keys.length ? " is-error" : ""}`, batch.summary.text);
      summary.setAttribute("role", batch.summary.failed_keys.length ? "alert" : "status");
      parts.push(summary);
    }
    if (batch.count) {
      const all = node("button", "button-primary om-batch-start", t(`${T}.cards.batch_start`));
      all.type = "button";
      all.setAttribute("aria-describedby", STOP_NOTE_ID);
      all.addEventListener("click", () => startAll());
      parts.push(node("p", "om-batch-header", batch.header_text), all, stopNote());
    }
  }
  if (view.batchError) {
    const error = node("p", "om-notice is-error", view.batchError);
    error.setAttribute("role", "alert");
    parts.push(error);
  }
  if (batch.excluded.length) {
    // Folded, so that the cards stay in sight; kept open through the redraws.
    const box = node("details", "om-batch-out");
    box.open = els.batch.querySelector(".om-batch-out")?.open ?? false;
    const list = node("ul", "om-batch-excluded");
    for (const item of batch.excluded) {
      list.append(node("li", "", t(`${T}.cards.batch_excluded_item`, { name: item.name_text, reason: item.reason_text })));
    }
    box.append(node("summary", "", t(`${T}.cards.batch_excluded`, { count: batch.excluded.length })), list);
    parts.push(box);
  }
  els.batch.hidden = parts.length === 0;
  els.batch.replaceChildren(...parts);
  const button = els.batch.querySelector(".om-batch-start");
  if (button && busy()) {
    setUnavailable(button, t(`${T}.cards.busy`)); // as each card's « Télécharger »
  }
  if (focused) els.batch.querySelector(focused.tagName === "SUMMARY" ? "summary" : "button")?.focus();
}

async function startAll() {
  if (busy()) return;
  view.launching = true; // a second click sends nothing
  view.batchError = null;
  view.notices.clear();
  drawCards();
  const answer = await send("/api/intentions/download_all", {});
  if (!answer.ok) view.batchError = answer.detail;
  await refresh();
  view.launching = false;
  drawCards();
}

// ---------- the OpenRouter key (S20) ----------

// The key goes out in this request and the field is empty before it does; no message repeats it.
// Refused, it goes back to the masked field (its value only, never the markup), so that it need
// not be typed again; saved, nothing of it stays in the page.
async function saveKey() {
  const { input } = view.keyBox;
  const key = input.value.trim();
  if (!key || view.savingKey) return;
  input.value = "";
  view.savingKey = true;
  view.notices.delete(KEY_CARD);
  drawCards();
  const answer = await send("/api/intentions/set_provider_key", { provider: KEY_PROVIDER, key });
  view.notices.set(KEY_CARD, { text: (answer.ok ? answer.message : answer.detail) ?? "", error: !answer.ok });
  view.savingKey = false;
  if (!answer.ok && !input.value) input.value = key;
  await refresh();
  drawCards();
  // The LLM tab reads the provider's key and list again.
  if (answer.ok) document.dispatchEvent(new CustomEvent("provider-key-saved", { detail: { provider: KEY_PROVIDER } }));
}

// ---------- the stream (relayed by the page) ----------

// The place in the queue running: « Tout télécharger »'s, or « Tout installer »'s (U6).
const placeOf = (session) => {
  const at = session?.download_batch ?? session?.setup;
  return at ? `${at.phase ?? ""}${at.index}` : undefined;
};

document.addEventListener("models-stream", (event) => {
  const { kind, payload, live } = event.detail;
  if (kind === "session_state") {
    const before = view.session?.state;
    const position = placeOf(view.session);
    view.session = payload;
    // The download ended (here or elsewhere, tab open or not): no card is « in flight » now.
    if (before === "download" && payload.state !== "download" && !view.launching) view.activeKey = null;
    drawCards();
    updateProgress(true);
    // A download started or ended, here or elsewhere (the RAG workshop): the list is read again.
    // S20: « Tout télécharger » going to its next model too.
    if (live && view.open && ((payload.state === "download") !== (before === "download") || placeOf(payload) !== position)) refresh();
    // J6: an index build ended: the active embedding's card is « Actif » without the button now.
    if (live && view.open && before === "index_build" && payload.state !== "index_build") {
      refresh();
      view.rebuildKey = null;
    }
    return;
  }
  // J6: the failure or the stop of « Reconstruire l'index » is written on its card.
  if (live && view.rebuildKey && kind === "harness_error") {
    view.notices.set(view.rebuildKey, { text: [payload.message_text, payload.effect_text].filter(Boolean).join(" "), error: true });
    drawCards();
    return;
  }
  // A replayed line of the journal is no news; and a line goes on a card only while its download
  // runs (the failure and the stop are written before the session goes back to `idle`).
  // S20: during « Tout télécharger », a failure is said by the queue's outcome (`batch`), so that
  // it cannot land on the next model's card.
  if (!live || !view.activeKey || !busy() || view.session?.download_batch || view.session?.setup) return;
  if (kind === "harness_error") {
    // The cause may name a folder or an address: it stays in the event log (decision 10).
    const text = [payload.message_text, t(`${T}.cards.failed_detail`)].filter(Boolean).join(" ");
    view.notices.set(view.activeKey, { text, error: true });
  } else if (kind === "effect_applied" && payload.effect === "model_download_stopped") {
    view.notices.set(view.activeKey, { text: (payload.lines ?? []).join(" ") || t(`${T}.cards.stopped`), error: false });
  } else {
    return;
  }
  drawCards();
});

initOtherModels();
