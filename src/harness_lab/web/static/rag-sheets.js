// V1.2 story 19 (CAP-16, CAP-17), the "Fiches" tab: the component sheets and the architecture sheets,
// with the compliance sheet on seven axes. Declared content served by the session (AD-1, `/api/rag_lab/
// sheets`): the page asks for a sheet, receives it, draws it. Nothing is computed here. A level states
// an exposure in a word and a chip, never a verdict. Every text is drawn as text (`textContent`).

import { withTabLinks } from "./tab-chip.js";
import { t } from "./i18n.js";
import { icon } from "./icons.js";
import { $, el, registerTab } from "./rag.js";
import { whileLoading } from "./rag-loading.js";

// S31, T8: a grid of one band per family, each card saying what its element is for, with a filter;
// a sheet opens in a dialog over the page, from its button or from an address `#sheets/<type>/<id>` (the way in for a link of another tab or page).
// T7: ◀ ▶ go through `order`, the sheets the grid showed (filter included) when the dialog opened;
// `key` is the sheet on screen.
const sh = { body: null, loading: null, asked: 0, key: null, order: [], scroll: null, leaving: false };
const DIRECT = /^#sheets\/(component|architecture|art)\/([\w.]+)$/;
// T8: the landmark of each family, a pictogram of `icons.svg` (its colour: `[data-family]`, rag.css).
const FAMILY_ICON = {
  architectures: "layers",
  prepare: "scissors",
  question: "chat",
  search: "search",
  prompt: "scroll",
  answer: "check",
  agents: "robot",
};

const fill = (template, values = {}) => String(template ?? "").replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ""));

const tx = (path, values = {}) => {
  let value = sh.body?.texts;
  for (const key of path.split(".")) value = value?.[key];
  return typeof value === "string" ? fill(value, values) : "";
};

