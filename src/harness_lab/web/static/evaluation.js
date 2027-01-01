// U7: the page Évaluation (`/evaluation`): the cases, what each plays, a run (every case once, or
// one case 1 or 3 times), its tries side by side, and two runs compared. A run plays in the
// session's only conversation: the page says it empties it before any click, and the server
// restores the configuration at its end.
//
// This module holds the state, the requests and the list; evaluation-case.js draws a case,
// evaluation-answers.js the whole texts of its tries (V13), evaluation-compare.js a comparison,
// evaluation-ui.js what they share. `GET /state` is read once a
// second while something runs, one request at a time, and again when the page comes back in view
// (the model or the prompt may have changed in Harnais).
import { answersBlock, watchTexts } from "./evaluation-answers.js";
import { caseSheet, fold, journals, reliability, triesBlock } from "./evaluation-case.js";
import { comparisonBlock, defaultPair, tryPicker } from "./evaluation-compare.js";
import { API, button, el, getJson, link, promptText, sendJson, sentence, statusMark, te, timeText } from "./evaluation-ui.js";
import { numberFormat, ready, t } from "./i18n.js";
import { markBlocked, setUnavailable } from "./reasons.js";

const POLL_MS = 1000;
const $ = (id) => document.getElementById(id);

const view = {
  cases: null, // `GET /cases`
  state: null, // `GET /state`
  runs: new Map(), // run_id → run; a finished one never changes
  step: 1,
  caseId: null,
  tries: null, // {key, body}: the tries side by side of the case shown
  transcripts: new Map(), // V13: same key → the whole texts, null once forgotten by the server
  raw: false, // « Texte brut », kept from one case to another
  opened: new Set(), // the reasonings unfolded
  pairCase: null, // step 3: the case whose answers are read
  pairTry: { before: 1, after: 1 }, // and the try of each side
  traces: new Map(), // `run|case|tries` → [trace of each try]
  comparisons: new Map(), // `a|b` → body
  pick: null, // {before, after} once the trainer chose; null: the default pair
  folds: new Set(),
  promptOpen: false,
  confirmClear: false,
  starting: false, // a POST /runs on its way, until `GET /state` answers
  stopClicked: null, // the run « Arrêter » was clicked for
  launched: null, // the run launched from this page, until its end is handled
  touched: false, // a case chosen since that launch: its end selects no other
  refusal: "",
  notice: "",
  noAnswer: false,
  polling: false,
  again: false,
  timer: null,
  progressKey: null,
};

// ---------- what is read ----------

const allCases = () => (view.cases ? [...view.cases.provided, ...view.cases.session] : []);
const caseOf = (id) => allCases().find((found) => found.id === id) ?? null;
const running = () => Boolean(view.state?.current || view.state?.runs.some((run) => run.status === "running"));
const runningId = () => view.state?.current?.run_id ?? view.state?.runs.find((run) => run.status === "running")?.run_id ?? null;
/** V13: nothing was ever run: the page says where to start. */
const neverRun = () => Boolean(view.state && !view.state.runs.length && !view.starting);
const finishedRuns = () => (view.state?.runs ?? []).filter((run) => run.status !== "running");

/** Why nothing can be launched now, or null. */
function busyText() {
  if (view.starting || running()) return te("busy");
  // The warning (« vide la conversation ») is drawn with the state: no launch before it.
  if (!view.state) return te(view.noAnswer ? "no_answer" : "loading");
  return view.state.busy_text ?? null;
}

/** The case's result shown: the running run's if it plays the case, else the last run's. */
function resultOf(caseId) {
  for (const summary of [...(view.state?.runs ?? [])].reverse()) {
    const run = view.runs.get(summary.run_id);
    const result = run?.cases.find((found) => found.case_id === caseId);
    if (result && (run.status === "running" || result.status !== "pending")) return { run, result };
  }
  return null;
}

