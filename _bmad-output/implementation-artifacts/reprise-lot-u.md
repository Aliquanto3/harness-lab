# Reprise du lot U après le redémarrage du 2026-12-31 (vers 13:55)

Relancer avec des agents neufs, 5 développements et 7 agents actifs au plus (le poste a saturé à 8 agents et 6 développements, avec un banc d'un autre projet). Relancer aussi la minuterie de secours et les attentes de CI.

- **U1** (hl-w1, PR 399) : revue Opus interrompue, 8353596d poussé ; détail dans le journal.
- **U8** (hl-w4, PR 401) : revue Opus interrompue, corrections du second avis en cours ; détail dans le journal.
- **U11** (hl-w7, PR 403) : revue passe 1 interrompue, fcae3886 poussé, correctif `settle()` NON TESTÉ. À jouer : test_llm_structured et garde-fous, E2E `llm_structured llm_screen llm_live`, puis `hl-outils/tmp/U11/vue.py` (écrans en, de, projection) ; écrire `## Revue`. Aucun Important trouvé à la lecture.
- **U13** (hl-w5, PR 402) : revue passe 1 à refaire depuis 28311bd9, rien de modifié. Regarder surtout la lisibilité des briques estompées à 28 % en projection et `openBrickDetail` (index -1).
- **U12** (hl-w3, PR 405, 55ea77db) : CI ROUGE (groupe 4, Ubuntu et Windows), à corriger d'abord. Second avis : 0 medium, 4 low : drapeau `revisionChanged` comparé à la valeur précédente et non à la révision connectée (mcp.js:1759) ; sélecteur actif pendant l'envoi (mcp.js:2512) ; deux boutons de reconnexion à réunir en un seul ; « Agrandir le schéma » retiré, à signaler en recette.
- **U2** (hl-w2, aa4b0ea7), **U4** (hl-w6, 084c260d), **U14** (hl-w8) : développement à finir ; détail dans le journal.
- Ensuite : U3 (après U2), U5 et U6 (après U4 ; fiche `spec-u6-tout-installer.md`, décisions validées), puis U7, U9, U10, U15.