async function getJson(url) {
  try {
    const response = await fetch(url);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

// One request at a time: the tab may be shown again before the answer.
function load() {
  sh.loading ??= fetchListing().finally(() => (sh.loading = null));
  return sh.loading;
}

async function fetchListing() {
  const body = await getJson("/api/rag_lab/sheets");
  if (!body) {
    $("rag-sh-list").replaceChildren(el("p", "rag-note", t("rag.sheets_error"))); // the tab retries when reopened
    return;
  }
  sh.body = body;
  drawChrome();
  drawList();
  applyFilter();
}

function drawChrome() {
  $("rag-sh-title").textContent = tx("title_text");
  $("rag-sh-hint").textContent = tx("hint_text");
  $("rag-sh-list").setAttribute("aria-label", tx("list_label_text"));
  $("rag-sh-filter").setAttribute("aria-label", tx("filter_label_text"));
  $("rag-sh-filter").placeholder = tx("filter_placeholder_text");
  $("rag-sh-close").setAttribute("aria-label", tx("close_text"));
  $("rag-sh-close").title = tx("close_text");
}

// Every sheet of the listing: what its button says, and the family it is filed in.
function allSheets() {
  const { architectures, components, state_of_art: art } = sh.body;
  // Two components may bear one name (the decision API): their stage then tells them apart.
  const names = components.map((c) => c.label_text);
  return [
    ...architectures.map((a) => ({
      type: "architecture",
      id: a.id,
      family: a.family,
      label: a.label_text,
      summary: a.summary_text,
      first: a.first_read_text,
      upcoming: a.available ? "" : tx("upcoming_text", { story: a.story }),
    })),
    ...components.map((c) => ({
      type: "component",
      id: c.key,
      family: c.family,
      label: c.label_text,
      summary: c.summary_text,
      kind: c.kind_label_text,
      workshop: c.workshop_label_text,
      stage: names.indexOf(c.label_text) === names.lastIndexOf(c.label_text) ? "" : c.kind_label_text,
    })),
    ...(art?.sheets ?? []).map((a) => ({ type: "art", id: a.id, family: a.family, label: a.title_text, summary: a.summary_text })),
  ];
}

// Without accents nor case (« memoire » finds « Mémoire »).
const fold = (value) =>
  value
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/ß/g, "ss")
    .replace(/œ/g, "oe")
    .replace(/’/g, "'");

// A card: the name, the sentence, then its marks. A screen reader hears the name and the marks, then
// the sentence as a description. The filter also finds the stage by its word in the other tabs.
function entry(sheet, familyLabel) {
  const button = el("button", "rag-sh-entry");
  button.type = "button";
  button.dataset.sheetType = sheet.type;
  button.dataset.sheetId = sheet.id;
  button.dataset.search = fold([sheet.label, sheet.summary, sheet.kind ?? "", sheet.workshop ?? "", familyLabel].join(" "));
  button.setAttribute("aria-haspopup", "dialog");
  const name = el("span", "rag-sh-card-name", sheet.label);
  if (sheet.stage) name.append(" ", el("span", "rag-sh-stage", sheet.stage));
  const summary = el("span", "rag-sh-summary", sheet.summary);
  summary.id = `rag-sh-summary-${sheet.type}-${sheet.id}`;
  button.append(name, " ", summary);
  const marks = [sheet.first && tx("first_reads_title_text"), sheet.upcoming];
  button.setAttribute("aria-label", [sheet.label, sheet.stage, ...marks].filter(Boolean).join(", "));
  button.setAttribute("aria-describedby", summary.id);
  if (sheet.first) button.append(" ", el("span", "rag-badge rag-sh-first-mark", tx("first_reads_title_text")));
  if (sheet.upcoming) button.append(" ", el("span", "rag-badge", sheet.upcoming));
  button.addEventListener("click", () => openSheet(sheet.type, sheet.id));
  return button;
}

// The pictogram of a family, on a square of its colour: a landmark, the name says it.
function familyMark(id) {
  const mark = el("span", "rag-sh-mark");
  mark.append(icon(FAMILY_ICON[id]));
  return mark;
}

function drawList() {
  const sheets = allSheets();
  const nodes = [];
  for (const family of sh.body.families) {
    const band = el("div", "rag-sh-family");
    band.dataset.family = family.id;
    const head = el("div", "rag-sh-band");
    head.append(familyMark(family.id), el("h3", "rag-sh-group", family.label_text), el("span", "rag-sh-count"));
    const cards = el("div", "rag-sh-cards");
    for (const sheet of sheets.filter((x) => x.family === family.id)) cards.append(entry(sheet, family.label_text));
    band.append(head, cards);
    nodes.push(band);
  }
  if (sh.body.pending_text) nodes.push(el("p", "rag-note", sh.body.pending_text)); // empty since story 19b
  $("rag-sh-list").replaceChildren(...nodes);
}

// Each band says how many sheets it has, and « n of total » while the filter narrows them.
function applyFilter() {
  if (!sh.body) return;
  const wanted = fold($("rag-sh-filter").value.trim());
  let found = 0;
  for (const band of $("rag-sh-list").querySelectorAll(".rag-sh-family")) {
    const cards = band.querySelectorAll(".rag-sh-entry");
    let here = 0;
    for (const button of cards) {
      button.hidden = !button.dataset.search.includes(wanted);
      if (!button.hidden) here += 1;
    }
    band.hidden = here === 0;
    const said = here === cards.length ? "family_count_text" : "family_found_text";
    band.querySelector(".rag-sh-count").textContent = tx(said, { n: here, total: cards.length });
    found += here;
  }
  const said = found ? tx("count_text", { n: found }) : tx("none_text");
  $("rag-sh-count").textContent = wanted ? said : "";
}

const buttonOf = (type, id) =>
  $("rag-sh-list").querySelector(`.rag-sh-entry[data-sheet-type="${CSS.escape(type)}"][data-sheet-id="${CSS.escape(id)}"]`);

const rankIn = (order, { type, id }) => order.findIndex((x) => x.type === type && x.id === id);

// The sheets in the order of the grid: those it shows, or all of them for a sheet the filter hides.
function gridOrder(key) {
  const entries = [...$("rag-sh-list").querySelectorAll(".rag-sh-entry")];
  const keysOf = (buttons) => buttons.map((b) => ({ type: b.dataset.sheetType, id: b.dataset.sheetId }));
  const shown = keysOf(entries.filter((b) => !b.hidden));
  return rankIn(shown, key) >= 0 ? shown : keysOf(entries);
}

// The banner: the name, the family, the position, and the arrows, inert at each end.
function drawHead(found) {
  const rank = rankIn(sh.order, sh.key);
  const total = sh.order.length;
  const family = sh.body.families.find((f) => f.id === found?.family);
  $("rag-sh-dialog").dataset.family = found?.family ?? "";
  $("rag-sh-name").textContent = found?.label ?? tx("error_text");
  $("rag-sh-position").textContent = found
    ? [family?.label_text, found.kind, tx("position_text", { n: rank + 1, total })].filter(Boolean).join(" · ")
    : "";
  const arrow = (id, blocked, label, why) => {
    $(id).setAttribute("aria-disabled", String(blocked));
    $(id).setAttribute("aria-label", tx(blocked && found ? why : label));
    $(id).title = tx(blocked && found ? why : label);
  };
  arrow("rag-sh-prev", rank <= 0, "previous_text", "at_first_text");
  arrow("rag-sh-next", rank < 0 || rank === total - 1, "next_text", "at_last_text");
}

// ◀ ▶: the neighbour, in the same dialog. The focus stays in the banner: the sheet is replaced.
function move(step) {
  const next = sh.order[rankIn(sh.order, sh.key) + step];
  if (!next || $(step < 0 ? "rag-sh-prev" : "rag-sh-next").getAttribute("aria-disabled") === "true") return;
  if (!$("rag-sh-head").contains(document.activeElement)) $(step < 0 ? "rag-sh-prev" : "rag-sh-next").focus();
  openSheet(next.type, next.id);
}

/** Shows a sheet over the page, the listing being loaded: the one path of the buttons, of the
 * arrows and of the addresses. The address follows, without a history entry. Closing gives the
 * focus to the button of the sheet on screen, and the scroll back if it is the sheet opened by its
 * button: one reached by an address (`direct`) or an arrow has no place to go back to. */
async function openSheet(type, id, { direct = false } = {}) {
  const dialog = $("rag-sh-dialog");
  const found = allSheets().find((x) => x.type === type && x.id === id);
  sh.scroll = direct || dialog.open ? null : [window.scrollX, window.scrollY];
  sh.key = { type, id };
  if (!dialog.open || rankIn(sh.order, sh.key) < 0) sh.order = gridOrder(sh.key);
  history.replaceState(null, "", `#sheets/${type}/${id}`);
  drawHead(found);
  const box = $("rag-sh-sheet");
  box.replaceChildren();
  delete box.dataset.sheet;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  sh.asked += 1; // cancels an answer still on its way
  const asked = sh.asked;
  let nodes;
  if (type === "art") {
    const art = sh.body.state_of_art;
    const sheet = art?.sheets.find((s) => s.id === id);
    nodes = sheet ? artNodes(art, sheet) : null;
  } else {
    const sheet = await whileLoading(box, () => getJson(`/api/rag_lab/sheets/${type}/${encodeURIComponent(id)}`));
    if (asked !== sh.asked) return;
    nodes = sheet && (type === "component" ? commonBlocks(sheet) : architectureNodes(sheet));
  }
  if (nodes && found?.first) nodes.splice(1, 0, firstRead(found.first));
  box.dataset.sheet = `${type}.${id}`;
  box.replaceChildren(...(nodes || [el("p", "rag-note", tx("error_text"))]));
}

// F3: why this sheet is one to read first.
function firstRead(reason) {
  const node = el("div", "rag-sh-first-read");
  const line = el("p");
  line.append(el("span", "rag-badge", tx("first_reads_title_text")), " ", reason);
  node.append(line, el("p", "rag-note", tx("first_reads_hint_text")));
  return node;
}

// Closed by the reader (Échap, the button, outside the sheet): on the button of the sheet on screen.
function giveBack() {
  const button = buttonOf(sh.key.type, sh.key.id);
  const home = button?.getClientRects().length ? button : null;
  if (home && sh.scroll) {
    home.focus({ preventScroll: true });
    window.scrollTo(...sh.scroll);
    return;
  }
  (home ?? $("rag-sh-filter")).focus(); // no button: the filter hid it, or the address names no sheet
}

// Closed because the sheet leads elsewhere (a tab, a demonstration): the focus follows the link.
function leave() {
  const dialog = $("rag-sh-dialog");
  if (!dialog.open) return;
  sh.leaving = true;
  dialog.close();
}

function wireDialog() {
  const dialog = $("rag-sh-dialog");
  $("rag-sh-filter").addEventListener("input", applyFilter);
  $("rag-sh-close").addEventListener("click", () => dialog.close());
  $("rag-sh-prev").addEventListener("click", () => move(-1));
  $("rag-sh-next").addEventListener("click", () => move(1));
  // On the document: a click on a text of the sheet leaves the focus on the body.
  document.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step || !dialog.open || event.defaultPrevented) return;
    if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    if (event.target !== document.body && !dialog.contains(event.target)) return;
    // A field keeps its arrows, and a block that scrolls sideways its own.
    if (event.target.closest("input, textarea, select, [contenteditable]") || event.target.matches(".rag-sh-block")) return;
    event.preventDefault();
    move(step);
  });
  // Outside the sheet: the backdrop is the dialog itself. A selection dragged out does not close.
  let pressedOutside = false;
  dialog.addEventListener("pointerdown", (event) => (pressedOutside = event.target === dialog));
  dialog.addEventListener("click", (event) => {
    if (pressedOutside && event.target === dialog) dialog.close();
  });
  // Captured: the page is inert under a modal dialog, so it closes before the link acts.
  dialog.addEventListener(
    "click",
    (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey) return;
      if (event.target.closest('a[href^="#"], .tab-go')) leave();
    },
    true,
  );
  window.addEventListener("hashchange", () => {
    if (!location.hash.startsWith("#sheets")) leave();
    else if (!DIRECT.test(location.hash)) dialog.close(); // « Back » from a sheet's address to the grid
  });
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    sh.asked += 1;
    if (location.hash.startsWith("#sheets/")) history.replaceState(null, "", "#sheets");
    if (sh.leaving) sh.leaving = false;
    else giveBack();
  });
}

