// U7: what the Harnais keeps of the evaluation, whose page is `/evaluation` (evaluation.js): the
// badge « Cas : titre » over a turn a case played, and the way from « En faire un cas » to the tab.
import { onCaseSaved, registerOpenView } from "./agent-case-form.js";
import { t } from "./i18n.js";

const RETRY_MS = 5000; // at most one read every few seconds: the chat is drawn at each event

const titles = new Map(); // case id → title
let triedAt = 0;

registerOpenView((caseId) => window.location.assign(`/evaluation?case=${encodeURIComponent(caseId)}`));
onCaseSaved((saved) => titles.set(saved.id, saved.title_text));

/** « Cas : titre » before a case run's turn, or null; its id until the title is read. */
export function caseBadge(caseId) {
  if (!caseId) return null;
  const badge = document.createElement("span");
  badge.className = "ae-badge";
  badge.dataset.caseId = caseId;
  write(badge);
  if (!titles.has(caseId) && Date.now() - triedAt > RETRY_MS) {
    triedAt = Date.now();
    readTitles();
  }
  return badge;
}

function write(badge) {
  const id = badge.dataset.caseId;
  badge.textContent = t("main.agent_eval.badge", { title: titles.get(id) ?? id });
}

async function readTitles() {
  try {
    const response = await fetch("/api/agent_eval/cases");
    if (!response.ok) return;
    const listing = await response.json();
    for (const found of [...listing.provided, ...listing.session]) titles.set(found.id, found.title_text);
  } catch {
    return; // the badges keep the ids; the next one tries again
  }
  for (const badge of document.querySelectorAll(".ae-badge[data-case-id]")) write(badge);
}
