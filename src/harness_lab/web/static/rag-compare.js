// V1.2 story 4, tab « Comparer » (CAP-9): the pinned run kept as a small snapshot in the browser
// (it survives a reload), drawn beside the current run, row by row (search, context, answer,
// costs), the differences marked. Figures and strings are the session's (AD-1). Registered with
// the shell (`registerTab`); the pin button sits in the Build bar, wired here.

import { createStepper } from "./diagram.js";
import { tabButton, withTabLinks } from "./tab-chip.js";
import { fillTaskBox } from "./task-box.js";
import { $, costFigures, el, fmtInt, keep, quote, registerTab, store, stored, text } from "./rag.js";

const PIN_KEY = "harness_lab.ragLab.pin";
const RETRIEVAL_KINDS = ["vector_search", "lexical_search", "fusion", "rerank"];
// Q7: the stages that decide (System One's three, Corrective RAG's fallback): their sentence.
const DECISION_STEPS = ["router", "passage_filter", "fallback", "grounding_check"];
let pin = null; // the pinned run's snapshot
let stepsOpen = false; // K12: « Étape par étape » stays open across the redraws
let stepsAt = null; // K12: the step shown for the same two runs, { pair, kind }, kept across the redraws

// ----- the pin: a run kept as a small snapshot, drawn beside the current one -----

function loadPin() {
  try {
    const pin = JSON.parse(stored(PIN_KEY) ?? "null");
    const ok = pin && typeof pin === "object" && Array.isArray(pin.stages) && pin.stages.every((s) => s && Array.isArray(s.items));
    return ok ? pin : null;
  } catch {
    return null;
  }
}

// A finished run as the comparison reads it: the question, the chain's names, each stage's
// passages (rank, title: no text), the prompt and the answer, the costs by time. Strings and
// figures of the session's events, none computed here (AD-1).
function snapshotOf(run, costs, update) {
  const stages = run.stages.map((s) => ({
    kind: s.kind,
    option: s.option,
    label_text: s.label_text,
    option_label_text: s.option_label_text,
    status: s.status,
    items: (s.ended?.items ?? []).map((i) => ({ key: `${i.doc_id}:${i.chunk_id}`, rank: i.rank, title_text: i.title_text })),
    prompt_text: s.ended?.prompt_text ?? null,
    output_text: s.kind === "generation" ? (s.ended?.output_text ?? "") : "",
    // Q7: what a deciding stage said (its own sentence, or why it was skipped), and, for a
    // check that regenerated, the answer that stands.
    decision_text: DECISION_STEPS.includes(s.kind) ? ((s.status === "skipped" ? s.ended?.error_text : s.ended?.output_text) ?? "") : "",
    final_answer: s.ended?.self_rag?.final_answer ?? null,
  }));
  return {
    // S25: which run this is, so a column is never compared with itself unsaid. The time of its
    // start tells apart the `run_id`s, which begin again when the application restarts.
    run_key: `${run.runId}@${run.startedAt}`,
    question: run.question,
    corpus: run.corpus, // Q2
    at: run.startedAt,
    stages,
    costs: { build: costs.build ?? null, update: update?.summary ?? null, query: costs.query ?? null },
  };
}

const runEndedWell = () => Boolean(store.run?.ended && store.run.ended.status === "ok");

function pinRun() {
  if (!runEndedWell()) return;
  pin = snapshotOf(store.run, store.costs, store.update);
  // Q2: a run on « Mes documents » is never written in the browser's storage: it holds their text.
  if (pin.corpus === "user") forgetPin();
  else keep(PIN_KEY, JSON.stringify(pin));
  renderPin();
  renderCompare();
}

function forgetPin() {
  try {
    localStorage.removeItem(PIN_KEY);
  } catch {
    // no storage: the pin lived with the page
  }
}

// Q2: the documents it read are erased: the pin goes with them.
export function dropUserPin() {
  if (pin?.corpus === "user") unpinRun();
}

function unpinRun() {
  pin = null;
  forgetPin();
  renderPin();
  renderCompare();
}

function renderPin() {
  const ready = runEndedWell();
  const button = $("rag-pin");
  button.disabled = !ready;
  button.title = ready ? "" : text("compare.pin_wait_text");
  const said = pin ? [text("compare.pinned_status_text", { question: quote(pin.question) })] : [];
  if (pin?.corpus === "user") said.push(text("user_docs.pin_text"));
  $("rag-pin-status").textContent = said.join(" ");
}

