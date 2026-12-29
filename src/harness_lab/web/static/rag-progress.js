// S36: the line above the views, saying where the chain stands: « Étape 8 sur 10, en cours :
// Reranking », one segment per step of the sequence, a plain sentence, each phase's own count.
// Everything is read from the run's events (AD-1): « Terminé » only once the run ended, a failure
// or a stop with its step and reason, a model's load only when an event says it. The screen
// reader hears it once per step, never once per event.

const SEEN = ["running", "ok", "error", "cancelled", "not_run"];
const SEGMENTS = { ok: "is-done", running: "is-current", error: "is-failed", cancelled: "is-failed", skipped: "is-skipped", not_run: "is-skipped" };
const BROKEN = ["error", "cancelled"];
let said = null; // the last state announced, by run, state and step
let watched = null; // the run seen going on: only its end is announced

function make(tag, className) {
  const node = document.createElement(tag);
  node.className = className;
  return node;
}

function build(host) {
  const bar = make("div", "rag-progress-bar");
  bar.setAttribute("aria-hidden", "true");
  const live = make("p", "rag-visually-hidden rag-progress-live");
  live.setAttribute("role", "status");
  live.setAttribute("aria-live", "polite");
  host.append(make("p", "rag-progress-line"), bar, make("p", "rag-progress-phases"), make("p", "rag-progress-say"), make("p", "rag-progress-notes"), live);
}

// One row per step of the sequence. A step with figures of its own (its stage, or a part of it)
// has that status; one that only reads a stage (Documents, the question) is passed once a later
// step began.
function rowsOf(entries, run) {
  const rows = entries.map(({ step }) => {
    const stage = step.stage ? run?.stages.find((s) => s.kind === step.stage) ?? null : null;
    const own = Boolean(step.own || step.part);
    const mine = own ? (step.part ? stage?.parts?.[step.part] ?? null : stage) : null;
    return { step, stage, own, mine, status: mine?.status ?? "waiting" };
  });
  const reached = rows.findLastIndex((r) => r.own && SEEN.includes(r.status));
  rows.forEach((row, i) => {
    if (!row.own) {
      if (row.stage?.status === "skipped") row.status = "skipped";
      else if (i < reached) row.status = "ok";
    }
    // A run that ended: what never ran (a second generation never needed) was not run.
    if (run?.ended && row.status === "waiting") row.status = "skipped";
  });
  return rows;
}

// Where the run stands: `state`, and `at`, the row the line is about (-1: none).
function stateOf(rows, run) {
  if (!run) return { state: "ready", at: -1 };
  const reached = rows.findLastIndex((r) => (r.own ? SEEN.includes(r.status) : r.status === "ok"));
  if (!run.ended) {
    // A part under way (the prefix, a second generation) says more than its running stage.
    let at = rows.findIndex((r) => r.status === "running" && r.step.part);
    if (at < 0) at = rows.findIndex((r) => r.status === "running");
    if (at >= 0) return { state: "running", at };
    return reached >= 0 ? { state: "between", at: reached } : { state: "starting", at: -1 };
  }
  const last = (status) => rows.findLastIndex((r) => r.own && r.status === status);
  const cancelled = run.ended.status === "cancelled" ? last("cancelled") : -1;
  if (cancelled >= 0) return { state: "failed", at: cancelled };
  // A run that went to its end with an error: the step it went on without (the reranker).
  const error = run.ended.status === "ok" ? rows.findIndex((r) => r.own && r.status === "error") : last("error");
  if (error >= 0) return { state: "failed", at: error, continued: run.ended.status === "ok" };
  if (run.ended.status === "ok") return { state: "done", at: -1 };
  // Cut short during a step (the page closed the run itself, or no end came for the step).
  const during = rows.findLastIndex((r) => r.own && (r.mine?.cut || r.status === "running"));
  return during >= 0 ? { state: "interrupted", at: during, during: true } : { state: "interrupted", at: reached };
}

function lineOf(rows, { state, at, during }, text) {
  const total = rows.length;
  const n = at + 1;
  const step = rows[at]?.step.label_text;
  if (state === "ready") return text("progress.ready_text", { total });
  if (state === "starting") return text("progress.starting_text", { total });
  if (state === "running") return text("progress.running_text", { n, total, step });
  if (state === "between") return text("progress.between_text", { n, total, step });
  if (state === "done") return text("progress.done_text", { done: rows.filter((r) => r.status === "ok").length, total });
  if (state === "interrupted") {
    if (at < 0) return text("progress.interrupted_early_text", { total });
    return text(during ? "progress.interrupted_in_text" : "progress.interrupted_text", { n, total, step });
  }
  const row = rows[at];
  const stopped = row.status === "cancelled";
  const reason = row.mine?.ended?.error_text || (stopped ? text("progress.stopped_reason_text") : "");
  return text(stopped ? "progress.stopped_text" : "progress.failed_text", { n, total, step, reason }).trim();
}