const hasFailed = (id) => {
  const result = resultOf(id)?.result;
  return Boolean(result && result.ran > result.successes);
};

// ---------- loading ----------

async function start() {
  await ready;
  view.caseId = new URLSearchParams(window.location.search).get("case");
  for (const step of document.querySelectorAll(".ev-steps [data-step]")) {
    step.addEventListener("click", () => goTo(Number(step.dataset.step)));
  }
  draw();
  await readCases();
  await poll();
  const back = () => document.visibilityState === "visible" && poll();
  document.addEventListener("visibilitychange", back);
  window.addEventListener("focus", back);
  window.addEventListener("pageshow", (event) => event.persisted && readCases().then(poll));
}

async function readCases() {
  const listing = await getJson(`${API}/cases`);
  if (listing.ok) view.cases = listing.body;
  view.noAnswer = !listing.ok;
  if (listing.ok && !caseOf(view.caseId)) view.caseId = allCases()[0]?.id ?? null;
}

/** One `GET /state`; the next one a second after its answer while something runs. */
async function poll() {
  if (view.polling) {
    view.again = true;
    return;
  }
  clearTimeout(view.timer);
  view.polling = true;
  const answer = await getJson(`${API}/state`);
  view.noAnswer = !answer.ok;
  if (answer.ok) {
    if (!view.cases) await readCases(); // the first read failed
    await applyState(answer.body);
    await readShown();
  }
  view.polling = false;
  draw();
  if (view.again) {
    view.again = false;
    poll();
  } else if (running() || view.starting || view.state?.busy_text || view.noAnswer) {
    later();
  }
}

function later() {
  clearTimeout(view.timer);
  view.timer = setTimeout(poll, POLL_MS);
}

/** The runs not known yet, or changed: the one under way only when its case or try moved. */
async function applyState(state) {
  const first = !view.state; // the first one read, late when the server did not answer at once
  view.state = state;
  // Back on the page during a run: its end is followed as if it had been launched from here.
  if (first) view.launched ??= runningId();
  const current = state.current;
  const key = current ? `${current.run_id}|${current.index}|${current.trial}` : null;
  const moved = key !== view.progressKey;
  view.progressKey = key;
  const listed = new Set(state.runs.map((run) => run.run_id));
  for (const id of view.runs.keys()) if (!listed.has(id)) view.runs.delete(id);
  for (const key of view.transcripts.keys()) if (!listed.has(key.split("|")[0])) view.transcripts.delete(key);
  const wanted = state.runs.filter((run) => {
    const known = view.runs.get(run.run_id);
    return !known || known.status !== run.status || (run.status === "running" && moved);
  });
  const answers = await Promise.all(wanted.map((run) => getJson(`${API}/runs/${encodeURIComponent(run.run_id)}`)));
  answers.forEach((answer, at) => {
    if (answer.ok) view.runs.set(wanted[at].run_id, answer.body);
    else if (answer.status !== 404) view.noAnswer = true;
  });
  if (first && view.step === 1 && (view.launched || resultOf(view.caseId))) view.step = 2;
  const launched = view.runs.get(view.launched);
  if (launched && launched.status !== "running") ended(launched);
}

/** A run launched from here is over: said, and the first failure shown when no case was chosen. */
function ended(run) {
  view.launched = view.stopClicked = null;
  const known = ["cancelled", "budget", "error"].includes(run.status);
  $("ev-live").textContent = known
    ? te(`progress.${run.status}`)
    : te("progress.finished", { count: run.passed, passed: String(run.passed), ran: String(run.ran) });
  if (run.scope === "suite" && !view.touched && view.step === 2) showFailure();
}

function showFailure() {
  if (hasFailed(view.caseId)) return;
  const failed = allCases().find((found) => hasFailed(found.id));
  if (failed) setCase(failed.id);
}

