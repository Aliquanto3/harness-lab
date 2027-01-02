// Story 29: the « LLM nu » screen. Everything it shows comes from `GET /api/llm_lab` or
// from an event of the journal (AD-1): the page counts no token and computes no rate, no
// probability, no size; it lays them out, shows blanks (␣, ↵) and runs a local stopwatch
// anchored on a `*_started` event, replaced by its `*_ended`.
//
// Languages (4/5): the page's own texts come from `content/ui.yaml` (section `llm`) through
// `t()`, its formats from the language (`i18n.js`); the screen's texts stay those of
// `content/llm_lab.yaml`, read in the session's language by `GET /api/llm_lab`.

import { createStepper, explain, light, svgEl } from "./diagram.js";
import { locale, numberFormat, ready as textsReady, section, t } from "./i18n.js";
import { feedBar } from "./bar.js";
import { footprintNotes, footprintRows, footprintTable, measured, measureIcon } from "./footprint-table.js"; // U5, U9, U10, V2
import { announceFloating, closeWhenOtherOpens } from "./floating.js"; // D3 (K-08)
import { markBlocked, setUnavailable } from "./reasons.js"; // D1 (K-02)
import { createStructured } from "./llm-structured.js"; // G5
import { initTransfo, reducedMotion, renderTransfo, renderTransfoNote, shownToken, startTransfo, transfoDownloadFailed, transfoEvent, transfoReset } from "./llm-transfo.js"; // S4, S9
import { prependIcon as prependPicto } from "./icons.js"; // C6 (K-06, I-17)

const $ = (id) => document.getElementById(id);
const quote = (value) => t("common.format.quote", { text: value });

// G5: the structured-output demonstration (`llm-structured.js`), built in `main`.
let structured = { render() {}, event() {}, settle() {} };

const store = {
  content: null,
  session: { state: "diagnostic", reason_text: null },
  activeModel: null,
  // S5: `lab_state().witness`, the small fixed model the INPUT and the OUTPUT calculate with.
  witness: null,
  witnessNotice: "", // why the witness's last download failed
  witnessNoticeSeq: 0, // the journal when it was said: an older state never clears it
  textLimit: null, // `lab_state().text_limit`
  serverInstance: null,
  lastSeq: 0,
  // compare: `llm{n}.b`, story 5; step: `llm{n}.step`, lot 6 (the OUTPUT's draw)
  pending: { tokenize: null, generate: null, compare: null, step: null, twice: null, structured: null },
  // S8, part C: the comparison this page asked (`id` "llm{n}", its two lanes), the envelopes
  // held while the POST has not said its id (`asking`), and what its two calls cost.
  twice: { id: null, asking: false, held: [], lanes: null, cost: { model: null, text: null } },
  sampling: null, // `lab_state().sampling`: defaults, bounds, what can be set
  values: null, // the sliders' values, sent with « Générer »
  gen: { id: null, callTs: null, timer: null, first: false, cloud: false },
  // S7, part B: `own`, its text was changed by the person (no longer the Input's);
  // `cost`, what a paid call would be said before the click (`lab_state().send_cost_text`),
  // with the `model` it was read for: never shown for another one.
  reading: { own: false, cost: { model: null, text: null } },
  reasoning: null, // `lab_state().reasoning`: mode, reason, budget, reserve
  pinned: null, // the token whose candidates a click keeps open
  lastLoad: [], // the envelopes of the last model load
  load: { timer: null },
  // The requests already answered by an event: the answer may come before the POST's own.
  answered: new Set(),
  // Story 5 (2026-09-30): the live distribution (lot 6: in the OUTPUT). S5: of the witness
  // only. `tokens`: 1 once a step or a read of this page kept the next token's candidates, for
  // the text `prompt`; `lost`: a generation of stage 4 has since replaced the session's memory
  // (the bars stay, they are read again when a setting moves: `wanted` while busy); `ticket`:
  // the last request sent (the last answer wins). Correction C (2026-10-05): `example`, the
  // bars show the recorded example; `why`, the reason said with it.
  dist: { tokens: 0, ticket: 0, timer: null, prompt: null, lost: false, wanted: false, example: false, why: "" },
  // Correction C (2026-10-05): the cut and the step the page asks by itself on its first load
  // (S5: whenever the witness can calculate): "tokenize" until `llm_tokenized`, "step" until the step ends.
  auto: null,
  valuesB: null, // the comparison's settings B, as `values`
  // S6, stage 4: the run shown (`id` "llm{n}", the text it continues, its two lanes), the
  // envelopes held while the POST has not said its id (`asking`), and the recorded example.
  compare: { id: null, asking: false, held: [], prompt: null, lanes: null, twice: false, verdict: "" },
  example: null, // `GET /api/llm_lab/generation_example`
  compareShown: "", // what the lanes show now: redrawn only when it changes
  restart: false, // the witness came back: read again once the session is at rest
  win: { reserve: 0, reserveText: "" }, // the window diagram's output reserve (section B)
  // Lot 6 (2026-10-04): the three stages. `tokenized`: the last `llm_tokenized`; `step`: the
  // OUTPUT's draws (`added`: the tokens kept in the INPUT, for the text `forText`; `drawn`:
  // the last token the engine drew); `steppers`: the INPUT's and the OUTPUT's (the
  // TRANSFORMATION walks its own steps, `llm-transfo.js`).
  // Correction F (2026-10-05): `drawing`, a draw in the example in flight (only it greys
  // « Tirer » then); `ticket`, bumped by a setting moved: its answer then draws nothing.
  tokenized: null,
  cutShown: null, // the cut the INPUT shows (`currentCut`)
  step: {
    added: [],
    forText: null,
    prompt: null,
    drawn: null,
    measure: null, // U9: the last draw's `llm_generation_ended`
    history: [],
    status: "",
    error: false,
    drawing: false,
    ticket: 0,
  },
  steppers: { input: null, output: null },
};

// ---------- small helpers ----------

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// Correctif nuit du 2026-10-01 (restes différés) : the noun a `{one, other}` value picks,
// the same way `i18n.js`'s `t()` picks one for `content/ui.yaml` (« 1 tokens produits »).
let pluralRules = null;
let pluralLocale = null;
function pluralSelect(count) {
  if (pluralRules === null || pluralLocale !== locale()) {
    pluralLocale = locale();
    pluralRules = new Intl.PluralRules(pluralLocale);
  }
  return pluralRules.select(count);
}

// A text of content/llm_lab.yaml by its dotted path, `{name}` replaced by `values[name]`.
// A `{one, other}` value is chosen by `values.count` (a number), as `i18n.js`'s `t()` does.
function text(path, values = {}) {
  let value = store.content;
  for (const key of path.split(".")) value = value?.[key];
  if (value !== null && typeof value === "object" && typeof values.count === "number") {
    value = value[pluralSelect(values.count)] ?? value.other;
  }
  if (typeof value !== "string") return "";
  return value.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ""));
}

// Blanks made visible: a space ␣, a line break ↵, a tab ⇥ (the chip keeps its width).
const BLANKS = { " ": "␣", "\n": "↵", "\r": "␍", "\t": "⇥" };
const visibleBlanks = (value) => value.replace(/[ \n\r\t]/g, (c) => BLANKS[c]);

const PROMPT_KEY = "harness_lab.llm.prompt";
const READING_KEY = "harness_lab.llm.reading_prompt"; // S7: only a text the person changed

function loadDraft() {
  try {
    return localStorage.getItem(PROMPT_KEY);
  } catch {
    return null;
  }
}

function saveDraft(value) {
  try {
    localStorage.setItem(PROMPT_KEY, value);
  } catch {
    // no storage (private window, blocked data): the draft lives with the page
  }
}

// Never rejects: a network failure is an answer too, with a French detail.
async function post(path, body) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    return { ok: false, status: 0, body: { detail: t("common.unreachable") } };
  }
  let answer = {};
  try {
    answer = await response.json();
  } catch {
    answer = {};
  }
  return { ok: response.ok, status: response.status, body: answer };
}

// A refusal's text: the session's French detail, never « [object Object] ».
function refusalText(answer) {
  const detail = answer.body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return t("llm.invalid_intention", { detail: detail[0].msg });
  return answer.status ? t("common.refused_http", { status: String(answer.status) }) : t("common.unreachable");
}

// ---------- state of the session: what may be asked now ----------

function busyReason() {
  if (!store.activeModel) return text("no_model_text") || t("llm.no_model");
  const { state, reason_text: reason } = store.session;
  if (state !== "idle") return text("busy_text", { raison: reason || state }) || reason || state;
  return null;
}

// S5: the witness can calculate (on the disk, room in the memory budget).
const witnessReady = () => ["ready", "loaded"].includes(store.witness?.state);

// S5: why the witness cannot be asked now (it needs no active model), else `null`.
function witnessBusy() {
  const { state, reason_text: reason } = store.session;
  if (state !== "idle") return text("busy_text", { raison: reason || state }) || reason || state;
  return null;
}

const WITNESS_TARGET = "llm_witness"; // its `download_model` target
const witnessName = () => store.witness?.label_text || "";

function renderModel() {
  const model = store.activeModel;
  const tag = $("llm-model-tag");
  const name = $("llm-model-name");
  tag.replaceChildren();
  if (!model) {
    name.textContent = text("no_model_text") || t("llm.no_model");
    return;
  }
  const network = model.hosting === "network";
  const label = network
    ? t("llm.hosting.network", { provider: model.provider || "" })
    : model.kind === "server"
      ? t("llm.hosting.server", { provider: model.provider || t("llm.hosting.server_default") })
      : t("llm.hosting.file");
  const badge = el("span", network ? "hosting-tag-network" : "hosting-tag-local", label);
  if (network) prependPicto(badge, "globe");
  tag.append(badge);
  name.textContent = model.label;
}

function renderBusy() {
  const reason = busyReason();
  const busy = $("llm-busy");
  busy.hidden = !reason;
  busy.textContent = reason || "";
  const pending = anyPending();
  renderTokenizeButton();
  // D1: the reason is the « llm-busy » line. Part B: the active model's.
  markBlocked($("generate-button"), Boolean(reason) || pending, "llm-busy", Boolean(reason));
  renderCloudNotice(); // S7: said before the click
  renderCompareActions(); // S6: stage 4, the witness's
  // « Arrêter »: while the screen generates (class c, `/api/intentions/stop`).
  for (const id of ["stop-button", "reading-stop-button", "twice-stop-button"])
    $(id).disabled = store.session.state !== "llm_lab";
  renderReasoning(); // S8: part C's button and what it says before the click
  renderStep(); // lot 6: « Tirer le token suivant » and its reason
  structured.render(); // G5
}

// S5: « Découper en tokens » runs on the witness: without it, greyed, with why beside it.
function renderTokenizeButton() {
  const button = $("tokenize-button");
  const status = $("tokenize-status");
  if (exampleMode()) {
    markBlocked(button, true, "tokenize-status", true);
    status.classList.remove("is-error");
    status.setAttribute("aria-live", "off"); // T6: the box below says why aloud, once
    const missing = text("tokenization.witness_missing_text");
    if (status.textContent !== missing) status.textContent = missing; // said once, not at each state
    return;
  }
  if (status.textContent === text("tokenization.witness_missing_text")) status.textContent = "";
  status.setAttribute("aria-live", "polite");
  const busy = witnessBusy();
  markBlocked(button, Boolean(busy) || anyPending(), "llm-busy", Boolean(busy));
}

// The event `id` answers what this page asked, not another tab's request (the journal is the
// session's). "…": asked, its id not known yet.
function isOwn(kind, id) {
  return Boolean(id) && (store.pending[kind] === "…" || store.pending[kind] === id);
}

// A request of the screen not answered yet (lot 6: the OUTPUT's step included).
function anyPending() {
  return Object.values(store.pending).some((id) => id !== null);
}

// F7: the optional primer's steps, three blocks each (E3); a content, no mechanic of its own.
function renderPrimer() {
  $("llm-primer-summary").textContent = text("primer.summary_text");
  $("llm-primer-intro").textContent = text("primer.intro_text");
  $("llm-primer-essential").textContent = text("primer.essential_text");
  const list = $("llm-primer-steps");
  list.replaceChildren();
  const steps = store.content?.primer?.steps ?? [];
  steps.forEach((step, index) => {
    const item = el("li", "llm-primer-step");
    const title = el("h3", "llm-primer-step-title");
    title.textContent = `${step.title_text} (${text("primer.duration_text", { minutes: step.minutes })})`;
    item.append(title);
    for (const block of ["see", "do", "remember"]) {
      const row = el("p", "llm-primer-block");
      const label = el("strong");
      label.textContent = text(`primer.${block}_label_text`);
      row.append(label, document.createTextNode(` ${step[`${block}_text`]}`));
      item.append(row);
    }
    list.append(item);
  });
}

// F7: « /llm#parcours » (the welcome card's link) opens the primer, in « Essentiel » mode.
function openPrimerFromHash() {
  if (location.hash !== "#parcours") return;
  $("parcours").open = true;
  setView("essential", { persist: false });
  $("parcours").scrollIntoView();
}

function renderContent() {
  for (const node of document.querySelectorAll("[data-text]")) {
    const value = text(node.dataset.text);
    if (value) node.textContent = value;
  }
  if (!$("llm-step-button").querySelector(".ico")) prependPicto($("llm-step-button"), "dice"); // C6: the label stays written
  // Lot 1 of 2026-10-04 (D2): the h1 only; <title> keeps the full title (`llm.page_title`).
  const title = text("title_text");
  if (title) $("llm-title").textContent = title;
  $("llm-intro").textContent = text("intro_text");
  renderPrimer();
  const change = text("change_model_text");
  if (change) $("llm-change-model").textContent = change;
  const active = text("active_model_text");
  if (active) $("llm-model-label").textContent = active;
  const prompt = $("llm-prompt");
  prompt.placeholder = text("tokenization.placeholder_text");
  renderQuestions();
  renderExamples();
  renderCounter();
  renderCompare();
  if (store.steppers.input) {
    renderInput();
    renderTransfo();
    showOutputStep(store.steppers.output.index);
  }
}

// Story 5 (2026-09-30): « Les questions que vous vous posez », one list per section
// (`sections.{id}.questions_text`); a section without any hides its box.
function renderQuestions() {
  for (const list of document.querySelectorAll("[data-questions]")) {
    const section = store.content?.sections?.[list.dataset.questions];
    const items = section?.questions_text || [];
    // F4 (L-01): each question opens on its short answer (`answers_text`, same order).
    list.replaceChildren(
      ...items.map((question, index) => {
        const item = el("li");
        const details = el("details", "llm-question");
        details.append(el("summary", "", question), answer(section.answers_text?.[index] || ""));
        item.append(details);
        return item;
      })
    );
    const box = list.closest(".llm-questions");
    if (box) box.hidden = !items.length;
  }
}

// S5: an answer may name the button that shows the settings it speaks of (`{complet}`): a real
// button, which turns the OUTPUT to « Complet » and takes the focus there.
function answer(value) {
  const node = el("p", "llm-answer");
  const [before, after] = value.split("{complet}");
  node.append(before);
  if (after === undefined) return node;
  const button = el("button", "llm-answer-action", quote(text("sampling.view_full_text")));
  button.type = "button";
  button.addEventListener("click", () => {
    setView("full");
    const target = $("sampling-view-full");
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "center", behavior: reducedMotion() ? "auto" : "smooth" });
  });
  node.append(button, after);
  return node;
}