// The roles the comparison aligns the stages on, whatever the chains: the search (the last
// retrieval stage's list), the context (what the prompt receives), the answer.
function roleOf(snap, role) {
  if (role === "search") {
    const found = snap.stages.filter((s) => RETRIEVAL_KINDS.includes(s.kind) && s.items.length);
    return { items: found[found.length - 1]?.items ?? [] };
  }
  if (role === "context") return { items: snap.stages.find((s) => s.kind === "context")?.items ?? [] };
  const stage = snap.stages.find((s) => s.kind === "generation");
  // Q7: a check that regenerated (Self-RAG) holds the answer that stands, not the first one.
  const final = snap.stages.findLast((s) => s.final_answer)?.final_answer;
  return { items: [], answer: final ?? stage?.output_text ?? "", prompt: stage?.prompt_text ?? null };
}

function passageList(items, others, side) {
  const list = el("ol", "rag-cmp-passages");
  const known = new Set(others.map((i) => i.key));
  for (const item of items) {
    // What the other column lacks: lost (pinned side), added (current side).
    const apart = !known.has(item.key);
    const li = el("li", apart ? "is-apart" : "");
    li.dataset.key = item.key;
    li.append(el("span", "rag-num", fmtInt(item.rank)), el("span", "rag-doc-title", item.title_text));
    if (apart) li.append(el("span", `rag-cmp-mark is-${side}`, text(side === "pinned" ? "compare.lost_text" : "compare.added_text")));
    list.append(li);
  }
  if (!items.length) list.append(el("li", "rag-note", text("compare.none_text")));
  return list;
}

const COST_KEYS = ["tokens", "duration_ms", "usd", "energy_wh_min", "gco2e_min"];
const costDiffers = (a, b) => COST_KEYS.some((k) => (a?.[k] ?? null) !== (b?.[k] ?? null));

function cmpRow(role, title) {
  const row = el("section", "rag-cmp-row");
  row.dataset.role = role;
  const cells = el("div", "rag-cmp-cells");
  row.append(el("h4", "rag-cmp-row-title", title), cells);
  return { row, cells };
}

function cmpCell(side) {
  const cell = el("div", "rag-cmp-cell");
  cell.dataset.side = side;
  return cell;
}

// S25: a text which names a tab (`{tab:build}`), the name drawn as the bar's, clickable.
function linked(tag, className, path) {
  const node = el(tag, className);
  node.append(...withTabLinks($("rag-tabs"), text(path)));
  return node;
}