/** What the step shown needs: the tries of the case, or the comparison. */
async function readShown() {
  if (view.step === 3) return readComparison();
  const found = resultOf(view.caseId);
  if (!found || !found.result.trials.length) return undefined;
  const key = triesKey(found);
  if (view.tries?.key === key && view.transcripts.has(key)) return undefined;
  const query = new URLSearchParams({ case_id: view.caseId });
  const [answer] = await Promise.all([
    getJson(`${API}/runs/${encodeURIComponent(found.run.run_id)}/side_by_side?${query}`),
    readTranscript(found),
  ]);
  // Another case chosen, or another try over, meanwhile: its own reading draws it.
  const now = resultOf(view.caseId);
  if (!now || triesKey(now) !== key) return undefined;
  if (answer.ok) view.tries = { key, body: answer.body };
  else if (answer.status !== 404) view.noAnswer = true;
  if (view.folds.has("journal")) await readTraces();
  return undefined;
}

const triesKey = ({ run, result }) => `${run.run_id}|${result.case_id}|${result.trials.length}`;

/** V13: the whole texts of a case's tries; asked again a second later when the server is silent. */
async function readTranscript({ run, result }) {
  const key = triesKey({ run, result });
  if (view.transcripts.has(key)) return;
  const query = new URLSearchParams({ case_id: result.case_id });
  const answer = await getJson(`${API}/runs/${encodeURIComponent(run.run_id)}/transcript?${query}`);
  if (answer.ok) view.transcripts.set(key, answer.body);
  else if (answer.status === 404) view.transcripts.set(key, null);
  else {
    view.noAnswer = true;
    later();
  }
}

async function readTraces() {
  if (!view.tries || view.traces.has(view.tries.key)) return;
  const { key, body } = view.tries;
  const answers = await Promise.all(
    body.trials.map((trial) => {
      const query = new URLSearchParams({ case_id: body.case_id, trial: String(trial.trial) });
      return getJson(`${API}/runs/${encodeURIComponent(body.run_id)}/trace?${query}`);
    })
  );
  view.traces.set(
    key,
    answers.map((answer) => (answer.ok ? answer.body : null))
  );
}

function pair() {
  const runs = finishedRuns();
  if (runs.length < 2) return null;
  const listed = new Set(runs.map((run) => run.run_id));
  if (view.pick && listed.has(view.pick.before) && listed.has(view.pick.after)) return view.pick;
  const casesOf = (summary) => (view.runs.get(summary.run_id)?.cases ?? []).map((found) => found.case_id).join("|");
  return defaultPair(runs, casesOf);
}

async function readComparison() {
  const pick = pair();
  if (!pick || pick.before === pick.after) return;
  const key = `${pick.before}|${pick.after}`;
  if (!view.comparisons.has(key)) {
    const answer = await getJson(`${API}/compare?${new URLSearchParams({ a: pick.before, b: pick.after })}`);
    if (answer.ok) view.comparisons.set(key, answer.body);
    else if (answer.status !== 404) view.noAnswer = true;
  }
  await Promise.all(["before", "after"].map((side) => playedIn(pick[side])).filter(Boolean).map(readTranscript));
}

/** Step 3: the case opened, as the run `runId` played it, or null. */
function playedIn(runId) {
  const run = view.runs.get(runId);
  const result = run?.cases.find((found) => found.case_id === view.pairCase);
  return result ? { run, result } : null;
}

// ---------- actions ----------

async function goTo(step) {
  view.step = step;
  if (step === 2) showFailure();
  draw();
  await readShown();
  draw();
}

function setCase(id) {
  view.caseId = id;
  const query = new URLSearchParams({ case: id });
  window.history.replaceState(null, "", `${window.location.pathname}?${query}`);
}

async function choose(id) {
  setCase(id);
  view.touched = true;
  draw();
  showDetail();
  await readShown();
  draw();
}

/** One column (a phone): the case is under the list, brought into view. */
function showDetail() {
  const [list, detail] = [$("ev-list"), $("ev-detail")];
  if (detail.offsetTop > list.offsetTop) detail.scrollIntoView({ block: "start" });
}

