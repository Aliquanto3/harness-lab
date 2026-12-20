/* Lot H (H4): the trainer's notes window (`/formateur`). It follows the main window's scenario
   through `/api/stream` (the session's journal, replayed then followed) and writes no intention:
   the session computes, this page only shows the last `scenario_changed`, `guide_changed` and
   `trainer_mode_changed`. The stopwatch counts from the last launch's `ts`, with no alarm and
   nothing kept. */
import { language, ready, t } from "./i18n.js";
import { loadQuiz, predictionsOf } from "./quiz.js"; // H3: the right answer of the prediction asked

const $ = (id) => document.getElementById(id);
// E4: this window loads no glossary; a citation `[[g:key|text]]` (glossary.js) shows its text.
const CITATION = /\[\[g:([a-z][a-z0-9_]*)(?:\|([^\]]*))?\]\]/g;
const plain = (text) => text.replace(CITATION, (_, key, shown) => shown?.trim() || key);
const WATCHED = new Set(["scenario_changed", "guide_changed", "trainer_mode_changed", "language_changed"]);

const store = {
  instance: null, // `/api/state`'s `instance_id`: another process's journal reloads the page
  liveFrom: 0, // the events up to here were replayed: only later ones are announced
  // Review H3: drawn once the replay reaches `liveFrom`, never on the way (an earlier scenario,
  // its notes and its predictions' right answers would flash by).
  replaying: true,
  lastSeq: 0,
  scenarios: null, // the last `scenario_changed` payload
  launchedAt: null, // the last launch's `ts` (a `refresh` is no launch)
  guide: null,
  trainerMode: false,
  announced: null, // the scenario the live region last said
};

/** Every scenario of the programme, in the order of the chosen journey (H2), with its module. */
function ordered(program, journeyId) {
  const entries = [];
  for (const module of program.modules) for (const s of module.scenarios) entries.push({ ...s, module });
  for (const s of [...program.transverse, ...(program.annex ?? [])]) entries.push({ ...s, module: null });
  const journey = program.journeys?.find((j) => j.id === journeyId);
  if (!journey) return entries;
  return journey.scenarios.map((id) => entries.find((e) => e.id === id)).filter(Boolean);
}