// ---------- S5: one text for the whole page ----------

// The texts offered in one click (`tokenization.example_texts`), as if typed.
function renderExamples() {
  const box = $("prompt-examples");
  const examples = store.content?.tokenization?.example_texts || [];
  box.replaceChildren(el("span", "llm-examples-label", text("tokenization.examples_label_text")));
  for (const example of examples) {
    const button = el("button", "llm-example", quote(example));
    button.type = "button";
    button.addEventListener("click", () => {
      const prompt = $("llm-prompt");
      prompt.value = example;
      prompt.dispatchEvent(new Event("input"));
    });
    box.append(button);
  }
}

// « 23 / 2000 », at each keystroke; the limit is the session's.
function renderCounter() {
  followInput(); // S7: part B's text, unless the person changed it
  const count = String($("llm-prompt").value.length);
  $("prompt-count").textContent = store.textLimit
    ? text("tokenization.counter_text", { n: count, max: String(store.textLimit) })
    : "";
}

// ---------- S7: part B's own text ----------

// The session's limit counts characters (code points), not UTF-16 units.
const characters = (value) => [...value].length;

// Why part B's text cannot be sent, else "".
function readingProblem() {
  const value = $("reading-prompt").value;
  if (!value.trim()) return text("reading.empty_field_text");
  if (store.textLimit && characters(value) > store.textLimit) {
    return text("reading.too_long_text", { max: decimals().format(store.textLimit) });
  }
  return "";
}

function renderReadingField() {
  if (!store.content) return;
  const value = $("reading-prompt").value;
  $("reading-count").textContent = store.textLimit
    ? text("tokenization.counter_text", { n: String(characters(value)), max: String(store.textLimit) })
    : "";
  const problem = readingProblem();
  $("reading-problem").textContent = problem;
  $("reading-prompt").setAttribute("aria-invalid", String(Boolean(problem)));
  $("reading-source").textContent = text(store.reading.own ? "reading.own_text" : "reading.follow_text");
  $("reading-restore").hidden = !store.reading.own;
}

function followInput() {
  if (!store.reading.own) $("reading-prompt").value = $("llm-prompt").value;
  renderReadingField();
}

// Typed by the person: theirs, kept across reloads; the Input's very text follows it again.
function editReading() {
  const value = $("reading-prompt").value;
  store.reading.own = value !== $("llm-prompt").value;
  try {
    if (store.reading.own) localStorage.setItem(READING_KEY, value);
    else localStorage.removeItem(READING_KEY);
  } catch {
    // no storage: the text lives with the page
  }
  renderReadingField();
}

function restoreReading() {
  store.reading.own = false;
  try {
    localStorage.removeItem(READING_KEY);
  } catch {
    // no storage
  }
  followInput();
  $("reading-prompt").focus();
}

function loadReading() {
  let kept = null;
  try {
    kept = localStorage.getItem(READING_KEY);
  } catch {
    kept = null;
  }
  store.reading.own = kept !== null;
  if (kept !== null) $("reading-prompt").value = kept;
  followInput();
}

// A cloud model: its warning and what the call costs, before the click. Just after a switch,
// the cost read is still the former model's: none is shown until this one's is read.
function renderCloudNotice() {
  const model = store.activeModel;
  const cloud = model?.kind === "cloud";
  $("reading-cloud").hidden = !cloud;
  $("reading-cloud-warning").textContent = cloud ? model.warning_text || "" : "";
  const { model: of, text: cost } = store.reading.cost;
  $("reading-cloud-cost").textContent = cloud && of === model.id ? cost || "" : "";
}

// ---------- lot 6 (2026-10-04): stage 1, INPUT (real) ----------
//
// The text cut by the model's tokenizer (`llm_tokenized`), one column per token read down:
// its piece of text, its token, its id. The tokens the OUTPUT drew and the trainer added
// follow, as « produit » columns. A stepper of three steps: the text in one block, then cut
// into tokens, then their ids.

const INPUT_STEPS = ["text", "tokens", "ids"];

// A template of llm_lab.yaml whose `{name}` may be a node (a big figure): text and nodes.
function richText(path, values = {}) {
  let value = store.content;
  for (const key of path.split(".")) value = value?.[key];
  if (value !== null && typeof value === "object" && typeof values.count === "number") {
    value = value[pluralSelect(values.count)] ?? value.other;
  }
  if (typeof value !== "string") return [];
  return value.split(/(\{\w+\})/).map((part) => {
    const name = /^\{(\w+)\}$/.exec(part)?.[1];
    if (!name) return part;
    const shown = values[name];
    return shown instanceof Node ? shown : String(shown ?? "");
  });
}

// The last cut, only while the field holds the very text it was made of: a text changed since
// has no tokens yet (typed back, it finds them again).
function currentCut() {
  // S6: the witness gone, the INPUT says « Exemple » as the OUTPUT does; it finds them again.
  if (exampleMode()) return null;
  return store.tokenized?.text === $("llm-prompt").value ? store.tokenized : null;
}

// The tokens the INPUT shows: the text's, then the ones added.
function inputTokens() {
  const own = currentCut()?.tokens || [];
  return [...own, ...store.step.added.map((token) => ({ ...token, produced: true }))];
}

// Correction C (2026-10-05): nothing cut yet for this text, the recorded example's tokens and ids
// (`stages.input.example_*`, S5: the witness's cut of the default text), said so by the badge
// and a note; else `null`.
function inputExample() {
  const example = currentCut() ? [] : exampleTokens();
  return example.length ? example : null; // no texts read: no example either
}

function exampleTokens() {
  const input = store.content?.stages?.input;
  const ids = input?.example_ids || [];
  return (input?.example_tokens || []).map((piece, i) => ({ text: piece, id: ids[i] ?? null, example: true }));
}

// A stage's badge: « Réel · … », or « Exemple · … » for an example.
function stageTag(id, example, realPath, examplePath) {
  const tag = $(id);
  // S5: a real value names the model that calculated it.
  tag.textContent = text(example ? examplePath : realPath, { modele: witnessName() });
  tag.classList.toggle("is-example", example);
}

function inputColumn(token, index) {
  const column = el("li", "token-chip");
  column.dataset.parity = index % 2 ? "odd" : "even";
  if (token.produced) column.classList.add("is-produced");
  if (token.example) column.classList.add("is-example");
  // The piece of text as typed: only the line breaks and tabs made visible (one line).
  const piece = el("span", "llm-input-seg", token.text.replace(/[\n\r\t]/g, (c) => BLANKS[c]));
  const arrow = () => {
    const node = el("span", "llm-input-arrow");
    node.setAttribute("aria-hidden", "true");
    return node;
  };
  const chip = el("span", "token-chip-text", visibleBlanks(token.text));
  const id = el("span", "llm-input-id");
  id.append(el("span", "token-chip-id", token.id === null ? "…" : String(token.id)));
  if (token.special) {
    column.classList.add("is-special");
    id.append(el("span", "token-chip-special", text("tokenization.special_text") || t("llm.special")));
    column.title = text("tokenization.special_help_text");
  }
  for (const part of [piece, chip, id]) part.setAttribute("aria-hidden", "true");
  column.append(piece, arrow(), chip, arrow(), id);
  const label = token.produced ? "stages.input.produced_label_text" : "stages.input.column_label_text";
  column.setAttribute(
    "aria-label",
    text(label, { texte: shownToken(token), token: visibleBlanks(token.text), id: String(token.id) })
  );
  return column;
}

// One counter on the right: its figure big, its words after it (« 5 tokens »).
function inputCount(path, values, figure, key) {
  const line = el("p", "llm-input-count");
  line.dataset.count = key;
  line.append(...richText(path, { ...values, n: el("b", "", figure) }));
  return line;
}

function renderInput() {
  const p = currentCut();
  store.cutShown = p;
  $("token-info").textContent = p?.tokenizer_text || "";
  const list = $("token-chips");
  const counts = $("token-counts");
  const more = $("token-more");
  const example = inputExample();
  const tokens = example || inputTokens();
  list.replaceChildren(...tokens.map(inputColumn));
  counts.replaceChildren();
  $("token-empty").hidden = Boolean(tokens.length);
  stageTag("input-tag", Boolean(example), "stages.input.tag_text", "stages.input.example_tag_text");
  const note = $("token-example");
  note.hidden = !example;
  note.textContent = example ? text("stages.input.example_text") : "";
  if (!p) {
    counts.hidden = true;
    more.hidden = true;
    $("token-blanks").hidden = true;
  } else {
    // The session's figures (AD-1): the tokens and characters of the text, the ids' range.
    const figures = p.figures_text;
    const maxId = p.dimensions?.figures_text?.max_id;
    counts.hidden = false;
    counts.append(
      inputCount("tokenization.token_noun", { count: p.token_count }, figures.token_count, "tokens"),
      inputCount("tokenization.character_noun", { count: p.char_count }, figures.char_count, "chars"),
      maxId
        ? inputCount("stages.input.ids_count_text", { count: p.token_count, max: maxId }, figures.token_count, "ids")
        : inputCount("stages.input.ids_unknown_text", { count: p.token_count }, figures.token_count, "ids")
    );
    // The tokens the OUTPUT added: counted apart, the session's figures unchanged.
    const added = store.step.added.length;
    if (added) counts.append(inputCount("stages.input.added_text", { count: added }, decimals().format(added), "tokens"));
    more.hidden = !p.more;
    more.textContent = p.more ? text("tokenization.more_text", { reste: figures.more, count: p.more }) : "";
    $("token-blanks").hidden = !p.tokens.length;
  }
  // The begin-of-text token the OUTPUT's step reads before these tokens, when the model
  // asks one (Gemma, Llama): named by the session, never one of the columns.
  const bos = $("token-bos");
  const bosToken = p?.exact ? p.bos_token : null;
  bos.hidden = !bosToken;
  bos.replaceChildren(
    ...(bosToken ? richText("stages.input.bos_text", { bos: el("code", "token-bos-text", visibleBlanks(bosToken)) }) : [])
  );
  showInputStep(store.steppers.input?.index ?? 0);
}

// S5: the cut shows at once, whole (tokens and ids); the status says the next stage is ready,
// with a link down to it (no scrolling by itself). Then the witness reads the next token.
function renderTokenized(p) {
  const status = $("tokenize-status");
  status.classList.remove("is-error");
  status.textContent = "";
  store.tokenized = p;
  renderInput();
  if (currentCut()) {
    store.steppers.input?.follow();
    const tokens = text("tokenization.token_noun", { n: p.figures_text.token_count, count: p.token_count });
    const link = el("a", "llm-link", text("tokenization.ready_link_text"));
    link.href = "#stage-transfo";
    status.append(text("tokenization.ready_text", { tokens }), " ", link);
  }
  renderTransfoNote();
  if (store.auto === "tokenize") store.auto = null;
}

// Correction E (2026-10-05): the witness reads the next token's candidates, drawing nothing:
// the OUTPUT shows real values without a click.
function peek() {
  if (exampleMode() || anyPending() || stepReason()) return;
  store.auto = "step";
  drawStep();
}

// Correction C (2026-10-05): on the first load, the witness able to calculate and the session
// at rest, the page asks the session to cut the text of the field, then to read the next token
// (`peek`). Elsewhere it shows the example, nothing is asked. S6: the same when the witness
// comes back; a text already cut is only read.
function autoStart() {
  const prompt = $("llm-prompt").value;
  if (!prompt.trim() || !witnessReady() || witnessBusy() || anyPending()) return;
  if (currentCut()) {
    peek();
    return;
  }
  store.auto = "tokenize";
  tokenize();
}

// The INPUT's step `index`: the columns cut apart from step 2, the ids shown at step 3.
function showInputStep(index) {
  const box = $("llm-input");
  box.classList.toggle("is-cut", index >= 1);
  box.classList.toggle("show-tokens", index >= 1);
  box.classList.toggle("show-ids", index >= 2);
  const labels = box.querySelectorAll(".llm-input-rows span");
  labels.forEach((label, k) => label.classList.toggle("is-dim", (k >= 1 && index < 1) || (k >= 3 && index < 2)));
  for (const count of $("token-counts").querySelectorAll(".llm-input-count")) {
    const dim = (count.dataset.count === "tokens" && index < 1) || (count.dataset.count === "ids" && index < 2);
    count.classList.toggle("is-dim", dim);
  }
  $("token-bos").classList.toggle("is-dim", index < 1); // read with the tokens, from step 2
  const step = INPUT_STEPS[Math.max(0, index)];
  caption($("input-caption"), `stages.input.steps.${step}`);
}

// A stage's caption: the step's title in bold, then its text.
function caption(node, path, values = {}) {
  node.replaceChildren();
  const title = text(`${path}.title_text`, values);
  if (title) node.append(el("strong", "", title), " ");
  node.append(text(`${path}.text_text`, values));
}

async function tokenize() {
  const value = $("llm-prompt").value;
  const status = $("tokenize-status");
  if (exampleMode()) return;
  if (!value.trim()) {
    status.classList.add("is-error");
    status.textContent = t("llm.empty_prompt");
    return;
  }
  status.classList.remove("is-error");
  // The session stays `idle` while it cuts: the first load of the witness is said here.
  status.textContent =
    text(store.witness?.state === "ready" ? "tokenization.loading_witness_text" : "tokenization.running_text") || "…";
  store.pending.tokenize = "…"; // asked: its event may come before the POST's own answer
  renderBusy();
  const answer = await post("/api/intentions/llm_tokenize", { text: value, engine: "witness" });
  if (!answer.ok) {
    store.auto = null; // refused: no read follows
    status.classList.add("is-error");
    status.textContent = refusalText(answer);
    store.pending.tokenize = null;
    renderBusy();
    refreshWitness(); // refused because it left: no event says so
    return;
  }
  const id = answer.body.request_id;
  store.pending.tokenize = store.answered.has(id) ? null : id;
  renderBusy();
}

// ---------- the sampling settings (lot 6: in the OUTPUT's Draw) ----------

const SAMPLING_KEY = "harness_lab.llm.sampling";
const SAMPLING_ORDER = ["temperature", "top_k", "top_p", "min_p"];
const SAMPLING_STEP = { temperature: 0.05, top_k: 1, top_p: 0.05, min_p: 0.01 };
// Read at each use: the language is known once `textsReady` resolved.
const decimals = () => numberFormat({ maximumFractionDigits: 2 });

// The settings' display, remembered like the other choices of the screen: « essential » (the
// temperature alone, default) or « full » (the four settings).
const VIEW_KEY = "harness_lab.llm.view";

function loadView() {
  try {
    return localStorage.getItem(VIEW_KEY) === "full" ? "full" : "essential";
  } catch {
    return "essential";
  }
}

// `persist: false` (the primer's forced « Essentiel ») keeps the view in memory only: the
// stored choice of the user is not overwritten. A click on the buttons always persists.
function setView(view, { persist = true } = {}) {
  const same = (store.view || loadView()) === view;
  if (persist) {
    try {
      if (localStorage.getItem(VIEW_KEY) !== view) localStorage.setItem(VIEW_KEY, view);
    } catch {
      // no storage: the choice lives with the page
    }
  }
  if (same) return;
  store.view = view;
  renderView();
  // The settings in effect change (the hidden ones fall back to their default, or come back):
  // the token drawn goes and the bars are asked again, as after a slider's move.
  if (store.values) {
    clearDrawn();
    scheduleDistribution();
  }
}

