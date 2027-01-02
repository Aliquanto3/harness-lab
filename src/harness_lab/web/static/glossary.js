// V1.5 story 6 (CAP-6): the harness glossary, opened by « Glossaire » in the navigation shared by
// the seven pages (`#glossary-toggle`), read from `GET /api/glossary` (the setting's language).
//
// Citation syntax, shared with `harness_lab.glossary.CITATION`: a text of a brick or of a scenario
// cites a term with `[[g:key]]` (shown as the term's name) or `[[g:key|displayed text]]`. Wherever
// such a text lands in the page, it becomes a button (`.glossary-cite`) that opens the glossary
// on that term; a key the glossary does not know stays as its displayed text. E4: if the
// glossary cannot be read, every citation still shows its displayed text, never `[[g:…]]`.
//
// S18: `[[doc:page.md#anchor|displayed text]]` (`harness_lab.glossary.DOC_CITATION`) is the same
// kind of citation for a page of `docs/`: a link to the repository, opened in a new tab.
//
// K2: the fixed labels of `content/glossary_labels.yaml` (pane titles, headings, a column) are
// followed by a « ? » button (`.label-help`) that opens the glossary on their term. The « ? » is
// drawn by CSS, so the label's own text is unchanged; the button stands beside a heading, never in
// its accessible name.
//
// H7: the panel also answers a question (« Une question ? »), from `GET /api/guide/search`: at
// most three passages of the guide, the glossary and the bricks' sheets, copied word for word,
// found by BM25 without any model; nothing is sent to the model nor written to the Journal.

import { announceFloating, closeWhenOtherOpens, trapTab } from "./floating.js";
import { language, ready, t } from "./i18n.js";

