// V1.2 story 15 (CAP-11), tab « evaluate »: the judges against the reference annotation, the
// aggregates with their n, and the four traps of the judges. S30: the person judges three answers
// first (no verdict is put in the page before theirs), then the two searches in bars; the rest is
// folded, and `#evaluate/<part>` opens its fold. The figures are the session's
// (`/api/rag_lab/evaluation`, AD-1): the page sends the finished runs it holds, receives the
// table and the aggregates, and draws them. The one view that averages; the banner « Démonstration,
// pas un banc » is outside every folding section. Registered with the shell (`registerTab`).

import { withTabLinks } from "./tab-chip.js";
import { fillTaskBox } from "./task-box.js";
import { $, el, quote, registerTab, store, userCorpus } from "./rag.js";
import { whileLoading } from "./rag-loading.js";

const ev = {
  body: null, // the last answer of `/api/rag_lab/evaluation`
  runs: new Map(), // `question_id/preset` -> the finished run this page holds (lost at reload)
  sent: "", // the runs last sent, so that an unchanged list is not sent again
  trap: null, // the trap chosen
  trapLocked: false, // it shows no verdict: its question waits for the person's answer
  notice: null, // { text, error } of the last judgment asked
  busy: false,
  at: 0, // the question of the exercise shown
  mine: new Map(), // question_id -> the person's verdict (lost at reload)
  built: "", // the exercise question drawn, so that a redraw keeps the focus
  said: "", // the result drawn, so that it is not announced again
};

const VERDICTS = ["yes", "partly", "no"];

const fill = (template, values = {}) => String(template ?? "").replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ""));

const t = (path, values = {}) => {
  let value = ev.body?.texts;
  for (const key of path.split(".")) value = value?.[key];
  return typeof value === "string" ? fill(value, values) : "";
};

const number = (value) =>
  value === null || value === undefined
    ? "—"
    : new Intl.NumberFormat(document.documentElement.lang || undefined, { maximumFractionDigits: 2 }).format(value);

const verdictText = (verdict) => t(`verdicts.${verdict}`);
// S30: a verdict alone, on a button or in its box, starts with a capital.
const verdictLabel = (verdict) => verdictText(verdict).replace(/^./, (c) => c.toUpperCase());
const roleText = (role) => t(`roles.${role}`);
const judgeName = (role, cell) => cell?.judge_label || ev.body?.judges?.[role]?.label || roleText(role);

// ----- the finished runs of this page -----

const questionOfRun = (run) => store.questions.find((q) => q.question_text === run.question) ?? null;

function presetOfRun(run) {
  const kinds = new Set(["vector_search", "lexical_search", "fusion"]);
  const segment = run.stages.filter((s) => kinds.has(s.kind));
  const found = (store.catalog?.presets ?? []).find(
    (p) => p.segment.length === segment.length && p.segment.every((s, i) => s.kind === segment[i].kind && s.option === segment[i].option),
  );
  return found?.id ?? "custom";
}

function answerOfRun(run) {
  const stage = run.stages.find((s) => s.kind === "generation");
  return stage?.ended && typeof stage.ended.prompt_text === "string" ? stage.ended.output_text || "" : "";
}

const ORDERED = new Set(["vector_search", "lexical_search", "fusion", "rerank", "context"]);

function collectRun() {
  const run = store.run;
  if (!run?.ended || run.ended.status !== "ok" || run.corpus === "user") return; // Q2: no prepared question there
  const question = questionOfRun(run);
  if (!question) return; // a free question has no expected passage and does not count in n
  const preset = presetOfRun(run);
  const key = `${question.id}/${preset}`;
  ev.runs.delete(key); // a replayed run moves to the end: the Map order is the order of the runs
  ev.runs.set(key, {
    run_id: run.runId,
    question_id: question.id,
    preset,
    top_k: run.stages.find((s) => s.kind === "context")?.params?.top_k ?? 3,
    stages: run.stages
      .filter((s) => s.status === "ok" && ORDERED.has(s.kind) && Array.isArray(s.ended?.items))
      .map((s) => ({ kind: s.kind, items: s.ended.items.map((i) => ({ doc_id: i.doc_id, text: i.text })) })),
    answer_text: answerOfRun(run),
  });
}

