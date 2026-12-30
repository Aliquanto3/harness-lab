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

## T4 (worktree `../hl-w2`, branche `feat/t4-textes-structures`, c785314e, pas de PR, empilée sur T2)

Branche rouge en l'état : français au nouveau format, anglais et allemand encore à l'ancien. Aucun test ni E2E joué, rendu jamais vu dans un navigateur.

Fait : contrat `{title_text, blocks, fold}` et ses lecteurs, rendu `static/structured-text.js`, boucle d'affichage de `brickDetail`, textes français des 12 briques (51 à 140 mots visibles, aucun lien, nombre ou identifiant perdu).

Reste :
1. Anglais et allemand : `hl-outils/tmp/T4/en.txt` et `de.txt` (format de `fr.txt`), puis `apply.py`. S'ils manquent, les traduire depuis `fr.txt`.
2. `brickDetail` : l'explication après les réglages (mémoire, bouton du prompt système), une fois T3 fusionnée.
3. Tests à réaligner : test_text_accuracy.py (`_words`, trois briques courtes), test_i18n.py (`_shape`), test_content_language.py (`model_dump`), test_guide_search.py.
4. Tests à ajouter : 150 mots, ordre et titres dans les trois langues, ancien format, mot d'une section repliée, motif du gras identique en JS et en Python.
5. E2E : `_paragraphs` et les deux lectures de `.brick-explain` par `inner_text()` (~3463, 12047 : un `<details>` fermé n'y apparaît pas) ; gras, `**` non fermé, HTML tel quel, état déplié gardé ; clair, sombre, projection, 390 px, clavier.
6. Spec de story avec la liste des faits, `changes/T4.md`, contrôle rapide, fusion de main, PR.

Pièges : conflit probable avec T3 (`global_memory.yaml`, fin de `brickDetail`) ; une liste de deux points commençant par du gras s'affiche en deux cartes ; « Gain et coût » et « Limites » manquent là où l'ancien texte n'en disait rien ; contraste des titres `h3` à vérifier. Garder `hl-outils/tmp/T4/`.

## Relectures en attente (second avis fait, revue Opus à lancer, CI à relire)

| Story | PR | Commit | Second avis à transmettre au relecteur |
|---|---|---|---|
| T2 | 384 | f432522c | 0 medium. app.css:2525, une brique indisponible prend le contour de survol (DESIGN.md:1249 la veut plate) ; mcp.css:1310 et 1661, le rose gagne l'atelier MCP, absent de changes/T2.md ; app.js:1492, même nom accessible pour les deux interrupteurs ; run_e2e.py:32236, états en français seulement ; DESIGN.md:1005, tableau périmé avant T2 ; test_web_tokens.py:332, exception à la charte |
| T5 | 382 | 76ff4532 | 0 medium. model-menu.js:335, `choose()` ne relit pas `blocked` ; app.js:3218, `#cle=` porte aussi un id de modèle (validé) ; model-menu.js:201, `aria-selected` sur le modèle actif ; ordre par éditeur plus vérifié en E2E ; tests de chaînes. Vérifier « Arrêter » sans modèle précédent |
| T6 | 383 | 935d63ed | 3 medium. llm_witness.py ~150, témoin absent et mémoire insuffisante : « Télécharger » proposé, contre le critère 3 (à corriger) ; launch_app.py:104, le faux état cache ce cas ; llm.html:157, deux zones aria-live pour la même situation. Low : docs/guide.md:489 et 557 ; llm.js:2726, ancienne erreur réaffichée ; regex sensible à la casse ; monkeypatch interne |
| T8 | 385 | 342106d1 | 0 medium. rag-sheets.js:275, `icon()` non réemployé ; 117, nom accessible de la carte trop long ; test_web_tokens.py:526, bord mesuré sur `surface` et non `surface-raised` ; run_e2e.py `_sheet_grid`, collision d'identifiants possible |

Puis T11, après toutes les fusions. Ordre conseillé : revues de T2, T6, T5, T8 ; T3 ; T4.
