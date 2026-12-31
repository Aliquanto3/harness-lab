# Reprise du lot U après le redémarrage du 2026-12-31 (vers 13:55)

Relancer avec des agents neufs, 5 développements et 7 agents actifs au plus (le poste a saturé à 8 agents et 6 développements, avec un banc d'un autre projet). Relancer aussi la minuterie de secours et les attentes de CI.

- **U1** (hl-w1, PR 399) : revue Opus interrompue, 8353596d poussé ; détail dans le journal.
- **U8** (hl-w4, PR 401) : revue Opus interrompue, corrections du second avis en cours ; détail dans le journal.
- **U11** (hl-w7, PR 403) : revue passe 1 interrompue, fcae3886 poussé, correctif `settle()` NON TESTÉ. À jouer : test_llm_structured et garde-fous, E2E `llm_structured llm_screen llm_live`, puis `hl-outils/tmp/U11/vue.py` (écrans en, de, projection) ; écrire `## Revue`. Aucun Important trouvé à la lecture.
- **U13** (hl-w5, PR 402) : revue passe 1 à refaire depuis 28311bd9, rien de modifié. Regarder surtout la lisibilité des briques estompées à 28 % en projection et `openBrickDetail` (index -1).
- **U12** (hl-w3, PR 405, 55ea77db) : CI ROUGE (groupe 4, Ubuntu et Windows), à corriger d'abord. Second avis : 0 medium, 4 low : drapeau `revisionChanged` comparé à la valeur précédente et non à la révision connectée (mcp.js:1759) ; sélecteur actif pendant l'envoi (mcp.js:2512) ; deux boutons de reconnexion à réunir en un seul ; « Agrandir le schéma » retiré, à signaler en recette.
- **U2** (hl-w2, aa4b0ea7), **U4** (hl-w6, 084c260d), **U14** (hl-w8) : développement à finir ; détail dans le journal.
- Ensuite : U3 (après U2), U5 et U6 (après U4 ; fiche `spec-u6-tout-installer.md`, décisions validées), puis U7, U9, U10, U15.

## Détail U2 (aa4b0ea7, sans PR)
Code des 5 critères fini, 3 langues. Reste : E2E du bandeau pendant un tour (`.d2-undo-box` absent à la mesure : délai de 10 s ou vrai défaut, à trancher) ; contrôle Ollama « Cache KV » jamais passé ; spec, PR, contrôle rapide. À rejouer : pytest `test_context_window_setting test_compression_variants` et le compte de clés (33) ; E2E `effacement_annulable context_window bare_llm brick_colours system_prompt h5 linked_view barre_du_bas`, puis `rag rag_rerank`. Rendu à l'œil non fait.

## Détail U4 (084c260d, sans PR)
Code, textes et tests écrits, main fusionné. D'abord : dernière passe E2E en échec dès `diagnostic` (« Test réussi » absent), puis `linked_view h5 ui_language barre_du_bas` (« Envoyer » désactivé) : charge du poste, fusion ou régression ? Journal `hl-outils/tmp/U4/e5.log` ; rejouer sur un poste calme avant de conclure. À jouer : `h5 linked_view barre_du_bas ui_language model_search model_switch model_menu local_server model_catalog cache_module` ; pytest `test_model_menu_ui test_web_app test_cli_diagnostic test_rag_lab_embeddings` et garde-fous. Recette : fournisseur absent de la barre (survol seulement) ; modèles cloud indisponibles gardés au menu avec leur raison.

## CI de U12
`tests/test_web_tokens.py::test_static_files_w…` : `rgb(` écrit en dur dans `pages.css` (fond de `.hl-dialog`), à remplacer par une variable de `tokens.css`.

## Détail U1 (8353596d)
Revue passe 1 FINIE : 0 Important, 1 nit corrigé. Reste seulement : CI de 8353596d, et E2E `glossary guide_question harness_map` jamais rejoués ; puis fusion. Défaut antérieur (medium) à traiter en correctif à part ou dans U15 : à 390 px, la barre du haut sur 3 lignes couvre l'en-tête et « Fermer » du glossaire.

## Détail U8 (c32c0982)
Revue passe 1 interrompue : le medium (« Ralenti » non annoncé) est corrigé avec son E2E, 866 tests verts avant la fusion de main. Reste : E2E `llm_transfo_film` (ReadTimeout au passage en allemand, suite non jouée) et `llm_loop` (« OUTPUT, token de fin tiré » en échec, à rejouer sur main s'il persiste) ; contrôle rapide ; allemand en projection à l'œil ; compléter `## Revue` avec ces deux échecs ; CI de c32c0982.

## Détail U14 (631e34fc, sans PR)
Textes, CSS, tests et E2E écrits. Un échec E2E (allemand, pas 2, 798 px pour 768) corrigé mais NON vérifié. À jouer : `llm_screen llm_loop llm_transfo_film`, captures 1366 × 768 et 390 px, contrôle rapide, reprendre c32c0982 de U8, puis PR empilée sur 401. Captures non suivies (98 fichiers) laissées dans hl-w8 : restes d'E2E, à ne pas commiter.

## Proposé pour REVIEW.md
Annonce au lecteur d'écran liée à un état : la tester aussi quand on atteint cet état à la main (curseur, Suivant, Précédent).