async function launch(caseId, k) {
  if (busyText()) return;
  Object.assign(view, { starting: true, refusal: "", notice: "", touched: false, step: 2 });
  $("ev-live").textContent = "";
  draw();
  const answer = await sendJson("POST", `${API}/runs`, { case_id: caseId, k });
  if (answer.ok) view.launched = answer.body.run_id;
  else refused(answer);
  await poll();
  view.starting = false;
  await poll();
}

function refused(answer) {
  if (typeof answer.body?.detail === "string") view.refusal = answer.body.detail;
  else view.noAnswer = true;
}

async function stop() {
  view.stopClicked = runningId();
  draw();
  const answer = await sendJson("POST", "/api/intentions/stop", {});
  if (!answer.ok) refused(answer);
  poll();
}

async function remove(path) {
  Object.assign(view, { refusal: "", notice: "", confirmClear: false });
  const answer = await sendJson("DELETE", `${API}/cases${path}`);
  if (!answer.ok) refused(answer);
  await readCases();
  if (view.caseId) setCase(view.caseId);
  await readShown();
  draw();
}

/** The window a case asks for: the only setting this page changes, on a click, said beforehand. */
async function chooseWindow(size) {
  Object.assign(view, { refusal: "", notice: "" });
  const answer = await sendJson("POST", "/api/intentions/context_window", { window: size });
  if (answer.ok) view.notice = answer.body?.message_text ?? "";
  else refused(answer);
  poll();
}

// ---------- drawing ----------

const drawn = new Map(); // region → what it was drawn from

/** Draws a region when what it shows changed; the focus and every scroll position stay in place. */
function place(id, from, build) {
  const region = $(id);
  const signature = JSON.stringify(from);
  if (drawn.get(id) === signature) return;
  drawn.set(id, signature);
  const active = region.contains(document.activeElement) ? document.activeElement : null;
  const key = active?.dataset.focusKey;
  const keyed = () => region.querySelectorAll("[data-focus-key]");
  const scrolls = new Map();
  for (const node of keyed()) {
    if (node.scrollTop || node.scrollLeft) scrolls.set(node.dataset.focusKey, [node.scrollLeft, node.scrollTop]);
  }
  region.replaceChildren(...build());
  watchTexts(region);
  if (scrolls.size) {
    for (const node of keyed()) node.scrollTo(...(scrolls.get(node.dataset.focusKey) ?? [node.scrollLeft, node.scrollTop]));
  }
  if (!active || active === region) return;
  const again = key && region.querySelector(`[data-focus-key="${CSS.escape(key)}"]`);
  (again || (region.tabIndex >= -1 && region.hasAttribute("tabindex") ? region : $("main-content"))).focus({ preventScroll: true });
}

function draw() {
  for (const step of document.querySelectorAll(".ev-steps [data-step]")) {
    if (Number(step.dataset.step) === view.step) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  }
  $("ev-cases").hidden = view.step === 3;
  $("ev-compare").hidden = view.step !== 3;
  const busy = busyText();
  place("ev-settings", [view.state?.header, view.promptOpen, view.step === 3, neverRun()], settings);
  place("ev-messages", [view.noAnswer, view.refusal, view.notice, !view.cases], messages);
  place("ev-progress", [view.state?.current, runningId(), view.stopClicked, view.cases?.provided.length], progress);
  place("ev-start", [neverRun(), view.cases, view.caseId, view.state?.needs_model, busy], () => startBox(busy));
  const statuses = allCases().map((found) => shownStatus(found.id));
  place("ev-list", [view.cases, statuses, view.caseId, busy, view.confirmClear, neverRun()], () => list(busy));
  const found = resultOf(view.caseId);
  const shown = found && [found.run.run_id, found.run.status, found.result, view.tries?.key, view.traces.has(view.tries?.key), view.transcripts.has(view.tries?.key), view.transcripts.get(triesKey(found)) === null];
  place("ev-detail", [view.raw, neverRun(), view.cases, view.caseId, view.step, busy, view.state?.window, shown, [...view.folds]], () => detail(busy));
  if (view.step === 3) {
    const pick = pair();
    const key = pick && `${pick.before}|${pick.after}`;
    const sides = pick && [pick.before, pick.after].map((id) => playedIn(id)).map((found) => found && view.transcripts.has(triesKey(found)));
    const from = [finishedRuns(), pick, view.comparisons.has(key), view.pairCase, view.pairTry, view.raw, sides];
    place("ev-compare", from, () => compared(pick, key));
  }
}