const CITATION = /\[\[g:([a-z][a-z0-9_]*)(?:\|([^\]]*))?\]\]/g;
const DOC_CITATION = /\[\[doc:([a-z-]+\.md#[^|\]\s]+)\|([^\]]+)\]\]/g;
const DOCS_URL = "https://github.com/Aliquanto3/harness-lab/blob/main/docs/";
// No citation inside these (code, form fields, an existing button or link, the panel itself).
const SKIP = "script, style, textarea, input, select, option, code, pre, button, a, #glossary-panel";
const skipped = (node) => Boolean(node.parentElement?.closest(SKIP));

let terms = null; // [{key, term, definition}] once read, null while unknown
let unreadable = false; // E4: the last reading failed; citations then show their text only
let loading = null;
let panel = null;
let labels = {}; // K2: data-i18n key → term key
const helps = new WeakMap(); // K2: labelled element → its « ? »
let opener = null;

const $ = (id) => document.getElementById(id);
const byKey = (key) => terms?.find((entry) => entry.key === key);

function load() {
  loading ??= fetch("/api/glossary")
    .then((response) => (response.ok ? response.json() : Promise.reject(new Error(response.status))))
    .then((body) => {
      terms = body.terms;
      labels = body.labels ?? {};
      unreadable = false;
      citeAll(document.body);
      helpAll();
      return terms;
    })
    .catch(() => {
      loading = null; // read again at the next opening
      unreadable = true;
      citeAll(document.body); // E4: the displayed texts, without the brackets
      return null;
    });
  return loading;
}

function build() {
  const root = document.createElement("div");
  root.id = "glossary-panel";
  root.className = "glossary-panel";
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-modal", "false");
  root.setAttribute("aria-labelledby", "glossary-title");
  root.hidden = true;

  const head = document.createElement("div");
  head.className = "glossary-head";
  const title = document.createElement("h2");
  title.id = "glossary-title";
  title.textContent = t("common.glossary.title");
  const close = document.createElement("button");
  close.type = "button";
  close.id = "glossary-close";
  close.className = "bar-button";
  close.textContent = t("common.glossary.close");
  close.addEventListener("click", () => closeGlossary(true));
  head.append(title, close);

  const search = document.createElement("input");
  search.type = "search";
  search.id = "glossary-search";
  search.className = "glossary-search";
  search.setAttribute("aria-label", t("common.glossary.search"));
  search.placeholder = t("common.glossary.search");
  search.autocomplete = "off";
  search.addEventListener("input", renderList);

  const list = document.createElement("dl");
  list.id = "glossary-list";
  list.className = "glossary-list";

  root.append(head, buildAsk(), search, list);
  root.tabIndex = -1;
  root.addEventListener("keydown", (event) => {
    trapTab(event, root); // D3: the focus stays in the panel while it is open
    if (event.key === "Escape") {
      event.preventDefault();
      closeGlossary(true);
    }
  });
  document.body.appendChild(root);
  return root;
}

const fold = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

function renderList(focusKey = null) {
  const list = $("glossary-list");
  if (!list) return;
  list.replaceChildren();
  if (!terms) {
    const message = document.createElement("p");
    message.className = "glossary-empty";
    message.textContent = t("common.glossary.failed");
    list.appendChild(message);
    return;
  }
  const wanted = fold($("glossary-search").value.trim());
  const shown = [...terms]
    .sort((a, b) => a.term.localeCompare(b.term, document.documentElement.lang || undefined))
    .filter((entry) => !wanted || fold(`${entry.term} ${entry.definition}`).includes(wanted));
  if (!shown.length) {
    const none = document.createElement("p");
    none.className = "glossary-empty";
    none.textContent = t("common.glossary.empty");
    list.appendChild(none);
    return;
  }
  for (const entry of shown) {
    const name = document.createElement("dt");
    name.id = `glossary-term-${entry.key}`;
    name.dataset.term = entry.key;
    name.textContent = entry.term;
    const definition = document.createElement("dd");
    definition.textContent = entry.definition;
    list.append(name, definition);
  }
  if (typeof focusKey === "string") {
    const target = $(`glossary-term-${focusKey}`);
    target?.classList.add("glossary-current");
    target?.scrollIntoView({ block: "start" });
  }
}

// ---------- H7: a question answered from the repo's contents ----------

let askSeq = 0; // the last question asked: an older answer arriving late is dropped

function buildAsk() {
  const box = document.createElement("section");
  box.className = "ask";
  box.setAttribute("aria-labelledby", "ask-heading");
  const heading = document.createElement("h3");
  heading.id = "ask-heading";
  heading.className = "ask-heading";
  heading.textContent = t("common.ask.heading");
  const form = document.createElement("form");
  form.id = "ask-form";
  form.className = "ask-form";
  form.setAttribute("role", "search");
  const input = document.createElement("input");
  input.type = "search";
  input.id = "ask-input";
  input.className = "glossary-search ask-input";
  input.maxLength = 200;
  input.autocomplete = "off";
  input.setAttribute("aria-label", t("common.ask.label"));
  input.placeholder = t("common.ask.placeholder");
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.id = "ask-submit";
  submit.className = "bar-button";
  submit.textContent = t("common.ask.submit");
  form.append(input, submit);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    ask(input.value);
  });
  const results = document.createElement("div");
  results.id = "ask-results";
  results.className = "ask-results";
  results.hidden = true;
  const live = document.createElement("div");
  live.id = "ask-live";
  live.className = "ask-live";
  live.setAttribute("aria-live", "polite");
  box.append(heading, form, results, live);
  return box;
}

function sourceText(result) {
  const s = result.source;
  if (s.kind === "guide") return [t("common.ask.source_guide"), ...s.headings].join(" › ");
  if (s.kind === "glossary") return t("common.ask.source_glossary", { term: s.term });
  return t("common.ask.source_brick", { label: s.label });
}

// `{text, hit}` runs as text, each word found in a `<mark>`; never HTML from the server.
function fillRuns(node, runs, cutBefore = false, cutAfter = false) {
  node.replaceChildren();
  if (cutBefore) node.append("… ");
  for (const run of runs) {
    if (!run.hit) {
      node.append(run.text);
      continue;
    }
    const mark = document.createElement("mark");
    mark.textContent = run.text;
    node.appendChild(mark);
  }
  if (cutAfter) node.append(" …");
}

function renderResult(result, n) {
  const item = document.createElement("li");
  item.className = "ask-result";
  const source = document.createElement("p");
  source.className = "ask-source";
  if (result.source.kind === "glossary") {
    const link = document.createElement("button");
    link.type = "button";
    link.className = "ask-source-link";
    link.textContent = sourceText(result);
    link.addEventListener("click", () => showTerm(result.source.key));
    source.appendChild(link);
  } else {
    source.textContent = sourceText(result);
  }
  if (result.language !== language()) {
    const marker = document.createElement("span");
    marker.className = "ask-in-french";
    marker.textContent = ` ${t("common.ask.in_french")}`;
    source.appendChild(marker);
  }
  const quote = document.createElement("blockquote");
  quote.className = "ask-excerpt";
  quote.id = `ask-excerpt-${n}`;
  quote.lang = result.language;
  fillRuns(quote, result.excerpt, result.cut_before, result.cut_after);
  item.append(source, quote);
  if (result.cut_before || result.cut_after) {
    const more = document.createElement("button");
    more.type = "button";
    more.className = "ask-more";
    more.setAttribute("aria-expanded", "false");
    more.setAttribute("aria-controls", quote.id);
    more.textContent = t("common.ask.read_all");
    more.addEventListener("click", () => {
      const whole = more.getAttribute("aria-expanded") !== "true";
      if (whole) fillRuns(quote, result.passage);
      else fillRuns(quote, result.excerpt, result.cut_before, result.cut_after);
      more.setAttribute("aria-expanded", String(whole));
      more.textContent = t(whole ? "common.ask.read_less" : "common.ask.read_all");
    });
    item.appendChild(more);
  }
  return item;
}

function showAsk(nodes, announce) {
  const results = $("ask-results");
  results.replaceChildren(...nodes);
  results.hidden = !nodes.length;
  $("ask-live").textContent = announce;
}

async function ask(raw) {
  const question = raw.trim();
  if (!question) return;
  const seq = ++askSeq;
  let body = null;
  let status = 0;
  try {
    const response = await fetch(`/api/guide/search?q=${encodeURIComponent(question)}`);
    status = response.status;
    if (response.ok) body = await response.json();
  } catch {
    body = null;
  }
  if (seq !== askSeq || !panel) return;
  if (!body) {
    const failed = document.createElement("p");
    failed.className = "glossary-empty ask-empty";
    failed.textContent = t(status === 422 ? "common.ask.too_long" : "common.ask.failed");
    showAsk([failed], failed.textContent);
    return;
  }
  if (!body.results.length) {
    const none = document.createElement("p");
    none.className = "glossary-empty ask-empty";
    none.append(`${t("common.ask.empty")} `);
    const browse = document.createElement("button");
    browse.type = "button";
    browse.className = "ask-source-link ask-browse";
    browse.textContent = t("common.ask.browse");
    browse.addEventListener("click", () => {
      $("glossary-search").value = "";
      renderList();
      $("glossary-search").focus();
    });
    none.appendChild(browse);
    showAsk([none], t("common.ask.empty"));
    return;
  }
  const method = document.createElement("p");
  method.className = "ask-method";
  method.textContent = t("common.ask.method");
  const list = document.createElement("ol");
  list.className = "ask-list";
  list.append(...body.results.map(renderResult));
  const found = t("common.ask.found", { count: body.results.length });
  showAsk([method, list], `${found} ${t("common.ask.method")}`);
}

// A glossary source: the term shown and focused in the list below.
function showTerm(key) {
  $("glossary-search").value = "";
  renderList(key);
  const term = $(`glossary-term-${key}`);
  if (!term) return;
  term.tabIndex = -1;
  term.focus();
}

/** H7: opens the panel on its question box (the learner asked for it: the focus goes there). */
export async function openQuestion() {
  await openGlossary();
  $("ask-input").focus();
}

/** Opens the glossary, on the term `key` when given. `from` (K2): where Escape returns the focus,
 * even when the panel was already open. */
export async function openGlossary(key = null, from = null) {
  await ready;
  panel ??= build();
  if (from || panel.hidden) opener = from ?? document.activeElement;
  announceFloating("glossary"); // D3: one floating panel at a time
  panel.hidden = false;
  $("glossary-toggle")?.setAttribute("aria-expanded", "true");
  $("glossary-search").value = "";
  await load();
  renderList(key);
  if (!key) $("glossary-search").focus();
  else $("glossary-close").focus();
}

export function closeGlossary(returnFocus = false) {
  if (!panel || panel.hidden) return;
  panel.hidden = true;
  const toggle = $("glossary-toggle");
  toggle?.setAttribute("aria-expanded", "false");
  if (returnFocus) (opener?.isConnected ? opener : toggle)?.focus();
}

// ---------- citations ----------

function docLink(target, label) {
  const link = document.createElement("a");
  link.className = "doc-link";
  link.href = DOCS_URL + target;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = label;
  return link;
}

function termCite(key, shown) {
  const entry = byKey(key);
  const label = shown?.trim() || entry?.term || key;
  if (!entry) return document.createTextNode(label);
  const cite = document.createElement("button");
  cite.type = "button";
  cite.className = "glossary-cite";
  cite.dataset.term = key;
  cite.title = entry.definition;
  cite.textContent = label;
  return cite;
}

// Terms and documentation links alike, in the order of the text. A node without a whole citation
// is left as it is: replacing it by the same text would wake the observer of `bind` for ever.
function citeNode(node) {
  const text = node.nodeValue;
  // `matchAll` reads a copy: no `lastIndex` to reset (a `test` before it would skip a match).
  const found = [
    ...[...text.matchAll(CITATION)].map((match) => [match, termCite]),
    ...[...text.matchAll(DOC_CITATION)].map((match) => [match, docLink]),
  ].sort(([a], [b]) => a.index - b.index);
  if (!found.length) return;
  const parts = document.createDocumentFragment();
  let last = 0;
  for (const [match, build] of found) {
    if (match.index < last) continue; // inside the citation before it
    parts.append(text.slice(last, match.index), build(match[1], match[2]));
    last = match.index + match[0].length;
  }
  parts.append(text.slice(last));
  node.replaceWith(parts);
}

function citeAll(root) {
  if ((!terms && !unreadable) || !root) return;
  if (root.nodeType === Node.TEXT_NODE) {
    if (!skipped(root)) citeNode(root);
    return;
  }
  if (root.nodeType !== Node.ELEMENT_NODE || root.closest(SKIP)) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      /\[\[(g|doc):/.test(node.nodeValue) && !skipped(node) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT,
  });
  const found = [];
  while (walker.nextNode()) found.push(walker.currentNode);
  for (const node of found) citeNode(node);
}

// ---------- K2: « Qu'est-ce que c'est ? » after the fixed labels ----------

// One « ? » per label, put back when the label's text is rewritten (i18n.js), which also drops a
// child button. In a cell or a legend it can only be a child: the element's name is then said by
// `aria-label`, so that the button stays out of it. Beside anything else, on the same line.
function labelHelp(host) {
  const key = labels[host.dataset.i18n];
  if (!key || !byKey(key) || host.closest("button, a, label, summary")) return;
  let help = helps.get(host);
  if (!help) {
    help = document.createElement("button");
    help.type = "button";
    help.className = "label-help";
    help.dataset.term = key;
    helps.set(host, help);
  }
  const text = host.textContent.trim();
  const name = t("common.glossary.what", { label: text });
  if (help.getAttribute("aria-label") !== name) help.setAttribute("aria-label", name);
  if (host.matches("th, legend")) {
    if (host.getAttribute("aria-label") !== text) host.setAttribute("aria-label", text);
    if (help.parentNode !== host) host.append(help);
  } else if (help.previousElementSibling !== host) {
    const row = document.createElement("div");
    row.className = "label-help-row";
    // Moving a node blurs it: a heading focused by « Aller au contenu » or by a card, before the
    // glossary's answer came, keeps the focus.
    const focused = document.activeElement === host;
    host.replaceWith(row);
    row.append(host, help);
    if (focused) host.focus({ preventScroll: true });
  }
}

function helpAll() {
  for (const key of Object.keys(labels)) {
    for (const host of document.querySelectorAll(`[data-i18n="${key}"]`)) labelHelp(host);
  }
}

function bind() {
  // H7: « Une question ? » on the guided tour's line (module 1), where it exists.
  $("guide-ask")?.addEventListener("click", openQuestion);
  const toggle = $("glossary-toggle");
  if (!toggle) return;
  toggle.addEventListener("click", () => (panel && !panel.hidden ? closeGlossary(true) : openGlossary()));
  closeWhenOtherOpens("glossary", () => closeGlossary());
  // D3 (claude-code-52): Escape closes the panel wherever the focus is, and returns it to the opener.
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || event.defaultPrevented || !panel || panel.hidden) return;
    if (document.querySelector("dialog[open]")) return;
    event.preventDefault();
    closeGlossary(true);
  });
  document.addEventListener("click", (event) => {
    const cite = event.target.closest?.(".glossary-cite");
    if (cite) openGlossary(cite.dataset.term);
    const help = event.target.closest?.(".label-help");
    if (help) openGlossary(help.dataset.term, help);
  });
  // Texts arrive after load (bricks, scenarios, turns): cite what is added or rewritten.
  new MutationObserver((records) => {
    if (!terms && !unreadable) return;
    for (const record of records) {
      if (record.type === "characterData") citeAll(record.target);
      else for (const added of record.addedNodes) citeAll(added);
      if (record.target.dataset?.i18n) labelHelp(record.target); // K2: its text was rewritten
    }
  }).observe(document.body, { childList: true, subtree: true, characterData: true });
  ready.then(load);
}

bind();