async function show() {
  if (!sh.body) await load(); // the page reloads on a language change
  const [, type, id] = DIRECT.exec(location.hash) ?? [];
  if (sh.body && type) await openSheet(type, id, { direct: true });
}

function artNodes(art, sheet) {
  const nodes = [
    el("p", "rag-sh-lead", sheet.summary_text),
    el("p", "rag-note", `${art.group_title_text}. ${art.hint_text}`),
    el("p", "", sheet.body_text),
  ];
  const facts = el("section", "rag-sh-block");
  facts.dataset.block = "art-facts";
  const list = el("ul", "rag-sh-source-list");
  for (const fact of sheet.facts) {
    const item = el("li", "", `${fact.text} `);
    const link = el("a", "", fact.url);
    link.href = fact.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    item.append(link, ` (${fill(fact.published ? art.published_text : art.undated_text, { date: fact.date })})`);
    list.append(item);
  }
  facts.append(el("h4", "rag-sh-block-title", art.facts_title_text), list);
  nodes.push(facts);
  if (sheet.shows_text) {
    const shows = el("section", "rag-sh-block");
    shows.dataset.block = "art-shows";
    shows.append(el("h4", "rag-sh-block-title", art.shows_title_text), linked(sheet.shows_text));
    nodes.push(shows);
  }
  nodes.push(el("p", "rag-note", `${art.consulted_label_text} ${art.consulted_on}`));
  return nodes;
}