// The settings in effect: in essential mode, the temperature alone; the others take their
// neutral value (no cut: the harness's own top-k 20 and top-p 0.8 would still drop candidates),
// so that a hidden setting never acts unseen. The values chosen in « Complet » stay in
// `store.values` and come back with it.
const SAMPLING_NEUTRAL = { top_k: 0, top_p: 1, min_p: 0 };

function activeValues() {
  if (!store.values) return store.values;
  if ((store.view || loadView()) === "full") return store.values;
  return { ...store.values, ...SAMPLING_NEUTRAL };
}

// The two toggle buttons and the rows they show: in essential mode the other settings are
// hidden and set aside (`activeValues`), not forgotten. S6: stage 4's two lanes follow.
function renderView() {
  const view = store.view || loadView();
  for (const id of ["essential", "full"]) {
    $(`sampling-view-${id}`).setAttribute("aria-pressed", String(id === view));
  }
  $("sampling-view").setAttribute("aria-label", text("sampling.view_label_text"));
  const note = $("sampling-view-note");
  note.textContent = view === "essential" ? text("sampling.view_essential_note_text") : "";
  note.hidden = view !== "essential"; // an empty note would still take its margin
  for (const row of document.querySelectorAll(".sampling-controls .sampling-row")) {
    row.hidden = view === "essential" && row.dataset.setting !== "temperature";
  }
  for (const node of document.querySelectorAll(".compare-essential")) node.hidden = view !== "essential";
  renderSameSettings();
}

function loadSampling() {
  try {
    const saved = JSON.parse(localStorage.getItem(SAMPLING_KEY) || "null");
    return saved && typeof saved === "object" ? saved : null;
  } catch {
    return null;
  }
}

function saveSampling() {
  try {
    localStorage.setItem(SAMPLING_KEY, JSON.stringify(store.values));
  } catch {
    // no storage: the settings live with the page
  }
}

// Within the session's bounds, else the harness's value.
function clampSetting(name, value) {
  const [low, high] = store.sampling.bounds[name];
  const number = Number(value);
  if (!Number.isFinite(number)) return store.sampling.defaults[name];
  const clamped = Math.min(high, Math.max(low, number));
  return name === "top_k" ? Math.round(clamped) : clamped;
}

// One setting's card: its label, number field and slider kept in step with `values[name]`,
// `changed()` called at each move (`prefix`: the fields' ids, `sampling` for the OUTPUT,
// `lane-a` and `compare` for stage 4's settings A and B; no setting is ever greyed: the
// witness takes the four of them, whatever the active model does). Lot 6: `compact`, the OUTPUT's row on one line
// (name, slider, value), the name a button whose explanation shows on hover (`title`) and on
// a click, Enter or Space (diagram.js's `explain`, Escape closes it).
function samplingRow(name, values, prefix, changed, compact) {
  const sampling = store.sampling;
  const row = el("div", "sampling-row");
  row.dataset.setting = name;
  const head = el("div", "sampling-row-head");
  const labelText = text(`sampling.settings.${name}.label_text`) || name;
  const label = el("label", "", labelText);
  const number = el("input");
  number.type = "number";
  number.id = `${prefix}-${name}`;
  label.htmlFor = number.id;
  const range = el("input");
  range.type = "range";
  range.setAttribute("aria-label", t("llm.slider", { label: labelText }));
  const [low, high] = sampling.bounds[name];
  for (const input of [number, range]) {
    input.min = String(low);
    input.max = String(high);
    input.step = String(SAMPLING_STEP[name]);
    input.value = String(values[name]);
  }
  const sync = (source, other) => {
    source.addEventListener("input", () => {
      if (source === number && source.value === "") return;
      values[name] = clampSetting(name, source.value);
      other.value = String(values[name]);
      changed();
    });
    source.addEventListener("change", () => {
      // An emptied field takes back the value it had, not 0.
      if (source.value.trim() !== "") values[name] = clampSetting(name, source.value);
      source.value = other.value = String(values[name]);
      changed();
    });
  };
  sync(number, range);
  sync(range, number);
  if (compact) {
    row.classList.add("is-compact");
    const help = text(`sampling.settings.${name}.help_text`);
    const button = el("button", "sampling-row-name");
    button.type = "button";
    button.title = help;
    const mark = el("span", "sampling-row-mark", "?");
    mark.setAttribute("aria-hidden", "true");
    button.append(labelText, " ", mark);
    number.setAttribute("aria-label", labelText);
    row.append(button);
    const popover = explain(button, help);
    if (popover) {
      popover.id = `${prefix}-${name}-help`;
      button.setAttribute("aria-describedby", popover.id);
      row.append(popover);
    }
    row.append(range, number);
  } else {
    head.append(label, number);
    row.append(head, range);
  }
  return row;
}

function renderSampling() {
  const box = $("sampling-controls");
  const sampling = store.sampling;
  if (!sampling) return;
  if (!store.values) {
    const start = startValues("a");
    const saved = loadSampling();
    store.values = {};
    for (const name of SAMPLING_ORDER) store.values[name] = clampSetting(name, saved?.[name] ?? start[name]);
  }
  box.replaceChildren();
  $("compare-a-settings").replaceChildren();
  for (const name of SAMPLING_ORDER) {
    box.append(samplingRow(name, store.values, "sampling", () => settingMoved(name), true));
    $("compare-a-settings").append(samplingRow(name, store.values, "lane-a", () => settingMoved(name), false));
  }
  const [a, b] = LANES.map((lane) => decimals().format(startValues(lane).temperature));
  // U9: what « Réinitialiser les réglages » gives back.
  $("sampling-defaults").textContent = text("sampling.start_text", { a, b });
  renderCompareSettings();
  renderView();
}

// A setting of stage 3 or of settings A moved: the same values, shown in both places.
function settingMoved(name) {
  saveSampling();
  const value = String(store.values[name]);
  const inputs = document.querySelectorAll(
    `#sampling-controls [data-setting="${name}"] input, #compare-a-settings [data-setting="${name}"] input`
  );
  for (const input of inputs) if (input !== document.activeElement) input.value = value;
  // Story 5 (2026-09-30): each move asks the session for the distribution again.
  scheduleDistribution();
  clearDrawn(); // lot 6: drawn with the previous settings
  renderSameSettings();
}

// The settings a lane starts with, and « Réinitialiser les réglages » gives back: the harness's,
// the temperature apart (S6: the workshop starts cool, settings A are the OUTPUT's).
const startValues = (lane) => ({ ...store.sampling.defaults, temperature: START_TEMPERATURE[lane] });

// The settings of both lanes changed at once: kept, shown again, the bars asked again.
function showSettings(a, b) {
  clearDrawn(); // correction F: every setting moved, the token drawn goes (a draw in flight too)
  store.values = a;
  store.valuesB = b;
  saveSampling();
  saveSamplingB();
  renderSampling();
  scheduleDistribution();
}

function resetSampling() {
  if (!store.sampling) return;
  showSettings(startValues("a"), startValues("b"));
}

// What « Envoyer ce prompt » sends: the settings the model takes; the others keep the harness's value.
// F4: by default the settings in effect (`activeValues`, the temperature alone in essential mode).
function samplingToSend(values = activeValues()) {
  const sent = {};
  for (const name of SAMPLING_ORDER) {
    sent[name] = store.sampling.supported[name]
      ? store.sampling.defaults[name]
      : clampSetting(name, values[name]);
  }
  return sent;
}

// « T 0,2 · top-k 5 · top-p 0,9 · min-p 0,05 » from a `sampling` trace; `—` for what is not sent.
function samplingFr(trace) {
  const part = (label, value) => `${label} ${value === null || value === undefined ? "—" : decimals().format(value)}`;
  const line = [
    part("T", trace.temperature),
    part("top-k", trace.top_k),
    part("top-p", trace.top_p),
    part("min-p", trace.min_p),
  ].join(" · ");
  return trace.note_text ? `${line} (${trace.note_text})` : line;
}

// ---------- story 5 (2026-09-30): the live distribution, lot 6: the OUTPUT's Logits and Draw ----------
//
// The session keeps, for the last generation with the candidates (or the OUTPUT's last step),
// the most probable tokens of each token; at each move of a slider the page asks it
// (`POST /api/llm_lab/distribution`) which ones stay in the draw and their chance, for the
// settings shown (AD-1: the session computes, the page draws bars from the values received).
// Lot 6: the Logits draw their probabilities, the Draw their chances (the probability kept
// as a ghost bar), six words at most.

const DIST_ROWS = 6; // the bars shown; the others read are counted under them
const DIST_DEBOUNCE_MS = 80;

// No real candidates to show: why the witness cannot calculate, the session's answer
// (`detail`), or what to do. Correction C (2026-10-05): the OUTPUT is never empty, it then
// shows the recorded example, drawn again for the settings shown (`fetchExample`), the reason
// said under it.
function renderDistributionIdle(detail) {
  store.dist.ticket += 1; // an answer still in flight is stale: it draws nothing
  const why = exampleMode() ? "" : detail || text("distribution.empty_text");
  store.dist.why = why || ""; // S5: the witness's reason is said once, beside its download
  if (store.dist.example) {
    // The example already drawn stays while the session draws it again (no blink).
    setNote(exampleNote());
  } else {
    showNothing();
  }
  fetchExample();
}

// Nothing at all to show: the example could not be read either (the screen's texts).
function showNothing() {
  store.dist.example = false;
  $("distribution-body").hidden = true;
  $("logits-body").hidden = true;
  $("distribution-empty").textContent = store.dist.why;
  setNote("");
  $("logits-caption").textContent = text("stages.output.logits_start_text");
  $("distribution-token").textContent = "";
  stageTag("output-tag", true, "stages.output.tag_text", "stages.output.example.tag_text");
  renderStep();
}

// The example's note, a live region: written only when its text changes (a slider's move
// redraws the bars, never re-announces the same note).
function setNote(value) {
  const note = $("distribution-note");
  if (note.textContent !== value) note.textContent = value;
}

// The example's note, then why the real candidates are not shown (or what to do).
function exampleNote() {
  return [text("stages.output.example.note_text"), store.dist.why].filter(Boolean).join(" ");
}

// The settings the OUTPUT sends, bounded: the witness and the example take the four of them
// (`samplingToSend` is the active model's, which may not).
function outputSampling(values = activeValues()) {
  const sent = {};
  for (const name of SAMPLING_ORDER) sent[name] = clampSetting(name, values?.[name] ?? store.sampling.defaults[name]);
  return sent;
}

async function fetchExample() {
  if (!store.sampling || !store.content) {
    showNothing();
    return;
  }
  store.dist.ticket += 1;
  const ticket = store.dist.ticket;
  const answer = await post("/api/llm_lab/example_distribution", { sampling: outputSampling() });
  if (ticket !== store.dist.ticket) return; // a later request was sent: its answer wins
  if (!answer.ok) {
    store.dist.why = [store.dist.why, refusalText(answer)].filter(Boolean).join(" ");
    showNothing();
    return;
  }
  renderDistribution(answer.body);
}

function scheduleDistribution(delay = DIST_DEBOUNCE_MS) {
  if (store.dist.timer) clearTimeout(store.dist.timer);
  store.dist.timer = setTimeout(fetchDistribution, delay);
}

async function fetchDistribution() {
  store.dist.timer = null;
  // Asked only when the session keeps something: a 404 would be an error in the console.
  if (exampleMode() || !store.dist.tokens || !store.sampling || !store.values) {
    renderDistributionIdle();
    return;
  }
  if (store.dist.lost || store.pending.compare !== null) {
    // A generation of stage 4 replaced the session's memory (U9: or is about to, its first event
    // not here yet): the witness reads again.
    store.dist.wanted = Boolean(witnessBusy()) || anyPending();
    if (store.dist.wanted) return;
    const reason = stepReason(); // nothing can be read again (the limit of added tokens)
    if (reason) renderDistributionIdle(reason);
    else peek();
    return;
  }
  store.dist.ticket += 1;
  const ticket = store.dist.ticket;
  const answer = await post("/api/llm_lab/distribution", { index: 0, sampling: outputSampling() });
  if (ticket !== store.dist.ticket) return; // a later request was sent: its answer wins
  if (!answer.ok) {
    renderDistributionIdle(refusalText(answer));
    return;
  }
  renderDistribution(answer.body);
}

// A bar of one value in [0, 1] and its value in %, as the candidates' popover draws them.
function distributionBar(kind, value, label, name) {
  const cell = el("span", `dist-cell ${kind}`);
  if (name) cell.append(el("span", "llm-sr-only", `${name} `));
  const bar = el("span", "dist-bar");
  bar.setAttribute("aria-hidden", "true");
  const fill = el("span");
  fill.style.width = `${Math.max(0, Math.min(1, value)) * 100}%`;
  bar.append(fill);
  cell.append(bar, el("span", "dist-value", label));
  return cell;
}

// The Logits' caption: what the model had read before the token (its last three tokens).
function logitsCaption() {
  const tokens = inputTokens();
  let tail = tokens.length
    ? tokens
        .slice(-3)
        .map((token) => token.text)
        .join("")
    : (store.step.prompt || "").slice(-24);
  tail = tail.replace(/\s+/g, " ").trim();
  return tail ? text("stages.output.logits_text", { fin: tail }) : text("stages.output.logits_start_text");
}

// The example's Logits: the 6 words after the example's text (the INPUT's example, whole:
// its last tokens alone may start on a comma).
function exampleCaption() {
  const tail = exampleTokens()
    .map((token) => token.text)
    .join("")
    .replace(/\s+/g, " ")
    .trim();
  return tail ? text("stages.output.logits_text", { fin: tail }) : text("stages.output.logits_start_text");
}

function distText(value, className = "dist-text") {
  return el("span", className, visibleBlanks(value));
}

