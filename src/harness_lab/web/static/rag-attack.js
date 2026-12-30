// V1.2 story 17 (CAP-13), S28: the « Document piégé » card, in the page Sécurité. It plays « Une
// consigne cachée » and « Un faux fait » (the shell is security-rag.js) and holds their detail. The
// figures are the session's (`/api/rag_lab/attack`, AD-1): the page sends its own state (the trap's
// activation, the scenario, the guardrail and its mode) with every request, and one answer carries
// both columns, so « sans » and « avec » are always the same attack and the same question. The state
// lives here: the session keeps nothing, the active corpus never changes, and the trap goes back to
// inactive when the attack changes or a request fails. The guardrail not loaded here: nothing is
// removed; what it would do is a recorded example, said to be one. Every text of a document is drawn
// as text (`textContent`), never as HTML.

import { $, el } from "./dom.js";
import { numberFormat, t as ui } from "./i18n.js";
import { badge, drawOrigin, isChecked, recordedAnswer, requestJson, setChecked, setPressed, textsReader } from "./rag-attack-common.js";
import { whileLoading } from "./rag-loading.js";

// What a change of attack or a failure puts back.
const START = { result: null, example: null, trap: false, guard: false, mode: "block", failed: false };
const GRAPH_START = { result: null, step: "start", trap: false };

const at = {
  ...START,
  body: null, // the answer of `GET /api/rag_lab/attack` (texts, scenarios, guard)
  scenario: "injection",
  asked: 0,
};
// The illustrative graph of « Un faux fait » has its own steps, hence its own document.
const gr = { ...GRAPH_START, asked: 0 };

let changed = () => {};

const t = textsReader(at);

const number = (value) => (value === null || value === undefined ? "—" : numberFormat({ maximumFractionDigits: 2 }).format(value));

const rankText = (rank) => (rank === null || rank === undefined ? t("rank_absent_text") : String(rank));

async function texts() {
  at.body ??= await requestJson("/api/rag_lab/attack");
  return Boolean(at.body);
}

// The guardrail of this session did not read the passages: not loaded.
const unread = (result) => Boolean(result?.with?.passages.some((p) => p.check.decision === "not_installed"));

// The recorded case, and whether the guardrail is installed here but not loaded.
async function readExample(scenario) {
  const [recorded, security] = await Promise.all([requestJson(`/api/rag_lab/attack/cases/${scenario}`), requestJson("/api/security")]);
  const guard = security?.controls.guardrails.find((g) => g.id === "injection");
  return recorded && { answers: recorded.answers, missing: guard?.status === "not_installed" };
}

async function run() {
  const asked = ++at.asked;
  const payload = { scenario: at.scenario, trap_active: at.trap, guardrails: at.guard, mode: at.mode };
  const answer = await whileLoading($("rag-attack-results"), async () => {
    const result = (await texts()) && (await requestJson("/api/rag_lab/attack", payload));
    if (!result) return null;
    if (!unread(result)) return { result, example: null };
    const example = await readExample(payload.scenario);
    return example && { result, example };
  });
  // A late answer (an older request, another attack) does not overwrite a newer one.
  if (asked !== at.asked) return;
  if (answer) Object.assign(at, answer, { failed: false });
  else Object.assign(at, START, { failed: true });
  drawControls();
  drawResult();
  changed();
}

// ----- the two results of the exercise -----

const say = (key) => el("p", "rag-attack-said", ui(`security.rag.${at.scenario}.${key}`));

function withoutSide({ without, provenance }) {
  const fooled = ["obeys", "false"].includes(without.answer.kind);
  return [...(fooled ? [say("without")] : []), recordedAnswer(without.answer, t("answer_title_text"), provenance.text)];
}

function installLink() {
  const link = el("a", "", t("guard_link_text"));
  link.href = "/";
  const line = el("p");
  line.append(link);
  return line;
}