function clock(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  const seconds = String(total % 60).padStart(2, "0");
  const minutes = Math.floor(total / 60) % 60;
  const hours = Math.floor(total / 3600);
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${seconds}` : `${minutes}:${seconds}`;
}

function tick() {
  $("trainer-timer").textContent = store.launchedAt === null ? "0:00" : clock(Date.now() - store.launchedAt);
}

function render() {
  $("trainer-mode-off").hidden = store.trainerMode;
  const payload = store.scenarios;
  const list = payload?.program ? ordered(payload.program, payload.progress?.journey) : [];
  const index = list.findIndex((s) => s.id === payload?.active);
  const scenario = index >= 0 ? list[index] : payload?.program ? ordered(payload.program, null).find((s) => s.id === payload.active) : null;
  $("trainer-empty").hidden = Boolean(scenario);
  $("trainer-content").hidden = !scenario;
  if (!scenario) return;
  $("trainer-scenario").textContent = scenario.title_text;
  const position = $("trainer-position");
  position.textContent = index >= 0 ? t("trainer.position", { n: String(index + 1), total: String(list.length) }) : "";
  position.hidden = index < 0;
  const module = $("trainer-module");
  module.textContent = scenario.module
    ? t("trainer.module", { title: scenario.module.title_text, minutes: String(scenario.module.duration_min) })
    : "";
  module.hidden = !scenario.module;
  $("trainer-todo").textContent = plain(scenario.todo_text ?? scenario.brief?.do_text ?? "");
  // H1: the step the learner is on, while the tour is shown and is this scenario's.
  const g = store.guide;
  const steps = scenario.do_steps_text ?? [];
  const step = g?.enabled && g.scenario === scenario.id && g.current !== null ? steps[g.current] : null;
  $("trainer-step-section").hidden = !step;
  if (step) $("trainer-step").textContent = t("trainer.step", { n: String(g.current + 1), total: String(steps.length), text: step });
  $("trainer-notes").textContent = plain(scenario.trainer_notes_text || t("trainer.no_notes"));
  // H3: the predictions the learner is asked in this scenario, with their right answer.
  const predictions = predictionsOf(scenario.id);
  $("trainer-predict-section").hidden = predictions.length === 0;
  $("trainer-predict").replaceChildren(
    ...predictions.map((p) => {
      const item = document.createElement("li");
      item.textContent = t("trainer.predict_answer", { question: p.question_text, answer: p.options_text[p.answer - 1] });
      return item;
    }),
  );
  const next = index >= 0 ? list[index + 1] : null;
  $("trainer-next-section").hidden = !next;
  if (next) $("trainer-next").textContent = next.title_text;
  tick();
}

function announce(scenarioId) {
  if (scenarioId === store.announced) return;
  store.announced = scenarioId;
  const title = ordered(store.scenarios.program, null).find((s) => s.id === scenarioId)?.title_text;
  $("trainer-live").textContent = title ? t("trainer.live", { title }) : "";
}

function apply(kind, envelope) {
  const p = envelope.payload;
  switch (kind) {
    case "scenario_changed":
      store.scenarios = p;
      if (!p.refresh) {
        store.launchedAt = p.active ? Date.parse(envelope.ts) : null;
        if (envelope.seq > store.liveFrom && p.active) announce(p.active);
      }
      break;
    case "guide_changed":
      store.guide = p;
      break;
    case "trainer_mode_changed":
      store.trainerMode = p.enabled;
      break;
    case "language_changed":
      if (envelope.seq > store.liveFrom && p.language !== language()) location.reload();
      break;
    default:
      return;
  }
  if (!store.replaying) render();
}

function replayed() {
  if (!store.replaying || store.lastSeq < store.liveFrom) return;
  store.replaying = false;
  render();
}

// SSE read by hand, as app.js and llm.js: the server names each event after its `kind`. The
// journal is replayed from its start (the launch's `ts` is in it): only the events watched here
// are parsed.
async function stream() {
  for (;;) {
    try {
      const response = await fetch("/api/stream", { headers: store.lastSeq ? { "Last-Event-ID": String(store.lastSeq) } : {} });
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sep;
        while ((sep = buffer.indexOf("\n\n")) !== -1) {
          const raw = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          let event = null;
          let data = null;
          for (const line of raw.split("\n")) {
            if (line.startsWith("event:")) event = line.slice(6).trim();
            else if (line.startsWith("data:")) data = line.slice(5).trim();
          }
          if (!data || (event !== "server_instance" && !WATCHED.has(event))) {
            // An unwatched event still moves the resume point.
            const seq = Number((/"seq":\s*(\d+)/.exec(data ?? "") ?? [])[1]);
            if (seq > store.lastSeq) store.lastSeq = seq;
            replayed();
            continue;
          }
          let parsed;
          try {
            parsed = JSON.parse(data);
          } catch {
            continue;
          }
          if (event === "server_instance") {
            if (store.instance !== null && parsed.instance_id !== store.instance) {
              location.reload();
              return;
            }
          } else if (parsed.seq > store.lastSeq) {
            store.lastSeq = parsed.seq;
            apply(event, parsed);
            replayed();
          }
        }
      }
    } catch {
      // The reconnection below resumes at `lastSeq`.
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

async function start() {
  await ready;
  try {
    const body = await (await fetch("/api/state")).json();
    store.instance = body.instance_id ?? null;
    store.liveFrom = body.seq ?? 0;
    store.trainerMode = Boolean(body.trainer_mode);
  } catch {
    // The stream below says the rest.
  }
  store.replaying = store.liveFrom > 0;
  // A journal cut short (or a lost `/api/state`) never reaches `liveFrom`: drawn anyway.
  setTimeout(() => {
    if (!store.replaying) return;
    store.replaying = false;
    render();
  }, 8000);
  render();
  loadQuiz().then((body) => body && !store.replaying && render());
  setInterval(tick, 1000);
  stream();
}

start();