function renderDistribution(body) {
  const rows = body.candidates || [];
  const example = Boolean(body.example);
  if (!rows.length) {
    if (example) showNothing();
    else renderDistributionIdle();
    return;
  }
  store.dist.example = example;
  stageTag("output-tag", example, "stages.output.tag_text", "stages.output.example.tag_text");
  $("distribution-empty").textContent = "";
  setNote(example ? exampleNote() : "");
  $("distribution-body").hidden = false;
  $("logits-body").hidden = false;
  $("logits-caption").textContent = example ? exampleCaption() : logitsCaption();
  // Correction D (2026-10-05): a step's token is named and marked only while its chip shows
  // (none after a read of the candidates, none once a setting moved), as the mockup.
  const named = Boolean(store.step.drawn);
  // Correction F (2026-10-05): the example's token drawn by « Tirer » is marked in both
  // charts by its position (the session's `index`), never named (no engine drew it).
  const chosenIndex = example && store.step.drawn?.example ? store.step.drawn.index : null;
  const chosen = example ? null : named ? body.token_text : null;
  const isChosen = (c, i) => (example ? i === chosenIndex : chosen !== null && c.text === chosen);
  $("distribution-token").textContent =
    chosen === null ? "" : text("stages.output.step_token_text", { texte: quote(visibleBlanks(chosen)) });
  const shown = rows.slice(0, DIST_ROWS);
  const probability = text("distribution.probability_text");
  const chance = text("distribution.chance_text");
  // The Logits: the model's probability of each word, then the rest of the vocabulary.
  const logits = $("logits-bars");
  logits.replaceChildren();
  shown.forEach((c, i) => {
    const row = el("li", "dist-row");
    if (isChosen(c, i)) row.classList.add("is-chosen");
    row.append(distText(c.text), distributionBar("is-model", c.p, percent().format(c.p), probability));
    logits.append(row);
  });
  const rest = el("li", "dist-row is-tail");
  rest.append(el("span", "dist-text", text("distribution.tail_text")));
  rest.append(distributionBar("is-model", body.tail, percent().format(body.tail), probability));
  rest.title = text("distribution.tail_help_text", {
    reste: percent().format(body.tail),
    lus: decimals().format(rows.length),
  });
  logits.append(rest);
  // The Draw: the same words in the same order, their chance of being drawn.
  const list = $("distribution-bars");
  list.replaceChildren();
  shown.forEach((c, i) => {
    const row = el("li", "dist-row");
    if (!c.kept) row.classList.add("is-dropped");
    if (isChosen(c, i)) row.classList.add("is-chosen");
    const why = body.dropped_by?.[i];
    const dropped = why ? text("stages.output.dropped_text", { reglage: why }) : text("distribution.dropped_text");
    row.append(distText(c.text));
    // A token drawn never reads « 0 % » (candidateShare, as the candidates window).
    const share = (value) => candidateShare({ chosen: isChosen(c, i) }, value);
    row.append(distributionBar("is-model", c.p, share(c.p), probability));
    row.append(distributionBar("is-chance", c.p_sampled, c.kept ? share(c.p_sampled) : dropped, chance));
    list.append(row);
  });
  // The rest of the vocabulary: its mass at temperature 1, never drawn here (approximate).
  const tail = el("li", "dist-row is-tail");
  tail.append(el("span", "dist-text", text("distribution.tail_text")));
  tail.append(distributionBar("is-model", body.tail, percent().format(body.tail), probability));
  tail.append(el("span", "dist-cell is-chance"));
  list.append(tail);
  const more = rows.length > DIST_ROWS ? text("distribution.more_text", { reste: decimals().format(rows.length - DIST_ROWS), count: rows.length - DIST_ROWS }) : "";
  $("distribution-kept").textContent = [
    text("stages.output.kept_text", {
      gardes: decimals().format(body.kept_count),
      lus: decimals().format(rows.length),
      reste: percent().format(body.tail),
      count: body.kept_count,
    }),
    more,
  ]
    .filter(Boolean)
    .join(" ");
  renderStep();
}

// ---------- lot 6 (2026-10-04): stage 3, OUTPUT: the token the engine draws ----------
//
// « Tirer le token suivant » asks the engine for one token (`POST /api/intentions/llm_step`):
// it reads the INPUT's text and the tokens already added, draws one with the OUTPUT's
// settings and reads its candidates. The page draws nothing: the token and its candidates
// come with `llm_token` (`llm{n}.step`). « Ajouter à la suite » keeps it in the INPUT,
// « Retirer le dernier » takes the last one back; a changed text erases them.

const OUTPUT_STEPS = ["logits", "draw", "token"];
const OUTPUT_PARTS = { logits: "part-logits", draw: "part-draw", token: "part-token" };
const STEP_LIMIT = 64; // as the session's `llm_lab.STEP_LIMIT`
const HISTORY = 8; // the last draws said

function showOutputStep(index) {
  const step = OUTPUT_STEPS[Math.max(0, index)];
  light($("stage-output"), $(OUTPUT_PARTS[step]));
  caption($("output-caption"), `stages.output.steps.${step}`);
}

// Correction F (2026-10-05): no token can be drawn (S5: the witness absent, downloading or
// refused): « Tirer » draws among the example's kept candidates (`/api/llm_lab/example_draw`).
function exampleMode() {
  return Boolean(store.witness) && !witnessReady();
}

// Why « Tirer » cannot be pressed now, else `null` (none in the example: it needs no model).
function stepReason() {
  if (exampleMode()) return null;
  const busy = witnessBusy();
  if (busy) return busy;
  if (store.step.added.length >= STEP_LIMIT) return text("stages.output.limit_text");
  // The INPUT, the TRANSFORMATION and the Logits show the last text cut: the same one only.
  if (!currentCut()) {
    return text("stages.output.tokenize_first_text");
  }
  return null;
}

// A setting moved: the token drawn was drawn with the previous ones (the mockup's rule).
function clearDrawn() {
  store.step.ticket += 1; // correction F: a draw in the example in flight is stale
  if (!store.step.drawn) return;
  store.step.drawn = null;
  store.step.measure = null; // U9: the table was this token's
  unmarkStepToken();
  renderStep();
}

// Correction D (2026-10-05): a step's token chip gone, its name and its marked rows go with
// it at once (the bars asked again draw them so too, `renderDistribution`). Correction F
// (2026-10-05): the example's marked row goes too.
function unmarkStepToken() {
  $("distribution-token").textContent = "";
  for (const row of document.querySelectorAll("#logits-bars .is-chosen, #distribution-bars .is-chosen")) {
    row.classList.remove("is-chosen");
  }
}

// U9: beside « Tirer », the text it extends: the INPUT's (the example's in the example), then
// the tokens added and the one drawn, the last one framed and said « dernier ». Blanks are
// drawn (␣, ↵) and a long text scrolls inside its box, which follows its end.
function renderSoFar() {
  const step = store.step;
  const example = exampleMode();
  const prompt = $("llm-prompt").value;
  const start = example
    ? exampleTokens()
        .map((token) => token.text)
        .join("")
    : prompt;
  const tokens = example ? [] : [...step.added];
  const drawnHere = step.drawn && (example ? step.drawn.example : !step.drawn.example && step.prompt === prompt);
  if (drawnHere) tokens.push(step.drawn);
  const box = $("llm-step-sofar");
  box.hidden = !start;
  const key = JSON.stringify([start, tokens.map((token) => token.text)]);
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  const shown = (value) => value.replace(/[ \n\r\t]/g, (c) => BLANKS[c] + (c === "\n" ? "\n" : "\u200b"));
  const nodes = [el("span", "llm-sofar-start", shown(start))];
  tokens.forEach((token, index) => {
    const last = index === tokens.length - 1;
    if (!last) {
      // V15: a block per line of the token, its line breaks between the blocks, so that none is
      // cut and the text after a « ↵ » still starts a line.
      shown(token.text)
        .split("\n")
        .forEach((part, at) => {
          if (at) nodes.push("\n");
          if (part) nodes.push(el("span", "llm-sofar-token", part));
        });
      return;
    }
    const chip = el("span", "llm-sofar-token is-last", shown(token.text));
    const tail = el("span", "llm-sofar-last"); // V11: the frame and « dernier » on one line
    tail.append(chip, el("span", "llm-sofar-mark", text("stages.output.sofar_last_text")));
    nodes.push(tail);
  });
  const body = $("llm-step-text");
  body.replaceChildren(...nodes);
  body.scrollTop = body.scrollHeight;
}

// U9: the drawn token's cost and footprint; none in the example, which calls no model.
function renderStepFootprint() {
  const node = $("step-footprint");
  const measure = exampleMode() ? null : store.step.measure;
  if (node.shownMeasure === measure) return;
  node.shownMeasure = measure;
  footprintBlock(node, [{}], measure ? [measure] : []);
}

function renderStep() {
  renderSoFar();
  renderStepFootprint();
  renderTransfoNote(); // S11: the TRANSFORMATION's button waits for the same requests
  const step = store.step;
  const example = exampleMode();
  const reason = stepReason();
  const pending = anyPending();
  const draw = $("llm-step-button");
  // Correction F (2026-10-05): in the example, greyed only while its own draw is in flight.
  // D1: the reason is written beside « Tirer » (busy, no model, limit, tokenize first).
  setUnavailable(draw, !example && reason ? reason : null);
  if (!(example ? step.drawing : Boolean(reason) || pending)) markBlocked(draw, false);
  else if (!draw.d1Why) markBlocked(draw, true);
  const drawn = $("llm-step-drawn");
  drawn.replaceChildren();
  if (step.drawn?.example) {
    // Drawn in the example by the session: its chip says so, in words, not by colour alone.
    const chip = el("span", "llm-output-chip is-example", visibleBlanks(step.drawn.text));
    chip.setAttribute("aria-label", text("stages.output.example.chip_label_text", { texte: quote(step.drawn.text) }));
    const mention = el("span", "llm-stage-tag is-example llm-output-chip-mention", text("stages.output.example.drawn_text"));
    mention.setAttribute("aria-hidden", "true"); // said by the chip's name
    drawn.append(chip, mention);
  } else if (step.drawn) {
    const chip = el("span", "llm-output-chip", visibleBlanks(step.drawn.text));
    chip.setAttribute("aria-label", t("llm.token_label", { text: quote(step.drawn.text), id: String(step.drawn.id) }));
    drawn.append(chip);
  } else {
    drawn.append(el("span", "llm-output-history", text("stages.output.none_text")));
  }
  // The example has nothing to follow: neither « Ajouter à la suite » nor « Retirer le dernier ».
  $("llm-step-append").hidden = example;
  $("llm-step-undo").hidden = example;
  $("llm-step-append").disabled = !step.drawn || step.drawn.id === null || pending || step.added.length >= STEP_LIMIT;
  $("llm-step-undo").disabled = !step.added.length || pending;
  // « sans gabarit »: said only where the witness can draw.
  $("llm-step-raw").hidden = example;
  $("llm-step-history").textContent = step.history.length
    ? text("stages.output.history_text", { tirages: step.history.map(visibleBlanks).join(" · ") })
    : "";
  const status = $("llm-step-status");
  status.classList.toggle("is-error", step.error);
  // The reason « Tirer » is greyed (busy, a text to cut first, the limit), unless a status
  // says more.
  status.textContent = step.status || (pending ? "" : reason || "");
  // Correction F: in the example, the note under the Draw says what « Tirer » draws from.
  if (example) draw.setAttribute("aria-describedby", "distribution-note");
  else draw.removeAttribute("aria-describedby");
}

function setStepStatus(message, error = false) {
  store.step.status = message || "";
  store.step.error = Boolean(message) && error;
  renderStep();
}

// Correction F (2026-10-05): no model can draw: the session draws one of the example's kept
// candidates, by the chances the Draw shows (AD-1: the page sends the settings shown and draws
// the answer). No event, no journal line.
async function drawExample() {
  store.step.ticket += 1;
  const ticket = store.step.ticket;
  store.step.drawing = true;
  store.step.measure = null;
  setStepStatus("");
  const answer = await post("/api/llm_lab/example_draw", { sampling: outputSampling() });
  store.step.drawing = false;
  // A setting moved meanwhile, or the witness arrived: drawn with what no longer shows.
  if (ticket !== store.step.ticket || !exampleMode()) {
    renderStep();
    return;
  }
  if (!answer.ok) {
    // The error alone: the previous chip and its marked rows go with it.
    store.step.drawn = null;
    unmarkStepToken();
    setStepStatus(refusalText(answer), true);
    return;
  }
  const drawnText = answer.body.token_text;
  store.step.drawn = { id: null, index: answer.body.index, text: drawnText, example: true };
  store.step.history = [drawnText, ...store.step.history].slice(0, HISTORY);
  store.step.status = "";
  store.step.error = false;
  store.steppers.output?.show(OUTPUT_STEPS.length - 1);
  renderStep();
  fetchExample(); // its row marked in both charts
}

async function drawStep() {
  if (exampleMode()) {
    await drawExample();
    return;
  }
  const prompt = $("llm-prompt").value;
  if (!prompt.trim()) {
    store.auto = null; // no read follows: the next « Tirer » draws
    setStepStatus(t("llm.empty_prompt"), true);
    return;
  }
  // Correction E (2026-10-05): the first load's own step asks the next token's candidates
  // only; the session reads them and draws nothing. « Tirer » draws.
  const candidatesOnly = store.auto === "step";
  store.pending.step = "…";
  store.step.measure = null;
  setStepStatus(text(candidatesOnly ? "stages.output.reading_text" : "stages.output.running_text"));
  renderBusy();
  const answer = await post("/api/intentions/llm_step", {
    prompt,
    continuation: store.step.added.map((token) => token.id),
    sampling: outputSampling(),
    candidates_only: candidatesOnly,
    engine: "witness",
  });
  if (!answer.ok) {
    store.pending.step = null;
    store.auto = null;
    setStepStatus(refusalText(answer), true);
    renderBusy();
    refreshWitness(); // refused because it left: no event says so
    return;
  }
  const id = answer.body.request_id;
  store.step.forText = prompt;
  store.step.prompt = prompt;
  store.pending.step = store.answered.has(id) ? null : id;
  renderBusy();
}

// The OUTPUT's distribution no longer matches the INPUT (a token added or taken back, the
// text changed): the example again until the next read (the session's memory is left as is).
function forgetStepDistribution() {
  if (!store.dist.tokens) return;
  store.dist.tokens = 0;
  renderDistributionIdle();
}

function inputChanged() {
  renderInput();
  forgetStepDistribution();
  renderStep();
}

function appendStep() {
  const drawn = store.step.drawn;
  if (!drawn || drawn.id === null || store.step.added.length >= STEP_LIMIT) return;
  if (store.step.prompt !== $("llm-prompt").value) return; // drawn for another text
  store.step.added.push({ id: drawn.id, text: drawn.text });
  store.step.forText = $("llm-prompt").value;
  store.step.drawn = null;
  store.step.history = [];
  store.step.status = "";
  inputChanged();
  store.steppers.input?.follow(); // the ids shown: « le modèle ne voit que ça »
  store.steppers.output?.show(0);
  $("stage-input").scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
}

function undoStep() {
  if (!store.step.added.length) return;
  store.step.added.pop();
  store.step.drawn = null;
  store.step.measure = null;
  store.step.history = [];
  store.step.status = "";
  inputChanged();
}

// A text changed in the INPUT: what was added and drawn belonged to the old one.
function clearSteps() {
  const { added, drawn, history, measure } = store.step;
  if (!added.length && !drawn && !history.length && !measure) return;
  store.step.added = [];
  store.step.drawn = null;
  store.step.measure = null;
  store.step.history = [];
  store.step.status = "";
  store.step.forText = null;
  inputChanged();
}

