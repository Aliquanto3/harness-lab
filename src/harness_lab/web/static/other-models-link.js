// J7: the link a download button of a brick or of the RAG workshop gains, « Voir dans Autres
// modèles »: it opens the tab of the Modèles page with the card of that model shown (the
// card is found by its `download_target`, the same one the button posts: one download, one
// route, one state). The text is `<scope>.other_models_link` of ui.yaml (`main` or `rag`).

import { t } from "./i18n.js";

export function otherModelsLink(scope, target, name, className) {
  const link = document.createElement("a");
  link.className = className;
  link.href = `/diagnostic?cible=${encodeURIComponent(target)}#autres-modeles`;
  link.textContent = t(`${scope}.other_models_link.label`);
  if (name) link.setAttribute("aria-label", t(`${scope}.other_models_link.label_for`, { model: name }));
  link.dataset.target = target;
  return link;
}