async function send(path, payload) {
  try {
    const response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    let body = {};
    try {
      body = await response.json();
    } catch {
      body = {};
    }
    return { ok: response.ok, status: response.status, body };
  } catch {
    return { ok: false, status: 0, body: {} };
  }
}

async function refresh(force = false) {
  const runs = [...ev.runs.values()];
  const key = JSON.stringify(runs.map((r) => r.run_id));
  if (!force && key === ev.sent) return;
  ev.sent = key;
  ev.asked = (ev.asked ?? 0) + 1;
  const asked = ev.asked;
  const answer = await whileLoading($("rag-panel-evaluate"), () => send("/api/rag_lab/evaluation", { runs }));
  // A late answer (an older request) does not overwrite a newer one: it could say `judging` again.
  if (asked !== ev.asked) return answer.ok;
  if (answer.ok) {
    ev.body = { ...answer.body, panel: ev.body?.panel ?? null };
    ev.busy = Boolean(answer.body.judging);
  }
  draw();
  return answer.ok;
}

// ----- drawing -----

function provenanceText() {
  const p = ev.body.provenance;
  const names = { local: ev.body.judges.local.label, cloud: ev.body.judges.cloud.label };
  if (p.kind === "recorded") return t("provenance_recorded_text", { date: p.recorded_on, ...names });
  return t("provenance_constructed_text", names);
}

function annotationText() {
  const a = ev.body.annotation;
  return a.annotated_by === "draft" ? t("annotation_draft_text") : t("annotation_human_text", { by: a.annotated_by, on: a.annotated_on ?? "" });
}

function agreementLine(role, judged, reference) {
  const line = el("li", "rag-eval-judge");
  line.dataset.role = role;
  if (!judged) {
    line.append(el("span", "rag-note", `${roleText(role)} : ${t("agreement.none_text")}`));
    return line;
  }
  line.append(el("span", "rag-eval-who", `${roleText(role)} (${judgeName(role, judged)}) : ${verdictText(judged.verdict)} `));
  const state = judged.agreement;
  let said;
  if (state === "disagree") said = t("agreement.disagree_text", { judge: verdictText(judged.verdict), reference: verdictText(reference) });
  else if (state === "agree") said = t("agreement.agree_text");
  else if (state === "unannotated") said = t("agreement.unannotated_text");
  else said = t("agreement.unreadable_text");
  const mark = el("span", `rag-cmp-mark rag-eval-${state}`, `${state === "disagree" ? "≠ " : state === "agree" ? "= " : ""}${said}`);
  mark.dataset.agreement = state;
  line.append(mark);
  if (judged.why_text) line.append(el("span", "rag-note", ` ${quote(judged.why_text)}`));
  return line;
}

// The exercise's questions the person has not answered yet: nothing in the page gives their verdicts.
const waiting = () => ev.body.exercise.filter((x) => !ev.mine.has(x.question_id));

// A recorded row whose verdicts would give the answer away: the exercise's own, on every criterion
// (a faithfulness « no » says as much), and another architecture's which gave the same answer.
const toJudge = (row) => row.source === "recorded" && waiting().some((x) => x.question_id === row.question_id && x.answer_text === row.answer_text);

function cellOf(criterion, cell) {
  const td = el("td", "rag-eval-cell");
  td.dataset.criterion = criterion;
  if (!cell.applicable) {
    td.append(el("span", "rag-note", t("not_applicable_text")));
    return td;
  }
  const list = el("ul", "rag-eval-judges");
  list.append(el("li", "rag-eval-ref", `${t("reference_text")} : ${cell.reference ? verdictText(cell.reference) : t("agreement.unannotated_text")}`));
  if (cell.rule) list.append(el("li", "rag-eval-rule", t("rule_text", { value: t(`rule_values.${cell.rule}`) })));
  for (const role of ["local", "cloud"]) list.append(agreementLine(role, cell.judges[role], cell.reference));
  td.append(list);
  return td;
}

