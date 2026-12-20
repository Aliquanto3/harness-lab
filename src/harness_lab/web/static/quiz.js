// Lot H (H3, I-04 and I-05): the end-of-module quiz and the « Que va-t-il se passer ? » question.
//
// No model, no intention, nothing sent to the server: `GET /api/quiz` gives the questions (the
// session's language) and the page marks the answers itself. What the person answered lives in
// this module's memory only: never in `localStorage`, `sessionStorage` or a cookie, and it is
// gone with the page (a reset clears it too, `forgetAnswers`). Both panels are floating panels
// of D3: one at a time, Escape closes and gives the focus back, Tab turns round inside.
import { announceFloating, closeWhenOtherOpens, focusablesIn, trapTab } from "./floating.js";
import { icon } from "./icons.js";
import { t } from "./i18n.js";

let content = null;
let loading = null;

/** Reads `/api/quiz` once; resolves with the content, or null when it cannot be read (the quiz
 *  and the predictions are then simply absent: the demo works without them). */
export function loadQuiz() {
  loading ??= fetch("/api/quiz")
    .then((response) => (response.ok ? response.json() : Promise.reject(new Error(response.status))))
    .then((body) => {
      content = body;
      return body;
    })
    .catch(() => {
      loading = null; // read again at the next call
      return null;
    });
  return loading;
}

// An option as quoted in a sentence: without its final stop (« … » is then closed by the sentence's).
const quoted = (text) => text.replace(/[.!?]+$/, "");

const el = (tag, className, text) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
};

// ---------- what was answered, in memory only ----------

const quizAnswers = new Map(); // `m3:0` -> the option chosen (from 0)
const settled = new Set(); // predictions asked or skipped since the scenario's launch

/** The session was reset, or a scenario launched again: what was answered is forgotten. */
export function forgetAnswers() {
  quizAnswers.clear();
  settled.clear();
}

/** A scenario was launched: its predictions are asked again. */
export function forgetPredictions() {
  settled.clear();
}

// ---------- the quiz ----------

export const questionsOf = (moduleKey) => content?.modules?.[moduleKey] ?? [];

/** True once every question of the module is answered. */
export function quizDone(moduleKey) {
  const questions = questionsOf(moduleKey);
  return questions.length > 0 && questions.every((_, i) => quizAnswers.has(`${moduleKey}:${i}`));
}

function scoreOf(moduleKey) {
  return questionsOf(moduleKey).filter((q, i) => quizAnswers.get(`${moduleKey}:${i}`) === q.answer - 1).length;
}

let panel = null; // the open panel (quiz or prediction)
let opener = null;
let anchor = null; // what the open panel sits above (the composer), or null

function place(node, below) {
  // Over the page, never in its layout: the conversation keeps its height (rule C1).
  if (below) {
    const box = below.getBoundingClientRect();
    const width = Math.min(Math.max(box.width, 352), window.innerWidth - 16);
    node.style.width = `${Math.round(width)}px`;
    node.style.left = `${Math.max(8, Math.min(Math.round(box.left), Math.round(window.innerWidth - width - 8)))}px`;
    node.style.bottom = `${Math.round(window.innerHeight - box.top + 6)}px`;
  }
}

function closePanel(giveFocus = true) {
  if (!panel) return;
  const node = panel;
  panel = null;
  anchor = null;
  node.dispatchEvent(new CustomEvent("h3-closed")); // a prediction not answered ends as cancelled
  if (node.matches(":popover-open")) node.hidePopover();
  node.remove();
  if (giveFocus && opener?.isConnected) opener.focus();
  opener = null;
}

function openPanel(node, id, from, below) {
  closePanel(false);
  panel = node;
  node.dataset.floating = id;
  opener = from;
  anchor = below;
  document.body.append(node);
  place(node, below);
  node.showPopover();
  announceFloating(id);
  (focusablesIn(node)[0] ?? node).focus();
  node.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      node.dispatchEvent(new CustomEvent("h3-cancel"));
      closePanel();
    } else {
      trapTab(event, node);
    }
  });
}

// A menu or another panel opening closes this one without taking the focus back (D3).
for (const id of ["h3-quiz", "h3-prediction"]) {
  closeWhenOtherOpens(id, () => {
    if (panel?.dataset.floating === id) closePanel(false);
  });
}
// Review H3: a resize (projection, a window moved) keeps the panel open, placed again over the
// composer: closing it would cancel the message being sent without a word.
window.addEventListener("resize", () => {
  if (panel && anchor?.isConnected) place(panel, anchor);
});

