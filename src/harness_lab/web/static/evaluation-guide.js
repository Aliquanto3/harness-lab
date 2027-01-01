// Lot V (V9): the guided tour's line on the page Évaluation, for a scenario of the module whose
// steps point at it (`page:/evaluation`): `eval_fail` too, played in Harnais, which it leads to. The session computes the steps (`guide_changed`, read in
// `/api/state`, AD-1); this page's buttons do them by their own controls, never in their place.
// A tick or « fait » names its scenario: another may be launched meanwhile (404 then).
import { ready, t } from "./i18n.js";
import { API, getJson, sendJson, te } from "./evaluation-ui.js";

const HERE = "page:/evaluation";
const POLL_MS = 1000;
const $ = (id) => document.getElementById(id);

let state = null; // the last `/api/state`
let run = null; // `GET /api/agent_eval/state`, read for a step that launches a run
let refused = null; // the step that could not be done, and why
let busy = false; // a click under way: a second one sends nothing
let timer = null;
let reading = null; // the read under way, shared
let again = false; // asked for meanwhile: read once more, what it has may be older
const arrived = new Set(); // « Ouvrez Évaluation » steps already marked

function program() {
  const found = state?.scenario_changed?.program;
  if (!found) return [];
  return [...found.modules.flatMap((m) => m.scenarios), ...found.transverse, ...(found.annex ?? [])];
}

// The scenarios this page shows the tour of: with a step here, and the others of their module.
function aboutThisPage(scenario) {
  const here = (s) => s.guide_steps?.some((step) => step.target === HERE);
  return here(scenario) || state.scenario_changed.program.modules.some((m) => m.scenarios.some(here) && m.scenarios.some((s) => s.id === scenario.id));
}

// The tour this page shows, or null: hidden, not about this page, or a state about another scenario.
function tour() {
  const g = state?.guide_changed;
  if (!g?.enabled) return null;
  const scenario = program().find((s) => s.id === g.scenario);
  const steps = scenario?.guide_steps;
  if (!steps?.length || !aboutThisPage(scenario) || g.steps.length !== steps.length) return null;
  return { g, scenario, step: g.current === null ? null : steps[g.current] };
}

// The scenario after this one, in the order shown (the journey chosen, else the programme).
function following(id) {
  const chosen = state.scenario_changed.progress?.journey;
  const journey = state.scenario_changed.program.journeys?.find((j) => j.id === chosen);
  const order = journey ? journey.scenarios : program().map((s) => s.id);
  const at = order.indexOf(id);
  return at < 0 ? null : (program().find((s) => s.id === order[at + 1]) ?? null);
}

// What the line says and its button offers. `role`: `next`, `read`, `do`, `skip` (the step
// cannot be done, its reason said), `back` (the step is done in Harnais), `null` (a run under way).
function now({ g, scenario, step }) {
  const next = following(scenario.id);
  const idle = state.session_state?.state === "idle";
  const stopped = refused?.scenario === scenario.id && refused.step === g.current ? refused.why : "";
  if (!step) return { role: next ? "next" : null, next, text: t(`main.h1_guide.${next ? "finished" : "finished_last"}`), why: stopped };
  const text = scenario.do_steps_text?.[g.current] ?? "";
  const line = (role, why = "") => ({ role, next: role === "next" ? next : null, text, why });
  if (stopped) return line("skip", stopped);
  if (step.target !== HERE) return line("back");
  if (step.done_when.startsWith("eval_run_ended")) {
    if (!idle) return line(null, state.session_state?.reason_text ?? te("busy"));
    if (run?.needs_model) return line("skip", te("start.no_model"));
    return line("do", run?.busy_text ?? "");
  }
  if (step.action) return line("do");
  return line(g.current === scenario.guide_steps.length - 1 && next ? "next" : "read");
}

// The control of the page the current step is about.
function targetOf(step) {
  if (!step || step.target !== HERE) return null;
  if (step.done_when.startsWith("eval_run_ended")) return document.querySelector("[data-focus-key='run-all']");
  if (step.action === "open_eval_compare") return $("ev-step-3");
  return null;
}

function draw() {
  const shown = tour();
  const box = $("ev-guide");
  box.hidden = !shown;
  const line = shown ? now(shown) : null;
  const target = targetOf(shown?.step);
  for (const node of document.querySelectorAll(".ev-guide-target")) if (node !== target) node.classList.remove("ev-guide-target");
  target?.classList.add("ev-guide-target");
  if (!shown) return;
  const total = String(shown.g.steps.length);
  const count = shown.step
    ? t("main.h1_guide.count", { n: String(shown.g.current + 1), total })
    : t("main.h1_guide.count_done", { total });
  set($("ev-guide-count"), count);
  set($("ev-guide-step"), line.text);
  set($("ev-guide-why"), line.why);
  const button = $("ev-guide-do");
  button.hidden = !line.role;
  button.dataset.role = line.role ?? "";
  if (line.role) {
    const name = line.role === "next" ? t("main.h1_guide.next", { title: line.next.title_text })
      : line.role === "back" ? te("guide.back") : t(`main.h1_guide.${line.role}`);
    set(button, name);
  }
  // « Scénario suivant » waits for the session to be at rest, as the arrow of Harnais.
  const blocked = line.role === "next" && state.session_state?.state !== "idle";
  button.setAttribute("aria-disabled", String(blocked || busy));
  if (blocked) set($("ev-guide-why"), state.session_state?.reason_text ?? "");
  $("ev-guide-warning").hidden = line.role !== "next";
  set($("ev-guide-live"), [count, line.text, line.why].filter(Boolean).join(" "));
}

