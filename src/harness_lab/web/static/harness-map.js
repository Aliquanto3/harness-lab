// The harness map (V1.4-2, K7, U13): the bricks in the paper's 7 subsystems, laid out along a
// turn: security above, then context, model, actions, the loop under them, extensibility below.
//
// - The brick's subsystem, roles, discipline, summary and module come from the session
//   (`bricks_changed`, `scenario_changed`, AD-1); this file only lays them out.
// - The legend is a filter (`aria-pressed`): the bricks of another role are dimmed, never removed.
// - A click on a brick fills the side panel and gives it the focus; Échap (or its cross) closes
//   it and gives the focus back to the brick; a second Échap closes the map.
import { el } from "./dom.js";
import { has, t } from "./i18n.js";
import { icon } from "./icons.js";

const MAP = "main.harness_map";
const HARNESS_CORE = ["loop", "llm", "orchestration"]; // subsystems the harness core fills
const FILTERS = [
  { id: "all", icon: "grid" },
  { id: "guide", icon: "flag" },
  { id: "sensor", icon: "eye" },
  { id: "capability", icon: "plus" },
];
const ROLE_ICONS = Object.fromEntries(FILTERS.map((f) => [f.id, f.icon]));

const $ = (id) => document.getElementById(id);

let host = null; // { bricks(), scenarios(), openBrick(id) }, given by the page
let origin = null; // what opened the map, where the focus goes back
let filter = "all";
let selected = null; // the id of the brick the side panel tells
let drawn = []; // the session's payloads the open map was drawn from
// K7: « Tout afficher » is the page's choice (kept while the page lives), not the session's.
let showAll = false;

const rolesOf = (brick) => (brick.roles.length ? brick.roles : ["capability"]);
// A model that always reasons keeps its brick on, whatever `wanted` (`always_text`, story 13).
const isOff = (brick) => !(brick.always_text || (brick.wanted && brick.available));
const isOffPath = (brick) => !showAll && !brick.first_module;
const brickOf = (id) => host.bricks().find((b) => b.id === id);
const brickButton = (id) => [...document.querySelectorAll(".harness-map-brick")].find((b) => b.dataset.brick === id);

// K7: a brick is named once the first module of the path shown that turns it on is done
// (`scenario_changed.modules_done`, computed by the session), or when it is on; before that,
// its place is empty. The core's bricks stay named, and so does a brick no module of the path
// lights (no module will reveal it: the map says it is outside this path).
function isDiscovered(brick) {
  if (showAll || !brick.first_module || HARNESS_CORE.includes(brick.subsystem)) return true;
  if (!isOff(brick)) return true;
  return (host.scenarios()?.modules_done ?? []).includes(brick.first_module);
}

function moduleText(brick) {
  const title = host.scenarios()?.program?.modules?.[brick.first_module - 1]?.title_text;
  const n = brick.first_module;
  return title ? t(`${MAP}.detail.module_value`, { n, title }) : t(`${MAP}.detail.module_number`, { n });
}

// ---------- the map ----------

function brickNode(brick) {
  const button = el("button", "harness-map-brick");
  button.type = "button";
  button.dataset.brick = brick.id;
  button.setAttribute("aria-controls", "harness-map-detail");
  button.addEventListener("click", () => openPanel(brick.id));
  if (!isDiscovered(brick)) {
    // An empty place, told in words (a dashed outline is only its look).
    button.classList.add("is-empty");
    button.append(el("span", "harness-map-name", t(`${MAP}.k7_to_discover`, { n: brick.first_module })));
    return button;
  }
  const roles = rolesOf(brick);
  button.dataset.discipline = brick.category;
  button.dataset.roles = roles.join(" ");
  const marks = el("span", "harness-map-role");
  marks.append(...roles.map((role) => icon(ROLE_ICONS[role])));
  const notes = el("span", "harness-map-notes");
  notes.append(el("span", "harness-map-role-name", t(`${MAP}.roles.${roles.join("_")}`)));
  if (isOff(brick)) {
    button.classList.add("is-off");
    notes.append(el("span", "harness-map-state", t(`${MAP}.off_badge`)));
  }
  if (isOffPath(brick)) {
    button.classList.add("is-off-path");
    notes.append(el("span", "harness-map-off-path", t(`${MAP}.k7_off_path`)));
  }
  button.append(marks, el("span", "harness-map-name", brick.label_text), notes);
  return button;
}

