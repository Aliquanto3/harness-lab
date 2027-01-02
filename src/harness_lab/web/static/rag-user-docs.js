// Q2, « Mes documents » at the top of « Construire »: the learner's files (imported one after the
// other, listed, removed, erased) and the corpus the chain reads. Their names are written as
// text, never as HTML; the reasons are the session's (`/api/user_docs`). Registered with the
// shell (`registerTab`).

import { dateTimeFormat, t } from "./i18n.js";
import { installParts } from "./install-hint.js";
import { otherModelsLink } from "./other-models-link.js";
import { markBlocked, setUnavailable } from "./reasons.js";
import { dropUserPin } from "./rag-compare.js";
import { $, changed, chain, dropUserRun, el, fmtInt, installExtra, keep, post, QUESTION_KEY, refusalText, registerTab, setCorpus, store, text, userCorpus } from "./rag.js";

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
  scan: null, // Q5: why no passage can be looked for, and what the marks are worth
  poll: null,
  panelDrawn: "",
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
    docs.scan = answer.body.scan;
    if (!docs.list.length && userCorpus()) {
      pick("shipped");
      say(text("user_docs.back_text"));
    }
  }
  render();
  // Q5: a reading or a download under way: the list is read again until it ends.
  clearTimeout(docs.poll);
  if (docs.scan?.running || (docs.scan?.downloading && docs.scan.reason_text)) docs.poll = setTimeout(load, 700);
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

// ---------- Q5: the suspect passages ----------

async function scan(docId) {
  fresh = true;
  $("rag-user-said").replaceChildren();
  const answer = await call(`/api/user_docs/${encodeURIComponent(docId)}/scan`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
  if (!answer.ok) say(refusalText(answer), true);
  await load();
}

async function download(target) {
  const answer = await post("/api/intentions/download_model", { target });
  fresh = true;
  if (!answer.ok) say(refusalText(answer), true);
  await load();
}

function exclude(input) {
  const pipeline = chain();
  if (!pipeline || input.getAttribute("aria-disabled") === "true") {
    input.checked = false;
    return;
  }
  pipeline.exclude_suspect = input.checked;
  changed();
  renderControls();
}

// What a document's line says of its passages: never « 0 » for one that was not read.
function scanLines(doc) {
  const named = (key, params) => text(`user_docs.${key}`, params);
  const counted =
    doc.suspect_chunks > 0
      ? t("rag.user_docs_suspects", { count: doc.suspect_chunks, model: doc.model_text })
      : doc.suspect_chunks === 0
        ? named("scan_clear_text", { model: doc.model_text })
        : null;
  if (doc.scan === "running") return [named("scan_running_text")];
  if (doc.scan === "failed") return [counted, named("scan_failed_text", { reason: doc.reason_text })].filter(Boolean);
  if (doc.scan === "stale") return [counted, named("scan_stale_text", { model: doc.model_text })];
  return [counted ?? named("scan_none_text")];
}

// Why no passage can be looked for, with its button, then what the marks are worth.
function renderSuspects() {
  const scan = docs.scan;
  if (!scan) return;
  const input = $("rag-user-exclude");
  input.checked = Boolean(chain()?.exclude_suspect);
  markBlocked(input, Boolean(scan.reason_text) && !input.checked, "rag-user-scan-why");
  const why = $("rag-user-scan-why");
  why.textContent = scan.reason_text ?? "";
  why.hidden = !scan.reason_text;
  $("rag-user-limits").textContent = scan.limits_text;
  const notice = $("rag-user-scan-notice");
  notice.textContent = scan.notice_text ?? "";
  notice.hidden = !scan.notice_text;
  const drawn = JSON.stringify([scan.offer, scan.download, scan.target, scan.model_text, store.session?.state, store.session?.reason_text, text("user_docs.scan_text")]);
  if (docs.panelDrawn === drawn) return;
  docs.panelDrawn = drawn;
  const box = $("rag-user-scan-action");
  const held = box.contains(document.activeElement);
  const parts = installParts(scan.offer, { session: store.session, onInstall: installExtra, focusKey: "install-extra:guardrails:user-docs" });
  if (scan.download) {
    const button = el("button", "rag-button-secondary rag-download", scan.download.label_text);
    button.type = "button";
    button.dataset.target = scan.download.target;
    button.addEventListener("click", () => download(scan.download.target));
    parts.push(button);
  }
  if (scan.target) parts.push(otherModelsLink("rag", scan.target, scan.model_text, "rag-other-models"));
  box.replaceChildren(...parts);
  if (held) (box.querySelector("button, a") ?? input).focus();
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
  for (const button of $("rag-user-list").querySelectorAll("button[data-act=remove]")) markBlocked(button, docs.erasing, "rag-user-erase-d1-why");
  const unable = Boolean(docs.scan?.reason_text);
  for (const button of $("rag-user-list").querySelectorAll("button[data-act=scan]")) markBlocked(button, docs.erasing || unable, unable ? "rag-user-scan-why" : "rag-user-erase-d1-why");
  renderSuspects();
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
  remove.dataset.act = "remove";
  item.append(el("span", "rag-doc-title", doc.title_text), el("span", "rag-note", about.join(" · ")), remove);
  const found = el("span", "rag-user-scan");
  found.classList.toggle("is-suspect", doc.suspect_chunks > 0);
  found.setAttribute("role", "status");
  found.textContent = scanLines(doc).join(" ");
  item.append(found);
  if (["none", "failed", "stale"].includes(doc.scan)) {
    const again = el("button", "rag-button-secondary", text(doc.scan === "stale" ? "user_docs.rescan_text" : "user_docs.scan_text"));
    again.type = "button";
    again.dataset.act = "scan";
    again.setAttribute("aria-label", text(doc.scan === "stale" ? "user_docs.rescan_label_text" : "user_docs.scan_label_text", { name: doc.title_text }));
    again.addEventListener("click", () => {
      if (again.getAttribute("aria-disabled") !== "true") scan(doc.doc_id);
    });
    item.append(again);
  }
  return item;
}

function renderList() {
  const list = $("rag-user-list");
  const shown = docs.list ?? [];
  const drawn = JSON.stringify([text("user_docs.remove_text"), shown]);
  if (docs.drawn !== drawn) {
    // The keyboard's focus stays on its document, on the same button when it is still there.
    const held = list.contains(document.activeElement) ? document.activeElement : null;
    const [doc, act] = [held?.closest("li")?.dataset.doc, held?.dataset.act];
    list.replaceChildren(...shown.map(row));
    docs.drawn = drawn;
    if (doc) (list.querySelector(`li[data-doc="${doc}"] button[data-act="${act}"]`) ?? list.querySelector(`li[data-doc="${doc}"] button`))?.focus();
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
  $("rag-user-exclude").addEventListener("change", (event) => exclude(event.target));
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