// The events of a step (`llm{n}.step`): its token and candidates in the OUTPUT only, as the
// comparison's B fills its column only.
function stepEvent(kind, p) {
  if (!isOwn("step", p.request_id)) {
    // Another tab's step replaced the session's memory: read again when a setting moves.
    if (kind === "llm_generation_started") store.dist.lost = true;
    return;
  }
  if (kind === "llm_generation_started") {
    store.step.drawn = null;
    unmarkStepToken();
    store.step.prompt = p.prompt;
  } else if (kind === "llm_token") {
    // Drawn for a text edited since: never shown, never added to the new one.
    if (store.step.prompt !== $("llm-prompt").value) return;
    store.step.drawn = { id: p.token_id, text: p.text };
    store.step.history = [p.text, ...store.step.history].slice(0, HISTORY);
    store.step.status = "";
    if (p.candidates?.length) keptForStep();
    store.steppers.output?.show(OUTPUT_STEPS.length - 1);
    renderStep();
  } else if (kind === "llm_generation_ended") {
    if (store.auto === "step") store.auto = null;
    // Correction E (2026-10-05): the first load's read (`candidates_only`): no token drawn,
    // no `llm_token`; the session keeps the next token's candidates as the token 0, shown as
    // real bars, the OUTPUT left on its first step (Logits), nothing shown drawn.
    const read = p.candidates_only && p.status === "completed" && store.step.prompt === $("llm-prompt").value;
    if (read) {
      keptForStep();
    } else if (p.candidates_only || !store.step.drawn || !store.dist.tokens) {
      // Correction C (2026-10-05): no token shown (the end token, an error, « Arrêter », a
      // text edited since): nothing kept for it, the OUTPUT goes back to the example.
      store.dist.tokens = 0;
      renderDistributionIdle();
    }
    store.answered.add(p.request_id);
    store.pending.step = null;
    // U9: a token drawn (or the end token) has its table, a stopped or failed draw none.
    const drawnForText = !p.candidates_only && store.step.prompt === $("llm-prompt").value;
    store.step.measure = drawnForText && MEASURED_STATUSES.includes(p.status) ? p : null;
    if (p.status === "error") setStepStatus([text("generation.status.error"), p.message_text].filter(Boolean).join(" "), true);
    else if (p.status === "cancelled" && !store.step.drawn) setStepStatus(text("generation.status.cancelled"));
    else if (p.candidates_only) setStepStatus(""); // nothing drawn: no « token de fin » either
    else if (!store.step.drawn) setStepStatus(p.message_text || text("stages.output.end_text"));
    else setStepStatus("");
    renderBusy();
    refreshWitness(); // loaded by this calculation, or why it could not be
  }
}

// The session keeps the next token's candidates of the step (or of the read): drawn.
function keptForStep() {
  Object.assign(store.dist, { tokens: 1, prompt: store.step.prompt, lost: false, wanted: false });
  scheduleDistribution(0);
}

// ---------- story 5 (2026-09-30), S6: stage 4, the same text under two settings ----------
//
// « Générer » asks the witness to continue the INPUT's text twice (`llm_compare`, `engine:
// "witness"`): A with the OUTPUT's settings, then B. Each lane shows its text, one focusable
// span per token, its candidates in the popover. The page follows the run whose id its own
// POST answered: another tab's events, and late ones, never fill a column.

const START_TEMPERATURE = { a: 0.2, b: 1.5 }; // `startValues`
const SAMPLING_B_KEY = "harness_lab.llm.sampling_b_witness";
const LANES = ["a", "b"];
const MEASURED_STATUSES = ["completed", "limit"]; // U9: the generations the table speaks of

function saveSamplingB() {
  try {
    localStorage.setItem(SAMPLING_B_KEY, JSON.stringify(store.valuesB));
  } catch {
    // no storage: the settings live with the page
  }
}

function renderCompareSettings() {
  const sampling = store.sampling;
  if (!sampling) return;
  if (!store.valuesB) {
    let saved = null;
    try {
      saved = JSON.parse(localStorage.getItem(SAMPLING_B_KEY) || "null");
    } catch {
      saved = null;
    }
    const first = startValues("b");
    store.valuesB = {};
    for (const name of SAMPLING_ORDER) {
      store.valuesB[name] = clampSetting(name, saved?.[name] ?? first[name]);
    }
  }
  const box = $("compare-b-settings");
  box.replaceChildren();
  const changed = () => {
    saveSamplingB();
    renderSameSettings();
  };
  for (const name of SAMPLING_ORDER) box.append(samplingRow(name, store.valuesB, "compare", changed, false));
}

// `llm{n}.a` → "a", `llm{n}.b` → "b", anything else → null.
function compareLane(requestId) {
  const match = /\.(a|b)$/.exec(requestId || "");
  return match ? match[1] : null;
}

// What each lane sends: in essential mode B's other settings are set aside too.
function laneSampling(lane) {
  if (lane === "a") return outputSampling();
  const essential = (store.view || loadView()) !== "full";
  return outputSampling(essential ? { ...store.valuesB, ...SAMPLING_NEUTRAL } : store.valuesB);
}

function renderSameSettings() {
  if (!store.values || !store.valuesB) return;
  const [a, b] = LANES.map(laneSampling);
  // The recorded texts do not follow the sliders: nothing to say of them there.
  $("compare-same").hidden = exampleMode() || SAMPLING_ORDER.some((name) => a[name] !== b[name]);
}

function renderCompareActions() {
  const example = exampleMode();
  const busy = witnessBusy();
  const pending = anyPending();
  for (const id of ["compare-button", "twice-zero-button"]) {
    const button = $(id);
    if (example) markBlocked(button, true, "compare-note", true);
    else markBlocked(button, Boolean(busy) || pending, "llm-busy", Boolean(busy));
  }
}

// What the lanes hold: the recorded example (witness unable), else the run of the very text in
// the field, else nothing. Redrawn when that changes only: a popover open stays open.
function renderCompare(force = false) {
  const prompt = $("llm-prompt").value;
  const example = exampleMode();
  const run = store.compare;
  const own = !example && run.lanes && run.prompt === prompt;
  const shown = example ? (store.example ? "example" : "no-example") : own ? `run ${run.id}` : "none";
  stageTag("generation-tag", example, "compare.tag_text", "compare.example_tag_text");
  $("compare-head").textContent = text(example ? "compare.example_head_text" : "compare.head_text");
  const said = example ? store.example?.prompt || "" : prompt;
  $("compare-prompt").textContent = said || text("compare.no_prompt_text");
  // The sentences the page provides are French in every language (the witness's own text) and
  // declared so; a typed text has no language to declare.
  const provided = [store.example?.prompt, text("tokenization.default_text_text"), ...(store.content?.tokenization?.example_texts || [])];
  if (said && provided.includes(said)) $("compare-prompt").lang = "fr";
  else $("compare-prompt").removeAttribute("lang");
  $("compare-note").textContent = example
    ? [text("compare.example_note_text"), text("compare.missing_text")].join(" ")
    : "";
  renderCompareActions();
  renderSameSettings();
  if (!force && shown === store.compareShown) return;
  store.compareShown = shown;
  store.pinned = null;
  hideCandidates();
  for (const id of LANES) {
    if (example) drawLane(id, store.example ? exampleLane(id) : null);
    else drawLane(id, own ? run.lanes[id] : null);
  }
  renderVerdict(own ? run.verdict : "");
  renderCompareFootprint();
}

// U9: U5's « coût et empreinte » table of what was generated, one column per measure (a
// `llm_generation_ended`; the caller leaves out the ones it does not show), what it covers and,
// for a footprint not measured, why. Nothing without a measure. `extra` (U10): the screen's own
// rows, above.
function footprintBlock(node, columns, measures, extra = []) {
  node.hidden = !measures.length;
  node.replaceChildren();
  if (!measures.length) return;
  const why = measures.filter((m) => !measured(m)).map((m) => m.impact_note_text).filter(Boolean);
  node.append(
    footprintTable({ columns, rows: [...extra, ...footprintRows(measures)] }),
    ...[...footprintNotes(measures), ...new Set(why)].map((line) => el("p", "llm-note", line))
  );
}

// The comparison's table, once both lanes are over and while their texts are the ones shown.
function renderCompareFootprint() {
  const run = store.compare;
  const done = store.compareShown === `run ${run.id}` && LANES.every((id) => run.lanes?.[id].ended);
  const lanes = done ? LANES.filter((id) => run.lanes[id].measure) : [];
  footprintBlock(
    $("compare-footprint"),
    lanes.map((id) => ({ label: text(`compare.lane_${id}_text`) })),
    lanes.map((id) => run.lanes[id].measure)
  );
}

function renderVerdict(verdict) {
  const node = $("twice-zero-verdict");
  node.hidden = !verdict;
  node.replaceChildren();
  if (verdict) node.append(el("strong", "", `${text("compare.twice_zero_verdict_label_text")} `), verdict);
}

function exampleLane(id) {
  const lane = store.example[id];
  return {
    sampling: null,
    status: laneEndText(lane.status),
    error: false,
    ended: true,
    measure: null,
    tokens: lane.tokens.map((token, index) => ({ ...token, index })),
  };
}

// Why a text stops there: the end token drawn, or the comparison's length.
function laneEndText(status) {
  if (status === "completed") return text("compare.end_text");
  return status === "limit" ? text("compare.limit_text") : text(`generation.status.${status}`);
}

function laneNodes(id) {
  const box = $(`compare-${id}`);
  return {
    sampling: box.querySelector(".compare-lane-sampling"),
    text: box.querySelector(".compare-lane-text"),
    status: box.querySelector(".compare-lane-status"),
  };
}

function drawLane(id, lane) {
  laneNodes(id).text.replaceChildren(...(lane?.tokens || []).map(laneTokenSpan));
  drawLaneState(id, lane);
}

// Everything of a lane but its tokens: written without touching them (a popover stays open).
function drawLaneState(id, lane) {
  const nodes = laneNodes(id);
  nodes.sampling.textContent = lane?.sampling ? samplingFr(lane.sampling) : "";
  nodes.status.classList.toggle("is-error", Boolean(lane?.error));
  nodes.status.textContent = lane ? lane.status : "";
  if (!lane || (lane.ended && !lane.tokens.length)) nodes.text.textContent = text("compare.empty_text");
}

// One token of a lane's text: what was decoded (a dot for a part of a character, its bytes
// named), its candidates on hover, focus, click or tap.
function laneTokenSpan(token) {
  let shown = token.text;
  if (!shown) shown = "·";
  else if (!shown.trim()) shown = visibleBlanks(shown) + shown.replace(/[^\n]/g, "");
  const node = el("span", "lane-token", shown);
  node.dataset.index = String(token.index);
  node.setAttribute("aria-label", quote(token.piece || token.text));
  if (token.candidates?.length) bindCandidates(node, token);
  return node;
}

// One envelope of the page's own run.
function laneEvent(envelope) {
  const p = envelope.payload;
  const run = store.compare;
  const id = compareLane(p.request_id || envelope.step_id);
  const lane = run.lanes[id];
  const visible = store.compareShown === `run ${run.id}`;
  if (envelope.kind === "llm_generation_started") {
    Object.assign(lane, { sampling: p.sampling, status: text("generation.running_text"), tokens: [] });
  } else if (envelope.kind === "llm_token") {
    const token = {
      index: p.index,
      text: (p.parts || []).map((part) => part.text).join(""),
      piece: p.text,
      candidates: p.candidates,
    };
    lane.tokens.push(token);
    if (visible) {
      const node = laneNodes(id).text;
      if (lane.tokens.length === 1) node.replaceChildren();
      node.append(laneTokenSpan(token));
    }
    return;
  } else if (envelope.kind === "llm_generation_ended") {
    Object.assign(lane, {
      status: [laneEndText(p.status), p.message_text].filter(Boolean).join(" "),
      error: p.status === "error",
      ended: true,
      measure: MEASURED_STATUSES.includes(p.status) ? p : null, // U9
    });
    if (id === "b") {
      run.verdict = p.twice_zero_text || "";
      store.pending.compare = null;
      $("compare-status").textContent = "";
    }
  } else {
    return;
  }
  if (visible) {
    if (envelope.kind === "llm_generation_started") drawLane(id, lane);
    else drawLaneState(id, lane);
    renderVerdict(run.verdict);
    renderCompareFootprint();
  }
  if (id === "b" && envelope.kind === "llm_generation_ended") {
    renderBusy();
    refreshWitness(); // loaded by this calculation, or why it could not be
  }
}

function compareEvent(envelope) {
  const run = store.compare;
  const id = envelope.payload.request_id || envelope.step_id;
  if (run.asking) run.held.push(envelope);
  else if (run.id && id.startsWith(`${run.id}.`)) laneEvent(envelope);
}

async function compareRun({ twice = false } = {}) {
  const status = $("compare-status");
  const prompt = $("llm-prompt").value;
  if (exampleMode() || !store.sampling) return;
  if (!prompt.trim()) {
    status.classList.add("is-error");
    status.textContent = t("llm.empty_prompt");
    return;
  }
  status.classList.remove("is-error");
  status.textContent = text(twice ? "compare.twice_zero_running_text" : "compare.running_text");
  // U9: the sliders first, then what they show is sent: both at 0, B with A's other settings
  // (the session's own rule for `twice_zero`).
  const before = [store.values, store.valuesB];
  if (twice) showSettings({ ...store.values, temperature: 0 }, { ...store.values, temperature: 0 });
  footprintBlock($("compare-footprint"), [], []);
  Object.assign(store.compare, { asking: true, held: [] });
  store.pending.compare = "…";
  renderBusy();
  const answer = await post("/api/intentions/llm_compare", {
    prompt,
    sampling_a: laneSampling("a"),
    sampling_b: laneSampling("b"),
    twice_zero: twice,
    engine: "witness",
  });
  const held = store.compare.held;
  Object.assign(store.compare, { asking: false, held: [] });
  if (!answer.ok) {
    status.classList.add("is-error");
    status.textContent = refusalText(answer);
    store.pending.compare = null;
    if (twice) showSettings(...before); // U9: nothing was generated at 0, the settings come back
    else if (store.dist.wanted) scheduleDistribution(0); // a setting moved meanwhile
    store.dist.wanted = false;
    renderCompareFootprint(); // the last run's texts are still shown, their table too
    renderBusy();
    refreshWitness(); // refused because it left: no event says so
    return;
  }
  const lane = (waiting) => ({ sampling: null, status: waiting, error: false, ended: false, measure: null, tokens: [] });
  Object.assign(store.compare, {
    id: answer.body.request_id,
    prompt,
    verdict: "",
    lanes: { a: lane(text("generation.running_text")), b: lane(text("compare.waiting_text")) },
  });
  renderCompare(true);
  held.forEach(compareEvent);
  renderBusy();
}

async function fetchGenerationExample() {
  try {
    const response = await fetch("/api/llm_lab/generation_example");
    store.example = response.ok ? await response.json() : null;
  } catch {
    store.example = null; // the lanes stay empty, the note still says why
  }
  renderCompare();
}

// ---------- story 5 (2026-09-30): the window diagram of section B ----------
//
// From `llm_generation_started` (`usable`, `reserve`, `prompt_tokens` and their figures): the
// window drawn as its two shares, the prompt filling the first, each token produced the
// second. CSS lays the widths out from the values received; the page counts nothing.

function renderWindow(p) {
  const figure = $("window-diagram");
  if (p.usable === null || p.usable === undefined) {
    figure.hidden = true;
    return;
  }
  figure.hidden = false;
  const figures = p.figures_text || {};
  const [usable, reserve] = figure.querySelectorAll(".window-part");
  const [usableLabel, reserveLabel] = [$("window-usable-label"), $("window-reserve-label")];
  for (const [part, label, grow] of [
    [usable, usableLabel, p.usable],
    [reserve, reserveLabel, p.reserve],
  ]) {
    part.style.flexGrow = String(Math.max(grow, 1));
    label.style.flexGrow = String(Math.max(grow, 1));
  }
  usable.title = text("window.free_text");
  const promptFill = figure.querySelector(".window-fill.is-prompt");
  promptFill.title = text("window.prompt_text", { tokens: figures.prompt_tokens });
  promptFill.style.width = `min(100%, calc(100% * ${p.prompt_tokens} / ${Math.max(p.usable, 1)}))`;
  figure.querySelector(".window-fill.is-output").style.width = "0";
  store.win.reserve = Math.max(p.reserve, 1);
  store.win.reserveText = text("window.reserve_text", { reserve: figures.reserve });
  usableLabel.textContent = text("window.prompt_text", { tokens: figures.prompt_tokens });
  reserveLabel.textContent = store.win.reserveText;
  $("window-caption").textContent = text("window.caption_text", {
    fenetre: figures.window,
    utilisables: figures.usable,
    reserve: figures.reserve,
  });
}

