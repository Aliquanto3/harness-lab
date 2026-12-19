# Story A4 : Ponts entre le programme et les ateliers

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (A4), constat H-09. Statut : review.

## Attendu

- Fin de la consigne (bulle « i ») : « Pour aller plus loin : <lien> », pour LLM nu (`/llm`), RAG (`/rag`), MCP complet (`/mcp`) et Hooks (`/security`), en fr, en, de.
- Contrat : champ `further_links` de `content/scenarios.yaml`, liste de `{label_text, href}` (modèle `WorkshopLink`, `bricks/contract.py`) ; `href` identique dans les surcouches, `label_text` traduit. Transmis par `ScenariosContent.payload()` (`further_links`, liste vide sinon). Pour E3 et H1.
- Carte RAG : champ `workshop_link` de `content/bricks/rag.yaml` (même modèle), transmis dans `BrickState.workshop_link`, rendu par le style `brick-workshop-link`.
- Texte neuf : `main.scenario.a4_further_label` (ui.yaml fr, en, de).
- « Retour au Harnais » : existe déjà, c'est le lien « Harnais » de la barre commune (`site-nav`, identique sur les pages, imposé par `test_web_app`). Aucun second lien ajouté.

## Tests

- `tests/test_scenario_links.py` : chaque lien (scénarios et carte RAG, 3 langues) vise une route GET de l'application ; libellés traduits ; payload ; lien « Harnais » sur les quatre ateliers. `tests/test_i18n.py` réaligné (adresses identiques, libellés libres).
- E2E `ponts_ateliers` (non lancé ici) : lien en fin de consigne de LLM nu, ouverture de `/llm`, retour par « Harnais » depuis chaque atelier.

## Reports

- Seuls les scénarios nommés portent le pont ; `rag_rerank`, `rag_agentic`, `mcp_lazy` n'en ont pas.
