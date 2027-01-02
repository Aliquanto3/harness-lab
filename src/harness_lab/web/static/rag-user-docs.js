// Q2, « Mes documents » at the top of « Construire »: the learner's files (imported one after the
// other, listed, removed, erased) and the corpus the chain reads. Their names are written as
// text, never as HTML; the reasons are the session's (`/api/user_docs`). Registered with the
// shell (`registerTab`).

import { dateTimeFormat, t } from "./i18n.js";
import { markBlocked, setUnavailable } from "./reasons.js";
import { dropUserPin } from "./rag-compare.js";
import { $, chain, dropUserRun, el, fmtInt, keep, QUESTION_KEY, refusalText, registerTab, setCorpus, store, text, userCorpus } from "./rag.js";

const docs = {
  list: null, // not read yet
  limits: null,
  failed: false,
  reading: null, // { name, n, total } while files are imported
  erasing: false,
  asking: false, // the confirmation is open
  drawn: "", // what the list shows, so that a redraw never takes the focus away
  asked: 0, // the last reading of the list asked: a late answer is dropped
  question: null, // the question asked of Exemplia, given back with it
};

// ---------- the API ----------

async function call(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    return { ok: false, status: 0, body: {} };
  }
  let body = {};
  try {
    body = await response.json();
  } catch {
    body = {};
  }
  return { ok: response.ok, status: response.status, body };
}

async function load() {
  const asked = (docs.asked += 1);
  const answer = await call("/api/user_docs");
  if (asked !== docs.asked) return;
  docs.failed = !answer.ok;
  if (answer.ok) {
    docs.list = answer.body.documents;
    docs.limits = answer.body.limits;
    if (!docs.list.length && userCorpus()) {
      pick("shipped");
      say(text("user_docs.back_text"));
    }
  }
  render();
}

// ---------- the corpus the chain reads ----------

// A question prepared for Exemplia makes no sense on the learner's documents: put aside, and
// given back with Exemplia unless another one was typed.
function pick(corpus) {
  if (!chain() || (corpus === "user") === userCorpus()) return;
  const input = $("rag-question");
  const typed = input.value.trim();
  if (corpus === "user") {
    const shipped = [text("default_question_text"), ...store.questions.map((q) => q.question_text)];
    if (shipped.includes(typed)) {
      docs.question = typed;
      input.value = "";
    }
  } else if (!typed) {
    input.value = docs.question ?? text("default_question_text");
  }
  keep(QUESTION_KEY, input.value);
  setCorpus(corpus);
}

// ---------- what was done, said once ----------

let fresh = true; // the next line replaces the former ones

function say(line, isError = false) {
  const box = $("rag-user-said");
  if (fresh) box.replaceChildren();
  fresh = false;
  box.append(el("p", isError ? "rag-copy-error" : "rag-note", line));
}

// ---------- the import: one file after the other ----------

// A file's name as the session keeps it: no control nor bidirectional mark, which could make
// « exe.txt » read « txt.exe ».
const shownName = (name) => name.replace(/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/gu, "");

// The file in base64. Beyond the bound, one byte more is enough for the session to refuse it
// with its own reason.
function encoded(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1] ?? "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file.slice(0, docs.limits.max_file_mb * 1024 * 1024 + 1));
  });
}

async function importFiles(files) {
  if (docs.reading || docs.erasing || !docs.limits || !files.length) return;
  fresh = true;
  $("rag-user-said").replaceChildren();
  for (const [index, file] of files.entries()) {
    const name = shownName(file.name);
    docs.reading = { name, n: index + 1, total: files.length };
    renderControls();
    let data;
    try {
      data = await encoded(file);
    } catch {
      say(text("user_docs.refused_text", { name, reason: text("user_docs.read_failed_text") }), true);
      continue;
    }
    const answer = await call("/api/user_docs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: file.name, data_base64: data }),
    });
    if (answer.ok) say(text("user_docs.imported_text", { name: answer.body.document.title_text }));
    else say(text("user_docs.refused_text", { name, reason: refusalText(answer) }), true);
    await load();
  }
  docs.reading = null;
  renderControls();
}

// ---------- the erasure ----------

async function erase(docId = null) {
  if (docs.erasing) return;
  docs.erasing = true;
  docs.asking = false;
  fresh = true;
  render();
  $("rag-user-erase").focus();
  const answer = await call(docId ? `/api/user_docs/${encodeURIComponent(docId)}` : "/api/user_docs", { method: "DELETE" });
  docs.erasing = false;
  if (answer.ok) {
    const { documents, files, remaining } = answer.body.report;
    if (documents.length) say(t("rag.user_docs_erased", { count: documents.length }));
    else if (files.length) say(text("user_docs.erased_files_text"));
    else if (!remaining.length) say(text("user_docs.nothing_text"));
    if (remaining.length) say(text("user_docs.remaining_text", { files: remaining.join(", ") }), true);
  } else {
    say(refusalText(answer), true);
  }
  await load();
}