function sentenceOf(rows, { state, at, continued }, text) {
  if (state === "ready") return text("progress.ready_note_text");
  if (state === "running" || state === "between") return rows[at].step.now_text;
  if (state === "failed") return continued ? text("progress.continued_text") : "";
  const answered = rows.some((r) => r.step.stage === "generation" && r.status === "ok");
  return state === "done" && answered ? text("progress.done_note_text") : "";
}

// What else the events say of the step under way: a model loaded, a loop, a step done again.
function notesOf(rows, { state, at }, { text, labelOfKind, view, run }) {
  const notes = [];
  const total = rows.length;
  const row = rows[at];
  if (state === "running") {
    const parts = Object.values(row.stage?.parts ?? {}).filter((p) => p.status === "running");
    const model = row.mine?.loading || parts.find((p) => p.loading)?.loading;
    if (model) notes.push(text("progress.loading_text", { model }));
    const rounds = ["agent_calls", "tree_levels"].includes(row.step.key) ? row.mine?.progress : null;
    if (rounds) notes.push(text("progress.rounds_text", rounds));
    // A part with no line of its own (the corrective fallback's new search): said, not counted.
    const again = parts.find((p) => p !== row.mine && !rows.some((r) => r.mine === p));
    if (again) notes.push(text("progress.redo_text", { step: labelOfKind(again.kind) }));
    if (rows.some((r, i) => i > at && r.own && r.status === "ok")) notes.push(text("progress.back_text", { step: row.step.label_text }));
  }
  if (state === "done") {
    const steps = rows.filter((r) => r.status !== "ok").map((r) => r.step.label_text);
    if (steps.length) notes.push(text("progress.skipped_text", { steps: steps.join(", ") }));
  }
  // ◀ ▶: the frame looked at is not the real state.
  const replayed = view && view.index >= 0 ? rows.findIndex((r) => r.step.key === view.frame) : -1;
  if (replayed >= 0) {
    const values = { n: replayed + 1, total, step: rows[replayed].step.label_text };
    // The tour says so from its first frame: the views below never move as it goes on.
    if (!run) notes.push(text("progress.tour_text", values));
    else if (run && (run.ended ? view.index !== view.landing : !view.live)) notes.push(text("progress.replay_text", values));
  }
  return notes;
}

function phasesOf(rows, phases, text) {
  return phases.flatMap((phase) => {
    const mine = rows.filter((r) => r.step.phase === phase.id);
    if (!mine.length) return [];
    const from = rows.indexOf(mine[0]) + 1;
    const done = mine.filter((r) => r.status === "ok").length;
    return [text("progress.phase_text", { phase: phase.label_text, done, total: mine.length, from, to: from + mine.length - 1 })];
  });
}

const write = (node, value) => {
  if (node.textContent !== value) node.textContent = value;
};

// `run`: the run of the chain shown, else null; `other`: another chain's run is going on;
// `view`: the stepper's frame (`null` outside « Dérouler »).
export function renderProgress(host, { entries, run, other, phases, view, text, labelOfKind }) {
  if (!host.childElementCount) build(host);
  const [line, bar, phaseLine, say, notes, live] = host.children;
  const rows = rowsOf(entries, run);
  const now = other ? { state: "other", at: -1 } : stateOf(rows, run);
  host.dataset.state = now.state;
  const head = other ? text("progress.other_text") : lineOf(rows, now, text);
  write(line, head);
  while (bar.childElementCount > rows.length) bar.lastElementChild.remove();
  while (bar.childElementCount < rows.length) bar.append(document.createElement("span"));
  rows.forEach((row, i) => {
    // One current segment: the step the line names.
    let status = row.status === "running" && i !== now.at ? "waiting" : row.status;
    if (now.during && i === now.at) status = "error";
    bar.children[i].className = SEGMENTS[status] ?? "";
  });
  write(phaseLine, other ? "" : phasesOf(rows, phases, text).join(" · "));
  write(say, other ? "" : sentenceOf(rows, now, text) ?? "");
  write(notes, other ? "" : notesOf(rows, now, { text, labelOfKind, view, run }).join(" "));
  announce(live, run, now, head);
}

function announce(live, run, { state, at }, head) {
  if (run && !run.ended) watched = run.runId;
  if (state === "between" || state === "starting") return; // the gap between two steps: silent
  const key = `${run?.runId ?? ""}|${state}|${at}`;
  if (key === said) return;
  said = key;
  // Nothing for what was already there when the page came (no run, or an older run's end).
  write(live, run && watched === run.runId ? head : "");
}