function makeClose(label, onClick) {
  const button = el("button", "h3-close");
  button.type = "button";
  button.setAttribute("aria-label", label);
  button.title = label;
  button.append(icon("cross"));
  button.addEventListener("click", onClick);
  return button;
}

/** Opens the quiz of a module (`m1` to `m11`) with its title; false when it has no question. */
export function openQuiz(moduleKey, title, from) {
  const questions = questionsOf(moduleKey);
  if (!questions.length) return false;
  const node = el("div", "h3-panel h3-quiz");
  node.id = "quiz-panel";
  node.setAttribute("popover", "manual");
  node.setAttribute("role", "dialog");
  node.setAttribute("aria-modal", "true");
  node.setAttribute("aria-labelledby", "quiz-title");
  node.tabIndex = -1;
  const head = el("div", "h3-head");
  const heading = el("h2", "h3-title", t("main.h3_quiz.title", { title }));
  heading.id = "quiz-title";
  head.append(heading, makeClose(t("main.h3_quiz.close"), () => closePanel()));
  const score = el("p", "h3-score");
  score.setAttribute("role", "status");
  const again = el("button", "h3-again", t("main.h3_quiz.again"));
  again.type = "button";
  const list = el("ol", "h3-questions");

  const refreshScore = () => {
    const done = quizDone(moduleKey);
    score.textContent = done ? t("main.h3_quiz.score", { right: String(scoreOf(moduleKey)), total: String(questions.length) }) : "";
    score.hidden = !done;
    again.hidden = !done;
  };
  const build = () => {
    list.replaceChildren(...questions.map((q, i) => questionItem(moduleKey, q, i, refreshScore)));
    refreshScore();
  };
  again.addEventListener("click", () => {
    questions.forEach((_, i) => quizAnswers.delete(`${moduleKey}:${i}`));
    build();
    list.querySelector(".h3-option")?.focus();
  });
  build();
  node.append(head, el("p", "h3-intro", t("main.h3_quiz.intro")), list, score, again);
  openPanel(node, "h3-quiz", from, null);
  return true;
}

function questionItem(moduleKey, q, index, onAnswer) {
  const key = `${moduleKey}:${index}`;
  const item = el("li", "h3-question");
  const text = el("p", "h3-question-text", q.question_text);
  text.id = `quiz-q-${moduleKey}-${index}`;
  const options = el("div", "h3-options");
  options.setAttribute("role", "group");
  options.setAttribute("aria-labelledby", text.id);
  const feedback = el("p", "h3-feedback");
  feedback.setAttribute("role", "status");
  const buttons = q.options_text.map((label, i) => {
    const button = el("button", "h3-option");
    button.type = "button";
    button.append(el("span", "h3-option-text", label));
    button.addEventListener("click", () => {
      if (quizAnswers.has(key)) return; // already corrected: the answer stays
      quizAnswers.set(key, i);
      mark();
      onAnswer();
    });
    return button;
  });
  const mark = () => {
    if (!quizAnswers.has(key)) return;
    const chosen = quizAnswers.get(key);
    const right = q.answer - 1;
    buttons.forEach((button, i) => {
      button.setAttribute("aria-disabled", "true");
      button.classList.toggle("is-right", i === right);
      button.classList.toggle("is-wrong", i === chosen && i !== right);
      button.querySelector(".ico")?.remove();
      if (i === right) button.prepend(icon("check"));
      else if (i === chosen) button.prepend(icon("cross"));
    });
    const verdict = chosen === right ? t("main.h3_quiz.right") : t("main.h3_quiz.wrong", { answer: quoted(q.options_text[right]) });
    feedback.textContent = `${verdict} ${q.explanation_text}`;
    feedback.classList.toggle("is-right", chosen === right);
  };
  options.append(...buttons);
  item.append(text, options, feedback);
  mark();
  return item;
}

// ---------- « Que va-t-il se passer ? » ----------

/** The prediction asked when `prompt` (the text of the scenario's suggested prompt number
 *  `promptIndex`) is sent in `scenarioId`, `facts` the state now (`brick_off:<id>`,
 *  `hook_on:<id>`, `trio_broken`); null when there is none, or it was already asked since the
 *  launch. Review H3: a question whose right answer needs a state is asked in that state only. */
