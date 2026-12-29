// V1.2 story 19 (CAP-16, CAP-17), the "Fiches" tab: the component sheets and the architecture sheets,
// with the compliance sheet on seven axes. Declared content served by the session (AD-1, `/api/rag_lab/
// sheets`): the page asks for a sheet, receives it, draws it. Nothing is computed here. A level states
// an exposure in a word and a chip, never a verdict. Every text is drawn as text (`textContent`).

import { withTabLinks } from "./tab-chip.js";
import { t } from "./i18n.js";
import { $, el, registerTab } from "./rag.js";
import { whileLoading } from "./rag-loading.js";

// S31: a grid by family with a filter; a sheet opens in a dialog over the page, from this tab,
// from another one (`openSheet`) or from an address `#sheets/<type>/<id>`.
const sh = { body: null, loading: null, asked: 0, opener: null, key: null, scroll: null, leaving: false };
const DIRECT = /^#sheets\/(component|architecture|art)\/([\w.]+)$/;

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

// One request at a time: the tab and `openSheet` may both ask.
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
  $("rag-sh-banner").textContent = tx("banner_text");
  $("rag-sh-title").textContent = tx("title_text");
  $("rag-sh-hint").textContent = tx("hint_text");
  $("rag-sh-list").setAttribute("aria-label", tx("list_label_text"));
  $("rag-sh-filter").setAttribute("aria-label", tx("filter_label_text"));
  $("rag-sh-filter").placeholder = tx("filter_placeholder_text");
  $("rag-sh-close").textContent = tx("close_text");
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
      first: a.first_read_text,
      upcoming: a.available ? "" : tx("upcoming_text", { story: a.story }),
    })),
    ...components.map((c) => ({
      type: "component",
      id: c.key,
      family: c.family,
      label: c.label_text,
      kind: c.kind_label_text,
      stage: names.indexOf(c.label_text) === names.lastIndexOf(c.label_text) ? "" : c.kind_label_text,
    })),
    ...(art?.sheets ?? []).map((a) => ({ type: "art", id: a.id, family: a.family, label: a.title_text })),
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

function entry(sheet, familyLabel) {
  const button = el("button", "rag-sh-entry", sheet.label);
  button.type = "button";
  button.dataset.sheetType = sheet.type;
  button.dataset.sheetId = sheet.id;
  button.dataset.search = fold([sheet.label, sheet.kind ?? "", familyLabel].join(" "));
  button.setAttribute("aria-haspopup", "dialog");
  if (sheet.stage) button.append(" ", el("span", "rag-sh-stage", sheet.stage));
  if (sheet.first) button.append(" ", el("span", "rag-badge rag-sh-first-mark", tx("first_reads_title_text")));
  if (sheet.upcoming) button.append(" ", el("span", "rag-badge", sheet.upcoming));
  button.addEventListener("click", () => openSheet(sheet.type, sheet.id, { opener: button }));
  return button;
}

function drawList() {
  const sheets = allSheets();
  const nodes = [];
  for (const family of sh.body.families) {
    const group = el("div", "rag-sh-family");
    group.dataset.family = family.id;
    group.append(el("h3", "rag-sh-group", family.label_text));
    for (const sheet of sheets.filter((x) => x.family === family.id)) group.append(entry(sheet, family.label_text));
    nodes.push(group);
  }
  if (sh.body.pending_text) nodes.push(el("p", "rag-note", sh.body.pending_text)); // empty since story 19b
  $("rag-sh-list").replaceChildren(...nodes);
}

function applyFilter() {
  if (!sh.body) return;
  const wanted = fold($("rag-sh-filter").value.trim());
  let found = 0;
  for (const group of $("rag-sh-list").querySelectorAll(".rag-sh-family")) {
    let here = 0;
    for (const button of group.querySelectorAll(".rag-sh-entry")) {
      button.hidden = !button.dataset.search.includes(wanted);
      if (!button.hidden) here += 1;
    }
    group.hidden = here === 0;
    found += here;
  }
  const said = found ? tx("count_text", { n: found }) : tx("none_text");
  $("rag-sh-count").textContent = wanted ? said : "";
}

