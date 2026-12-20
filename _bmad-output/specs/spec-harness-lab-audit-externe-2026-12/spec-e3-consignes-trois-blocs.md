---
title: E3 - Consignes en trois blocs
status: review
lot: E
story: E3
date: 2026-12-20
---

# E3 - Consignes en trois blocs (H-10, décision 1 B)

Témoins validés par Anaël le 2026-12-20 (`docs/audit-externe/e3-consignes-temoins-2026-12-20.md`).

## Décisions d'Anaël (2026-12-20)
1. Ton et longueur des trois témoins validés (« LLM nu », « RAG », « Hooks »).
2. La phrase « L'agent tient en quelques lignes, le reste est le harnais » va dans « Pour le formateur ».
3. « À retenir » est visible tout de suite (aucun masquage avant l'envoi du prompt).
4. Structure : `brief: {see_text, do_text, remember_text}` remplace `description_text` ; `trainer_notes_text` (détail replié) ; `do_steps_text` facultatif (pour H1) ; `todo_text` inchangé (ligne « À faire » de A1).

## Réalisation
- `scenarios.py` : `ScenarioBrief`, `Scenario.brief`, `trainer_notes_text`, `do_steps_text`, propriété `full_text` (les trois blocs et les notes, pour les tests). `description_text` disparaît ; la charge utile `scenario_changed.program` (et `ScenarioEntry`, `trace/catalog.py`) porte `brief`, `trainer_notes_text`, `do_steps_text`, après remplissage de `{candidates}` et `{keep}`.
- `content/scenarios.yaml` et surcouches `en`, `de` : les 32 scénarios migrés. Consigne de 69 à 120 mots en français (69 à 105 en anglais, 68 à 105 en allemand), lexique B2. Réglages, notes d'animation, secours de rejeu et limites du petit modèle dans `trainer_notes_text`.
- `app.js` (`renderScenarioInfo`) : la bulle `scenario-info` montre trois blocs titrés (`main.scenario.e3_*_title` dans `ui.yaml`, fr, en, de) puis un `<details>` « Pour le formateur » fermé par défaut ; nœuds DOM et `textContent`. Styles dans `app.css`.
- Tests réalignés : `test_scenarios`, `test_program`, `test_content_language`, `test_i18n` (lisent `full_text`) ; nouveau test de bornes de mots, de blocs non vides, d'absence de `description_text` et de termes bannis du lexique B2. E2E : `content_language` et `rag_rerank` lisent `brief`.

## Reports
- `do_steps_text` n'est renseigné pour aucun scénario (H1 l'ajoutera) ; le mode formateur (H4) affichera `trainer_notes_text` hors de la bulle.
- L'E2E `rag_rerank` échoue dans un worktree sans modèle d'embedding ni index (environnement, sans lien avec E3) : ses vérifications de consigne passent.
