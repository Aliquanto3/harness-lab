// HarnessLab — what the three cards of the Attack tab share (F3): the switches and the pressed
// buttons of the common button template, and the card's badge of origin with its visible line.
// Every text is drawn as text (`textContent`).

// A switch (`role="switch"` + `aria-checked`) or a pressed button (`aria-pressed`): no raw browser
// checkbox, radio or select.
export const setChecked = (node, on) => node.setAttribute("aria-checked", String(Boolean(on)));
export const isChecked = (node) => node.getAttribute("aria-checked") === "true";
export const setPressed = (node, on) => node.setAttribute("aria-pressed", String(Boolean(on)));

// The card's badge (« calculé ici » / « exemple simulé », the dominant origin, set in the page),
// the visible line under it (what is computed here, what is a prepared example) and the card's question.
export function drawOrigin(prefix, texts) {
  const badge = document.getElementById(`${prefix}-origin`);
  const origin = badge.dataset.origin === "computed" ? "computed" : "simulated";
  badge.textContent = texts?.origin?.[`${origin}_text`] ?? "";
  document.getElementById(`${prefix}-origin-note`).textContent = texts?.origin?.note_text ?? "";
  document.getElementById(`${prefix}-card-question`).textContent = texts?.card_question_text ?? "";
}