function settings() {
  const header = view.state?.header;
  if (!header) return [];
  const list = el("dl", "ev-settings");
  const line = (name, value, ...after) => {
    const box = el("div");
    box.append(el("dt", "", name), el("dd", "", value));
    if (after.length) box.lastElementChild.append(" ", ...after.flatMap((node) => [node, " "]));
    list.append(box);
  };
  line(te("settings.model"), header.model?.label ?? te("settings.no_model"), link(te("settings.change"), "/?open=model", te("settings.change_model")));
  const prompt = header.system_prompt;
  const read = button("ev-link", te(view.promptOpen ? "settings.fold" : "settings.read"), "prompt", () => {
    view.promptOpen = !view.promptOpen;
    draw();
  });
  read.setAttribute("aria-expanded", String(view.promptOpen));
  read.setAttribute("aria-controls", "ev-prompt");
  const change = link(te("settings.change"), "/?open=system_prompt", te("settings.change_prompt"));
  line(te("settings.prompt"), promptText(prompt.is_default), read, change);
  line(te("settings.judge"), te("settings.judge_value"));
  const text = el("p", "ev-prompt", prompt.text);
  text.id = "ev-prompt";
  text.hidden = !view.promptOpen;
  const nodes = [list, text];
  if (view.step !== 3 || neverRun()) {
    const note = el("p", "ev-note", te("launch_note"));
    note.id = "ev-launch-note";
    nodes.push(note);
  }
  return nodes;
}

/** V13: before the first run, the three things to do and the first click. The other launches are
 * then drawn plain: one button stands out. */
function startBox(busy) {
  const found = caseOf(view.caseId);
  if (!neverRun() || !found) return [];
  const box = el("section", "ev-start");
  const title = el("h2", "", te("start.title"));
  title.id = "ev-start-title";
  box.setAttribute("aria-labelledby", title.id);
  box.append(title);
  if (view.state.needs_model) {
    box.append(el("p", "", te("start.no_model")), link(te("start.models"), "/diagnostic"));
    return [box];
  }
  const list = el("ol");
  for (const text of [te("start.first"), te("start.second"), te("start.third")]) list.append(el("li", "", text));
  const chosen = el("p", "ev-soft", te("start.chosen", { title: found.title_text }));
  chosen.id = "ev-start-case";
  const go = button("ev-button is-primary", te("case.run_three"), "start", () => {
    launch(found.id, 3);
    showDetail();
    $("ev-detail").focus({ preventScroll: true }); // this box is gone
  }, "play");
  go.setAttribute("aria-describedby", "ev-start-case ev-launch-note");
  const line = el("div", "ev-actions");
  line.append(go);
  setUnavailable(go, busy);
  box.append(list, chosen, line);
  return [box];
}

/** A launch button's look: plain while « Par où commencer ? » has the one that stands out. */
const launchClass = () => (neverRun() ? "ev-button" : "ev-button is-primary");

function messages() {
  const nodes = [];
  const alert = (text) => {
    const line = el("p", "ev-alert", text);
    line.setAttribute("role", "alert");
    nodes.push(line);
  };
  if (view.noAnswer) alert(te("no_answer"));
  else if (!view.cases) nodes.push(el("p", "ev-soft", te("loading")));
  if (view.refusal) alert(view.refusal);
  if (view.notice) {
    const line = el("p", "ev-note", view.notice);
    line.setAttribute("role", "status");
    nodes.push(line);
  }
  return nodes;
}