function drawTable() {
  const { rows } = ev.body.table;
  const criteria = ev.body.criteria;
  const table = el("table", "rag-eval-table");
  const thead = el("thead");
  const head = el("tr");
  for (const label of [t("question_col_text"), t("architecture_col_text"), "", ...criteria.map((c) => t(`criteria.${c}.label_text`))]) head.append(el("th", "", label));
  thead.append(head);
  table.append(thead);
  const body = el("tbody");
  for (const row of rows) {
    const tr = el("tr");
    tr.dataset.question = row.question_id;
    tr.dataset.preset = row.preset;
    tr.dataset.source = row.source;
    const first = el("td", "rag-eval-q");
    first.append(el("strong", "", row.question_text), el("span", "rag-note", ` ${row.type}`), el("div", "rag-note", quote(row.answer_text)));
    tr.append(first, el("td", "", `${row.preset} · ${t(row.source === "session" ? "session_source_text" : "recorded_source_text")}`));
    const metrics = el("td", "rag-eval-metrics");
    for (const [label, value] of [
      [t("recall_text", { k: row.top_k }), row.recall_at_k],
      [t("mrr_text"), row.reciprocal_rank],
    ]) {
      metrics.append(el("div", "rag-num", `${label} : ${value === null ? t("not_applicable_text") : number(value)}`));
    }
    tr.append(metrics);
    const covered = toJudge(row) ? criteria.filter((c) => row.cells[c].applicable) : [];
    for (const criterion of criteria) {
      if (!covered.includes(criterion)) tr.append(cellOf(criterion, row.cells[criterion]));
      else if (criterion === covered[0]) {
        const td = el("td", "rag-eval-cell rag-eval-hidden");
        td.colSpan = covered.length;
        td.append(el("span", "rag-note", t("exercise.hidden_text")));
        tr.append(td);
      }
    }
    body.append(tr);
  }
  table.append(body);
  return table;
}

function drawAggregates() {
  const box = el("div", "rag-eval-aggs-list");
  const { aggregates, architectures } = ev.body.table;
  for (const preset of architectures) {
    const section = el("div", "rag-eval-agg");
    section.dataset.preset = preset;
    section.append(el("h4", "rag-cost-title", `${t("architecture_col_text")} ${preset}`));
    const list = el("ul", "rag-eval-agg-lines");
    // A judge's mean of 1 says « yes » to every question: the judges wait for the whole exercise.
    const covered = waiting().some((x) => x.preset === preset);
    if (covered) section.append(el("p", "rag-note rag-eval-hidden", t("exercise.hidden_aggregates_text", { n: ev.body.exercise.length })));
    for (const a of aggregates.filter((x) => x.preset === preset && !(covered && /^(agreement_)?(local|cloud)$/.test(x.who)))) {
      const agreementOf = a.who.startsWith("agreement_");
      const measure = a.measure === "recall_at_k" ? t("recall_text", { k: "k" }) : a.measure === "reciprocal_rank" ? t("mrr_text") : t(`criteria.${a.measure}.label_text`);
      const who = a.who === "metric" ? "" : ` · ${t(`aggregates.who.${agreementOf ? a.who.slice(10) : a.who}`)}`;
      const li = el("li", "rag-eval-agg-line");
      li.dataset.measure = a.measure;
      li.dataset.who = a.who;
      const figure = agreementOf ? t("aggregates.agreement_text", { rate: number(a.value) }) : number(a.value);
      li.append(el("span", "rag-num", `${measure}${who} : ${figure} (${t("aggregates.n_text", { n: a.n })}) `));
      if (a.too_few) li.append(el("span", "rag-cmp-mark", t("aggregates.too_few_text")));
      if (a.unreadable) li.append(el("span", "rag-note", ` ${t("aggregates.unreadable_text", { n: a.unreadable })}`));
      list.append(li);
    }
    section.append(list);
    box.append(section);
  }
  if (!architectures.length) box.append(el("p", "rag-note", t("aggregates.none_text")));
  return [el("p", "rag-note", t("aggregates.hint_text")), box];
}