function zone(id) {
  const box = el("section", "harness-map-box");
  box.dataset.subsystem = id;
  const head = el("div", "harness-map-box-head");
  const title = el("h4", "harness-map-box-title", t(`${MAP}.subsystems.${id}`));
  title.id = `harness-map-zone-${id}`;
  box.setAttribute("aria-labelledby", title.id);
  head.append(title);
  box.append(head);
  if (id === "loop") {
    box.prepend(icon("loop"));
    head.append(el("p", "harness-map-core", t(`${MAP}.core.loop`)));
    return box;
  }
  head.append(el("span", "harness-map-where", t(`${MAP}.where.${id}`)));
  const list = el("div", "harness-map-bricks");
  list.append(...host.bricks().filter((b) => b.subsystem === id).map(brickNode));
  box.append(list);
  if (HARNESS_CORE.includes(id)) box.append(el("p", "harness-map-core", t(`${MAP}.core.${id}`)));
  return box;
}

function arrow() {
  const node = el("span", "harness-map-arrow");
  node.append(icon("arrow-right"));
  return node;
}

// The disciplines the bricks declare, in the order of the page's legends.
function disciplineLegend() {
  const names = new Map(host.bricks().map((b) => [b.category, b.category_text]));
  const list = el("ul", "harness-map-disciplines");
  list.append(el("li", "", t(`${MAP}.legend_discipline`)));
  for (const id of ["prompt", "context", "harness"].filter((d) => names.has(d))) {
    const item = el("li", "harness-map-discipline");
    item.dataset.discipline = id;
    item.append(el("span", "harness-map-swatch"), el("span", "harness-map-discipline-name", names.get(id)));
    list.append(item);
  }
  return list;
}

function drawGrid() {
  const flow = el("div", "harness-map-flow");
  const actions = el("div", "harness-map-actions");
  actions.append(zone("tools"), zone("orchestration"));
  flow.append(zone("memory"), arrow(), zone("llm"), arrow(), actions);
  $("harness-map-grid").replaceChildren(zone("security"), flow, zone("loop"), zone("extensibility"), disciplineLegend());
  applyFilter();
}

// ---------- the filter ----------

function filterBar() {
  const bar = el("div", "harness-map-filter");
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", t(`${MAP}.filter.label`));
  for (const { id, icon: name } of FILTERS) {
    const button = el("button", "harness-map-filter-choice");
    button.type = "button";
    button.dataset.filter = id;
    const label = id === "all" ? t(`${MAP}.filter.all`) : t(`${MAP}.roles.${id}`);
    const text = t(`${MAP}.filter.${id}_text`, { count: host.bricks().length });
    button.append(icon(name), el("span", "harness-map-filter-name", label), el("span", "harness-map-filter-text", text));
    button.addEventListener("click", () => {
      filter = id;
      applyFilter();
    });
    bar.append(button);
  }
  return bar;
}

function applyFilter() {
  for (const button of document.querySelectorAll(".harness-map-filter-choice")) {
    button.setAttribute("aria-pressed", String(button.dataset.filter === filter));
  }
  for (const brick of document.querySelectorAll(".harness-map-brick")) {
    // A brick to discover has no role to tell yet: the filter leaves it as it is.
    const roles = brick.dataset.roles?.split(" ");
    brick.classList.toggle("is-dimmed", filter !== "all" && Boolean(roles) && !roles.includes(filter));
  }
}

// ---------- the side panel ----------

function definition(list, label, ...parts) {
  const value = el("dd");
  value.append(...parts);
  list.append(el("dt", "", label), value);
}

function told(name, ...texts) {
  const line = el("p", "harness-map-told");
  line.append(el("strong", "", name), ...texts.map((text) => el("span", "", text)));
  return line;
}