function block(key, ...children) {
  const section = el("section", "rag-sh-block");
  section.dataset.block = key;
  section.append(el("h4", "rag-sh-block-title", tx(`blocks.${key}`)), ...children);
  return section;
}

function sourcesNode(sheet) {
  const wrap = el("div", "rag-sh-sources");
  if (sheet.sources?.length) {
    const list = el("ul", "rag-sh-source-list");
    for (const source of sheet.sources) {
      const link = el("a", "", source.label_text);
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      const item = el("li");
      item.append(link);
      list.append(item);
    }
    wrap.append(el("h5", "rag-sh-sub", tx("sources_title_text")), list);
  }
  if (sheet.no_source_text) wrap.append(el("p", "rag-note", sheet.no_source_text));
  return wrap;
}

// S25: a text which names a tab (`{tab:compare}`), the name clickable.
function linked(value) {
  const node = el("p");
  node.append(...withTabLinks($("rag-tabs"), value));
  return node;
}

// T7: a row of boxes to compare, each with its title (`blocks.<key>`).
function boxes(kind, parts) {
  const row = el("div", `rag-sh-boxes rag-sh-boxes-${kind}`);
  for (const [key, value] of parts) {
    const box = el("div", "rag-sh-box");
    box.dataset.box = key;
    box.append(el(kind === "when" ? "h4" : "h5", "rag-sh-box-title", tx(`blocks.${key}`)), linked(value));
    row.append(box);
  }
  return row;
}