export function predictionFor(scenarioId, promptIndex, facts) {
  const found = (content?.predictions ?? []).find(
    (p) =>
      p.scenario === scenarioId &&
      p.prompt === promptIndex &&
      (!p.brick_off || facts.has(`brick_off:${p.brick_off}`)) &&
      (!p.requires || facts.has(p.requires)),
  );
  if (!found || settled.has(predictionKey(found))) return null;
  return found;
}

const predictionKey = (p) => `${p.scenario}:${p.prompt}:${p.brick_off ?? ""}:${p.requires ?? ""}`;

/** The predictions of a scenario, for the trainer's window (the right answer is shown there). */
export const predictionsOf = (scenarioId) => (content?.predictions ?? []).filter((p) => p.scenario === scenarioId);

/** Asks `prediction` over `anchor` (the composer). Resolves `{ choice }` (from 0) when the
 *  person answers then sends, `{ choice: null }` for « Passer » (send without answering),
 *  `null` when Escape or a menu cancels (nothing is sent). */
export function askPrediction(prediction, anchor, from) {
  return new Promise((resolve) => {
    const node = el("div", "h3-panel h3-prediction");
    node.id = "prediction-panel";
    node.setAttribute("popover", "manual");
    node.setAttribute("role", "dialog");
    node.setAttribute("aria-modal", "true");
    node.setAttribute("aria-labelledby", "prediction-title");
    node.tabIndex = -1;
    const head = el("div", "h3-head");
    const heading = el("h2", "h3-title", t("main.h3_prediction.title"));
    heading.id = "prediction-title";
    head.append(heading);
    const question = el("p", "h3-question-text", prediction.question_text);
    question.id = "prediction-question";
    const group = el("div", "h3-options");
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-labelledby", question.id);
    let chosen = null;
    const radios = prediction.options_text.map((label, i) => {
      const row = el("label", "h3-radio");
      const input = el("input");
      input.type = "radio";
      input.name = "prediction";
      input.addEventListener("change", () => {
        chosen = i;
        warning.hidden = true;
      });
      row.append(input, el("span", "h3-option-text", label));
      return row;
    });
    group.append(...radios);
    const warning = el("p", "h3-warning", t("main.h3_prediction.choose"));
    warning.setAttribute("role", "alert");
    warning.hidden = true;
    const actions = el("div", "h3-actions");
    const send = el("button", "h3-send");
    send.type = "button";
    send.append(icon("send"), t("main.h3_prediction.send"));
    const skip = el("button", "h3-skip", t("main.h3_prediction.skip"));
    skip.type = "button";
    actions.append(send, skip);
    let answered = false;
    const finish = (value, giveFocus) => {
      if (answered) return;
      answered = true;
      resolve(value);
      closePanel(giveFocus);
    };
    send.addEventListener("click", () => {
      if (chosen === null) {
        warning.hidden = false; // the reason is written, nothing is sent
        return;
      }
      settled.add(predictionKey(prediction));
      finish({ choice: chosen }, true);
    });
    skip.addEventListener("click", () => {
      settled.add(predictionKey(prediction));
      finish({ choice: null }, true);
    });
    node.addEventListener("h3-cancel", () => finish(null, true));
    node.addEventListener("h3-closed", () => finish(null, false)); // a menu opened behind, or another panel
    node.append(head, question, group, warning, el("p", "h3-hint", t("main.h3_prediction.hint")), actions);
    openPanel(node, "h3-prediction", from, anchor);
  });
}

/** What the demo recalls under the answer: the prediction, its verdict and what happened. */
export function recapNode(prediction, choice) {
  const box = el("div", "h3-recap");
  box.setAttribute("role", "note");
  const right = prediction.answer - 1;
  const verdict = choice === right ? t("main.h3_prediction.recap_right") : t("main.h3_prediction.recap_wrong");
  const line = el("p", "h3-recap-line");
  line.append(icon(choice === right ? "check" : "cross"), `${t("main.h3_prediction.recap_yours", { choice: quoted(prediction.options_text[choice]) })} ${verdict}`);
  box.append(
    line,
    el("p", "h3-recap-line", t("main.h3_prediction.recap_happened", { text: prediction.happened_text })),
  );
  return box;
}