function progress() {
  const id = runningId();
  if (!id) return [];
  const box = el("div", "ev-progress");
  const current = view.state.current;
  let text = te("busy");
  let done = 0;
  if (current) {
    const suite = view.state.runs.find((run) => run.run_id === current.run_id)?.scope === "suite";
    const title = caseOf(current.case_id)?.title_text ?? current.case_id;
    const at = suite ? [current.index, current.total] : [current.trial, current.k];
    done = (at[0] - 1) / Math.max(at[1], 1);
    text = suite
      ? te("progress.suite", { index: String(at[0]), total: String(at[1]), title })
      : te("progress.trials", { trial: String(at[0]), k: String(at[1]), title });
  }
  // Said by the page's own live region: one created with its text is not read reliably.
  if ($("ev-live").textContent !== text) $("ev-live").textContent = text;
  const said = el("span", "", text);
  const bar = el("span", "ev-bar");
  bar.setAttribute("aria-hidden", "true");
  const fill = el("span");
  fill.style.width = `${Math.round(100 * done)}%`;
  bar.append(fill);
  box.append(said, bar);
  if (current?.stop_requested || view.stopClicked === id) box.append(el("span", "", te("progress.stop_requested")));
  else box.append(button("ev-button", te("progress.stop"), "stop", stop, "stop"));
  return [box];
}

/** The case's status in the list: 3 tries say how many passed. */
function shownStatus(id) {
  const result = resultOf(id)?.result;
  if (!result) return ["never", te("status.never")];
  if (result.k === 3 && result.ran) {
    const text = te("status.tally", { passed: String(result.successes), ran: String(result.ran) });
    return [result.successes === result.ran ? "passed" : "failed", text];
  }
  return [result.status, te(`status.${result.status}`)];
}

function list(busy) {
  if (!view.cases) return [];
  const { provided, session, session_error: broken } = view.cases;
  const head = el("div", "ev-list-head");
  const all = button(launchClass(), te("list.run_all"), "run-all", () => launch(null, 1), "play");
  all.setAttribute("aria-describedby", "ev-launch-note");
  head.append(el("h2", "", te("list.provided", { count: provided.length })), all);
  setUnavailable(all, busy);
  const nodes = [head, caseList(provided)];
  const mine = el("div", "ev-list-head is-mine");
  mine.append(el("h2", "", te("list.mine")));
  if (session.length || broken) {
    const clear = button("ev-link", te("list.clear"), "clear", () => {
      view.confirmClear = true;
      draw();
      document.querySelector('[data-focus-key="clear-no"]')?.focus();
    });
    mine.append(clear);
    markBlocked(clear, Boolean(busy), `${all.d1Id}-d1-why`);
  }
  nodes.push(mine);
  if (view.confirmClear) nodes.push(clearBox(session.length));
  if (broken) nodes.push(el("p", "ev-list-note", te("list.unreadable")));
  else if (session.length) nodes.push(caseList(session));
  else nodes.push(el("p", "ev-list-note", te("list.mine_empty")));
  return nodes;
}

function caseList(cases) {
  const items = el("ul", "ev-case-list");
  for (const found of cases) {
    const face = button("ev-case", "", `case:${found.id}`, () => choose(found.id));
    face.dataset.caseId = found.id;
    if (found.id === view.caseId) face.setAttribute("aria-current", "true");
    face.append(el("span", "ev-case-title", found.title_text), " ", statusMark(...shownStatus(found.id)));
    const item = el("li");
    item.append(face);
    items.append(item);
  }
  return items;
}