const noteOf = (value) => (value ? [linked(value)] : []);

// « À utiliser » and « À éviter » are the titles of this block.
function whenBlock(sheet) {
  const section = el("section", "rag-sh-block");
  section.dataset.block = "when";
  section.append(boxes("when", [["use", sheet.use_text], ["avoid", sheet.avoid_text]]), ...noteOf(sheet.when_note_text));
  return section;
}

// The blocks common to a component and an architecture. Nothing measured: one line, no block.
function commonBlocks(sheet) {
  const costs = [["cost_build", sheet.cost_build_text], ["cost_update", sheet.cost_update_text], ["cost_query", sheet.cost_query_text]];
  const literature = block("literature", el("p", "", sheet.literature_text), sourcesNode(sheet));
  if (!sheet.bench_text) literature.append(el("p", "rag-note rag-sh-unmeasured", tx("bench_empty_text")));
  return [
    el("p", "rag-sh-lead", sheet.summary_text),
    block("purpose", el("p", "", sheet.purpose_text)),
    whenBlock(sheet),
    block("cost", boxes("cost", costs), ...noteOf(sheet.cost_note_text)),
    literature,
    ...(sheet.bench_text ? [block("bench", el("p", "", sheet.bench_text))] : []),
  ];
}

function chip(level) {
  if (!level) return el("span", "rag-note", tx("no_level_text"));
  const node = el("span", `status-chip${level === "low" ? "" : ` status-chip-${level}`}`, t(`mcp.policy.risk.${level}`));
  node.dataset.level = level;
  return node;
}

// S28: the demonstrations are attacks of the page Sécurité; the address says which one.
const ATTACK = { erasure: "erasure", rights: "access", injection: "injection" };

function demoLink(axis) {
  const link = el("a", "rag-sh-demo", tx(`demo.${axis.id}`));
  link.href = `/security?attack=${ATTACK[axis.id]}#rag`;
  link.dataset.demo = axis.demo;
  return link;
}

function listOf(items) {
  const list = el("ul", "rag-sh-components");
  for (const text of items) list.append(el("li", "", text));
  return list;
}

