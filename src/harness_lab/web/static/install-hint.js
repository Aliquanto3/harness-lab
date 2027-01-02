// S13: « Installer (n Mo) » where an optional component is missing. The session sends the offer
// (`extra`, `label_text`, how the last attempt ended); no command is ever shown here.
import { t } from "./i18n.js";

// Whether this offer's installation is the job in progress (`session_state`).
export const installing = (offer, session) => session?.state === "download" && session.download_target === `extra:${offer.extra}`;

// The offer's nodes: the progress while it runs, else how the last attempt ended (with the end of
// uv's output) and the button. `onInstall(extra)` posts the intention.
export function installParts(offer, { session, onInstall, focusKey }) {
  if (!offer) return [];
  if (installing(offer, session)) {
    const progress = node("p", "install-progress", session.reason_text || t("common.in_progress"));
    progress.setAttribute("role", "status");
    return [progress];
  }
  const parts = [];
  if (offer.notice_text) parts.push(node("p", offer.restart ? "install-restart" : "install-error", offer.notice_text));
  if (offer.cause_text) parts.push(node("pre", "install-cause", offer.cause_text));
  if (offer.restart) return parts; // installed: only a new launch is left to do
  const button = node("button", "install-button", offer.label_text);
  button.type = "button";
  button.dataset.extra = offer.extra;
  button.dataset.focusKey = focusKey ?? `install-extra:${offer.extra}`;
  button.disabled = session?.state !== "idle";
  if (button.disabled && session?.reason_text) button.title = session.reason_text;
  button.addEventListener("click", () => onInstall(offer.extra));
  parts.push(button);
  // What leaves for where, before the click.
  if (offer.source_text) parts.push(node("p", "install-source", offer.source_text));
  return parts;
}

function node(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}