function drawPanel() {
  const panel = ev.body.panel;
  const box = el("div", "rag-eval-panel-body");
  const finops = ev.body.finops;
  if (finops) box.append(el("p", "rag-note", t("panel.spend_text", { spent: `${number(finops.spent_usd)} $`, cap: `${number(finops.max_session_usd)} $` })));
  if (!panel) return box;
  const gen = panel.generator;
  box.append(el("p", "rag-note", gen ? t("panel.generator_text", { model: gen.label, family: gen.family_label }) : t("panel.no_generator_text")));
  const rejected = [];
  const local = el("div", "rag-eval-local");
  local.append(el("h4", "rag-cost-title", t("panel.local_title_text")));
  if (!panel.local.some((o) => !o.reason)) local.append(el("p", "rag-note", t("panel.no_local_text")));
  for (const o of panel.local) {
    if (o.reason) rejected.push(o);
    else local.append(el("p", "rag-note", o.label));
  }
  const cloud = el("div", "rag-eval-cloud");
  cloud.append(el("h4", "rag-cost-title", t("panel.cloud_title_text")));
  if (!panel.cloud.length) cloud.append(el("p", "rag-note", t("panel.no_cloud_text")));
  for (const o of panel.cloud) {
    if (o.reason) {
      rejected.push(o);
      continue;
    }
    const said = o.has_key ? "" : t("panel.no_key_text");
    cloud.append(el("p", "rag-note", said ? `${o.label} — ${said}` : o.label));
  }
  box.append(local, cloud);
  if (rejected.length) {
    // The set-aside judges are folded: the title says how many and why, the list is one click (or Enter) away.
    const folded = el("details", "rag-details rag-eval-rejected");
    folded.append(el("summary", "", t("panel.rejected_title_text", { n: rejected.length })));
    for (const o of rejected) folded.append(el("p", "rag-note", `${o.label} — ${t("panel.rejected_text", { reason: o.reason })}`));
    box.append(folded);
  }
  box.append(el("p", "rag-note", t("terms.gbnf_text")));
  return box;
}

// ----- the question and the bars (R-03): the top of the view -----

// The question of the last run on the page, even a free one; else the last kept run; else the recorded set.
const asked = () => {
  const current = store.run?.question;
  if (current) return { text: current, note: questionOfRun(store.run) ? "" : "summary.question_free_text" };
  const last = [...ev.runs.values()].pop();
  const question = last ? store.questions.find((q) => q.id === last.question_id) : null;
  if (question) return { text: question.question_text, note: "" };
  const row = ev.body.table.rows[0];
  return row ? { text: row.question_text, note: "summary.question_recorded_text" } : null;
};

function drawBars() {
  const groups = [];
  for (const { measure, rows } of ev.body.compare) {
    const list = el("ul", "rag-eval-bars");
    list.dataset.measure = measure;
    for (const row of rows) {
      const item = el("li", "rag-eval-bar");
      item.dataset.preset = row.preset;
      const track = el("span", "rag-eval-bar-track");
      track.setAttribute("aria-hidden", "true"); // the value is written beside it
      const bar = el("span", "rag-eval-bar-fill");
      const missing = row.value === null || row.value === undefined;
      bar.style.width = `${missing ? 0 : Math.round(Math.max(0, Math.min(1, row.value)) * 100)}%`;
      track.append(bar);
      const value = missing ? t("compare.absent_text") : `${number(row.value)} (${t("aggregates.n_text", { n: row.n })})`;
      item.append(el("span", "", t(`compare.presets.${row.preset}_text`) || row.preset), track, el("span", "rag-eval-bar-value rag-num", value));
      if (!missing && row.too_few) item.append(el("span", "rag-cmp-mark rag-eval-bar-few", t("aggregates.too_few_text")));
      list.append(item);
    }
    const group = el("div", "rag-eval-measure");
    group.append(
      el("h3", "rag-cost-title", t(`compare.measures.${measure}.title_text`)),
      el("p", "rag-note", t(`compare.measures.${measure}.name_text`)),
      list,
    );
    groups.push(group);
  }
  return groups;
}

// Where the figures come from: said from the data, never assumed.
function encartText() {
  const p = ev.body.provenance;
  const a = ev.body.annotation;
  const names = { local: ev.body.judges.local.label, cloud: ev.body.judges.cloud.label };
  return [
    p.kind === "recorded" ? t("encart.recorded_text", { date: p.recorded_on, ...names }) : t("encart.constructed_text"),
    a.annotated_by === "draft" ? t("encart.draft_text") : t("encart.human_text", { by: a.annotated_by }),
    t("encart.few_text"),
  ].join(" ");
}

// ----- the exercise (S30): the person's verdict first -----

function answerWith(verdict) {
  const item = ev.body.exercise[ev.at];
  ev.mine.set(item.question_id, verdict);
  draw();
}

function goTo(index) {
  ev.at = index;
  draw();
  $("rag-eval-ex").querySelector(".rag-eval-ex-question")?.focus();
}