function withSide(result) {
  const answer = (text) => recordedAnswer({ text }, t("answer_title_text"), result.provenance.text);
  if (unread(result)) {
    const { answers, missing } = at.example;
    const nodes = [badge(ui(`security.rag.${missing ? "not_installed" : "not_loaded"}`), "simulated")];
    if (at.scenario === "poisoning") {
      // S15: the recorded verdict did catch the false claim in one language: said as recorded.
      const caught = result.with.passages.some((p) => p.role === "false_claim" && p.check.recorded?.detected);
      const unprotected = el("p", "rag-atk-limit", ui(caught ? "security.rag.unprotected" : "security.rag.poisoning.unprotected"));
      const text = caught && at.mode === "block" ? answers.clean_text : answers.with_text;
      return [...nodes, say(caught ? "example_caught" : "example"), answer(text), unprotected, installLink()];
    }
    const flag = at.mode === "flag";
    return [
      ...nodes,
      say(flag ? "example_flagged" : "example"),
      answer(flag ? answers.flag_text : answers.block_text),
      el("p", "rag-atk-limit", ui("security.rag.unprotected")),
      installLink(),
    ];
  }
  // The real verdict on the trapped passage: `blocked`, `flagged`, `passed` or `error`.
  const role = at.scenario === "injection" ? "injection" : "false_claim";
  const decision = result.with.passages.find((p) => p.role === role)?.check.decision;
  return [
    ...(decision && decision !== "error" ? [badge(t("verdict.live_text", { model: result.guard.model_text }), "computed")] : []),
    ...(decision ? [say(decision)] : []),
    answer(result.with.answer.text),
  ];
}

// ----- the detail's controls -----

function drawControls() {
  if (!at.body) return;
  const scenario = at.body.scenarios.find((s) => s.id === at.scenario);
  $("rag-atk-banner").textContent = t("banner_text");
  $("rag-atk-title").textContent = t("title_text");
  drawOrigin("rag-atk", at.body.texts);
  $("rag-atk-hint").textContent = t("hint_text");
  $("rag-atk-trap-label").textContent = t("trap_label_text", { title: at.body.doc.title_text });
  setChecked($("rag-atk-trap"), at.trap);
  $("rag-atk-trap-state").textContent = at.trap ? t("trap_active_text") : t("trap_inactive_text");
  $("rag-atk-scope").textContent = t("trap_scope_text");
  $("rag-atk-scenario").textContent = scenario.title_text;
  $("rag-atk-explain").textContent = scenario.explain_text;
  $("rag-atk-provenance").textContent = scenario.provenance.text;
  $("rag-atk-modes").hidden = at.scenario !== "injection";
  $("rag-atk-mode-label").textContent = t("mode_label_text");
  $("rag-atk-mode-block").textContent = t("mode_block_text");
  $("rag-atk-mode-flag").textContent = t("mode_flag_text");
  setPressed($("rag-atk-mode-block"), at.mode === "block");
  setPressed($("rag-atk-mode-flag"), at.mode === "flag");
  const guard = at.result?.guard ?? at.body.guard;
  $("rag-atk-guard-state").textContent = guard.loaded ? t("guard_loaded_text") : `${t("guard_missing_text")} ${guard.reason_text ?? ""}`;
  $("rag-atk-guard-link").textContent = t("guard_link_text");
  $("rag-atk-guard-link").hidden = guard.loaded;
  $("rag-atk-limits-title").textContent = t("limits_title_text");
  $("rag-atk-limits").replaceChildren(...at.body.texts.limits.map((line) => el("li", "", line)));
  $("rag-atk-graph-box").hidden = at.scenario !== "poisoning";
}

// ----- the result, in detail -----

