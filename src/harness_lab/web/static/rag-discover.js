// S26, tab « 0 Découvrir »: a question asked to the model alone then with the documents (both
// answers written ahead, content/rag_lab.yaml), the delivered files by theme, each readable with
// one click, and the two stages to come. A document's text is shown as text, never as HTML.
// Registered with the shell (`registerTab`); its fixed texts are `data-text` of rag.html.

import { numberFormat } from "./i18n.js";
import { withTabLinks } from "./tab-chip.js";
import { $, el, registerTab, text } from "./rag.js";

const TOPICS = ["access", "incidents", "hr", "messaging", "data", "vendors"];
let corpus = null; // GET /api/rag_lab/corpus
let selected = null; // the id of the document opened
let shownDoc = null; // the document drawn, as answered: redrawn only when it changes
let asked = 0; // the last document asked, so that a late answer is dropped

async function getJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function tags(doc) {
  const list = [];
  if (!doc.active) list.push(el("span", "rag-disc-tag", text("discover.set_aside_text")));
  if (doc.audience === "hr") list.push(el("span", "rag-disc-tag", text("discover.hr_only_text")));
  return list;
}

function drawList() {
  const host = $("rag-disc-files");
  const scroll = host.scrollTop;
  const focused = host.contains(document.activeElement) ? document.activeElement.dataset.doc : null;
  host.setAttribute("aria-label", text("discover.files_label_text"));
  host.replaceChildren();
  for (const topic of TOPICS) {
    const documents = corpus.documents.filter((doc) => doc.topic === topic);
    if (!documents.length) continue;
    host.append(el("h3", null, text(`discover.topics.${topic}_text`)));
    for (const doc of documents) {
      const button = el("button");
      button.type = "button";
      button.dataset.doc = doc.id;
      button.setAttribute("aria-pressed", String(doc.id === selected));
      const marks = tags(doc);
      button.append(el("span", null, doc.title_text), ...(marks.length ? [el("br"), ...marks] : []));
      button.addEventListener("click", () => open(doc.id));
      host.append(button);
    }
  }
  host.scrollTop = scroll;
  if (focused) host.querySelector(`[data-doc="${focused}"]`)?.focus();
}

// The words of the written answer, marked where the document says them.
function paragraph(body) {
  const node = el("p");
  const mark = text("discover.highlight_text");
  const at = shownDoc.id === text("discover.example_doc_id") ? body.indexOf(mark) : -1;
  if (at < 0) node.textContent = body;
  else node.append(body.slice(0, at), el("mark", null, mark), body.slice(at + mark.length));
  return node;
}

function drawDoc() {
  const host = $("rag-disc-doc");
  const [first, ...rest] = shownDoc.text.split(/\n\s*\n/);
  const heading = first.startsWith("# ");
  const title = el("h3", null, heading ? first.slice(2) : shownDoc.title_text);
  host.replaceChildren(el("code", null, shownDoc.file_name), title, ...tags(shownDoc));
  host.append(...(heading ? rest : [first, ...rest]).map(paragraph));
}

async function open(id) {
  selected = id;
  for (const button of document.querySelectorAll("#rag-disc-files [data-doc]")) {
    button.setAttribute("aria-pressed", String(button.dataset.doc === id));
  }
  const request = ++asked;
  let doc;
  try {
    doc = await getJson(`/api/rag_lab/corpus/${encodeURIComponent(id)}`);
  } catch {
    if (request === asked) $("rag-disc-error").hidden = false;
    return;
  }
  if (request !== asked) return;
  $("rag-disc-error").hidden = true;
  const same = JSON.stringify(doc) === JSON.stringify(shownDoc);
  const another = doc.id !== shownDoc?.id;
  shownDoc = doc;
  if (!same) drawDoc();
  if (another) $("rag-disc-doc").scrollTop = 0;
}

// « Réessayer », under the error, only when the list of files could not be read.
function offerRetry(failed) {
  let button = $("rag-disc-retry");
  if (!button) {
    if (!failed) return;
    button = el("button", "rag-button-secondary");
    button.type = "button";
    button.id = "rag-disc-retry";
    button.addEventListener("click", load);
    $("rag-disc-error").after(button);
  }
  button.textContent = text("discover.retry_text");
  button.hidden = !failed;
}

async function load() {
  const before = JSON.stringify(corpus);
  try {
    corpus = await getJson("/api/rag_lab/corpus");
  } catch {
    $("rag-disc-error").hidden = false;
    offerRetry(true);
    return;
  }
  $("rag-disc-error").hidden = true;
  offerRetry(false);
  $("rag-disc-docs-title").textContent = text("discover.docs_title_text", { count: corpus.documents.length });
  const words = numberFormat().format(Math.round(corpus.words / 100) * 100);
  $("rag-disc-help").textContent = text("discover.docs_help_text", { words });
  $("rag-disc-copy").hidden = !corpus.copy_changed;
  const known = corpus.documents.some((doc) => doc.id === selected);
  if (!known) {
    const example = text("discover.example_doc_id");
    selected = corpus.documents.some((doc) => doc.id === example) ? example : corpus.documents[0].id;
  }
  if (JSON.stringify(corpus) !== before) drawList();
  await open(selected);
}

function render() {
  const question = document.querySelector("#rag-panel-discover .rag-disc-question");
  question.textContent = text("default_question_text");
  // Called at each event of a run (another window, an MCP client): the button is drawn once, so
  // that it keeps the focus, and the files are read again by `show` only.
  if (!$("rag-disc-next").childElementCount) {
    $("rag-disc-next").replaceChildren(...withTabLinks($("rag-tabs"), text("discover.next_text")));
  }
}

// `show`: the work copy may have changed in « Construire » since the last look.
registerTab("discover", { render, show: load });
