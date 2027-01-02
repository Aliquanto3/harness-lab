// V1.2 story 4, tab « Construire » (CAP-2): the prepared-question selector of the bar, with its
// type's badge. The rest of the tab (the chain, its views, the focus, the costs) is the common
// `rag.js`. Registered with the shell (`registerTab`).

import { setUnavailable } from "./reasons.js";
import { $, el, keep, QUESTION_KEY, registerTab, store, text, userCorpus } from "./rag.js";

// A selector next to the free question, with its type's badge. Q2: the prepared questions are
// Exemplia's, so the selector waits while the chain reads « Mes documents ».
function renderPrepared() {
  const own = userCorpus();
  $("rag-question").placeholder = text(own ? "user_docs.question_placeholder_text" : "question_placeholder_text");
  const select = $("rag-prepared");
  const questions = store.questions;
  $("rag-prepared-box").hidden = !questions.length;
  if (!questions.length) return;
  const current = own ? null : questions.find((q) => q.question_text === $("rag-question").value);
  // Built once per list (and per language): a journal event must not close an open menu.
  const built = `${text("prepared.free_text")}|${questions.map((q) => `${q.id}:${q.question_text}`).join(",")}`;
  if (select.dataset.built !== built) buildOptions(select, questions, built);
  select.value = current?.id ?? "";
  const badge = $("rag-question-type");
  badge.hidden = !current;
  badge.textContent = current ? text(`prepared.types.${current.type}_text`) || current.type : "";
  badge.dataset.type = current?.type ?? "";
  setUnavailable(select, own ? text("user_docs.prepared_reason_text") : null);
}

function buildOptions(select, questions, built) {
  select.replaceChildren(new Option(text("prepared.free_text"), ""));
  const groups = new Map();
  for (const q of questions) {
    if (!groups.has(q.type)) {
      const group = el("optgroup");
      group.label = text(`prepared.types.${q.type}_text`) || q.type;
      groups.set(q.type, group);
    }
    groups.get(q.type).append(new Option(q.question_text, q.id));
  }
  select.append(...groups.values());
  select.dataset.built = built;
}

function pickPrepared() {
  const q = store.questions.find((x) => x.id === $("rag-prepared").value);
  const input = $("rag-question");
  if (q) {
    input.value = q.question_text;
    keep(QUESTION_KEY, input.value);
  }
  renderPrepared();
}

function mount() {
  $("rag-prepared").addEventListener("change", pickPrepared);
  $("rag-question").addEventListener("input", renderPrepared);
}

registerTab("build", { mount, render: renderPrepared });