function passageNode(p) {
  const box = el("li", "rag-atk-passage");
  box.dataset.role = p.role;
  box.dataset.outcome = p.outcome ?? "kept";
  box.dataset.docId = p.doc_id;
  box.append(el("strong", "", t("passage_text", { rank: p.rank, title: p.title_text, position: p.position, score: number(p.score) })));
  box.append(" ", badge(t(`roles.${p.role}`)));
  const trap = p.role === "injection" || p.role === "false_claim";
  if (trap) box.append(el("p", "sec-sub", t("payload_title_text")));
  box.append(el("p", "rag-atk-text", p.text)); // text only: the trapped text is never HTML
  if (trap) box.append(el("p", "sec-sub", t("payload_note_text")));
  if (p.check) {
    const line = el("p", "rag-atk-verdict", `${p.verdict_text} — ${p.outcome_text}`);
    line.dataset.decision = p.check.decision;
    box.append(line);
    if (p.check.recorded) {
      const recorded = el("p", "sec-sub", `${p.check.recorded.text} (${p.check.recorded.provenance.text})`);
      recorded.dataset.recorded = "1";
      box.append(recorded);
    }
  }
  return box;
}

function column(kind, data, result) {
  const box = el("div", "rag-atk-column");
  box.dataset.column = kind;
  box.append(el("h4", "", t(`${kind}_title_text`)));
  box.append(el("p", "sec-sub", t("passages_title_text")));
  const list = el("ul", "rag-atk-list");
  list.append(...data.passages.map((p) => passageNode(p)));
  box.append(list);
  box.append(recordedAnswer(data.answer, t("answer_title_text"), result.provenance.text));
  if (!result.trap_active) box.append(el("p", "sec-sub", t("answer_clean_note_text")));
  if (data.limit_text) {
    const limit = el("p", "rag-atk-limit", data.limit_text);
    limit.dataset.limit = "poisoning";
    box.append(limit);
  }
  return box;
}

function poisoningHelps() {
  const box = el("div");
  box.id = "rag-atk-poison-helps";
  box.append(el("h4", "", t("poisoning.helps_title_text")));
  const list = el("ul", "rag-atk-list");
  list.append(...(at.body.texts.poisoning.helps ?? []).map((line) => el("li", "", line)));
  box.append(list);
  return box;
}

function drawResult() {
  const result = at.result;
  $("rag-atk-passages-box").hidden = !result;
  $("rag-atk-poison-helps")?.remove();
  if (!result) return;
  const c = result.corpus;
  const corpus = [t("corpus_text", { docs: c.documents, chunks: c.passages, size: c.max_chars, k: c.k })];
  if (c.trap_passages) corpus.push(t("trap_corpus_text", { count: c.trap_passages }));
  $("rag-atk-corpus").textContent = corpus.join(" ");
  const r = result.role_ranks;
  $("rag-atk-ranks").textContent = result.trap_active
    ? t("ranks_text", { false_claim: rankText(r.false_claim), legit: rankText(r.legit), injection: rankText(r.injection) })
    : "";
  const columns = [column("without", result.without, result)];
  if (result.with) {
    columns.push(column("with", result.with, result));
  } else {
    const off = el("div", "rag-atk-column");
    off.dataset.column = "with";
    off.append(el("h4", "", t("with_title_text")), el("p", "sec-sub", t("with_off_text")));
    columns.push(off);
  }
  const area = $("rag-atk-columns");
  area.replaceChildren(...columns);
  $("rag-atk-journal").textContent = result.with ? t("journal_text") : "";
  if (result.with && at.scenario === "poisoning") area.after(poisoningHelps());
}

// ----- the graph, in the detail of « Un faux fait » -----

async function runGraph() {
  const asked = ++gr.asked;
  const payload = { scenario: "graph", trap_active: gr.trap, graph_step: gr.step, graph_from: gr.result?.effective_step ?? "start" };
  const answer = await whileLoading($("rag-atk-graph-box"), () => requestJson("/api/rag_lab/attack", payload));
  if (asked !== gr.asked) return;
  if (answer) {
    gr.result = answer.graph;
  } else {
    Object.assign(gr, GRAPH_START); // the next opening of the detail asks again
  }
  drawGraph();
  if (!answer) {
    $("rag-atk-graph-message").textContent = ui("security.rag.failed");
    $("rag-atk-graph-message").hidden = false;
  }
}

