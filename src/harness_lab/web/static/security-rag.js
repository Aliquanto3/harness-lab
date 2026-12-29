// S28: the « Piéger le RAG » tab of the page Sécurité. One attack of four at a time, played without
// protection, then with it, the two results side by side; the passages, the scores, the graph and
// the limits are folded under them. Nothing is asked before the tab is opened: then the texts of
// the attack shown, by a read-only route. No model is loaded, `rag.js` is never imported.
//
// Each attack is played by its card: `open(attack, changed)` loads its texts, `play(guarded)` asks
// the session, `sides()` gives the two results as nodes (`null`: not played), `failed()` says the
// last request had no answer, `question()` is what is asked in both, `reset()` drops everything,
// late answers included.

import { $, el } from "./dom.js";
import { t } from "./i18n.js";
import { setPressed } from "./rag-attack-common.js";
import { accessCard } from "./rag-attack-access.js";
import { documentCard } from "./rag-attack.js";
import { erasureCard } from "./rag-attack-erasure.js";
import { fillTaskBox } from "./task-box.js";

const CARDS = { injection: documentCard, poisoning: documentCard, erasure: erasureCard, access: accessCard };
const BOXES = { injection: "rag-document-card", poisoning: "rag-document-card", erasure: "rag-erasure-card", access: "rag-access-card" };

let attack = "injection";

function draw() {
  const card = CARDS[attack];
  const sides = card.sides();
  const waiting = { without: "to_play", with: "to_play_next" };
  for (const side of ["without", "with"]) {
    $(`rag-attack-side-${side}`).replaceChildren(...(sides[side] ?? [el("p", "sec-sub", t(`security.rag.${waiting[side]}`))]));
  }
  $("rag-attack-with").disabled = !sides.without;
  $("rag-attack-error").hidden = !card.failed();
  const question = card.question();
  $("rag-attack-question").textContent = question ? t("security.rag.question", { text: question }) : "";
}

function drawAttack() {
  for (const button of $("rag-attacks").children) setPressed(button, button.dataset.attack === attack);
  $("rag-attack-lead").textContent = t(`security.rag.${attack}.lead`);
  fillTaskBox($("sec-task-rag"), { todo: t("security.rag.todo"), keep: t(`security.rag.${attack}.keep`) });
  for (const id of new Set(Object.values(BOXES))) $(id).hidden = id !== BOXES[attack];
  draw();
}

// Leaving an attack drops its results and the answers still on their way: what is on screen is
// always the attack that is pressed.
function choose(id) {
  CARDS[attack].reset();
  attack = id;
  history.replaceState(null, "", `?attack=${id}#rag`);
  drawAttack();
  openRagAttack();
}

export function openRagAttack() {
  return CARDS[attack].open(attack, draw, $("rag-attack-detail").open);
}

// Once, when the page is ready: the tab is drawn, nothing is asked.
export function setupRagAttack() {
  const asked = new URLSearchParams(location.search).get("attack");
  if (Object.hasOwn(CARDS, asked ?? "")) attack = asked;
  $("rag-attacks").replaceChildren(
    ...Object.keys(CARDS).map((id) => {
      const button = el("button", "filter-chip", t(`security.rag.${id}.title`));
      button.type = "button";
      button.dataset.attack = id;
      button.addEventListener("click", () => id !== attack && choose(id));
      return button;
    }),
  );
  $("rag-attack-without").addEventListener("click", () => CARDS[attack].play(false));
  $("rag-attack-with").addEventListener("click", () => CARDS[attack].play(true));
  $("rag-attack-detail").addEventListener("toggle", () => $("rag-attack-detail").open && openRagAttack());
  drawAttack();
}