function compareHead(side, snap) {
  const head = el("div", "rag-cmp-head");
  head.dataset.side = side;
  head.append(
    el("h3", "rag-cmp-side", text(side === "pinned" ? "compare.pinned_text" : "compare.current_text")),
    linked("p", "rag-note rag-cmp-help", `compare.${side === "pinned" ? "pinned" : "current"}_help_text`),
  );
  if (!snap) {
    head.append(linked("p", "rag-note rag-cmp-empty", side === "pinned" ? "compare.empty_pin_text" : "compare.empty_current_text"));
    return head;
  }
  const when = snap.at ? new Date(snap.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "";
  head.append(
    el("p", "rag-cmp-arch", snap.stages.map((s) => s.option_label_text).join(" → ")),
    el("p", "rag-cmp-question", quote(snap.question)),
    ...(snap.corpus === "user" ? [el("p", "rag-note rag-cmp-corpus", text("user_docs.corpus_user_text"))] : []),
    el("p", "rag-note", text("compare.at_text", { time: when })),
  );
  return head;
}

function passageRow(role, pinned, current) {
  const [a, b] = [roleOf(pinned, role), roleOf(current, role)];
  const { row, cells } = cmpRow(role, text(`compare.${role}_text`));
  const same = a.items.length === b.items.length && a.items.every((item, n) => item.key === b.items[n]?.key);
  row.classList.toggle("is-diff", !same);
  const left = cmpCell("pinned");
  const right = cmpCell("current");
  left.append(passageList(a.items, b.items, "pinned"));
  right.append(passageList(b.items, a.items, "current"));
  cells.append(left, right);
  row.append(el("p", "rag-note rag-cmp-verdict", text(same ? "compare.same_text" : "compare.differs_text")));
  return row;
}

function answerRow(pinned, current) {
  const parts = [roleOf(pinned, "answer"), roleOf(current, "answer")];
  const { row, cells } = cmpRow("answer", text("compare.answer_text"));
  row.classList.toggle("is-diff", parts[0].answer !== parts[1].answer);
  for (const [side, part] of [
    ["pinned", parts[0]],
    ["current", parts[1]],
  ]) {
    const cell = cmpCell(side);
    cell.append(el("p", "rag-cmp-answer", part.answer || text("compare.no_answer_text")));
    if (part.prompt) {
      const details = el("details", "rag-cmp-prompt");
      details.append(el("summary", "", text("compare.prompt_text")), el("pre", "rag-prompt", part.prompt));
      cell.append(details);
    }
    cells.append(cell);
  }
  return row;
}

// Q7: the decisions of each chain, stage by stage (the router's, the filter's, the fallback's,
// the check's and Self-RAG's regeneration), each in the session's own words.
function decisionsRow(pinned, current) {
  const { row, cells } = cmpRow("decisions", text("compare.decisions_text"));
  const lines = (snap) => snap.stages.filter((s) => s.decision_text);
  row.classList.toggle("is-diff", JSON.stringify(lines(pinned).map((s) => s.decision_text)) !== JSON.stringify(lines(current).map((s) => s.decision_text)));
  for (const [side, snap] of [
    ["pinned", pinned],
    ["current", current],
  ]) {
    const cell = cmpCell(side);
    const list = el("ol", "rag-cmp-decisions");
    for (const stage of lines(snap)) {
      const item = el("li", "rag-cmp-decision");
      item.dataset.kind = stage.kind;
      item.append(el("strong", "", stage.label_text), el("span", "", ` : ${stage.decision_text}`));
      if (stage.final_answer) item.append(el("em", "rag-cmp-final", text("compare.final_text", { answer: stage.final_answer })));
      list.append(item);
    }
    if (!list.children.length) list.append(el("li", "rag-note", text("compare.no_decision_text")));
    cell.append(list);
    cells.append(cell);
  }
  return row;
}

function costsRow(pinned, current) {
  const { row, cells } = cmpRow("costs", text("compare.costs_text"));
  const left = cmpCell("pinned");
  const right = cmpCell("current");
  let anyDiff = false;
  for (const phase of ["build", "update", "query"]) {
    const a = pinned.costs?.[phase] ?? null;
    const b = current.costs?.[phase] ?? null;
    const diff = costDiffers(a, b);
    anyDiff = anyDiff || diff;
    for (const [cell, summary] of [
      [left, a],
      [right, b],
    ]) {
      const block = el("div", `rag-cmp-cost${diff ? " is-diff" : ""}`);
      block.dataset.phase = phase;
      block.append(el("h5", "rag-cost-title", text(`costs.${phase}_text`)));
      block.append(summary ? costFigures(summary) : el("p", "rag-note", text("costs.not_measured_text")));
      cell.append(block);
    }
  }
  row.classList.toggle("is-diff", anyDiff);
  cells.append(left, right);
  return row;
}

// K12: « Étape par étape », under the four rows: each stage of the two chains side by side, one
// at a time, with ◀ ▶. The pin keeps the stages already: nothing is run again. The first step
// where the two runs part is said, and the view opens on it. Strings and lists are the session's.
const stagesReadable = (snap) => snap.stages.every((s) => typeof s.kind === "string" && s.kind && typeof s.label_text === "string");

// The stages of both chains in one order: the pinned chain's, the current one's extra stages put
// after the stage that precedes them.
function mergedKinds(pinned, current) {
  const kinds = pinned.stages.map((s) => s.kind);
  let at = -1;
  for (const { kind } of current.stages) {
    const known = kinds.indexOf(kind);
    if (known >= 0) at = known;
    else kinds.splice(++at, 0, kind);
  }
  return kinds;
}

// What a stage shows of a run, to tell whether two runs part there: its passages, else its words.
// A pin from before Q7 has no `decision_text`: read as empty, like the current run's, not as a gap.
const stageSignature = (s) => JSON.stringify([s.items.map((i) => i.key), (s.kind === "generation" ? s.output_text : s.decision_text) ?? ""]);

function stepFrames(pinned, current) {
  return mergedKinds(pinned, current).map((kind) => {
    const a = pinned.stages.find((s) => s.kind === kind) ?? null;
    const b = current.stages.find((s) => s.kind === kind) ?? null;
    return { kind, a, b, name: (b ?? a).label_text, apart: !a || !b || stageSignature(a) !== stageSignature(b) };
  });
}

function stepCell(side, stage, other) {
  const cell = cmpCell(side);
  if (!stage) {
    cell.classList.add("is-absent");
    cell.append(el("p", "rag-cmp-absent", text("compare.steps_absent_text")));
    return cell;
  }
  cell.append(el("p", "rag-cmp-arch", stage.option_label_text ?? ""));
  if (stage.kind === "generation") {
    cell.append(el("p", "rag-cmp-answer", stage.output_text || text("compare.no_answer_text")));
  } else if (stage.items.length || !stage.decision_text) {
    cell.append(passageList(stage.items, other?.items ?? [], side));
  }
  if (stage.decision_text) cell.append(el("p", "rag-cmp-decision", stage.decision_text));
  return cell;
}

// Exported for the E2E `rag_lab_compare_steps`, which draws it from two fixed snapshots.
export function stepsView(pinned, current) {
  const details = el("details", "rag-cmp-steps");
  details.open = stepsOpen;
  details.addEventListener("toggle", () => {
    stepsOpen = details.open;
  });
  details.append(el("summary", "", text("compare.steps_text")));
  if (!stagesReadable(pinned) || !stagesReadable(current)) {
    details.append(el("p", "rag-note rag-cmp-steps-missing", text("compare.steps_unreadable_text")));
    return details;
  }
  const frames = stepFrames(pinned, current);
  const first = frames.findIndex((f) => f.apart);
  details.dataset.firstGap = first >= 0 ? frames[first].kind : "";
  details.append(
    el("p", "rag-note rag-cmp-first-gap", first >= 0 ? text("compare.steps_first_gap_text", { name: frames[first].name }) : text("compare.steps_no_gap_text")),
  );
  const host = el("div", "rag-cmp-stepper");
  const body = el("div", "rag-cmp-step");
  // The same two runs drawn again (an event, a language): the step being read stays.
  const pair = JSON.stringify([pinned.at ?? null, current.at ?? null, pinned.question, current.question]);
  const show = (frame, index) => {
    if (!frame) return; // no stage on either side: nothing to draw
    stepsAt = { pair, kind: frame.kind };
    body.dataset.kind = frame.kind;
    const title = el("h5", "rag-cmp-step-title", text("compare.steps_position_text", { n: index + 1, total: frames.length, name: frame.name }));
    const cells = el("div", "rag-cmp-cells");
    cells.append(stepCell("pinned", frame.a, frame.b), stepCell("current", frame.b, frame.a));
    const verdict = !frame.a || !frame.b ? "compare.steps_one_side_text" : frame.apart ? "compare.steps_differs_text" : "compare.steps_same_text";
    body.replaceChildren(title, cells, el("p", "rag-note rag-cmp-verdict", text(verdict)));
    body.classList.toggle("is-diff", frame.apart);
  };
  details.append(host, body);
  // Read before the frames are loaded: `load` shows the last one, and `show` notes it.
  const kept = stepsAt?.pair === pair ? frames.findIndex((f) => f.kind === stepsAt.kind) : -1;
  const stepper = createStepper(host, { onShow: show, describe: (frame) => frame.name, liveText: text("compare.steps_last_text") });
  stepper.load(frames);
  stepper.show(kept >= 0 ? kept : Math.max(first, 0));
  return details;
}

// S25: the run compared with itself, said in a live region kept in the page (rag.html), written
// only when it changes. A pin of an older version has no `run_key`: nothing is said.
function renderSameRun(pinned, current) {
  const box = $("rag-cmp-status");
  const same = Boolean(pinned?.run_key && pinned.run_key === current?.run_key);
  if (same === box.childElementCount > 0) return;
  box.replaceChildren();
  if (!same) return;
  const note = linked("p", "rag-cmp-same", "compare.same_run_text");
  note.prepend(el("strong", "", text("compare.same_run_title_text")), " ");
  box.append(note);
}

function renderCompare() {
  const box = $("rag-cmp");
  if (!box || !store.content) return;
  const pinned = pin;
  const current = runEndedWell() ? snapshotOf(store.run, store.costs, store.update) : null;
  $("rag-unpin").hidden = !pinned;
  const heads = el("div", "rag-cmp-heads");
  heads.append(compareHead("pinned", pinned), compareHead("current", current));
  const parts = [heads];
  renderSameRun(pinned, current);
  if (pinned && current) {
    if (pinned.question !== current.question) parts.push(el("p", "rag-note rag-cmp-warning", text("compare.other_question_text")));
    parts.push(passageRow("search", pinned, current), passageRow("context", pinned, current), decisionsRow(pinned, current), answerRow(pinned, current), costsRow(pinned, current), stepsView(pinned, current));
  } else {
    // Audit A5: nothing to compare yet (one side or both missing), so the way back to Construire,
    // where a run is made and pinned.
    if (pinned || current) parts.push(linked("p", "rag-note rag-cmp-need", pinned ? "compare.need_current_text" : "compare.need_pin_text"));
    const go = tabButton($("rag-tabs"), text("compare.go_build_text"));
    go.classList.add("rag-cmp-go");
    go.id = "rag-cmp-go-build";
    parts.push(go);
  }
  box.replaceChildren(...parts);
}

function mount() {
  pin = loadPin();
  $("rag-pin").addEventListener("click", pinRun);
  $("rag-unpin").addEventListener("click", unpinRun);
}

// S25: the head of the tab, drawn once the bar bears its names.
function renderIntro() {
  fillTaskBox($("rag-cmp-task"), { todo: text("todo.compare_text"), keep: text("compare.takeaway_text") });
  $("rag-cmp-hint").replaceChildren(...withTabLinks($("rag-tabs"), text("compare.hint_text")));
}

function render() {
  renderIntro();
  renderPin();
  if (store.tab === "compare") renderCompare();
}

registerTab("compare", { mount, render, show: renderCompare });