function roleLines(brick) {
  const lines = rolesOf(brick).map((role) => {
    if (role !== "sensor") return told(t(`${MAP}.roles.${role}`), t(`${MAP}.filter.${role}_text`));
    const kind = `sensor_${brick.sensor_kind}`;
    return told(t(`${MAP}.roles.${kind}`), t(`${MAP}.filter.sensor_text`), t(`${MAP}.detail.${kind}`));
  });
  const note = `${MAP}.detail.notes.${brick.id}`;
  if (has(note)) lines.push(el("p", "harness-map-told", t(note)));
  return lines;
}

function drawPanel() {
  for (const button of document.querySelectorAll(".harness-map-brick")) {
    button.setAttribute("aria-expanded", String(button.dataset.brick === selected));
  }
  const panel = $("harness-map-detail");
  const brick = selected && brickOf(selected);
  panel.classList.toggle("is-waiting", !brick);
  if (!brick) {
    panel.removeAttribute("aria-labelledby");
    panel.replaceChildren(el("p", "", t(`${MAP}.detail.empty`)));
    return;
  }
  const known = isDiscovered(brick);
  const head = el("div", "harness-map-detail-head");
  const title = el("h4", "harness-map-detail-title", known ? brick.label_text : t(`${MAP}.detail.undiscovered`));
  title.id = "harness-map-detail-title";
  panel.setAttribute("aria-labelledby", title.id);
  const close = el("button", "harness-map-detail-close");
  close.type = "button";
  close.id = "harness-map-detail-close";
  close.setAttribute("aria-label", t(`${MAP}.detail.close`));
  close.title = t(`${MAP}.detail.close`);
  close.append(icon("cross"));
  close.addEventListener("click", closePanel);
  head.append(title, close);
  if (!known) {
    panel.replaceChildren(head, el("p", "", t(`${MAP}.detail.undiscovered_text`, { module: moduleText(brick) })));
    return;
  }
  const list = el("dl", "harness-map-facts");
  const facts = `${MAP}.detail`;
  definition(
    list,
    t(`${facts}.where`),
    told(t(`${MAP}.subsystems.${brick.subsystem}`), t(`${MAP}.where.${brick.subsystem}`))
  );
  definition(list, t(`${facts}.role`), ...roleLines(brick));
  definition(list, t(`${facts}.discipline`), el("span", "harness-map-discipline-name", brick.category_text));
  definition(list, t(`${facts}.module`), brick.first_module ? moduleText(brick) : t(`${MAP}.k7_off_path`));
  if (isOff(brick)) definition(list, t(`${facts}.state`), t(`${MAP}.off_badge`));
  const open = el("button", "harness-map-open", t(`${facts}.open`));
  open.type = "button";
  open.id = "harness-map-open-brick";
  open.addEventListener("click", () => {
    origin = null; // the focus goes to the brick's drawer, not back to the map's opener
    $("harness-map-dialog").close();
    host.openBrick(brick.id);
  });
  panel.replaceChildren(head, el("p", "", brick.summary_text), list, open);
}

function openPanel(brickId) {
  selected = brickId;
  drawPanel();
  const panel = $("harness-map-detail");
  panel.focus({ preventScroll: true });
  panel.scrollIntoView({ block: "nearest" }); // under the map on a narrow screen
}

function closePanel() {
  const button = brickButton(selected);
  selected = null;
  drawPanel();
  button?.focus();
}

// ---------- the dialog ----------

// CAP-3 (2026-10-27): the two sources as links opened in a new tab (URLs checked by hand,
// not translated: `[[g:…]]` citations are for terms, not for raw links).
function sources() {
  const p = el("p", "drawer-help harness-map-sources");
  const link = (key, href) => {
    const anchor = el("a", "", t(`${MAP}.${key}`));
    anchor.href = href;
    anchor.target = "_blank";
    anchor.rel = "noopener";
    return anchor;
  };
  p.append(
    `${t(`${MAP}.sources_label`)} `,
    link("source_arxiv", "https://arxiv.org/abs/2609.00006"),
    " ; ",
    link("source_fowler", "https://martinfowler.com/articles/harness-engineering.html"),
    "."
  );
  return p;
}

