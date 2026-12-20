// G5 (E-02, I-13): the « LLM nu » screen's structured-output demonstration. The same request
// answered twice by the local model, free then bound to a GBNF grammar, side by side. The page
// lays out what `POST /api/llm_lab/structured` returns (AD-1): the schema and the grammar are
// the session's, the verdict on each answer too. A model that cannot be bound to a grammar
// (a cloud model, an engine without it) greys the button, its reason written beside it (D1).
// Texts: `structured.*` of `content/llm_lab.yaml`, read through `ctx.text`.

import { markBlocked, setUnavailable } from "./reasons.js";

const el = (tag, className, id) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (id) node.id = id;
  return node;
};

export function createStructured(ctx) {
  const { store, text, post, busyReason, anyPending, renderBusy } = ctx;
  const tx = (key, values) => text(`structured.${key}`, values);
  const root = document.getElementById("structured");
  if (!root) return { render() {} };

  const title = el("h3", "compare-title", "structured-title");
  const intro = el("p", "llm-note");
  const promptLabel = el("p", "llm-note structured-label");
  const prompt = el("blockquote", "structured-prompt");
  const actions = el("div", "structured-actions");
  const button = el("button", "llm-button-secondary", "structured-button");
  button.type = "button";
  const status = el("span", "llm-status", "structured-status");
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  actions.append(button, status);

  const makeBlock = (id) => {
    const box = el("section", "compare-lane structured-lane", id);
    const heading = el("h4", "compare-lane-title");
    const body = el("pre", "structured-pre");
    const verdict = el("p", "compare-lane-status structured-verdict");
    verdict.setAttribute("role", "status");
    box.append(heading, body, verdict);
    return { box, heading, body, verdict };
  };
  const specs = el("div", "compare-lanes structured-specs");
  const schemaBlock = makeBlock("structured-schema");
  const grammarBlock = makeBlock("structured-grammar");
  specs.append(schemaBlock.box, grammarBlock.box);
  const lanes = el("div", "compare-lanes structured-lanes", "structured-lanes");
  lanes.hidden = true;
  const free = makeBlock("structured-free");
  const bound = makeBlock("structured-bound");
  lanes.append(free.box, bound.box);
  root.append(title, intro, promptLabel, prompt, specs, actions, lanes);

  const verdictText = (check) => {
    if (!check) return "";
    if (check.valid) return tx("g5_valid_text");
    if (!check.parsed) return tx("g5_not_json_text");
    const details = [];
    if (check.missing.length) details.push(tx("g5_missing_text", { fields: check.missing.join(", ") }));
    if (check.wrong_type.length) details.push(tx("g5_wrong_type_text", { fields: check.wrong_type.join(", ") }));
    if (check.extra.length) details.push(tx("g5_extra_text", { fields: check.extra.join(", ") }));
    return tx("g5_invalid_text", { details: details.join("; ") });
  };

  function show(block, answer, check) {
    block.body.textContent = answer || tx("g5_empty_text");
    block.verdict.textContent = verdictText(check);
    block.box.classList.toggle("is-valid", Boolean(check?.valid));
    block.box.classList.toggle("is-invalid", Boolean(check) && !check.valid);
  }

  async function run() {
    store.pending.structured = "…";
    lanes.hidden = true;
    status.classList.remove("is-error");
    status.textContent = tx("g5_running_text");
    renderBusy();
    const answer = await post("/api/llm_lab/structured", {});
    delete store.pending.structured;
    if (!answer.ok) {
      status.classList.add("is-error");
      status.textContent = tx("g5_error_text", { reason: String(answer.body?.detail ?? answer.status) });
    } else if (answer.body.cancelled) {
      status.textContent = tx("g5_stopped_text");
    } else {
      status.textContent = "";
      show(free, answer.body.free, answer.body.free_check);
      show(bound, answer.body.constrained, answer.body.check);
      lanes.hidden = false;
    }
    renderBusy();
  }
  button.addEventListener("click", run);

  function render() {
    const info = store.structured;
    if (!info) return;
    title.textContent = tx("g5_title_text");
    intro.textContent = tx("g5_intro_text");
    promptLabel.textContent = tx("g5_prompt_label_text");
    prompt.textContent = tx("g5_prompt_text");
    button.textContent = tx("g5_button_text");
    free.heading.textContent = tx("g5_free_title_text");
    bound.heading.textContent = tx("g5_constrained_title_text");
    schemaBlock.heading.textContent = tx("g5_schema_title_text");
    schemaBlock.body.textContent = JSON.stringify(info.schema, null, 2);
    grammarBlock.heading.textContent = tx("g5_grammar_title_text");
    grammarBlock.body.textContent = info.grammar;
    if (!info.available) {
      setUnavailable(button, info.reason_text || "-");
      return;
    }
    setUnavailable(button, "");
    const reason = busyReason();
    markBlocked(button, Boolean(reason) || anyPending(), "llm-busy", Boolean(reason));
  }

  return { render };
}