function windowToken(p) {
  const fill = document.querySelector("#window-diagram .window-fill.is-output");
  if (!fill || $("window-diagram").hidden) return;
  // A server or a cloud model sends fragments of several tokens: no share of the reserve
  // drawn from their count, only the count said.
  fill.style.width = store.gen.fragments
    ? "0"
    : `min(100%, calc(100% * ${p.index + 1} / ${store.win.reserve}))`;
  const output = store.gen.fragments ? "window.output_fragments_text" : "window.output_text";
  $("window-reserve-label").textContent = `${store.win.reserveText} · ${text(output, {
    tokens: decimals().format(p.index + 1),
    count: p.index + 1,
  })}`;
}

// ---------- section B and stage 4: the prompt's reading, the generation token by token ----------

const duration = (ms) =>
  ms < 1000 ? `${Math.round(ms)} ms` : `${decimals().format(Math.round(ms / 100) / 10)} s`;

function stopStopwatch() {
  if (store.gen.timer) clearInterval(store.gen.timer);
  store.gen.timer = null;
}

// The local stopwatch, anchored on `model_call_started.ts`, until the first token.
function startStopwatch(ts) {
  stopStopwatch();
  store.gen.callTs = Date.parse(ts);
  const tick = () => {
    if (store.gen.first) return stopStopwatch();
    const elapsed = Math.max(Date.now() - store.gen.callTs, 0);
    $("reading-first-token").textContent = text("reading.waiting_text", { duree: duration(elapsed) });
  };
  tick();
  store.gen.timer = setInterval(tick, 100);
}

const CHIP_LIMIT = 512; // as the tokenization: the page stays fluid on a projector

function renderGenerationStarted(p) {
  store.gen.id = p.request_id;
  store.gen.first = false;
  $("reading-answer").textContent = "";
  Object.assign(store.gen, { started: p, thinking: "", answer: "" }); // S8: `reflectionSays`
  $("reading-thinking").hidden = true;
  $("reading-thought").textContent = "";
  $("reading-thinking-title").textContent = text("reasoning.thinking_text");
  store.gen.cloud = !p.exact;
  store.gen.fragments = p.unit === "fragment";
  $("reading-empty").hidden = true;
  $("reading-body").hidden = false;
  $("reading-label").textContent = text(p.exact ? "reading.rendered_label_text" : "reading.body_label_text");
  $("reading-rendered").textContent = p.rendered;
  $("reading-tokens").textContent = text("reading.tokens_text", {
    tokens_phrase: text("reading.token_noun", { n: p.figures_text.prompt_tokens, count: p.prompt_tokens }),
    reserve_phrase: text("reading.token_noun", { n: p.figures_text.reserve, count: p.reserve }),
  });
  $("reading-sampling").textContent = text("reading.sampling_text", { reglages: samplingFr(p.sampling) });
  $("reading-first-token").textContent = "";
  footprintBlock($("reading-measures"), [], []);
  store.gen.outputTps = null;
  $("generation-tokens").replaceChildren();
  $("generation-count").textContent = "";
  $("generation-empty").hidden = true;
  const unitNote = $("generation-cloud");
  unitNote.hidden = !store.gen.fragments;
  unitNote.textContent = text(p.exact ? "generation.server_text" : "generation.cloud_text");
  $("generation-more").textContent = "";
  const status = $("generate-status");
  status.classList.remove("is-error");
  status.textContent = text("generation.running_text");
  renderWindow(p); // story 5 (2026-09-30): the window's diagram
}

function renderToken(p) {
  store.gen.first = true;
  // S7: the answer as text; S8: a reflection that came is folded under it.
  for (const part of p.parts || []) {
    const thought = part.channel === "reasoning";
    const channel = thought ? "thinking" : "answer";
    const piece = leadingBlanksCut(store.gen[channel], part.text);
    store.gen[channel] += part.text;
    $(thought ? "reading-thought" : "reading-answer").append(piece);
    if (thought) $("reading-thinking").hidden = !store.gen.thinking.trim();
  }
  windowToken(p);
  $("generation-count").textContent = text(store.gen.fragments ? "generation.fragments_text" : "generation.count_text", {
    tokens: decimals().format(p.index + 1),
    count: p.index + 1,
  });
  if (p.index >= CHIP_LIMIT) {
    $("generation-more").textContent = text("generation.more_text", {
      reste: decimals().format(p.index + 1 - CHIP_LIMIT),
    });
    return;
  }
  const chip = el("li", "token-chip");
  chip.dataset.parity = p.index % 2 ? "odd" : "even";
  chip.dataset.channel = p.channel;
  chip.dataset.index = String(p.index);
  if (store.gen.fragments) chip.classList.add("is-fragment");
  chip.setAttribute(
    "aria-label",
    p.token_id === null ? quote(p.text) : t("llm.token_label", { text: quote(p.text), id: String(p.token_id) })
  );
  chip.append(el("span", "token-chip-text", visibleBlanks(p.text)));
  chip.append(el("span", "token-chip-id", p.token_id === null ? "" : String(p.token_id)));
  $("generation-tokens").append(chip);
}

function renderCallEnded(p) {
  stopStopwatch();
  store.gen.first = true;
  $("reading-first-token").textContent = text("reading.first_token_text", { duree: duration(p.prompt_ms) });
  store.gen.outputTps = p.output_tps ?? null;
}

function renderGenerationEnded(p) {
  stopStopwatch();
  const status = $("generate-status");
  status.classList.toggle("is-error", p.status === "error");
  const run = { started: store.gen.started, ended: p, thinking: store.gen.thinking, answer: store.gen.answer };
  const why = reflectionSays(run);
  const answered = Boolean(run.answer.trim());
  status.textContent = [text(`generation.status.${p.status}`), p.message_text, answered && why].filter(Boolean).join(" ");
  $("reading-thinking-title").textContent = text("reasoning.thought_title_text", { compte: channelCount(run, "reasoning_tokens") });
  if (!$("generation-tokens").children.length) $("generation-empty").hidden = false;
  if (!answered) $("reading-answer").textContent = why || text("reading.no_answer_text");
  renderReadingMeasures(p);
}

// U10: the rates, then the call's cost and footprint (Story 16.2, CAP-6: read back from
// `model_call_ended`), one column. A stopped or failed call keeps the figures known of it (its
// cost above all), under a heading that says so.
function renderReadingMeasures(p) {
  const rate = (figure) => (figure === null || figure === undefined ? null : text("reading.rate_value_text", { debit: figure }));
  const output = store.gen.outputTps;
  const cut = cutShort(p);
  footprintBlock($("reading-measures"), [cut ? { label: text(`reading.${cut}_column_text`) } : {}], callKnown(p) ? [p] : [], [
    { kind: "read_rate", icon: "book", label: text("reading.read_rate_label_text"), values: [rate(p.figures_text?.read_tps)] },
    { kind: "output_rate", icon: "pencil", label: text("reading.output_rate_label_text"), values: [rate(output === null ? null : decimals().format(output))] },
  ]);
}

async function generate() {
  const status = $("generate-status");
  renderReadingField();
  if (readingProblem()) {
    // Said beside the field, which takes the focus.
    status.textContent = "";
    $("reading-prompt").focus();
    return;
  }
  status.classList.remove("is-error");
  status.textContent = text("generation.running_text");
  // Hidden until `llm_generation_started` redraws it: a request that fails before it must not
  // leave the previous answer and its reflection under its error.
  $("reading-body").hidden = true;
  store.pending.generate = "…";
  renderBusy();
  const answer = await post("/api/intentions/llm_generate", {
    prompt: $("reading-prompt").value,
    sampling: samplingToSend(),
  });
  if (!answer.ok) {
    status.classList.add("is-error");
    status.textContent = refusalText(answer);
    store.pending.generate = null;
    renderBusy();
    return;
  }
  const id = answer.body.request_id;
  store.pending.generate = store.answered.has(id) ? null : id;
  renderBusy();
}

async function stopGeneration() {
  await post("/api/intentions/stop", {});
}

// ---------- section A: the model's load ----------

const STEP_NAMES = section("llm.load_steps");

function stopLoadTimer() {
  if (store.load.timer) clearInterval(store.load.timer);
  store.load.timer = null;
}

function appendLoadStep(p) {
  const item = el("li", "load-step");
  item.dataset.step = p.step;
  item.dataset.ms = String(p.duration_ms);
  item.append(el("span", "load-step-name", STEP_NAMES[p.step] || p.step));
  item.append(el("span", "", p.label_text));
  const time = t("llm.step_time", { duration: duration(p.duration_ms), elapsed: duration(p.elapsed_ms) });
  item.append(durationEl("span", "load-step-time", time));
  $("loading-steps").append(item);
  $("loading-detail").hidden = false; // open or folded: as the person left it
}

// A load's measured duration, its clock before it.
function durationEl(tag, className, value) {
  const node = el(tag, `${className} load-duration`);
  node.append(measureIcon("duration"), value);
  return node;
}

// S7: a file loaded in this process, as blocks and arrows. The engine reads the file, places
// the weights and reserves the context in one call: one measured time for the three, never
// one invented for each. Cloud, server or a failed load: the sentences only.
const LOAD_BLOCKS = ["read", "place", "context", "ready"];

function renderLoadBlocks(p) {
  const shown = Boolean(p) && p.status === "ok" && p.model.kind === "file";
  const list = $("loading-blocks");
  const note = $("loading-together");
  list.hidden = !shown;
  note.hidden = !shown;
  list.replaceChildren();
  if (!shown) return;
  const engine = $("loading-steps").querySelector('[data-step="engine"]');
  note.hidden = !engine;
  const block = (id, time) => {
    const item = el("li", "load-block");
    item.dataset.block = id;
    if (id !== "read") {
      const arrow = el("span", "load-block-arrow");
      arrow.setAttribute("aria-hidden", "true");
      item.append(arrow);
    }
    const title = el("span", "load-block-title");
    title.append(el("span", "load-block-name", text(`loading.blocks.${id}.name_text`)));
    title.append(el("span", "load-block-sub", text(`loading.blocks.${id}.sub_text`)));
    item.append(title);
    if (time) item.append(durationEl("span", "load-block-time", time));
    return item;
  };
  const together = LOAD_BLOCKS.slice(0, -1);
  if (engine) {
    // U10: the brace says the one measure once, before the three steps it covers.
    const group = el("li", "load-group");
    const inner = el("ol", "load-group-blocks");
    inner.append(...together.map((id) => block(id)));
    const duree = duration(Number(engine.dataset.ms));
    group.append(durationEl("p", "load-brace", text("loading.together_text", { duree })), inner);
    list.append(group);
  } else {
    list.append(...together.map((id) => block(id, text("loading.unmeasured_text"))));
  }
  list.append(block("ready", text("loading.total_time_text", { duree: duration(p.duration_ms) })));
}

// The measured steps: folded under the blocks, open when there are none.
function renderLoadDetail() {
  const detail = $("loading-detail");
  detail.hidden = !$("loading-steps").children.length;
  detail.open = $("loading-blocks").hidden;
}

function renderLoadEnded(p) {
  stopLoadTimer();
  renderLoadBlocks(p);
  renderLoadDetail();
  const status = text(`loading.status.${p.status}`) || p.status;
  $("loading-total").textContent = [
    text("loading.total_text", { modele: p.model.label, statut: status, duree: duration(p.duration_ms) }),
    p.reason_text,
  ]
    .filter(Boolean)
    .join(" ");
  const memory = $("loading-memory");
  memory.hidden = !p.memory;
  memory.textContent = p.memory?.where_text || "";
  $("loading-local").hidden = !(p.status === "ok" && p.model.hosting === "local");
}

function renderLoadStarted(envelope) {
  stopLoadTimer();
  $("loading-steps").replaceChildren();
  renderLoadBlocks(null);
  renderLoadDetail();
  $("loading-empty").hidden = true;
  $("loading-memory").hidden = true;
  $("loading-local").hidden = true;
  const since = Date.parse(envelope.ts);
  const tick = () => {
    const elapsed = Math.max(Date.now() - since, 0);
    $("loading-total").textContent = `${envelope.payload.phase_label} ${text("loading.running_text", {
      duree: duration(elapsed),
    })}`;
  };
  tick();
  store.load.timer = setInterval(tick, 200);
}

function renderLastLoad() {
  // L4: the sub-agent's own local model is not the one this page is about.
  const events = (store.lastLoad || []).filter((e) => e.brick !== "subagent");
  $("loading-steps").replaceChildren();
  $("loading-empty").hidden = events.length > 0;
  renderLoadBlocks(null);
  renderLoadDetail();
  if (!events.length) {
    $("loading-total").textContent = "";
    return;
  }
  for (const envelope of events) {
    if (envelope.kind === "model_load_started") renderLoadStarted(envelope);
    else if (envelope.kind === "model_load_step") appendLoadStep(envelope.payload);
    else if (envelope.kind === "model_load_ended") renderLoadEnded(envelope.payload);
  }
}

// ---------- section C: reasoning (S8: the same question, without thinking then with it) ----------
//
// « Comparer » asks the active model twice (`llm_compare`, `reasoning: false` then
// `reasoning_b: true`, one sampling for both). The page follows the run whose id its own POST
// answered: the ids also end in `.a` / `.b`, as stage 4's, so neither part ever fills the other,
// and a reloaded page or another tab shows nothing of it. Model texts are written as text.

// The blank lines a model writes around its reflection are not shown above a text.
const leadingBlanksCut = (before, piece) => (before.trim() ? piece : piece.trimStart());

// Parts B and C: why an answer is empty or cut when the reflection explains it, else "".
function reflectionSays({ started, ended, thinking, answer }) {
  const thought = Boolean(thinking.trim());
  const reserve = decimals().format(started?.reserve ?? 0);
  const full = ended.status === "limit";
  if (answer.trim()) return full && thought ? text("reasoning.cut_answer_text", { reserve }) : "";
  if (full && thought) return text("reasoning.no_room_text", { reserve });
  if (full && started?.reasoning) return text("reasoning.no_room_hidden_text", { reserve });
  return ended.status === "completed" && thought ? text("reasoning.thought_only_text") : "";
}

// Parts B and C (U10): what stopped a call before its end, `null` for one that reached it.
const cutShort = (p) => ({ cancelled: "stopped", error: "failed" })[p.status] ?? null;

// Something was measured of the call: it reached its end, or gave an output, or was billed
// (`hosting` is on every call that counts in « Dépense »). Not one refused before any answer.
const callKnown = (p) => !cutShort(p) || Boolean(p.hosting || p.reasoning_tokens || p.answer_tokens);

// A channel's tokens (fragments for a stream), as the session counted them.
function channelCount({ started, ended }, name) {
  if (!ended[name]) return text("reasoning.none_text");
  return text(started?.unit === "fragment" ? "reasoning.fragments_count_text" : "reasoning.count_text", {
    tokens: ended.figures_text?.[name] ?? decimals().format(ended[name]),
    count: ended[name],
  });
}

