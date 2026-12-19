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

## Revue

### Passe 1 (2026-12-19, SHA revu fa8b71ae, CI absente)

CI de branche : aucune sur ce SHA (branche non poussée) ; elle tourne sur la PR. Base à jour (origin/main 95718e22).

- Important · high · second avis 1 · corrigé : `_mcp_lab` (run_e2e.py) lisait `a.brick-workshop-link` sans filtre ; avec la carte RAG, deux liens matchent et le mode strict de Playwright casse le scénario. Sélecteur limité à `[href="/mcp"]` ; seul usage dans run_e2e.py.
- Nit · low · second avis 2 · corrigé : le lien de la carte RAG est vérifié dans l'E2E `ponts_ateliers` (adresse `/rag`, libellé « Atelier RAG »).
- Nit · low · second avis 3 · corrigé : `test_labels_are_translated_and_addresses_identical` vérifie aussi le libellé traduit de la carte RAG (fr, en, de) ; `test_i18n` reste sur l'adresse (libellés libres).
- Nit · low · reviewer · corrigé : `data-focus-key="workshop"` du lien de carte, non qualifié, deviendrait ambigu au deuxième lien de carte ; passe à `workshop:<brique>`.
- Complexité : 0 constat.
