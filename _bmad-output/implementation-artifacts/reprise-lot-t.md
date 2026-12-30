# Reprise du lot T après la pause du 2026-12-30

## T3 (worktree `../hl-w5`, branche `feat/t3-editeurs-tiroir`, be9589e5, pas de PR, empilée sur T2)

Code écrit, jamais vu dans un navigateur, aucun E2E joué : `static/brick-editors.js` (deux éditeurs permanents mis à jour sur place), brouillons `{text, base}` dans `store.promptDraft` et `store.memoryDrafts` copiés en `sessionStorage`, emplacement `editor` dans `detail-drawer.js`, anciennes fenêtres retirées, textes fr/en/de.

Tests joués avant le dernier correctif : garde-fous 616 réussis, 21 échecs (20 dans test_i18n et test_ui_texts, cause probable : clé YAML `off:` lue comme un booléen, renommée `brick_off`, non retesté) ; groupe mémoire, undo, guide, web : 215 réussis, 1 échec (test_web_app).

Reste :
1. Relancer ces deux groupes ; ajouter `brick-editors.js` à `PAGES["index.html"]` (tests/test_ui_texts.py) ; réécrire `test_d3_keyboard.py::test_the_two_drawers_keep_the_focus_and_give_it_back` ; tests propres à T3.
2. `tools/e2e/run_e2e.py`, pas touché : `s_system_prompt`, thème sombre (~4127), `_memory_drawer_frame`, `s_global_memory`, agent_eval (~28586, 28679, 28728), guide (~29528), `_drawer_cycle` (30279, 30391), `_unsaved_text_keeps_its_drawer`, `s_brick_panel` (32606), `_detail_drawer_keys` (32782).
3. Scénario `brick_editors`, une vérification par critère (composition par CDP `Input.imeSetComposition`, tour lent « [lent] [long] ») ; clair, sombre, projection, 390 px, clavier, trois langues, 12 briques à 1600 × 900 avec un brouillon.
4. tools/e2e/README.md, docs/guide.md (56-58), DESIGN.md (513, 1251), EXPERIENCE.md (39, 165, 241-242, 660), commentaire de floating.js, `spec-t3-*.md`, `changes/T3.md`.
5. Contrôle rapide, `git merge origin/main`, push, PR.

Pièges : nouveaux ids `system-prompt-{text,save,discard,reset,status,alert}`, `memory-{list,lost,count,confirm,clear,alert}` ; disparus `edit-system-prompt`, `edit-memory`, `drawer-*`, `memory-x`, `memory-close`. Fichiers en CRLF. À trancher en revue : « Tout effacer » défile avec le tiroir, alors qu'il restait visible en 2.9.0. Supprimer `hl-outils/tmp/T3/` à la fin, ne pas rejouer ses scripts.