function showAllButton() {
  const toggle = el("button", "harness-map-show-all", t(`${MAP}.k7_show_all`));
  toggle.type = "button";
  toggle.id = "harness-map-show-all";
  toggle.setAttribute("aria-pressed", String(showAll));
  toggle.setAttribute("aria-describedby", "harness-map-fills-up");
  toggle.addEventListener("click", () => {
    showAll = !showAll;
    toggle.setAttribute("aria-pressed", String(showAll));
    drawGrid();
    drawPanel();
  });
  return toggle;
}

const payloads = () => [host.bricks(), host.scenarios()];

// Called at each render of the page (every 50 ms during a turn): the open map is drawn again
// only when the session sent new bricks or scenarios (a turn that ends a module, a download).
export function refreshHarnessMap() {
  if (!$("harness-map-dialog").open || payloads().every((payload, i) => payload === drawn[i])) return;
  drawn = payloads();
  const active = document.activeElement;
  const inPanel = $("harness-map-detail").contains(active);
  const { id } = active;
  const brickId = active.dataset.brick;
  drawGrid();
  drawPanel();
  if (active.isConnected) return;
  const twin = brickId ? brickButton(brickId) : inPanel && ($(id) ?? $("harness-map-detail"));
  if (twin) twin.focus({ preventScroll: true });
}

function draw() {
  drawn = payloads();
  const top = el("div", "harness-map-top");
  top.append(el("p", "harness-map-intro", t(`${MAP}.intro`)), showAllButton());
  const wrap = el("div", "harness-map-wrap");
  const grid = el("div", "harness-map-grid");
  grid.id = "harness-map-grid";
  const panel = el("section", "harness-map-detail");
  panel.id = "harness-map-detail";
  panel.tabIndex = -1;
  wrap.append(grid, panel);
  const fillsUp = el("p", "drawer-help", t(`${MAP}.k7_fills_up`));
  fillsUp.id = "harness-map-fills-up";
  $("harness-map-body").replaceChildren(
    top,
    filterBar(),
    wrap,
    fillsUp,
    el("p", "drawer-help", t(`${MAP}.off_note`)),
    el("p", "drawer-help", t(`${MAP}.legend_roles`)),
    el("p", "drawer-help", t(`${MAP}.not_shown`)),
    sources()
  );
  drawGrid();
  drawPanel();
}

export function openHarnessMap(opener) {
  if (!host.bricks().length) return;
  origin = opener;
  filter = "all";
  selected = null;
  draw();
  const popover = $("scenario-info-popover");
  const fromGuide = popover.contains(opener);
  if (fromGuide && popover.matches(":popover-open")) popover.hidePopover();
  if (fromGuide) origin = $("scenario-info");
  const dialog = $("harness-map-dialog");
  if (!dialog.open) dialog.showModal();
  host.opened?.(); // V7: the guided tour's step
}

export function setupHarnessMap(page) {
  host = page;
  const dialog = $("harness-map-dialog");
  const open = $("harness-map-open");
  open.addEventListener("click", () => openHarnessMap(open));
  $("harness-map-close").addEventListener("click", () => dialog.close());
  // Échap closes the side panel first, wherever the focus is (a click on a text leaves it on the
  // page's body); prevented, the key does not reach the dialog.
  document.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Escape" || !dialog.open || selected === null) return;
      event.preventDefault();
      event.stopPropagation();
      closePanel();
    },
    true
  );
  // Escape (native), « Fermer » or a click on the backdrop: the focus goes back to the opener.
  // A legend term (`[[g:…]]`, CAP-3) opens the glossary panel, which the modal map would keep
  // inert under its backdrop: close the map first (runs before glossary.js's document handler).
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog || event.target.closest?.(".glossary-cite")) dialog.close();
  });
  dialog.addEventListener("close", () => {
    origin?.focus();
    origin = null;
  });
}