function clearBox(count) {
  const box = el("div", "ev-confirm");
  box.setAttribute("role", "alert");
  const keep = () => {
    view.confirmClear = false;
    draw();
    document.querySelector('[data-focus-key="clear"]')?.focus();
  };
  box.addEventListener("keydown", (event) => event.key === "Escape" && keep());
  box.append(
    el("span", "", te("list.clear_ask", { count: Math.max(count, 1) })),
    button("ev-button is-danger", te("list.clear_yes"), "clear-yes", () => remove("")),
    button("ev-button", te("list.clear_no"), "clear-no", keep)
  );
  return box;
}

function detail(busy) {
  const found = caseOf(view.caseId);
  if (!found) return [];
  const head = el("div", "ev-detail-head");
  const title = el("h2", "", found.title_text);
  title.id = "ev-detail-title";
  const actions = el("div", "ev-actions");
  const once = button("ev-button", te("case.run_once"), "run-1", () => launch(found.id, 1), "play");
  const thrice = button(launchClass(), te("case.run_three"), "run-3", () => launch(found.id, 3), "play");
  for (const control of [once, thrice]) control.setAttribute("aria-describedby", "ev-launch-note");
  actions.append(once, thrice);
  setUnavailable(thrice, busy);
  markBlocked(once, Boolean(busy), `${thrice.d1Id}-d1-why`);
  head.append(title, actions);
  const nodes = [head];
  if (found.source === "séance") nodes.push(origin(found, busy, `${thrice.d1Id}-d1-why`));
  nodes.push(...windowLine(found, busy, `${thrice.d1Id}-d1-why`));
  // V13: once there are answers to read, they come first; what the case plays is folded below.
  if (!answersShown(found)) nodes.push(caseSheet(found));
  nodes.push(...results(found));
  return nodes;
}

function origin(found, busy, why) {
  const line = el("p", "ev-soft");
  const turn = /^t(\d+)$/.exec(found.origin_turn_id ?? "")?.[1];
  if (turn) line.append(te("case.origin", { turn: t("main.turn.name_inline", { n: turn }) }), " ");
  const erase = button("ev-link", te("case.delete"), "delete", () => remove(`/${encodeURIComponent(found.id)}`));
  line.append(erase);
  markBlocked(erase, Boolean(busy), why);
  return line;
}

function windowLine(found, busy, why) {
  const current = view.state?.window;
  if (!found.window || !current || found.window === current) return [];
  const line = el("p", "ev-note");
  line.dataset.role = "window";
  const n = (value) => numberFormat().format(value);
  const change = button("ev-link", te("case.window_choose"), "window", () => chooseWindow(found.window));
  line.append(`${te("case.window", { window: n(found.window), current: n(current) })} `, change, ` ${te("case.window_reload")}`);
  markBlocked(change, Boolean(busy), why);
  return [line];
}

/** The run and result whose answers step 2 shows for this case, or null. */
function answersShown(found) {
  const got = view.step === 2 ? resultOf(found.id) : null;
  if (!got?.result.trials.some((trial) => trial.has_trace)) return null;
  return view.tries?.key.startsWith(`${got.run.run_id}|${found.id}|`) ? got : null;
}

function results(found) {
  const got = resultOf(found.id);
  if (view.step === 1) {
    if (!got) return [];
    const line = el("p", "ev-last");
    line.append(`${te("result.last")} `, statusMark(...shownStatus(found.id)), " ", button("ev-link", te("result.see"), "see", () => goTo(2)));
    return [line];
  }
  const box = el("div", "ev-results");
  if (!got) box.append(el("p", "ev-soft", te("result.none")));
  else if (!got.result.trials.length) box.append(el("p", "ev-soft", te("result.waiting")));
  else if (!got.result.trials.some((trial) => trial.has_trace)) {
    box.append(el("p", "", te("result.not_run", { reason: sentence(got.result.reason_text) })));
  } else if (answersShown(found)) {
    box.append(...triesBlock({ ...got, view: view.tries.body, answers: answers() }), ...folds(got.result, found));
  } else {
    box.append(reading(view.transcripts.get(triesKey(got)))); // on its way, or forgotten by the server
  }
  return [box];
}