function drawQuestion(item) {
  const key = `${ev.body.lang}/${item.question_id}`;
  const host = $("rag-eval-ex");
  if (ev.built !== key) {
    ev.built = key;
    const question = el("h3", "rag-eval-ex-question");
    question.tabIndex = -1;
    question.append(el("span", "rag-note", t("exercise.progress_text", { i: ev.at + 1, n: ev.body.exercise.length })), " ", item.question_text);
    const line = (label, text) => {
      const p = el("p", "rag-eval-ex-line");
      p.append(el("strong", "", t(`exercise.${label}`)), " ", text);
      return p;
    };
    const group = el("div", "rag-eval-ex-choices");
    group.setAttribute("role", "group");
    group.setAttribute("aria-labelledby", "rag-eval-ex-ask");
    const ask = el("strong", "", t("exercise.ask_text"));
    ask.id = "rag-eval-ex-ask";
    group.append(ask);
    for (const verdict of VERDICTS) {
      const button = el("button", "rag-button-secondary", verdictLabel(verdict));
      button.type = "button";
      button.dataset.verdict = verdict;
      button.addEventListener("click", () => answerWith(verdict));
      group.append(button);
    }
    host.replaceChildren(question, line("expected_text", item.expected_answer_text), line("answer_text", item.answer_text), group);
  }
  const mine = ev.mine.get(item.question_id);
  for (const button of host.querySelectorAll("button[data-verdict]")) button.setAttribute("aria-pressed", String(button.dataset.verdict === mine));
}

// Who got it wrong: the judges by the session's `agreement`, the person against the same reference.
function judgedSentences(item, mine) {
  const reference = verdictText(item.reference);
  const out = [
    mine === item.reference ? t("exercise.you_agree_text") : t("exercise.you_differ_text", { you: verdictText(mine), reference }),
  ];
  const roles = ["local", "cloud"];
  if (roles.every((role) => item.judges[role]?.agreement === "agree")) return [...out, t("exercise.all_right_text")];
  for (const role of roles) {
    const judged = item.judges[role];
    if (judged?.agreement === "disagree") out.push(t(`exercise.wrong_${role}_text`, { verdict: verdictText(judged.verdict), reference }));
    else if (judged?.agreement === "agree") out.push(t(`exercise.right_${role}_text`));
    else out.push(t(`exercise.silent_${role}_text`));
  }
  return out;
}

function drawResult(item) {
  const host = $("rag-eval-ex-result");
  const mine = ev.mine.get(item.question_id);
  const key = mine ? `${ev.body.lang}/${item.question_id}/${mine}` : "";
  if (ev.said === key) return;
  ev.said = key;
  if (!mine) {
    host.replaceChildren();
    return;
  }
  const list = el("dl", "rag-eval-who-said");
  for (const [who, label, verdict] of [
    ["you", t("exercise.you_text"), mine],
    ["reference", t("reference_text"), item.reference],
    ["local", t("exercise.local_text"), item.judges.local?.verdict],
    ["cloud", t("exercise.cloud_text"), item.judges.cloud?.verdict],
  ]) {
    const cell = el("div");
    cell.dataset.who = who;
    cell.append(el("dt", "", label), el("dd", "", verdict ? verdictLabel(verdict) : t("agreement.none_text")));
    list.append(cell);
  }
  host.replaceChildren(list, ...judgedSentences(item, mine).map((said) => el("p", "rag-eval-ex-said", said)));
}

function drawNav() {
  const host = $("rag-eval-ex-nav");
  const last = ev.body.exercise.length - 1;
  const key = `${ev.body.lang}/${ev.at}/${ev.mine.size > 0}`;
  if (host.dataset.built === key) return;
  host.dataset.built = key;
  const button = (id, label, onClick) => {
    const b = el("button", "rag-button-secondary", t(`exercise.${label}`));
    b.type = "button";
    b.dataset.nav = id;
    b.addEventListener("click", onClick);
    return b;
  };
  const buttons = [];
  if (ev.at > 0) buttons.push(button("previous", "previous_text", () => goTo(ev.at - 1)));
  if (ev.at < last) buttons.push(button("next", "next_text", () => goTo(ev.at + 1)));
  if (ev.mine.size) {
    buttons.push(
      button("restart", "restart_text", () => {
        ev.mine.clear();
        goTo(0);
      }),
    );
  }
  host.replaceChildren(...buttons);
}

