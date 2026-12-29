// HarnessLab — what the cards of « Piéger le RAG » share (F3, S28): the switches and the pressed
// buttons of the common button template, the card's badge of origin with its visible line, and the
// requests. Every text is drawn as text (`textContent`). No import of `rag.js`, which starts the
// RAG workshop.

import { $, el } from "./dom.js";
import { t as ui } from "./i18n.js";

// A switch (`role="switch"` + `aria-checked`) or a pressed button (`aria-pressed`): no raw browser
// checkbox, radio or select.
export const setChecked = (node, on) => node.setAttribute("aria-checked", String(Boolean(on)));
export const isChecked = (node) => node.getAttribute("aria-checked") === "true";
export const setPressed = (node, on) => node.setAttribute("aria-pressed", String(Boolean(on)));

// The card's badge (« calculé ici » / « exemple simulé », the dominant origin, set in the page),
// the visible line under it (what is computed here, what is a prepared example) and the card's question.
export function drawOrigin(prefix, texts) {
  const badge = $(`${prefix}-origin`);
  const origin = badge.dataset.origin === "computed" ? "computed" : "simulated";
  badge.textContent = texts?.origin?.[`${origin}_text`] ?? "";
  $(`${prefix}-origin-note`).textContent = texts?.origin?.note_text ?? "";
  $(`${prefix}-card-question`).textContent = texts?.card_question_text ?? "";
}

// The JSON of a route, or `null`: a refusal and a network failure are said the same way.
export async function requestJson(path, body) {
  const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  try {
    const response = await fetch(path, options);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

// The reader of a card's texts, by dotted path, `{name}` replaced by `values[name]`.
export const textsReader = (card) => (path, values = {}) => {
  let value = card.body?.texts;
  for (const key of path.split(".")) value = value?.[key];
  return typeof value === "string" ? value.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? "")) : "";
};

export const badge = (text, origin) => {
  const node = el("span", "status-chip status-chip-off", text);
  if (origin) {
    node.classList.add("rag-atk-origin");
    node.dataset.origin = origin;
  }
  return node;
};

// A recorded answer is always said to be an example, with where it comes from.
export function recordedAnswer(answer, title, provenance) {
  const box = el("div", "rag-atk-answer");
  if (answer.kind) box.dataset.kind = answer.kind;
  const head = el("p", "rag-atk-answer-head");
  head.append(badge(ui("security.rag.example"), "simulated"), " ", el("strong", "", title));
  box.append(head, el("p", "rag-atk-text", answer.text), el("p", "sec-sub", provenance));
  return box;
}
