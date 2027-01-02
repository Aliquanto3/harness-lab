// G5 (E-02, I-13), U11: the « LLM nu » screen's structured-output demonstration, part D. What
// is imposed (the schema, then the grammar derived from it), then what the local model answers
// to the same request, free then bound to the grammar, one after the other. The answers come by
// the page's own stream, as a comparison's: `llm{n}.free` then `llm{n}.bound`, routed here by
// `llm.js` (`event`). The schema, the grammar and the verdict on each whole answer are the
// session's (AD-1); a stopped or failed answer keeps its text and has no verdict. A model that
// cannot be bound to a grammar (a cloud model, an engine without it) greys the button, its
// reason written beside it (D1). Texts: `structured.*` of `content/llm_lab.yaml`.

import { markBlocked, setUnavailable } from "./reasons.js";

const el = (tag, className, id) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (id) node.id = id;
  return node;
};

export function createStructured(ctx) {
  const { store, text, post, refusalText, busyReason, anyPending, renderBusy, stop, footprint } = ctx;
  const tx = (key, values) => text(`structured.${key}`, values);
  const root = document.getElementById("structured");
  if (!root) return { render() {}, event() {}, settle() {} };

  // The run this page asked: `id` "llm{n}"; `asking`, the POST has not said it yet and the
  // envelopes wait in `held`; `problem`, what the status line keeps once both answers ended.
  const run = { id: null, asking: false, held: [], problem: false };

  const intro = el("p", "llm-note");

  const makeGroup = (id) => {
    const group = el("section", "structured-group", id);
    const heading = el("h3", "structured-group-title", `${id}-title`);
    group.setAttribute("aria-labelledby", heading.id);
    group.append(heading);
    return { group, heading };
  };
  const makeBlock = (id, className) => {
    const box = el("section", `compare-lane ${className}`, id);
    const heading = el("h4", "structured-title", `${id}-title`);
    box.setAttribute("aria-labelledby", heading.id);
    const body = el("pre", "structured-pre");
    box.append(heading, body);
    return { box, heading, body };
  };
  const makeAnswer = (id) => {
    const block = makeBlock(id, "structured-lane");
    // Neither the text nor its state is a live region: only the verdict is read aloud.
    const state = el("p", "compare-lane-status structured-state");
    const verdict = el("p", "compare-lane-status structured-verdict");
    verdict.setAttribute("role", "status");
    block.box.append(state, verdict);
    return { ...block, state, verdict, text: "", started: false, ended: false };
  };

  const imposed = makeGroup("structured-imposed");
  const specs = el("div", "structured-specs");
  const schemaBlock = makeBlock("structured-schema", "structured-spec");
  const grammarBlock = makeBlock("structured-grammar", "structured-spec");
  const arrow = el("span", "structured-arrow");
  arrow.setAttribute("aria-hidden", "true"); // the grammar's title says it
  specs.append(schemaBlock.box, arrow, grammarBlock.box);
  imposed.group.append(specs);

  const answers = makeGroup("structured-answers");
  const promptLabel = el("p", "llm-note structured-label");
  const prompt = el("blockquote", "structured-prompt");
  const actions = el("div", "structured-actions");
  const button = el("button", "llm-button-secondary", "structured-button");
  button.type = "button";
  const stopButton = el("button", "llm-button-secondary", "structured-stop-button");
  stopButton.type = "button";
  stopButton.disabled = true;
  const status = el("span", "llm-status", "structured-status");
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  actions.append(button, stopButton, status);
  const lanes = el("div", "compare-lanes structured-lanes", "structured-lanes");
  lanes.hidden = true;
  const lane = { free: makeAnswer("structured-free"), bound: makeAnswer("structured-bound") };
  lanes.append(lane.free.box, lane.bound.box);
  const cost = el("div", "llm-footprint", "structured-footprint");
  cost.hidden = true;
  answers.group.append(promptLabel, prompt, actions, lanes, cost);
  root.append(intro, imposed.group, answers.group);

  const verdictText = (check) => {
    if (check.valid) return tx("g5_valid_text");
    if (!check.parsed) return tx("g5_not_json_text");
    const details = [];
    if (check.missing.length) details.push(tx("g5_missing_text", { fields: check.missing.join(", ") }));
    if (check.wrong_type.length) details.push(tx("g5_wrong_type_text", { fields: check.wrong_type.join(", ") }));
    if (check.extra.length) details.push(tx("g5_extra_text", { fields: check.extra.join(", ") }));
    return tx("g5_invalid_text", { details: details.join("; ") });
  };

  function setStatus(message, isError = false) {
    status.classList.toggle("is-error", isError);
    status.textContent = message;
  }

  // U9: the table of the answers that reached their end, once the second one is over.
  function showCost() {
    const ended = Object.values(lane).filter((block) => block.measure);
    footprint(cost, ended.map((block) => ({ label: block.heading.textContent })), ended.map((block) => block.measure));
  }

  function reset(block, state) {
    block.measure = null;
    block.text = "";
    block.started = false;
    block.ended = false;
    block.body.textContent = "";
    block.state.textContent = state;
    block.verdict.textContent = "";
    block.box.classList.remove("is-valid", "is-invalid");
  }

  function stateText(p, started) {
    if (p.status === "limit") return tx("g5_limit_text", { count: store.structured?.max_tokens });
    if (p.status === "error") return tx("g5_answer_failed_text");
    if (p.status === "cancelled") return tx(started ? "g5_answer_stopped_text" : "g5_not_started_text");
    return "";
  }

  function answerEnded(id, p) {
    const block = lane[id];
    const check = p.format_check;
    block.ended = true;
    block.measure = p.status === "completed" || p.status === "limit" ? p : null;
    // An answer that began and gave nothing says so; one that never began only says that.
    if (!block.text.trim() && block.started) block.body.textContent = tx("g5_empty_text");
    block.state.textContent = stateText(p, block.started);
    block.verdict.textContent = check ? verdictText(check) : "";
    block.box.classList.toggle("is-valid", Boolean(check?.valid));
    block.box.classList.toggle("is-invalid", Boolean(check) && !check.valid);
    if (p.status === "error") {
      run.problem = true;
      setStatus(tx("g5_error_text", { reason: p.message_text || "" }), true);
    } else if (p.status === "cancelled" && !run.problem) {
      run.problem = true;
      setStatus(tx("g5_stopped_text"));
    }
    if (id !== "bound") return;
    showCost();
    store.pending.structured = null;
    if (!run.problem) setStatus("");
    renderBusy();
  }

  function event(envelope) {
    if (run.asking) {
      run.held.push(envelope);
      return;
    }
    const p = envelope.payload;
    const [asked, id] = (p.request_id || envelope.step_id).split(".");
    if (!run.id || asked !== run.id) return; // another tab's, or a former run's
    const block = lane[id];
    if (envelope.kind === "llm_generation_started") {
      block.started = true;
      block.state.textContent = tx("g5_writing_text");
    } else if (envelope.kind === "llm_token") {
      // The blanks a model often starts with are not shown; the verdict reads without them too.
      const piece = block.text ? p.text : p.text.trimStart();
      block.text += piece;
      if (piece) block.body.append(piece); // a text node, never HTML
    } else if (envelope.kind === "llm_generation_ended") {
      answerEnded(id, p);
    }
  }

  // The session is back to `idle`: an answer whose end never came (its event could not be
  // traced) is over too, said as failed rather than left « en cours ».
  function settle() {
    if (!run.id || store.pending.structured !== run.id) return;
    for (const block of Object.values(lane)) {
      if (!block.ended) block.state.textContent = tx(block.started ? "g5_answer_failed_text" : "g5_not_started_text");
    }
    store.pending.structured = null;
    setStatus(tx("g5_answer_failed_text"), true);
  }

  async function start() {
    Object.assign(run, { id: null, asking: true, held: [], problem: false });
    store.pending.structured = "…";
    lanes.hidden = true;
    reset(lane.free, tx("g5_writing_text")); // nothing of the former run stays, even refused
    reset(lane.bound, tx("g5_waiting_text"));
    showCost(); // nothing of the former run's
    setStatus(tx("g5_running_text"));
    renderBusy();
    const answer = await post("/api/llm_lab/structured", {});
    const held = run.held;
    Object.assign(run, { asking: false, held: [] });
    if (!answer.ok) {
      store.pending.structured = null;
      setStatus(tx("g5_error_text", { reason: refusalText(answer) }), true);
      renderBusy();
      return;
    }
    run.id = store.pending.structured = answer.body.request_id;
    lanes.hidden = false;
    held.forEach(event);
    renderBusy();
  }
  button.addEventListener("click", start);
  stopButton.addEventListener("click", stop);

  function render() {
    const info = store.structured;
    if (!info) return;
    intro.textContent = tx("g5_intro_text");
    imposed.heading.textContent = tx("g5_imposed_title_text");
    answers.heading.textContent = tx("g5_answers_title_text");
    promptLabel.textContent = tx("g5_prompt_label_text");
    prompt.textContent = tx("g5_prompt_text");
    button.textContent = tx("g5_button_text");
    stopButton.textContent = text("generation.stop_text");
    stopButton.disabled = store.session.state !== "llm_lab"; // as the other « Arrêter »
    lane.free.heading.textContent = tx("g5_free_title_text");
    lane.bound.heading.textContent = tx("g5_constrained_title_text");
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

  return { render, event, settle };
}