const twiceNode = (id, name) => $(`twice-${id}`).querySelector(`.twice-${name}, .reasoning-${name}`);

function renderReasoning() {
  const r = store.reasoning;
  const button = $("twice-button");
  const cloud = store.activeModel?.kind === "cloud";
  $("twice-cloud").hidden = !cloud || r?.mode !== "toggle";
  $("twice-cloud-warning").textContent = cloud ? store.activeModel.warning_text || "" : "";
  const { model: of, text: cost } = store.twice.cost; // as part B's: never another model's
  $("twice-cloud-cost").textContent = cloud && of === store.activeModel.id ? cost || "" : "";
  // Greyed: a model that always or never reasons (why, from its capabilities, stays written),
  // no model or a busy session (the « llm-busy » line), a request not answered yet.
  const why = !r || !store.activeModel || r.mode === "toggle" ? "" : r.mode === "always" ? text("reasoning.always_text") : cannotCompare(r.reason_text);
  const busy = busyReason();
  setText($("reasoning-reason"), why);
  $("reasoning-refused").hidden = !r?.refuses_sampling;
  const describedBy = why ? "reasoning-reason" : "llm-busy";
  markBlocked(button, Boolean(why || busy) || anyPending(), describedBy, Boolean(why || busy));
  if (!r) return;
  $("reasoning-budget").textContent = [
    r.budget_text,
    text("reasoning.reserve_text", { reserve: decimals().format(r.reserve), count: r.reserve }),
  ]
    .filter(Boolean)
    .join(" ");
}

// The capabilities' reason is a clause (« le gabarit n'a pas… ») or whole sentences.
function cannotCompare(reason) {
  return !reason || reason.endsWith(".") ? reason || "" : text("reasoning.unavailable_text", { raison: reason });
}

// Written only when it changes: renderBusy runs often.
function setText(node, value) {
  if (node.textContent !== value) node.textContent = value;
}

// Two sides, `a` without thinking and `b` with it, emptied.
function resetTwice() {
  const lane = () => ({ started: null, ended: null, thinking: "", answer: "" });
  store.twice.lanes = { a: lane(), b: lane() };
  $("twice-differs").hidden = true;
  for (const id of LANES) {
    for (const name of ["sampling", "thought", "answer", "state", "note", "cut"]) {
      const node = twiceNode(id, name);
      node.textContent = "";
      if (name === "cut") node.hidden = true;
    }
    twiceNode(id, "state").classList.remove("is-error");
    twiceNode(id, "thinking").hidden = true;
  }
  twiceNode("b", "state").textContent = text("reasoning.waiting_text");
  renderTwiceFootprint();
}

// What is said of a side's reflection: none asked, none received, or one that came anyway.
function twiceNote(id) {
  const lane = store.twice.lanes[id];
  if (id === "a") return lane.thinking.trim() ? text("reasoning.despite_text") : lane.started ? text("reasoning.not_asked_text") : "";
  return lane.ended && lane.started && !lane.thinking.trim() ? text("reasoning.none_received_text") : "";
}

// U10: the common table under the two columns, « sans » then « avec » as above, once both answers
// are over, however they ended. A side cut short says so in its heading and keeps the figures
// known of it; the rest is « non mesuré ».
function renderTwiceFootprint() {
  const sides = LANES.map((id) => store.twice.lanes[id]);
  const lanes = sides.every((lane) => lane.ended) ? sides : [];
  const heading = (lane, name) => {
    const cut = cutShort(lane.ended);
    const why = cut === "stopped" && !lane.started ? "not_run" : cut;
    return { label: why ? text(`reasoning.${why}_column_text`, { colonne: text(name) }) : text(name) };
  };
  const names = ["reasoning.without_text", "reasoning.with_text"];
  const tokens = (kind, icon, label) => ({
    kind,
    icon,
    label: text(label),
    values: lanes.map((lane) => (callKnown(lane.ended) ? channelCount(lane, kind) : null)),
  });
  footprintBlock(
    $("twice-footprint"),
    lanes.map((lane, at) => heading(lane, names[at])),
    lanes.map((lane) => (callKnown(lane.ended) ? lane.ended : {})),
    [
      tokens("reasoning_tokens", "brain", "reasoning.thinking_tokens_text"),
      tokens("answer_tokens", "chat", "reasoning.answer_tokens_text"),
    ]
  );
}

function twiceEnded(id, p) {
  const lane = store.twice.lanes[id];
  lane.ended = p;
  const state = twiceNode(id, "state");
  state.classList.toggle("is-error", p.status === "error");
  const notRun = id === "b" && !lane.started && p.status === "cancelled";
  const why = reflectionSays(lane);
  const answered = Boolean(lane.answer.trim());
  state.textContent = notRun
    ? text("reasoning.not_run_text")
    : [text(`generation.status.${p.status}`), p.message_text, answered && why].filter(Boolean).join(" ");
  if (!answered && !notRun) twiceNode(id, "answer").textContent = why || text("reasoning.no_answer_text");
  if (id === "a") {
    if (p.status === "cancelled") return; // the second one's end says it
    $("twice-status").textContent = text(p.status === "error" ? "reasoning.first_failed_text" : "reasoning.first_done_text");
    twiceNode("b", "state").textContent = text("generation.running_text");
    return;
  }
  const statuses = LANES.map((x) => store.twice.lanes[x].ended?.status);
  const empty = LANES.some((x) => !store.twice.lanes[x].answer.trim());
  const said = statuses.includes("cancelled") ? "stopped" : statuses.includes("error") ? "failed" : empty ? "empty" : "done";
  $("twice-status").textContent = text(`reasoning.${said}_text`);
  renderTwiceFootprint();
  store.pending.twice = null;
  renderBusy();
}

// One envelope of the page's own comparison.
function twiceLaneEvent(envelope, id) {
  const p = envelope.payload;
  const lane = store.twice.lanes[id];
  if (envelope.kind === "llm_generation_started") {
    lane.started = p;
    twiceNode(id, "sampling").textContent = samplingFr(p.sampling);
    twiceNode(id, "state").textContent = text("generation.running_text");
    const { a, b } = store.twice.lanes;
    if (a.started && b.started) $("twice-differs").hidden = samplingFr(a.started.sampling) === samplingFr(b.started.sampling);
  } else if (envelope.kind === "llm_token") {
    for (const part of p.parts || []) {
      const channel = part.channel === "reasoning" ? "thinking" : "answer";
      const piece = leadingBlanksCut(lane[channel], part.text);
      lane[channel] += part.text;
      if (channel === "thinking") twiceNode(id, "thinking").hidden = !lane.thinking.trim();
      twiceNode(id, channel === "thinking" ? "thought" : "answer").append(piece);
    }
  } else if (envelope.kind === "reasoning_cut") {
    const cut = twiceNode(id, "cut");
    cut.hidden = false;
    cut.textContent = p.message_text;
    return;
  } else if (envelope.kind === "llm_generation_ended") {
    twiceEnded(id, p);
  } else {
    return;
  }
  setText(twiceNode(id, "note"), twiceNote(id));
}

function twiceEvent(envelope) {
  const run = store.twice;
  const requestId = envelope.payload.request_id || envelope.step_id;
  if (run.asking) run.held.push(envelope);
  else if (run.id && requestId.startsWith(`${run.id}.`)) twiceLaneEvent(envelope, compareLane(requestId));
}

async function compareReasoning() {
  const status = $("twice-status");
  status.classList.remove("is-error");
  renderReadingField();
  if (readingProblem()) {
    // Part B's field holds the question: the problem is said there, which takes the focus.
    status.textContent = "";
    $("reading-prompt").focus();
    return;
  }
  const prompt = $("reading-prompt").value;
  const sampling = samplingToSend();
  status.textContent = text("reasoning.running_text");
  footprintBlock($("twice-footprint"), [], []); // asked again: the former figures go at once
  Object.assign(store.twice, { id: null, asking: true, held: [] });
  store.pending.twice = "…";
  renderBusy();
  const answer = await post("/api/intentions/llm_compare", {
    prompt,
    sampling_a: sampling,
    sampling_b: sampling,
    reasoning: false,
    reasoning_b: true,
  });
  const held = store.twice.held;
  Object.assign(store.twice, { asking: false, held: [] });
  if (!answer.ok) {
    status.classList.add("is-error");
    status.textContent = refusalText(answer);
    if (store.twice.lanes) renderTwiceFootprint(); // the former answers stay shown: so do their figures
    store.pending.twice = null;
    renderBusy();
    return;
  }
  store.twice.id = store.pending.twice = answer.body.request_id;
  resetTwice();
  $("twice-question").textContent = text("reasoning.question_text", {
    modele: store.activeModel?.label || "",
    question: prompt,
  });
  $("twice-body").hidden = false;
  held.forEach(twiceEvent);
  renderBusy();
}

// ---------- increment 4: the candidates of each token ----------

const percent = () => numberFormat({ style: "percent", maximumFractionDigits: 1 });

// A token drawn never shows « 0 % »: under 0.1 %, it says so.
function candidateShare(c, value) {
  const tiny = value < 0.0005 && (value > 0 || c.chosen);
  return tiny ? `< ${percent().format(0.001)}` : percent().format(value);
}

function bindCandidates(chip, p) {
  chip.classList.add("has-candidates");
  chip.tabIndex = 0;
  chip.setAttribute("role", "button");
  chip.setAttribute("aria-haspopup", "dialog");
  const show = () => showCandidates(chip, p);
  // A click keeps a token's candidates open: the pointer passing over another token leaves them.
  chip.addEventListener("mouseenter", () => !store.pinned && show());
  chip.addEventListener("focus", () => {
    if (store.pinned !== chip) store.pinned = null;
    show();
  });
  chip.addEventListener("mouseleave", () => !store.pinned && hideCandidates());
  chip.addEventListener("blur", () => store.pinned !== chip && hideCandidates());
  const toggle = () => {
    store.pinned = store.pinned === chip ? null : chip;
    if (store.pinned) {
      show();
      announceFloating("candidates"); // D3: a pinned popover is one floating panel among the others
    } else hideCandidates();
  };
  chip.addEventListener("click", toggle);
  chip.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      toggle();
    }
  });
}

function showCandidates(chip, p) {
  const box = $("candidates-popover");
  for (const other of document.querySelectorAll("[aria-describedby='candidates-popover']")) {
    other.removeAttribute("aria-describedby");
  }
  for (const other of document.querySelectorAll(".lane-token[aria-expanded='true']")) {
    other.setAttribute("aria-expanded", "false");
  }
  chip.setAttribute("aria-describedby", "candidates-popover");
  chip.setAttribute("aria-expanded", "true");
  $("candidates-title").textContent = text("candidates.title_text", { index: p.index + 1 });
  const list = $("candidates-list");
  list.replaceChildren();
  for (const c of p.candidates) {
    const row = el("li", "candidate");
    if (c.chosen) row.classList.add("is-chosen");
    if (!c.kept) row.classList.add("is-dropped");
    row.append(el("span", "candidate-text", quote(visibleBlanks(c.text))));
    const bar = el("span", "candidate-bar");
    const fill = el("span");
    fill.style.width = `${Math.max(0, Math.min(1, c.p)) * 100}%`;
    bar.append(fill);
    bar.setAttribute("aria-hidden", "true");
    row.append(bar, el("span", "candidate-p", candidateShare(c, c.p)));
    const notes = [
      text("candidates.chance_text", { chance: candidateShare(c, c.p_sampled) }),
      c.kept ? null : text("candidates.dropped_text"),
      c.chosen ? text("candidates.chosen_text") : null,
    ].filter(Boolean);
    row.append(el("span", "candidate-note", notes.join(" · ")));
    list.append(row);
  }
  box.hidden = false;
  const rect = chip.getBoundingClientRect();
  const width = box.offsetWidth;
  const left = Math.min(rect.left + window.scrollX, window.scrollX + document.documentElement.clientWidth - width - 16);
  box.style.left = `${Math.max(left, 16)}px`;
  box.style.top = `${rect.bottom + window.scrollY + 6}px`;
}

// D3 (K-08): a pinned popover lets go when another floating panel opens (« Affichage ▾ », glossary…).
closeWhenOtherOpens("candidates", () => {
  if (!store.pinned) return;
  store.pinned = null;
  hideCandidates();
});

function hideCandidates() {
  $("candidates-popover").hidden = true;
  for (const chip of document.querySelectorAll(".lane-token[aria-expanded='true']")) {
    chip.setAttribute("aria-expanded", "false");
  }
}

// ---------- S4: the two sub-tabs, « Dans le modèle » and « Autour du modèle » ----------

// Each sub-tab's address. Switching only hides a panel: what runs (a generation) goes on.
const TAB_HASH = { inside: "#dans-le-modele", around: "#autour-du-modele" };
const tabButtons = () => [...document.querySelectorAll("#llm-tabs [role=tab]")];

function setTab(tab, { focus = false } = {}) {
  for (const button of tabButtons()) {
    const selected = button.dataset.tab === tab;
    button.setAttribute("aria-selected", String(selected));
    button.tabIndex = selected ? 0 : -1;
    const panel = $(button.getAttribute("aria-controls"));
    // The candidates' popover belongs to a chip of the panel being left.
    if (!selected && !panel.hidden) {
      store.pinned = null;
      hideCandidates();
    }
    panel.hidden = !selected;
    if (selected && focus) button.focus();
  }
}

// The address: a sub-tab's own, or a section's (or anything inside it), which opens its sub-tab.
function setTabFromHash() {
  const tab = Object.keys(TAB_HASH).find((key) => TAB_HASH[key] === location.hash);
  if (tab) return setTab(tab);
  const target = location.hash ? document.getElementById(location.hash.slice(1)) : null;
  const panel = target?.closest("[role=tabpanel]");
  if (!panel) return;
  setTab(panel.dataset.tab);
  target.scrollIntoView();
}

function bindTabs() {
  const buttons = tabButtons();
  const choose = (button, options) => {
    setTab(button.dataset.tab, options);
    history.replaceState(null, "", TAB_HASH[button.dataset.tab]);
  };
  for (const button of buttons) {
    button.addEventListener("click", () => choose(button));
    button.addEventListener("keydown", (event) => {
      const at = buttons.indexOf(button);
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: buttons.length - 1 }[event.key];
      if (to === undefined) return;
      event.preventDefault();
      choose(buttons[(to + buttons.length) % buttons.length], { focus: true });
    });
  }
  window.addEventListener("hashchange", setTabFromHash);
}

// ---------- the journal ----------