const reading = (body) => el("p", "ev-soft", te(body === null ? "answers.gone" : "answers.loading"));

function setRaw(raw) {
  view.raw = raw;
  draw();
}

/** V13: the whole texts of the tries shown. */
function answers() {
  const { key } = view.tries;
  const body = view.transcripts.get(key);
  if (!body) return reading(body);
  const columns = body.trials.map((trial) => ({
    key: `${body.run_id}|${body.case_id}|${trial.trial}`,
    name: te("result.trial", { trial: String(trial.trial) }),
    trial,
    prompt: body.prompt,
  }));
  return answersBlock({ columns, raw: view.raw, onRaw: setRaw, opened: view.opened });
}

/** V13, step 3: the case opened, before and after the change; one try a side. */
function pairAnswers(pick) {
  const sides = ["before", "after"].map((side) => ({ side, found: playedIn(pick[side]) }));
  if (sides.some(({ found }) => found && !view.transcripts.has(triesKey(found)))) return reading(undefined);
  const columns = sides.map(({ side, found }) => {
    const name = te(`compare.${side}`);
    if (!found) return { key: side, name, trial: null, note: te("answers.absent") };
    const body = view.transcripts.get(triesKey(found));
    if (!body) return { key: side, name, trial: null, note: te("answers.gone") };
    const trial = body.trials.find((one) => one.trial === view.pairTry[side]) ?? body.trials[0] ?? null;
    const onTry = (chosen) => {
      view.pairTry = { ...view.pairTry, [side]: chosen };
      draw();
    };
    return {
      key: `${side}|${body.run_id}|${body.case_id}|${trial?.trial}`,
      name,
      trial,
      prompt: body.prompt,
      pick: body.trials.length > 1 ? tryPicker(side, body.trials, trial.trial, onTry) : null,
      detail: te("compare.column", { time: timeText(found.run.started_at) }),
      note: te("result.not_played"),
    };
  });
  const title = te("answers.of_case", { title: sides.find(({ found }) => found)?.found.result.title_text ?? "" });
  return answersBlock({ title, columns, raw: view.raw, onRaw: setRaw, opened: view.opened });
}

async function openPair(id) {
  view.pairCase = view.pairCase === id ? null : id;
  view.pairTry = { before: 1, after: 1 };
  draw();
  if (!view.pairCase) return;
  await readShown();
  draw();
  $("ev-pair")?.scrollIntoView({ block: "nearest" });
}

function folds(result, found) {
  const { key, body } = view.tries;
  const journal = fold("journal", te("result.journal"));
  const traces = view.traces.get(key);
  if (traces) journal.append(...journals(body, traces));
  else journal.append(el("p", "ev-soft", te("result.journal_loading")));
  const sheet = fold("sheet", te("case.sheet"));
  sheet.append(caseSheet(found));
  const boxes = [sheet, reliability(result), journal].filter(Boolean);
  for (const box of boxes) {
    const name = box.dataset.fold;
    box.open = view.folds.has(name);
    box.addEventListener("toggle", async () => {
      if (box.open === view.folds.has(name)) return;
      if (box.open) view.folds.add(name);
      else view.folds.delete(name);
      if (name === "journal" && box.open) {
        await readTraces();
        draw();
      }
    });
  }
  return boxes;
}

function compared(pick, key) {
  const onPick = async (side, id) => {
    view.pick = { ...pick, [side]: id };
    view.pairTry = { before: 1, after: 1 };
    draw();
    await readComparison();
    draw();
  };
  const comparison = pick && pick.before === pick.after ? "same" : (view.comparisons.get(key) ?? null);
  const opened = view.pairCase;
  const answers = opened && pick ? pairAnswers(pick) : null;
  return comparisonBlock({ runs: finishedRuns(), pick, comparison, onPick, opened, answers, onOpen: openPair });
}

start();