const buttonOf = (type, id) =>
  $("rag-sh-list").querySelector(`.rag-sh-entry[data-sheet-type="${CSS.escape(type)}"][data-sheet-id="${CSS.escape(id)}"]`);

/** Opens a sheet over the page, whatever the tab: the one path of every caller. Closing it gives
 * the focus and the scroll back to `opener`; `direct` (an address) has no place to go back to. */
export async function openSheet(type, id, { opener = document.activeElement, direct = false } = {}) {
  if (!sh.body) await load();
  if (!sh.body) return;
  const dialog = $("rag-sh-dialog");
  const found = allSheets().find((x) => x.type === type && x.id === id);
  if (!dialog.open) {
    sh.opener = opener;
    sh.key = { type, id };
    sh.scroll = direct ? null : [window.scrollX, window.scrollY];
  }
  dialog.setAttribute("aria-label", found?.label ?? tx("error_text"));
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
    nodes = sheet && (type === "component" ? componentNodes(sheet) : architectureNodes(sheet));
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

// Closed by the reader (Échap, the button, outside the sheet): back where it was opened from.
function giveBack() {
  const shown = (node) => node && node !== document.body && node.isConnected && node.getClientRects().length > 0;
  const same = sh.key && buttonOf(sh.key.type, sh.key.id);
  const home = [sh.opener, same].find(shown);
  if (home && sh.scroll) {
    home.focus({ preventScroll: true });
    window.scrollTo(...sh.scroll);
    return;
  }
  (home ?? $("rag-sh-filter")).focus(); // the filter hid the button, or an address opened the sheet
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
  if (sh.body && type) await openSheet(type, id, { opener: buttonOf(type, id), direct: true });
}

function artNodes(art, sheet) {
  const nodes = [
    el("h3", "rag-sh-name", sheet.title_text),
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

function fiveBlocks(sheet) {
  return [
    block("purpose", el("p", "", sheet.purpose_text)),
    block("when", el("p", "", sheet.when_text)),
    block("cost", linked(sheet.cost_text)),
    block("literature", el("p", "", sheet.literature_text), sourcesNode(sheet)),
    block("bench", el("p", "", sheet.bench_text || tx("bench_empty_text"))),
  ];
}

function componentNodes(sheet) {
  return [el("h3", "rag-sh-name", `${sheet.kind_label_text} : ${sheet.label_text}`), ...fiveBlocks(sheet)];
}

function chip(level) {
  if (!level) return el("span", "rag-note", tx("no_level_text"));
  const node = el("span", `status-chip${level === "low" ? "" : ` status-chip-${level}`}`, t(`mcp.policy.risk.${level}`));
  node.dataset.level = level;
  return node;
}

// The link opens the Attack tab through the hash (`rag.js` listens to it), then brings the card to the screen.
function goTo(id, tries = 0) {
  const panel = $("rag-panel-attack");
  const target = document.getElementById(id);
  if (panel && !panel.hidden && target) {
    target.scrollIntoView({ block: "start" });
    target.tabIndex = -1;
    target.focus();
    return;
  }
  if (tries < 60) requestAnimationFrame(() => goTo(id, tries + 1));
}

function demoLink(axis) {
  const link = el("a", "rag-sh-demo", tx(`demo.${axis.id}`));
  link.href = "#attack";
  link.dataset.demo = axis.demo;
  link.addEventListener("click", () => goTo(axis.demo));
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

function architectureNodes(sheet) {
  const nodes = [el("h3", "rag-sh-name", sheet.label_text)];
  if (!sheet.available) nodes.push(el("p", "rag-badge rag-sh-upcoming", tx("upcoming_text", { story: sheet.story })));
  nodes.push(...fiveBlocks(sheet));
  const compliance = block("compliance", el("p", "rag-eval-banner rag-sh-legal", sheet.banner_text), el("p", "rag-note", `${tx("levels_note_text")} ${tx("level_hint_text")}`), complianceTable(sheet));
  compliance.querySelector(".rag-sh-block-title").textContent = tx("compliance_title_text");
  nodes.push(compliance);
  return nodes;
}

wireDialog();
registerTab("sheets", { show });