// G2: the official texts the regulatory axis asks about, by their ELI on EUR-Lex (common to the
// three languages; the labels are content).
const LEGAL_TEXTS = [
  ["legal_gdpr_text", "https://eur-lex.europa.eu/eli/reg/2016/679/oj"],
  ["legal_ai_act_text", "https://eur-lex.europa.eu/eli/reg/2024/1689/oj"],
  ["legal_omnibus_text", "https://eur-lex.europa.eu/eli/reg/2026/1744/oj"],
];

function legalTexts() {
  const note = el("p", "rag-note rag-sh-legal-texts", `${tx("legal_texts_text")} `);
  LEGAL_TEXTS.forEach(([key, url], i) => {
    const link = el("a", "", tx(key));
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.append(el("span", "rag-visually-hidden", ` (${tx("new_tab_text")})`));
    if (i) note.append(" · ");
    note.append(link);
  });
  return note;
}

function axisCell(axis) {
  const cell = el("td");
  cell.append(el("p", "rag-sh-axis-text", axis.text));
  if (axis.id === "regulatory") cell.append(legalTexts());
  if (axis.components) {
    cell.append(el("h5", "rag-sh-sub", tx("components_located_text")), listOf(axis.components.map((c) => `${tx(`components.${c.id}`)} : ${tx(`classes.${c.class}`)}`)));
  }
  if (axis.before_search !== undefined) cell.append(el("p", "rag-note", tx(axis.before_search ? "before_yes_text" : "before_no_text")));
  if (axis.places) {
    cell.append(
      el("h5", "rag-sh-sub", tx("places_title_text")),
      listOf(axis.places.map((p) => p.label_text)),
      el("p", "rag-note", `${tx("update_title_text")} : ${axis.update_text}`),
      el("p", "rag-note", tx("update_unmeasured_text")),
    );
  }
  return cell;
}

function complianceTable(sheet) {
  const table = el("table", "rag-sh-table");
  const head = el("tr");
  for (const key of ["axis", "level", "text", "link"]) {
    const th = el("th", "", tx(`columns.${key}`));
    th.setAttribute("scope", "col");
    head.append(th);
  }
  const thead = el("thead");
  thead.append(head);
  const body = el("tbody");
  for (const axis of sheet.axes) {
    const row = el("tr");
    row.dataset.axis = axis.id;
    const name = el("th", "", tx(`axes.${axis.id}`));
    name.setAttribute("scope", "row");
    const level = el("td");
    level.append(chip(axis.level));
    const link = el("td");
    if (axis.demo) link.append(demoLink(axis));
    row.append(name, level, axisCell(axis), link);
    body.append(row);
  }
  table.append(thead, body);
  return table;
}

// T7: folded; its title counts the axes whose level is high, the legal notice is inside.
function complianceBlock(sheet) {
  const high = sheet.axes.filter((axis) => axis.level === "high").length;
  const title = { 0: "compliance_none_text", 1: "compliance_one_text" }[high] ?? "compliance_many_text";
  const details = el("details", "rag-details rag-sh-compliance");
  details.append(
    el("summary", "", tx(title, { n: high })),
    el("p", "rag-eval-banner rag-sh-legal", sheet.banner_text),
    el("p", "rag-note", `${tx("levels_note_text")} ${tx("level_hint_text")}`),
    complianceTable(sheet),
  );
  const section = el("section", "rag-sh-block");
  section.dataset.block = "compliance";
  section.append(details);
  return section;
}

function architectureNodes(sheet) {
  const [lead, ...blocks] = commonBlocks(sheet);
  const upcoming = sheet.available ? [] : [el("p", "rag-badge rag-sh-upcoming", tx("upcoming_text", { story: sheet.story }))];
  return [lead, ...upcoming, ...blocks, complianceBlock(sheet)];
}

wireDialog();
registerTab("sheets", { show });