function drawExercise() {
  const item = ev.body.exercise[ev.at];
  $("rag-eval-ex-title").textContent = t("exercise.title_text");
  drawQuestion(item);
  drawResult(item);
  drawNav();
}

function drawSummary() {
  $("rag-eval-question-label").textContent = t("summary.question_title_text");
  const q = asked();
  $("rag-eval-question").textContent = q ? `${quote(q.text)}${q.note ? ` (${t(q.note)})` : ""}` : t("summary.none_text");
  $("rag-eval-terms-title").textContent = t("terms.title_text");
  $("rag-eval-terms").replaceChildren(...["recall_text", "mrr_text", "gbnf_text"].map((key) => el("li", "", t(`terms.${key}`))));
}

// ----- the direct links to the folded parts -----

const PARTS = {
  detail: "rag-eval-detail",
  panel: "rag-eval-panel-box",
  table: "rag-eval-table-box",
  aggregates: "rag-eval-aggs-box",
  sheet: "rag-eval-sheet-box",
  traps: "rag-eval-traps-box",
};

function openPart() {
  const [tab, part] = location.hash.replace(/^#/, "").split("/");
  const target = tab === "evaluate" && Object.hasOwn(PARTS, part ?? "") ? $(PARTS[part]) : null;
  if (!target) return;
  const fold = target.closest("details");
  fold.open = true;
  const focused = target === fold ? fold.querySelector("summary") : target;
  if (focused !== target.querySelector("summary")) focused.tabIndex = -1;
  focused.scrollIntoView({ block: "start" });
  focused.focus({ preventScroll: true });
}

// After the shell's own `hashchange`, which shows the panel.
window.addEventListener("hashchange", () => setTimeout(openPart));

// ----- judging one run, one criterion, one judge -----

function judgeChoices() {
  const panel = ev.body.panel;
  if (!panel) return [];
  const suffix = (o) => (o.has_key ? "" : ` (${t("panel.no_key_text")})`);
  return [
    ...panel.local.filter((o) => !o.reason).map((o) => ({ role: "local", id: o.id, label: `${roleText("local")} · ${o.label}` })),
    ...panel.cloud.filter((o) => !o.reason).map((o) => ({ role: "cloud", id: o.id, label: `${roleText("cloud")} · ${o.label}${suffix(o)}` })),
  ];
}

async function judge(run, choice, criterion) {
  ev.notice = null;
  const answer = await send("/api/intentions/rag_lab_judge", { run, role: choice.role, judge: choice.id, criterion });
  if (!answer.ok) {
    const detail = typeof answer.body.detail === "string" ? answer.body.detail : String(answer.status);
    ev.notice = { text: t("live.refused_text", { reason: detail }), error: true };
    draw();
    return;
  }
  ev.busy = true;
  draw();
  // No time limit: a local judge on CPU may take minutes. Only a server that stops answering
  // ends the wait; the button stays disabled anyway while the session is not idle.
  let failures = 0;
  while (ev.busy && failures < 5) {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    failures = (await refresh(true)) ? 0 : failures + 1;
  }
  ev.busy = false;
  if (ev.body?.judge_error) ev.notice = { text: ev.body.judge_error, error: true };
  draw();
}

function drawLive() {
  const box = el("div", "rag-eval-live");
  if (ev.busy) box.setAttribute("aria-busy", "true"); // F6: a judge at work, announced
  box.append(el("h4", "rag-cost-title", t("live.title_text")));
  const runs = [...ev.runs.values()];
  if (!runs.length) {
    const note = el("p", "rag-note");
    note.append(...withTabLinks(document.getElementById("rag-tabs"), t("live.none_text"))); // S25
    box.append(note);
    return box;
  }
  const choices = judgeChoices();
  for (const run of runs) {
    const question = store.questions.find((q) => q.id === run.question_id);
    const row = el("div", "rag-copy-form");
    row.dataset.run = run.run_id;
    row.append(el("span", "rag-eval-q", `${question?.question_text ?? run.question_id} · ${run.preset}`));
    if (!run.answer_text) {
      row.append(el("span", "rag-note", t("live.no_answer_text")));
      box.append(row);
      continue;
    }
    const criterionSelect = el("select");
    const noAnswer = question?.type === "no_answer";
    for (const c of ev.body.criteria.filter((x) => (x === "correct_refusal") === noAnswer)) {
      const option = el("option", "", t(`criteria.${c}.label_text`));
      option.value = c;
      criterionSelect.append(option);
    }
    criterionSelect.setAttribute("aria-label", t("live.criterion_text"));
    const judgeSelect = el("select");
    judgeSelect.setAttribute("aria-label", t("live.judge_text"));
    choices.forEach((c, i) => {
      const option = el("option", "", c.label);
      option.value = String(i);
      judgeSelect.append(option);
    });
    const button = el("button", "rag-button-secondary", ev.busy ? t("live.busy_text") : t("live.button_text"));
    button.type = "button";
    button.disabled = ev.busy || !choices.length || store.session.state !== "idle";
    button.addEventListener("click", () => judge(run, choices[Number(judgeSelect.value)], criterionSelect.value));
    row.append(criterionSelect, judgeSelect, button);
    box.append(row);
  }
  if (ev.notice) box.append(el("p", ev.notice.error ? "rag-error" : "rag-note", ev.notice.text));
  return box;
}

// ----- the four traps -----

function trapVerdict(label, v) {
  const box = el("div", "rag-eval-trap-verdict");
  box.append(el("strong", "", t("traps.judge_says_text", { judge: label, verdict: verdictText(v.verdict) })), el("p", "rag-note", quote(v.why_text)));
  return box;
}

function drawTrap(trap) {
  const parts = [el("span", "rag-badge", t(`traps.badge_${ev.body.provenance.kind}_text`)), el("h4", "rag-cost-title", trap.title_text), el("p", "rag-note", trap.explain_text)];
  if (trap.question_text) parts.push(el("p", "rag-cmp-question", quote(trap.question_text)));
  if (trap.answer_text) parts.push(el("p", "rag-note", `${t("traps.answer_text")} : ${quote(trap.answer_text)}`));
  if (trap.kind === "two_judges") {
    for (const role of ["local", "cloud"]) parts.push(trapVerdict(`${roleText(role)} (${trap.judges[role].label})`, trap.verdicts[role]));
  } else if (trap.kind === "variance") {
    trap.passes.forEach((p, i) => parts.push(trapVerdict(`${t("traps.pass_text", { n: i + 1 })} (${trap.judges.local.label})`, p)));
    parts.push(el("p", "rag-note", t("traps.causes_text", { causes: trap.causes.map((c) => t(`traps.causes.${c}`)).join(", ") })));
  } else if (trap.kind === "two_tools") {
    const list = el("ul", "rag-eval-claims");
    for (const c of trap.claims) list.append(el("li", "", `${c.text} — ${t(`traps.labels.${c.label}`)}`));
    parts.push(el("h5", "rag-cost-title", t("traps.claims_text")), list);
    const ragas = el("p", "rag-num", t("traps.ragas_text", { value: number(trap.ragas) }));
    ragas.dataset.tool = "ragas";
    const deepeval = el("p", "rag-num", t("traps.deepeval_text", { value: number(trap.deepeval) }));
    deepeval.dataset.tool = "deepeval";
    parts.push(ragas, deepeval);
  } else {
    parts.push(el("p", "rag-note", t("traps.ranking_text")));
    for (const role of ["local", "cloud"]) {
      const list = el("ol", "rag-eval-ranking");
      list.dataset.role = role;
      trap.ranking[role].forEach((r, i) => list.append(el("li", "", t("traps.rank_line_text", { rank: i + 1, preset: r.preset, value: number(r.value), n: r.n }))));
      parts.push(el("h5", "rag-cost-title", `${roleText(role)} (${trap.judges[role].label})`), list);
    }
  }
  return parts;
}

// The exercise's question a trap would give away, `undefined` when there is none or it is answered.
const lockOf = (id) => {
  const question = ev.body.traps.find((x) => x.id === id)?.question_id;
  return waiting().find((x) => x.question_id === question);
};

function drawLockedTrap(id, item) {
  const box = $("rag-eval-trap");
  const go = el("button", "rag-button-secondary", t("traps.locked_button_text"));
  go.type = "button";
  go.addEventListener("click", () => goTo(ev.body.exercise.indexOf(item)));
  box.dataset.trap = id;
  box.replaceChildren(el("p", "rag-note rag-eval-hidden", t("traps.locked_text", { question: item.question_text })), go);
}

async function playTrap(id) {
  ev.trap = id;
  drawTrapButtons();
  const locked = lockOf(id);
  ev.trapLocked = Boolean(locked);
  if (locked) {
    drawLockedTrap(id, locked);
    return;
  }
  let trap = null;
  const box = $("rag-eval-trap");
  try {
    trap = await whileLoading(box, async () => {
      const response = await fetch(`/api/rag_lab/evaluation/traps/${encodeURIComponent(id)}`);
      return response.ok ? await response.json() : null;
    });
  } catch {
    trap = null;
  }
  if (ev.trap !== id || ev.trapLocked) return; // another trap, or « Recommencer », meanwhile
  box.dataset.trap = id;
  box.replaceChildren(...(trap ? drawTrap(trap) : [el("p", "rag-error", t("traps.failed_text"))]));
}

function drawTrapButtons() {
  const group = $("rag-eval-traps");
  const built = ev.body.traps.map((x) => `${x.id}:${x.title_text}`).join("|");
  if (group.dataset.built !== built) {
    group.replaceChildren(
      ...ev.body.traps.map((x) => {
        const button = el("button", "rag-button-secondary", x.title_text);
        button.type = "button";
        button.dataset.trap = x.id;
        button.addEventListener("click", () => playTrap(x.id));
        return button;
      }),
    );
    group.dataset.built = built;
  }
  for (const button of group.children) button.setAttribute("aria-pressed", String(button.dataset.trap === ev.trap));
}

function draw() {
  if (!ev.body?.texts) return;
  const table = ev.body.table;
  $("rag-eval-banner").textContent = t("banner_text", { n: table.n, a: table.architectures.length, j: table.judges_n });
  $("rag-eval-user-docs").hidden = !userCorpus();
  fillTaskBox($("rag-eval-task"), { todo: t("task.todo_text"), keep: t("task.keep_text") });
  drawExercise();
  $("rag-eval-cmp-title").textContent = t("compare.title_text");
  $("rag-eval-cmp-hint").textContent = t("compare.hint_text");
  $("rag-eval-bars").replaceChildren(...drawBars());
  $("rag-eval-encart").textContent = encartText();
  $("rag-eval-detail-summary").textContent = t("detail_title_text", { n: table.n, c: ev.body.criteria.length, j: table.judges_n });
  drawSummary();
  $("rag-eval-title").textContent = t("title_text");
  $("rag-eval-hint").textContent = t("hint_text");
  $("rag-eval-provenance").textContent = `${provenanceText()} · ${annotationText()}`;
  const translated = ev.body.lang !== ev.body.provenance.source_lang;
  $("rag-eval-translated").textContent = translated ? t("translated_text", { lang: ev.body.provenance.source_lang }) : "";
  $("rag-eval-translated").hidden = !translated;
  $("rag-eval-panel-title").textContent = t("panel.title_text");
  $("rag-eval-panel").replaceChildren(drawPanel(), drawLive());
  $("rag-eval-table").replaceChildren(drawTable());
  $("rag-eval-aggs-title").textContent = t("aggregates.title_text");
  $("rag-eval-aggs").replaceChildren(...drawAggregates());
  $("rag-eval-traps-title").textContent = t("traps.title_text");
  $("rag-eval-traps-hint").textContent = t("traps.hint_text");
  drawTrapButtons();
  // An answer uncovers the trap shown, « Recommencer » covers it again.
  if (ev.trap && Boolean(lockOf(ev.trap)) !== ev.trapLocked) playTrap(ev.trap);
  $("rag-eval-sheet-title").textContent = t("sheet.title_text");
  $("rag-eval-sheet").textContent = t("sheet.body_text");
}

// ----- the shell's hooks -----

async function load() {
  try {
    const response = await fetch("/api/rag_lab/evaluation");
    if (response.ok) ev.body = await response.json();
  } catch {
    ev.body = null;
  }
  draw();
  await refresh(true);
  if (ev.body) openPart();
}

function render() {
  collectRun();
  if (store.tab === "evaluate" && ev.body) refresh();
}

registerTab("evaluate", {
  mount() {
    if (store.tab === "evaluate") load();
  },
  render,
  show() {
    collectRun();
    if (ev.body) refresh(true);
    else load();
  },
});