function applyEnvelope(envelope) {
  store.lastSeq = envelope.seq;
  // Story 9 (CAP-3, CAP-7, CAP-9): the bar's « Dépense » and « Journal », live, in O(1).
  feedBar(envelope);
  const p = envelope.payload;
  if (envelope.kind === "session_state") {
    store.session = { state: p.state, reason_text: p.reason_text };
    if (p.active_model !== undefined) store.activeModel = p.active_model;
    // S7: at rest, no generation is running: the button never stays blocked.
    if (p.state === "idle" && store.pending.generate !== "…") store.pending.generate = null;
    if (p.state === "idle" && store.pending.twice !== "…") store.pending.twice = null; // S8
    if (p.state === "idle") structured.settle(); // U11
    renderModel();
    renderBusy();
    refreshWitness(); // S5: a download's progress; a release of the witness emits nothing
    if (p.state === "idle" && store.dist.wanted) scheduleDistribution(0);
    return;
  }
  if (envelope.brick === "subagent" && envelope.kind.startsWith("model_load_")) return; // L4
  if (envelope.kind === "model_load_started") {
    renderLoadStarted(envelope);
    return;
  }
  if (envelope.kind === "model_load_step") {
    appendLoadStep(p);
    return;
  }
  if (envelope.kind === "model_load_ended") {
    renderLoadEnded(p);
    refresh(); // the active model, its tokenizer and its last load: read them again
    return;
  }
  if (envelope.kind === "harness_reset") return transfoReset(); // S24
  if (envelope.context_id !== "llm") return;
  // Story 5 (2026-09-30): a comparison's events, routed by `request_id` (`llm{n}.a`,
  // `llm{n}.b`; `step_id` for the model call's own). S6: the witness's, stage 4 only.
  // Lot 6 (2026-10-04): the OUTPUT's step (`llm{n}.step`), in the OUTPUT only.
  if (/\.step$/.test(p.request_id || envelope.step_id || "")) {
    stepEvent(envelope.kind, p);
    return;
  }
  if (envelope.kind === "llm_layers_ended") return transfoEvent(p); // S11
  // S5: a generation, of stage 4 or of part B, replaces the session's memory of the
  // candidates: the OUTPUT reads them again when a setting moves, and says so.
  if (envelope.kind === "llm_generation_started") store.dist.lost = true;
  // U11: « Imposer le format », `llm{n}.free` then `llm{n}.bound`, in part D only.
  if (/\.(free|bound)$/.test(p.request_id || envelope.step_id || "")) return structured.event(envelope);
  if (compareLane(p.request_id || envelope.step_id)) {
    compareEvent(envelope);
    twiceEvent(envelope); // S8: each part follows its own run's id only
    return;
  }
  switch (envelope.kind) {
    case "llm_tokenized":
      store.answered.add(p.request_id);
      if (!isOwn("tokenize", p.request_id)) break; // another tab's text
      store.pending.tokenize = null;
      // The screen names the witness: a cut of another model is not shown.
      if (p.model_label === witnessName()) renderTokenized(p);
      else $("tokenize-status").textContent = "";
      renderBusy();
      peek();
      refreshWitness();
      break;
    case "llm_generation_started":
      renderGenerationStarted(p);
      break;
    case "model_call_started":
      if (envelope.step_id !== store.gen.id) break;
      startStopwatch(envelope.ts);
      break;
    case "llm_token":
      // S7: a page reloaded mid-answer shows none of it rather than a part.
      if (p.request_id !== store.gen.id) break;
      renderToken(p);
      break;
    case "model_call_ended":
      if (envelope.step_id !== store.gen.id) break;
      renderCallEnded(p);
      break;
    case "llm_generation_ended": {
      store.answered.add(p.request_id);
      const own = isOwn("generate", p.request_id);
      if (store.pending.generate === p.request_id) store.pending.generate = null;
      if (p.request_id === store.gen.id) renderGenerationEnded(p);
      else if (own) {
        // S7: it failed before it started (the model could not be had): still said.
        const status = $("generate-status");
        status.classList.toggle("is-error", p.status === "error");
        status.textContent = [text(`generation.status.${p.status}`), p.message_text].filter(Boolean).join(" ");
      }
      renderBusy();
      break;
    }
    case "harness_error":
      if (envelope.step_id) store.answered.add(envelope.step_id);
      // T6: by its target, not `store.witness.download` (`null` while it downloads).
      if (envelope.step_id === WITNESS_TARGET) {
        noteWitness([p.message_text, p.cause].filter(Boolean).join(" "));
        renderWitness();
      }
      transfoDownloadFailed(envelope.step_id, [p.message_text, p.cause].filter(Boolean).join(" ")); // S24
      if (/^llm\d+$/.test(envelope.step_id || "") && isOwn("tokenize", envelope.step_id)) {
        store.pending.tokenize = null;
        store.auto = null; // correction C: the first load's cut failed, no step follows
        const status = $("tokenize-status");
        status.classList.add("is-error");
        status.textContent = [p.message_text, p.cause].filter(Boolean).join(" ");
        renderBusy();
        refreshWitness();
      }
      break;
    default:
      break;
  }
}

// SSE read by hand, as app.js: the server names each event after its `kind`.
async function streamEvents() {
  for (;;) {
    try {
      const response = await fetch("/api/stream", {
        headers: store.lastSeq ? { "Last-Event-ID": String(store.lastSeq) } : {},
      });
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
          if (!data) continue;
          let parsed;
          try {
            parsed = JSON.parse(data);
          } catch {
            continue;
          }
          if (event === "server_instance") {
            // Another process's journal: the page reloads, as the workshop does.
            if (store.serverInstance === null) store.serverInstance = parsed.instance_id;
            else if (parsed.instance_id !== store.serverInstance) {
              location.reload();
              return;
            }
          } else if (parsed.seq > store.lastSeq) {
            applyEnvelope(parsed);
          }
        }
      }
    } catch {
      // reconnection below resumes at lastSeq
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

// ---------- S5: the witness, what the page shows of it ----------

// Why it cannot calculate, and the download offered (never silent), or its progress. T6: at
// the INPUT (`input-`) and the OUTPUT (no prefix), each with the button that takes the focus
// once its box is gone.
const WITNESS_BOXES = [
  { prefix: "input-", after: "tokenize-button" },
  { prefix: "", after: "llm-step-button" },
];

function renderWitness() {
  for (const box of WITNESS_BOXES) drawWitness(box);
}

function drawWitness({ prefix, after }) {
  const node = (part) => $(`${prefix}witness-${part}`);
  const box = node("box");
  const held = box.contains(document.activeElement) ? document.activeElement : null;
  const missing = exampleMode();
  box.hidden = !missing;
  if (missing) {
    const witness = store.witness;
    const downloading = witness.state === "downloading";
    const reason = node("reason");
    // While it downloads, the « llm-busy » line already says this sentence aloud.
    if (reason.getAttribute("role")) reason.setAttribute("aria-live", downloading ? "off" : "polite");
    // Written only when it changes: a live region is not read again.
    const why = witness.reason_text || "";
    if (reason.textContent !== why) reason.textContent = why;
    const download = node("download");
    download.hidden = !witness.download;
    download.textContent = witness.download?.label_text || "";
    markBlocked(download, Boolean(witnessBusy()), "llm-busy", Boolean(witnessBusy()));
    node("stop").hidden = !downloading;
    const error = node("error");
    if (error.textContent !== store.witnessNotice) error.textContent = store.witnessNotice;
    error.hidden = !store.witnessNotice;
  }
  // « Télécharger » turned « Arrêter », or back: the focus follows, never lost.
  if (held && (box.hidden || held.hidden)) {
    const next = !box.hidden && [node("download"), node("stop")].find((button) => !button.hidden);
    (next || $(after)).focus({ preventScroll: true });
  }
}

async function downloadWitness() {
  const target = store.witness?.download?.target;
  if (!target) return;
  store.witnessNotice = "";
  const answer = await post("/api/intentions/download_model", { target });
  if (!answer.ok) noteWitness(refusalText(answer));
  refreshWitness();
}

function noteWitness(why) {
  store.witnessNotice = why;
  store.witnessNoticeSeq = store.lastSeq;
}

// The witness's state taken from the session, read at `seq`: a mode that changes (the witness
// arrives, or leaves) drops what the other mode drew.
function setWitness(witness, seq) {
  const was = store.witness ? exampleMode() : null;
  store.witness = witness;
  // T6: a new attempt (any tab's) or the witness there: the last failure is over.
  const over = ["downloading", "ready", "loaded"].includes(witness?.state);
  if (over && seq >= store.witnessNoticeSeq) store.witnessNotice = "";
  if (was === null || was === exampleMode()) return false;
  store.step.ticket += 1;
  store.step.drawn = null;
  store.step.history = [];
  store.dist.tokens = 0;
  return true;
}

let witnessAsked = null; // one read of `/api/llm_lab` at a time
let witnessAgain = false;

async function refreshWitness() {
  if (witnessAsked) {
    witnessAgain = true;
    return;
  }
  witnessAsked = fetch("/api/llm_lab").then((response) => (response.ok ? response.json() : null));
  let body = null;
  try {
    body = await witnessAsked;
  } catch {
    body = null; // the stream reconnects, the next state asks again
  }
  witnessAsked = null;
  if (body) {
    store.reading.cost = { model: body.active_model?.id, text: body.send_cost_text }; // S7
    store.twice.cost = { model: body.active_model?.id, text: body.compare_cost_text }; // S8
    store.reasoning = body.reasoning; // S8: a model switch changes what part C may ask
    renderCloudNotice();
    store.layerModels = body.layer_models || []; // S24
    const changed = setWitness(body.witness, body.seq);
    renderWitness();
    renderInput();
    renderCompare();
    renderBusy();
    if (changed) {
      scheduleDistribution(0);
      store.restart = !exampleMode();
    }
    if (store.restart && !witnessBusy() && !anyPending()) {
      store.restart = false;
      autoStart();
    }
  }
  if (witnessAgain) {
    witnessAgain = false;
    refreshWitness();
  }
}

async function refresh() {
  let body;
  try {
    const response = await fetch("/api/llm_lab");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    body = await response.json();
  } catch (error) {
    const alert = $("llm-content-error");
    alert.hidden = false;
    alert.textContent = t("llm.unavailable", { cause: error.message });
    return null;
  }
  store.content = body.content;
  // A late answer never takes the page back in time: the stream may already be further.
  if (body.seq >= store.lastSeq) {
    store.activeModel = body.active_model;
    store.session = body.session_state;
  }
  store.textLimit = body.text_limit;
  $("llm-prompt").maxLength = body.text_limit;
  store.reading.cost = { model: body.active_model?.id, text: body.send_cost_text }; // S7
  store.layerModels = body.layer_models || []; // S24
  store.twice.cost = { model: body.active_model?.id, text: body.compare_cost_text }; // S8
  setWitness(body.witness, body.seq);
  store.sampling = body.sampling;
  store.reasoning = body.reasoning;
  store.structured = body.structured; // G5
  store.lastLoad = body.last_load;
  const alert = $("llm-content-error");
  alert.hidden = !body.content_error_text;
  alert.textContent = body.content_error_text || "";
  renderContent();
  renderModel();
  renderWitness();
  renderSampling();
  if (!store.load.timer) renderLastLoad();
  renderBusy();
  scheduleDistribution(0);
  return body;
}

// Lot 6: a stepper for the INPUT and one for the OUTPUT, in their head, over fixed steps (built
// once the texts are read: `createStepper` reads its labels when it is built). The INPUT ends on
// « Tout montrer », the OUTPUT on « Suivre le direct ».
function buildSteppers() {
  const make = (id, steps, onShow, liveText) => {
    const stepper = createStepper($(id), { onShow: (_, index) => onShow(index), liveText });
    for (const step of steps) stepper.push(step);
    stepper.show(0);
    return stepper;
  };
  const all = text("stages.show_all_text") || undefined;
  store.steppers.input = make("input-stepper", INPUT_STEPS, showInputStep, all);
  store.steppers.output = make("output-stepper", OUTPUT_STEPS, showOutputStep);
  renderInput();
  renderStep();
}

async function main() {
  initTransfo({
    $, el, text, quote, visibleBlanks, store,
    post, refusalText, witnessBusy, anyPending, renderBusy, stop: stopGeneration, // S11
    refreshWitness, // S24
  }); // S4
  await textsReady; // the page's texts and formats in the session's language (languages 4/5)
  const prompt = $("llm-prompt");
  // The stream starts from the answer's `seq`: without it, retried, never the whole journal.
  let body = await refresh();
  while (!body) {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    body = await refresh();
  }
  $("llm-content-error").hidden = !body.content_error_text;
  prompt.value = loadDraft() ?? (text("tokenization.default_text_text") || "");
  loadReading(); // S7
  renderCounter();
  $("reading-prompt").addEventListener("input", editReading);
  $("reading-restore").addEventListener("click", restoreReading);
  prompt.addEventListener("input", () => {
    saveDraft(prompt.value);
    renderCounter();
    // S5: « Étape 2 prête » was said for the text just changed.
    if (!exampleMode() && !store.pending.tokenize) $("tokenize-status").textContent = "";
    // Lot 6: the tokens added and drawn belonged to the text they were drawn for.
    if (store.step.forText !== null && prompt.value !== store.step.forText) clearSteps();
    // S5: the candidates read for another text are no longer this one's.
    if (store.dist.tokens && prompt.value !== store.dist.prompt) forgetStepDistribution();
    // The tokens shown are the field's text's, or the example's.
    if (currentCut() !== store.cutShown) renderInput();
    renderStep(); // « Tirer » waits for this text's tokens
    renderCompare(); // S6: the lanes of another text go, and come back with it
  });
  buildSteppers();
  await startTransfo(); // S9: drawn before the page says it is ready
  bindTabs();
  structured = createStructured({ store, text, post, refusalText, busyReason, anyPending, renderBusy, stop: stopGeneration, footprint: footprintBlock }); // G5, U9
  structured.render();
  $("tokenize-button").addEventListener("click", tokenize);
  $("llm-step-button").addEventListener("click", drawStep);
  $("llm-step-append").addEventListener("click", appendStep);
  $("llm-step-undo").addEventListener("click", undoStep);
  $("generate-button").addEventListener("click", generate);
  $("stop-button").addEventListener("click", stopGeneration);
  $("reading-stop-button").addEventListener("click", stopGeneration);
  $("twice-button").addEventListener("click", compareReasoning);
  $("twice-stop-button").addEventListener("click", stopGeneration);
  for (const { prefix } of WITNESS_BOXES) {
    $(`${prefix}witness-download`).addEventListener("click", downloadWitness);
    $(`${prefix}witness-stop`).addEventListener("click", stopGeneration);
  }
  for (const id of ["sampling-reset", "compare-reset"]) $(id).addEventListener("click", resetSampling);
  for (const id of ["essential", "full"]) $(`sampling-view-${id}`).addEventListener("click", () => setView(id));
  $("compare-button").addEventListener("click", () => compareRun());
  $("twice-zero-button").addEventListener("click", () => compareRun({ twice: true }));
  document.addEventListener("keydown", (event) => {
    // Story 2 (2026-09-30): an Escape that closed « Affichage ▾ » (site-nav.js) stops there.
    if (event.key === "Escape" && !event.defaultPrevented) {
      store.pinned = null;
      hideCandidates();
    }
  });
  // A press elsewhere (a finger has no Escape) closes the candidates kept open.
  document.addEventListener("pointerdown", (event) => {
    if (!store.pinned || event.target.closest(".has-candidates, #candidates-popover")) return;
    store.pinned = null;
    hideCandidates();
  });
  store.lastSeq = body.seq;
  fetchGenerationExample(); // S6: never awaited, the page works without it
  document.body.dataset.labReady = "true";
  openPrimerFromHash();
  setTabFromHash(); // S4: after the content, so that a section's link lands on it
  streamEvents();
  autoStart(); // correction C (2026-10-05): real values at once when the witness can calculate
}

main();
