// B5b: a missing optional component says one plain sentence to the learner; the `uv sync …`
// command, which the session sends apart (`install_command`, never cut out of the sentence),
// sits in a closed « Pour l'installateur » detail. No command: no detail.
import { t } from "./i18n.js";

export function installDetails(command) {
  if (!command) return null;
  const details = document.createElement("details");
  details.className = "b5b-install";
  const summary = document.createElement("summary");
  summary.textContent = t("common.b5b_installer_summary");
  const code = document.createElement("code");
  code.textContent = command;
  // Review: where to run it, and why `--inexact` (it keeps the other extras installed).
  const note = document.createElement("p");
  note.textContent = t("common.b5b_installer_note");
  details.append(summary, code, note);
  return details;
}