const set = (node, text) => {
  if (node.textContent !== text) node.textContent = text;
};

// One read at a time; a click's own read never settles for an answer asked before it.
function read() {
  again = Boolean(reading);
  reading ??= readAll().finally(() => (reading = null));
  return reading;
}

async function readAll() {
  clearTimeout(timer);
  let follow;
  do {
    again = false;
    follow = await readOnce();
  } while (again);
  // Followed while the line is on screen; else the next return to the page reads again.
  if (follow) timer = setTimeout(() => document.visibilityState === "visible" && read(), POLL_MS);
}

async function readOnce() {
  const answer = await getJson("/api/state");
  if (answer.ok) state = answer.body;
  const shown = state && tour();
  if (shown?.step?.done_when.startsWith("eval_run_ended")) {
    const found = await getJson(`${API}/state`);
    if (found.ok) run = found.body;
  }
  await arrive();
  draw();
  return !answer.ok || Boolean(shown);
}

// « Ouvrez la page Évaluation »: being here does it, however one came.
async function arrive() {
  const shown = state && tour();
  if (shown?.step?.action !== "open_page:/evaluation" || shown.step.done_when !== "manual") return;
  const key = `${shown.scenario.id}|${shown.g.current}`;
  if (arrived.has(key)) return;
  arrived.add(key);
  await stepPost("guide_mark", shown, { step: shown.g.current, done: true });
  again = true;
}

const pause = () => new Promise((resolve) => setTimeout(resolve, POLL_MS));

const stepPost = (intention, shown, body) =>
  sendJson("POST", `/api/intentions/${intention}`, { ...body, scenario: shown.scenario.id });

const refuse = (shown, why) => {
  refused = { scenario: shown.scenario.id, step: shown.g.current, why };
};

const said = (answer) => (typeof answer.body?.detail === "string" ? answer.body.detail : t("common.action_refused"));

async function act(shown, line) {
  const { g, step } = shown;
  const mark = () => stepPost("guide_mark", shown, { step: g.current, done: true });
  refused = null;
  if (line.role === "back") {
    // The step is Harnais's: its own line does it there.
    location.assign("/");
  } else if (line.role === "next") {
    if (step) await mark();
    const answer = await sendJson("POST", "/api/intentions/scenario", { scenario_id: line.next.id });
    if (!answer.ok) refuse(shown, said(answer));
    else if (line.next.guide_steps?.[0]?.action === "open_page:/evaluation") {
      window.dispatchEvent(new Event("focus")); // the page reads its cases and runs again
    } else location.assign("/");
  } else if (line.role === "read" || line.role === "skip") {
    await mark();
  } else if (step.action === "open_eval_compare") {
    $("ev-step-3").click(); // its listener below says the step done
  } else if (step.action === "set_system_prompt") {
    const answer = await sendJson("POST", "/api/intentions/system_prompt", { text: shown.scenario.guide_system_prompt_text });
    if (!answer.ok) refuse(shown, said(answer));
    else {
      await stepPost("guide_do", shown, { step: g.current });
      window.dispatchEvent(new Event("focus"));
    }
  } else if (step.done_when.startsWith("eval_run_ended")) {
    // The page may not have heard yet that the previous run is over: waited for a while.
    const button = () => document.querySelector("[data-focus-key='run-all']");
    const free = () => button() && button().getAttribute("aria-disabled") !== "true";
    for (let waited = 0; !free() && waited < 5; waited += 1) await pause();
    if (!free()) {
      const why = (button()?.getAttribute("aria-describedby") ?? "").split(" ").map((id) => $(id)?.textContent ?? "");
      refuse(shown, run?.busy_text || why.join(" ").trim() || te("no_answer"));
      return;
    }
    const all = button();
    // The line itself, not its text: the page draws it again for the same refusal twice.
    const refusal = () => document.querySelector("#ev-messages .ev-alert");
    const before = refusal();
    all.click();
    await pause();
    // A refusal of this click: not a passing silence of the server, which the page says itself.
    const alert = refusal();
    if (alert && alert !== before && alert.textContent !== te("no_answer")) refuse(shown, alert.textContent);
  } else {
    await mark(); // « Ouvrez la page Évaluation », unticked since or refused on arrival: one is here
  }
}

async function onClick(event) {
  const button = event.currentTarget;
  const shown = tour();
  if (event.detail > 1 || busy || !shown || button.getAttribute("aria-disabled") === "true") return;
  busy = true;
  button.setAttribute("aria-busy", "true");
  try {
    await act(shown, now(shown));
  } finally {
    busy = false;
    button.removeAttribute("aria-busy");
    await read();
    if (!button.hidden && document.activeElement === document.body) button.focus();
  }
}

async function start() {
  await ready;
  $("ev-guide-do").addEventListener("click", onClick);
  // The learner's own click on step 3 does the step too.
  $("ev-step-3").addEventListener("click", async () => {
    const shown = tour();
    if (shown?.step?.action !== "open_eval_compare") return;
    await stepPost("guide_do", shown, { step: shown.g.current });
    await read();
  });
  document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && read());
  window.addEventListener("focus", read);
  window.addEventListener("pageshow", (event) => event.persisted && read());
  await read();
}

start();