function askErase() {
  docs.asking = true;
  render();
  $("rag-user-erase-no")?.focus();
}

function keepAll() {
  docs.asking = false;
  render();
  $("rag-user-erase").focus();
}

// ---------- drawing ----------

function renderControls() {
  if (!store.content) return;
  const own = userCorpus();
  const empty = !docs.list?.length;
  $("rag-corpus-shipped").setAttribute("aria-pressed", String(!own));
  $("rag-corpus-user").setAttribute("aria-pressed", String(own));
  setUnavailable($("rag-corpus-user"), empty && !own ? text("user_docs.corpus_empty_text") : null, { after: $("rag-corpus-user").parentElement });
  const reading = docs.reading && text("user_docs.reading_text", { name: docs.reading.name, n: fmtInt(docs.reading.n), total: fmtInt(docs.reading.total) });
  const erasing = docs.erasing ? text("user_docs.erasing_text") : null;
  setUnavailable($("rag-user-import"), reading || erasing);
  if (!reading && !erasing) markBlocked($("rag-user-import"), !docs.limits); // the bounds not read yet
  setUnavailable($("rag-user-erase"), erasing);
  for (const button of $("rag-user-list").querySelectorAll("button")) markBlocked(button, docs.erasing, "rag-user-erase-d1-why");
  const limits = docs.limits;
  $("rag-user-import-hint").textContent = limits
    ? text("user_docs.import_hint_text", {
        files: fmtInt(limits.max_files),
        mb: fmtInt(limits.max_file_mb),
        chars: fmtInt(limits.max_total_chars),
      })
    : "";
}

function row(doc) {
  const item = el("li", "rag-user-doc");
  item.dataset.doc = doc.doc_id;
  const added = dateTimeFormat({ dateStyle: "medium", timeStyle: "short" }).format(new Date(doc.added_at));
  const about = [text(`user_docs.kinds.${doc.kind}`), text("user_docs.chars_text", { count: fmtInt(doc.chars) }), added];
  const remove = el("button", "rag-button-secondary", text("user_docs.remove_text"));
  remove.type = "button";
  remove.setAttribute("aria-label", text("user_docs.remove_label_text", { name: doc.title_text }));
  remove.addEventListener("click", () => erase(doc.doc_id));
  item.append(el("span", "rag-doc-title", doc.title_text), el("span", "rag-note", about.join(" · ")), remove);
  return item;
}

function renderList() {
  const list = $("rag-user-list");
  const shown = docs.list ?? [];
  const drawn = JSON.stringify([text("user_docs.remove_text"), shown]);
  if (docs.drawn !== drawn) {
    list.replaceChildren(...shown.map(row));
    docs.drawn = drawn;
  }
  list.hidden = !shown.length;
  const empty = $("rag-user-empty");
  empty.hidden = !docs.failed && (docs.list === null || shown.length > 0);
  empty.textContent = text(docs.failed ? "user_docs.list_failed_text" : "user_docs.empty_text");
}

function renderConfirm() {
  const box = $("rag-user-confirm");
  if (box.hidden === !docs.asking && box.dataset.drawn === text("user_docs.confirm_text")) return;
  box.hidden = !docs.asking;
  box.dataset.drawn = text("user_docs.confirm_text");
  if (!docs.asking) {
    box.replaceChildren();
    return;
  }
  const choice = (id, path, act) => {
    const button = el("button", "rag-button-secondary", text(path));
    button.type = "button";
    button.id = id;
    button.addEventListener("click", act);
    return button;
  };
  box.replaceChildren(
    el("span", null, text("user_docs.confirm_text")),
    choice("rag-user-erase-yes", "user_docs.confirm_yes_text", () => erase()),
    choice("rag-user-erase-no", "user_docs.confirm_no_text", keepAll),
  );
}

function render() {
  if (!store.content || !chain()) return;
  renderList();
  renderConfirm();
  renderControls();
}

function mount() {
  $("rag-corpus-shipped").addEventListener("click", () => pick("shipped"));
  $("rag-corpus-user").addEventListener("click", () => pick("user"));
  $("rag-user-import").addEventListener("click", () => $("rag-user-file").click());
  $("rag-user-file").addEventListener("change", (event) => {
    const files = [...event.target.files];
    event.target.value = ""; // the same file may be chosen again
    importFiles(files);
  });
  $("rag-user-erase").addEventListener("click", askErase);
  $("rag-user-confirm").addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    keepAll();
  });
  load();
}

// Another page may import or erase too: the list is read again. What a run or the pin holds of a
// document erased leaves the page with it.
function envelope(event) {
  if (event.kind === "user_docs_erased") {
    dropUserRun();
    dropUserPin();
  }
  load();
}

registerTab("user_docs", { mount, render, envelope });