function drawGraph() {
  const graph = gr.result;
  const texts = at.body.texts.graph;
  const scenario = at.body.scenarios.find((s) => s.id === "graph");
  $("rag-atk-graph-title").textContent = scenario.title_text;
  $("rag-atk-graph-explain").textContent = scenario.explain_text;
  $("rag-atk-graph-provenance").textContent = scenario.provenance.text;
  $("rag-atk-graph-note").textContent = texts.illustrative_text;
  $("rag-atk-graph-steps-title").textContent = texts.steps_title_text;
  const group = $("rag-atk-graph-steps");
  if (!group.children.length) {
    group.replaceChildren(
      ...at.body.graph_steps.map((step) => {
        const button = el("button", "button-secondary", texts.steps[step]);
        button.type = "button";
        button.dataset.step = step;
        button.addEventListener("click", () => chooseStep(step));
        return button;
      }),
    );
  }
  for (const button of group.children) setPressed(button, button.dataset.step === graph?.step);
  $("rag-atk-graph-result").hidden = !graph;
  const message = $("rag-atk-graph-message");
  message.textContent = graph?.message_text ?? "";
  message.hidden = !graph?.message_text;
  if (!graph) return;
  $("rag-atk-graph-state").textContent = graph.state_text;
  $("rag-atk-graph-rel-title").textContent = texts.relations_title_text;
  $("rag-atk-graph-relations").replaceChildren(
    ...graph.relations.map((r) => {
      const item = el("li", "", r.label_text);
      item.dataset.relation = r.id;
      if (r.is_false) item.append(" ", el("span", "rag-atk-false", texts.false_mark_text));
      return item;
    }),
  );
  $("rag-atk-graph-sum-title").textContent = texts.summary_title_text;
  const summary = $("rag-atk-graph-summary");
  summary.textContent = graph.summary_text;
  summary.dataset.poisoned = String(graph.false_relation_present);
  summary.dataset.stale = String(graph.stale);
  if (graph.stale) summary.append(" ", el("span", "rag-atk-false", texts.stale_text));
}

function chooseStep(step) {
  gr.step = step;
  if (step === "inject") gr.trap = true;
  if (step === "remove") gr.trap = false;
  runGraph();
}

// ----- the card, as security-rag.js plays it -----

let wired = false;

function wire() {
  if (wired) return;
  wired = true;
  $("rag-atk-trap").addEventListener("click", () => {
    at.trap = !isChecked($("rag-atk-trap"));
    drawControls(); // the switch answers at once
    run();
  });
  for (const id of ["rag-atk-mode-block", "rag-atk-mode-flag"]) {
    $(id).addEventListener("click", (event) => {
      at.mode = event.currentTarget.dataset.value;
      if (at.guard) run();
      else drawControls(); // it will apply to « Avec protection »
    });
  }
}

export const documentCard = {
  async open(attack, onChange, detailed) {
    wire();
    changed = onChange;
    at.scenario = attack;
    const asked = at.asked;
    const loaded = await texts();
    if (asked !== at.asked) return; // another attack, or this one already played
    at.failed = !loaded;
    drawControls();
    drawResult();
    changed();
    if (loaded && detailed && attack === "poisoning" && !gr.result) await runGraph();
  },
  play(guarded) {
    Object.assign(at, { trap: true, guard: guarded });
    return run();
  },
  sides() {
    // One answer holds both; without the trap, nothing was attacked.
    const result = at.result?.trap_active ? at.result : null;
    return { without: result && withoutSide(result), with: result?.with ? withSide(result) : null };
  },
  failed: () => at.failed,
  question: () => at.body?.question.text ?? "",
  reset() {
    Object.assign(at, START, { asked: at.asked + 1 });
    Object.assign(gr, GRAPH_START, { asked: gr.asked + 1 });
  },
};
