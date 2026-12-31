# Run autonome du lot T : retours d'Anaël du 2026-12-30

Spec : `_bmad-output/specs/spec-harness-lab-retours-2026-12-30/` (`SPEC.md`, `stories.yaml`, 11 stories), constats et maquette dans
`docs/retours-2026-12-30/`. Base : `main` be46e51a (v2.9.0). État sur la branche `chore/etat-run-2026-12-30` (worktree
`../hl-etat`), jamais dans une PR de story. Lot S terminé : `run-autonome-lot-s-2026-12-29.md`. Run J à Q en pause :
`run-autonome-j-q-2026-12-20.md`, à reprendre après ce lot.

## Périmètre

| Périmètre | Epics | Note |
|---|---|---|
| Dans le run | Lot T (T1 à T11) | T11 : release publiée seulement après accord d'Anaël |
| Hors run | Lots J à Q, lot I | en pause |

Au plus 3 stories en développement à la fois (SPEC) ; 8 agents actifs au plus ; un seul E2E à la fois.

## Règles

- Chaîne : `dev-story` → PR poussée (la CI part) → `second-avis` → `reviewer` avec l'état de la CI → CI verte → fusion en squash, `MERGED` vérifié. ★ : dev sur Opus.
- Fusion autorisée par Anaël (lancement du run, 2026-12-30) quand la revue et la CI sont vertes. Release : demander d'abord.
- Consignes communes aux agents : `../hl-outils/consignes.md`. Verrou E2E : `../hl-outils/e2e_lock.py`. Journal : `../hl-outils/j.sh`. Fusion : `../hl-outils/fusion.sh`.
- Mise à jour d'une branche par `git merge origin/main`, jamais de push forcé.
- Poste : portable Dumas (Ryzen 7 5800H, 31 Go). RAM libre et pool non paginé relevés avant chaque lancement ; pool au-delà de 6 Go : journaliser et prévenir. Worktrees `../hl-w1` à `hl-w5` réutilisés d'une story à l'autre.
- Quota : lire `~/.claude/cost-kit/quota.json` avant chaque lancement.
- Suite complète : la CI de branche (Windows et Ubuntu). Local : contrôle rapide, tests ciblés, E2E nommés.
- Arrêt seulement pour une décision de produit ou une ressource à activer, avec notification ; le reste avance. Minuterie de secours toujours en fond.

## Contrats partagés en cours

Ceux du SPEC, section « Contrats partagés ».

## Recettes à faire par Anaël

Cahier : `docs/recette/cahier-recette-lot-t-2026-12-30.html`.

## Récapitulatif (2026-12-31)

**Résultat** : les 11 stories (T1 à T11) et un correctif né du parcours complet (T12) sont sur `main` ; version 2.10.0 publiée le 2026-12-31 (tag `v2.10.0` sur 82acc34b, CI de `main` verte, accord d'Anaël).

**Mesures** : parcours complet de 123 scénarios en 26 tranches (23:47 à 00:49, avec d'autres agents) : 4 261 vérifications réussies, 17 en échec dans 4 scénarios. Bouton du modèle : vrai défaut de T5, corrigé (T12). `model_catalog` : vert deux fois seul. `security_module` et `iam` : non reproduits, cause non établie. Lots 5, 7, 8, 13 et 17 rejoués sur `main` après T12 : 764 vérifications, 0 échec. Une session coupée deux fois (redémarrage à 21:12, coupure vers 21:46, reprise à 23:13) : aucun travail perdu.

**Défauts connus, antérieurs au lot sauf mention**
- ~~Prompt système enregistré pendant « Évaluer l'agent » : écrasé.~~ Constat faux, rejoué le 2026-12-31 : l'enregistrement est refusé avec son motif, le texte tapé est gardé.
- Prompt système enregistré vide : le texte par défaut est remis (voulu, comme en 2.9.0) ; seul le message est trompeur (fiche `spec-harness-lab-corrections-2-10`).
- Barre du bas à 840-911 px (zoom 150 %) : scénario et nom du modèle illisibles. Allemand : la page défile de 18 px à 840 px (menu d'affichage de la barre du haut) ; la barre du haut déborde en projection dans certains ordres de scénarios.
- Atelier trop étroit à 390 px. Page Diagnostic : cause brute du fournisseur sous le message.
- T12 : avec un volet lié ou en projection, « Réinitialiser » se réduit à « ⟲ » et la légende de la jauge disparaît plus tôt.
- T6 : mémoire libérée dans un autre onglet, le bouton de téléchargement attend le prochain état.
- T3, futur déploiement cloud : horloge du navigateur en retard, un brouillon tapé juste après « Réinitialiser » peut se perdre au rechargement.
- E2E : `model_switch` échoue après `clavier_lecteur` (ordre). GIF et vidéo du README anciens.

**Reste à Anaël** : recette dans `docs/recette/cahier-recette-lot-t-2026-12-30.html` (23 cas), plus la barre du bas de T12 avec un volet lié et au vidéoprojecteur ; ensuite reprise des lots J à Q.

## Brief

- **Tâche du run** : « Lance le run autonome du lot T d'après le SPEC et stories.yaml, décisions validées. Suis run-autonome.md du kit et limites-poste.md. Fusionne chaque story quand sa revue et sa CI sont vertes. Ne m'arrête que pour une décision de produit ou une ressource à activer, et demande-moi avant de publier la release. »
- **Reprise** : relire ce fichier, `reprise-lot-t.md` (pause du 2026-12-30), `../hl-outils/consignes.md`, puis `gh pr list` et `git worktree list`.

## Sprint 1 — Lot T

| Vague | Stories en parallèle | Après | Fichiers |
|---|---|---|---|
| V0 | T1 · T6 · T7 · T9 · T10 | — | T1 app.js (briques) ; T6 llm.js ; T7 rag-sheets.js, rag.css ; T9 mcp.js ; T10 models/cloud_*.py |
| V1 | T2 ★ · T5 ★ · T8 | T2 ← T1 ; T8 ← T7 | T2 app.js, app.css, detail-drawer.js ; T5 model-menu.js, app.js (barre) ; T8 rag-sheets.js, rag.css |
| V2 | T3 ★ | T3 ← T2 | app.js, index.html |
| V3 | T4 | T4 ← T3 | bricks/contract.py, content/bricks |
| V4 | T11 (mixte) | T11 ← T1, T2, T3, T4, T5, T6, T7, T8, T9, T10 | docs/ |

## Journal

- 2026-12-30 18:12 · run · décision · run du lot T lancé sur main be46e51a ; portable Dumas, 18,3 Go libres, pool 1,46 Go, quota vert (7 jours : 15 %) ; T1, T7, T9 d'abord, puis T10, T6, T5 · be46e51a
- 2026-12-30 18:12 · T1 · dev · lancé (Sonnet), sans cadrage · be46e51a
- 2026-12-30 18:12 · T7 · dev · lancé (Opus), sans cadrage · be46e51a
- 2026-12-30 18:12 · T9 · dev · lancé (Opus), sans cadrage · be46e51a
- 2026-12-30 18:19 · T1 · dev · fini, 407 tests ciblés, 198 vérifications E2E · 20ad00d5
- 2026-12-30 18:19 · T1 · PR · #378 ouverte · 20ad00d5
- 2026-12-30 18:19 · T1 · second-avis · lancé (Haiku) · 20ad00d5
- 2026-12-30 18:19 · T5 · dev · lancé (Opus), sans cadrage · be46e51a
- 2026-12-30 18:23 · T1 · second-avis · 0 medium, 4 low ; revue dès la fin de la CI · 20ad00d5
- 2026-12-30 18:30 · T9 · dev · fini, 820 tests ciblés, 124 vérifications E2E · bcfda888
- 2026-12-30 18:30 · T9 · PR · #379 ouverte · bcfda888
- 2026-12-30 18:30 · T9 · second-avis · lancé (Haiku) · bcfda888
- 2026-12-30 18:30 · T10 · dev · lancé (Sonnet), sans cadrage · be46e51a
- 2026-12-30 18:34 · T9 · second-avis · 2 medium (réponse sans liste bloquée sur « attendue », éléments cliquables avant l'étape), 4 low ; revue dès la fin de la CI · bcfda888
- 2026-12-30 18:35 · T1 · CI · verte avant revue · 20ad00d5
- 2026-12-30 18:35 · T1 · review · lancé (Opus) · 20ad00d5
- 2026-12-30 18:40 · T7 · dev · fini, 593 tests ciblés, 227 vérifications E2E · 9fb4392b
- 2026-12-30 18:40 · T7 · PR · #380 ouverte · 9fb4392b
- 2026-12-30 18:40 · T7 · second-avis · lancé (Haiku) · 9fb4392b
- 2026-12-30 18:40 · T6 · dev · lancé (Sonnet), sans cadrage · be46e51a
- 2026-12-30 18:43 · T10 · dev · fini, tests ciblés cloud et garde-fous verts, 141 vérifications E2E · d05480f6
- 2026-12-30 18:43 · T10 · PR · #381 ouverte · d05480f6
- 2026-12-30 18:43 · T10 · second-avis · lancé (Haiku) · d05480f6
- 2026-12-30 18:45 · T10 · second-avis · 1 high (le message brut de Google, « retry in 41s », suit le nouveau message), 2 medium, 4 low ; revue dès la fin de la CI · d05480f6
- 2026-12-30 18:47 · T7 · second-avis · 0 medium, 5 low ; revue dès la fin de la CI · 9fb4392b
- 2026-12-30 18:48 · T7 · CI · rouge (test_pictograms : « ✕ » dans rag.html, ubuntu) · 9fb4392b
- 2026-12-30 18:48 · T7 · review · lancé (Opus), corrige d'abord la CI · 9fb4392b
- 2026-12-30 18:48 · T9 · CI · verte avant revue · bcfda888
- 2026-12-30 18:48 · T9 · review · lancé (Opus) · bcfda888
- 2026-12-30 19:01 · T9 · review · passe 1 (Opus) : 0 Important, 3 low non corrigés · bcfda888
- 2026-12-30 19:01 · T9 · CI · verte · bcfda888
- 2026-12-30 19:01 · T9 · fusion · PR #379 MERGED · d1e7050d
- 2026-12-30 19:01 · T9 · recette · serveur public réel : largeur d'une colonne « Aucun » ; second serveur, changement de langue en relecture ; sombre et projection · -
- 2026-12-30 19:03 · T1 · review · passe 1 (Opus) : 1 medium corrigé (anneau de focus invisible en sombre), 2 low corrigés ; correctif CSS d'une règle testé en E2E, pas de passe 2 · 99ccb3c9
- 2026-12-30 19:03 · T1 · capitalisation · Proposé pour REVIEW.md : nouveau bouton, l'atteindre par Tab en clair et en sombre (règle :focus-visible avec --color-focus) · -
- 2026-12-30 19:03 · T2 · dev · lancé (Opus), sans cadrage, empilé sur la branche de T1 · 99ccb3c9
- 2026-12-30 19:03 · T10 · CI · verte avant revue · d05480f6
- 2026-12-30 19:03 · T10 · review · lancé (Opus) · d05480f6
- 2026-12-30 19:13 · T10 · review · passe 1 (Opus) : 1 high et 1 medium corrigés (texte brut du fournisseur ; avertissement absent de la fenêtre du sélecteur), 2 low corrigés ; passe 2 sur le correctif lancée (Sonnet, avec E2E) · ae353d5d
- 2026-12-30 19:13 · T10 · capitalisation · Proposé pour REVIEW.md : champ ajouté à l'avertissement cloud, l'afficher dans openWarning et openCloudWarning ; message qui déconseille d'attendre, ne pas y ajouter le texte brut du fournisseur et affirmer le message entier · -
- 2026-12-30 19:13 · T10 · recette · vrai refus « limit: 0 » de Google (clé d'Anaël) et liste des modèles Google · -
- 2026-12-30 19:16 · T7 · review · passe 1 (Opus) : 1 medium et 2 low corrigés (pictogramme, sens en/de du titre de conformité, coût de mise à jour du découpage) ; textes et icône seuls, pas de passe 2 · cd39cc70
- 2026-12-30 19:16 · T7 · capitalisation · Proposé pour REVIEW.md : un texte qui décrit ce que fait l'atelier se vérifie contre la fonction qui l'exécute ; un niveau traduit se relit seul en en et de · -
- 2026-12-30 19:16 · T7 · recette · relire les 58 accroches et les cases de coût, ouvrir une fiche de chaque famille · -
- 2026-12-30 19:19 · T1 · CI · verte · 99ccb3c9
- 2026-12-30 19:19 · T1 · fusion · PR #378 MERGED · 6a2812de
- 2026-12-30 19:21 · T10 · review · passe 2 (Sonnet) : 0 Important, 181 vérifications E2E ; connu : la page Diagnostic montre la cause brute du fournisseur sous le message · ae353d5d
- 2026-12-30 19:31 · T6 · dev · fini, 683 tests ciblés, 277 vérifications E2E · 935d63ed
- 2026-12-30 19:31 · T6 · PR · #383 ouverte · 935d63ed
- 2026-12-30 19:31 · T6 · second-avis · lancé (Haiku) · 935d63ed
- 2026-12-30 19:31 · T8 · dev · lancé (Sonnet), sans cadrage, empilé sur la branche de T7 · cd39cc70
- 2026-12-30 19:33 · T10 · CI · verte · ae353d5d
- 2026-12-30 19:33 · T10 · fusion · PR #381 MERGED · ef412b38
- 2026-12-30 19:33 · T6 · second-avis · 3 medium (téléchargement proposé sans la mémoire, faux serveur E2E qui cache ce cas, deux annonces), 4 low ; revue dès la fin de la CI · 935d63ed
- 2026-12-30 19:36 · T2 · dev · fini, 688 tests ciblés, 17 scénarios E2E · f432522c
- 2026-12-30 19:36 · T2 · PR · #384 ouverte · f432522c
- 2026-12-30 19:36 · T2 · second-avis · lancé (Haiku) · f432522c
- 2026-12-30 19:36 · T2 · recette · rose d'une brique allumée au vidéoprojecteur ; mot « Contexte » seul dans le bandeau · -
- 2026-12-30 19:36 · T3 · dev · lancé (Opus), sans cadrage, empilé sur la branche de T2 · f432522c
- 2026-12-30 19:37 · T5 · dev · fini, 733 tests ciblés, E2E verts · 76ff4532
- 2026-12-30 19:37 · T5 · PR · #382 ouverte · 76ff4532
- 2026-12-30 19:37 · T5 · second-avis · lancé (Haiku) · 76ff4532
- 2026-12-30 19:37 · T5 · recette · vrai modèle local chargé puis « Arrêter » ; menu en projection et en sombre ; modèle sans clé · -
- 2026-12-30 19:37 · run · report · E2E projection_pages : 10 débordements en allemand après cloud_catalog, préexistants sur main ; à regarder au parcours final · -
- 2026-12-30 19:37 · T7 · CI · verte · cd39cc70
- 2026-12-30 19:37 · T7 · fusion · PR #380 MERGED · a09b6991
- 2026-12-30 19:40 · T5 · second-avis · 0 medium, 5 low ; revue dès la fin de la CI · 76ff4532
- 2026-12-30 19:41 · T2 · second-avis · 0 medium, 6 low (survol d'une brique indisponible, même nom pour les deux interrupteurs, rose propagé à l'atelier MCP…) ; revue dès la fin de la CI · f432522c
- 2026-12-30 19:43 · T8 · dev · fini, 788 tests ciblés, 233 vérifications E2E · 342106d1
- 2026-12-30 19:43 · T8 · PR · #385 ouverte · 342106d1
- 2026-12-30 19:43 · T8 · second-avis · lancé (Haiku) · 342106d1
- 2026-12-30 19:43 · T8 · recette · vocabulaire des étiquettes d'étape (fr/de), couleurs et densité de la grille · -
- 2026-12-30 19:43 · T4 · décision · lancée avant T3 : la dépendance ne tient qu'à brickDetail (app.js) ; contrat, lecteurs et textes d'abord, ordre du tiroir après la fusion de T3 · f432522c
- 2026-12-30 19:43 · T4 · dev · lancé (Opus), sans cadrage, empilé sur la branche de T2 · f432522c
- 2026-12-30 19:46 · T8 · second-avis · 0 medium, 4 low ; revue dès la fin de la CI · 342106d1
- 2026-12-30 19:47 · run · décision · pause demandée par Anaël (besoin de la mémoire du PC) : aucun nouveau lancement, T3 et T4 commitent et s'arrêtent ; T2, T5, T6, T8 attendent leur revue · -
- 2026-12-30 19:50 · T3 · dev · en pause, code écrit et poussé, tests et E2E à finir ; détail dans reprise-lot-t.md · be9589e5
- 2026-12-30 19:51 · T4 · dev · en pause, contrat, rendu et français poussés, anglais et allemand à appliquer ; détail dans reprise-lot-t.md · c785314e
- 2026-12-30 19:51 · run · blocked · pause complète à la demande d'Anaël, reprise sur son signal · -
- 2026-12-30 20:16 · run · décision · reprise à la demande d'Anaël ; 13,2 Go libres, pool 2,41 Go, quota 16 % · a09b6991
- 2026-12-30 20:16 · T2 · CI · verte avant revue · f432522c
- 2026-12-30 20:16 · T5 · CI · verte avant revue · 76ff4532
- 2026-12-30 20:16 · T6 · CI · verte avant revue · 935d63ed
- 2026-12-30 20:16 · T8 · CI · verte avant revue · 342106d1
- 2026-12-30 20:16 · T2 · review · lancé (Opus) · f432522c
- 2026-12-30 20:16 · T5 · review · lancé (Opus) · 76ff4532
- 2026-12-30 20:16 · T6 · review · lancé (Opus) · 935d63ed
- 2026-12-30 20:16 · T8 · review · lancé (Opus) · 342106d1
- 2026-12-30 20:16 · T3 · dev · relancé (Opus, agent neuf) · be9589e5
- 2026-12-30 20:16 · T4 · dev · relancé (Opus, agent neuf) · c785314e
- 2026-12-30 20:25 · T8 · review · passe 1 (Opus) : 1 medium corrigé (filtre muet sur « chunking » et les noms des autres onglets), 4 low corrigés ; passe 2 sur le correctif lancée (Sonnet) · 79899fc6
- 2026-12-30 20:25 · T8 · recette · « Vectorisation » et « Reclassement » s'écartent du glossaire français (« Embedding », « Reranking ») · -
- 2026-12-30 20:25 · T2 · review · passe 1 (Opus) : 0 Important, aucun correctif ; relue et testée fusionnée avec main ; report : citer le rose de l'atelier MCP dans changes/T2.md (T11) · f432522c
- 2026-12-30 20:25 · T2 · CI · verte · f432522c
- 2026-12-30 20:25 · T2 · fusion · PR #384 MERGED · c7335f9c
- 2026-12-30 20:29 · T5 · review · passe 1 (Opus) : 1 medium et 1 low corrigés (focus perdu et Échap muet après un clic dans une marge ; « aucun modèle » affiché quand la liste n'a pas pu être relue), 4 nit corrigés ; passe 2 sur le correctif lancée (Sonnet) · 6fb1d19e
- 2026-12-30 20:29 · T5 · capitalisation · Proposé pour REVIEW.md : panneau flottant, Échap le ferme aussi après un clic sur un texte du panneau et depuis son bouton ; un clic dedans ne fait jamais tomber le focus sur la page · -
- 2026-12-30 20:29 · T8 · review · passe 2 (Sonnet) : 0 constat, fusion à la CI verte · 79899fc6
- 2026-12-30 20:33 · T6 · review · passe 1 (Opus) : 3 medium et 2 low corrigés (refus mémoire avant l'absence, faux état E2E, annonces en double, ancienne erreur, guide) ; passe 2 sur le correctif lancée (Sonnet) · 6f09a04d
- 2026-12-30 20:33 · T6 · capitalisation · Proposé pour REVIEW.md : un faux état E2E (launch_app.py) change une entrée, jamais le résultat du contrôle testé · -
- 2026-12-30 20:33 · T6 · recette · étape 1 sans le témoin : lancer, arrêter, relancer le vrai téléchargement ; connu : mémoire libérée dans un autre onglet, le bouton attend le prochain état · -
- 2026-12-30 21:14 · run · blocked · PC redémarré à 21:12 : quatre agents coupés, aucun travail perdu ; 22,3 Go libres, pool 0,75 Go · -
- 2026-12-30 21:14 · T8 · CI · verte · 79899fc6
- 2026-12-30 21:14 · T8 · fusion · PR #385 MERGED · 005b218e
- 2026-12-30 21:14 · T5 · CI · verte, passe 2 relancée · 6fb1d19e
- 2026-12-30 21:14 · T6 · CI · verte, passe 2 relancée · 6f09a04d
- 2026-12-30 21:14 · T3 · dev · relancé après redémarrage (E2E en cours d'écriture) · d0c5b509
- 2026-12-30 21:14 · T4 · dev · relancé après redémarrage (7 commits à pousser) · 3a071987
- 2026-12-30 21:16 · T5 · review · passe 2 (Sonnet) : 0 constat ; T2 et T5 jouées ensemble, 171 vérifications E2E · 6fb1d19e
- 2026-12-30 21:16 · T5 · CI · verte · 6fb1d19e
- 2026-12-30 21:16 · T5 · fusion · PR #382 MERGED · 03a97262
- 2026-12-30 21:24 · T4 · dev · fini, 899 tests ciblés, 387 vérifications E2E · 56865ed6
- 2026-12-30 21:24 · T4 · PR · #386 ouverte · 56865ed6
- 2026-12-30 21:24 · T4 · second-avis · lancé (Haiku) · 56865ed6
- 2026-12-30 21:24 · T4 · recette · tiroirs RAG, MCP et Mémoire globale ; relire l'anglais et l'allemand · -
- 2026-12-30 21:29 · T6 · review · passe 2 (Sonnet) : 0 constat, 134 vérifications E2E · 6f09a04d
- 2026-12-30 21:29 · T6 · CI · verte · 6f09a04d
- 2026-12-30 21:29 · T6 · fusion · PR #383 MERGED · 10e97eaa
- 2026-12-30 21:29 · T11 · décision · commencée avant la fin de T3 et T4 : cahier de recette et guide des stories fusionnées ; T3, T4, captures et version complétés ensuite · -
- 2026-12-30 21:29 · T11 · dev · lancé (Sonnet), sans cadrage · 10e97eaa
- 2026-12-30 21:31 · T4 · second-avis · 1 medium (texte de la mémoire en avance sur T3, voulu : pas de release entre les deux), 3 low (titre vide accepté, titres non cherchés, couleur des titres) ; revue dès la fin de la CI · 56865ed6
- 2026-12-30 21:35 · T11 · dev · première partie finie : cahier de 23 cas, guide et modèles ; reste T3 et T4 après fusion, captures, version · de4c3171
- 2026-12-30 21:35 · T11 · PR · #388 en brouillon · de4c3171
- 2026-12-30 21:40 · T3 · CI · rouge (test_security_page : « brouillon » interdit dans tout ui.yaml, ubuntu) · 29dff9ef
- 2026-12-30 21:46 · T3 · dev · fini, brouillons effacés par Réinitialiser et Tout effacer, brick_editors 74/74 · 7b44643f
- 2026-12-30 21:46 · T3 · PR · #387 ouverte, CI rouge corrigée · 7b44643f
- 2026-12-30 21:46 · T3 · second-avis · lancé (Haiku) · 7b44643f
- 2026-12-30 21:46 · T3 · recette · place de Tout effacer en bas d'une longue liste ; Réinitialiser efface les brouillons · -
- 2026-12-30 21:46 · T4 · CI · verte ; revue lancée (Opus) · 56865ed6
- 2026-12-30 23:13 · run · blocked · session coupée vers 21:46, reprise à 23:13 : aucun travail perdu ; 21,7 Go libres, pool 1,02 Go · -
- 2026-12-30 23:13 · T4 · review · passe 1 reprise · 56865ed6
- 2026-12-30 23:13 · T3 · CI · verte ; second avis repris · 7b44643f
- 2026-12-30 23:14 · T3 · second-avis · 0 high, 1 medium (portée du test « brouillon », voulue par l'orchestrateur), 5 low ; revue lancée (Opus) · 7b44643f
- 2026-12-30 23:22 · T4 · review · passe 1 (Opus) : 1 Important corrigé (deux mots introuvables par la recherche) ; correctif de textes testé, pas de passe 2 ; CI attendue · 124f7999
- 2026-12-30 23:23 · T3 · review · passe 1 (Opus) : 0 Important, 3 mineurs corrigés, 144 vérifications E2E ; intégration de T4 en local · 0f80e756
- 2026-12-30 23:23 · T3 · report · déploiement cloud : horloge du navigateur en retard, brouillon tapé juste après Réinitialiser perdu au rechargement · -
- 2026-12-30 23:23 · T3 · report · antérieur : un prompt système enregistré pendant « Évaluer l'agent » est écrasé à la fin de l'évaluation · -
- 2026-12-30 23:28 · T3 · rebase · T4 intégrée en local, 892 tests et 193 vérifications E2E ; à pousser après la fusion de T4 ; 3 captures E2E de T4 à remettre à l'état d'avant en T3 · 97ae77c3
- 2026-12-30 23:43 · T4 · CI · verte · 124f7999
- 2026-12-30 23:43 · T4 · fusion · PR #386 MERGED · badf03da
- 2026-12-30 23:44 · T3 · rebase · main (T4) intégrée, contenu vérifié identique ; captures remises en l'état ; CI relancée · efb8b274
- 2026-12-30 23:46 · run · integration-local · parcours complet lancé sur T3+T4 (123 scénarios, tranches de 5, hl-w3) · efb8b274
- 2026-12-30 23:46 · T11 · dev · seconde partie lancée (cas T3 et T4 à l'écran, guide, captures) · -
- 2026-12-31 00:03 · T3 · CI · verte · efb8b274
- 2026-12-31 00:03 · T3 · fusion · PR #387 MERGED · 2cfc0780
- 2026-12-31 00:04 · run · integration-local · parcours, 11 tranches sur 26 : bouton du modèle coupé dans la barre (T5) ; 1 échec isolé dans security_module et 1 dans iam, à attribuer · 2cfc0780
- 2026-12-31 00:04 · T12 · dev · correctif du parcours lancé (Sonnet), hl-w4 · 2cfc0780
- 2026-12-31 00:06 · T11 · dev · fini : 23 cas, T3 et T4 rejouées à l'écran, 5 captures ; documentation seule, ni second avis ni revue ; CI attendue · d915b53d
- 2026-12-31 00:06 · T11 · report · GIF et vidéo du README non refaits · -
- 2026-12-31 00:06 · T3 · report · un prompt système vide s'enregistre sans refus (voulu ? à vérifier) · -
- 2026-12-31 00:18 · T11 · CI · verte · d915b53d
- 2026-12-31 00:18 · T11 · fusion · PR #388 MERGED · 159c75ad
- 2026-12-31 00:18 · run · integration-local · parcours 17 tranches sur 26 : model_catalog en échec (« Route is already handled »), à rejouer seul · 159c75ad
- 2026-12-31 00:50 · run · integration-local · parcours complet fini : 22 tranches vertes sur 26 au moins, model_catalog rejoué seul · 159c75ad
- 2026-12-31 00:56 · run · integration-local · model_catalog rejoué seul deux fois : vert ; échec du parcours = aléa de l'outil de test (Route.fulfill) · efb8b274
- 2026-12-31 01:08 · T12 · dev · fini : bouton lisible dès 840 px, « Premier palier » ne pousse plus Réinitialiser ; security_module et iam non reproduits (aléa probable) · adcea78d
- 2026-12-31 01:08 · T12 · PR · #389 ouverte · adcea78d
- 2026-12-31 01:08 · T12 · second-avis · lancé (Haiku) · adcea78d
- 2026-12-31 01:08 · T12 · recette · barre avec un volet lié : légende de la jauge resserrée, scénario rétréci · -
- 2026-12-31 01:08 · T12 · report · antérieur : à 840-911 px (zoom 150 %), scénario et nom du modèle illisibles dans la barre ; allemand à 840 px, page qui défile de 18 px ; allemand en projection, barre du haut qui déborde · -
- 2026-12-31 01:11 · T12 · second-avis · 0 high, 4 medium à mesurer à l'écran, 3 low ; revue lancée (Opus) · adcea78d
- 2026-12-31 01:11 · run · report · leçons du lot T dans REVIEW.md, PR #390 à fusionner par Anaël · -
- 2026-12-31 01:35 · T12 · review · passe 1 (Opus) : 4 Important corrigés (débordement à 390 et 768 px, palier illisible, Réinitialiser poussé avec un volet lié, tests manquants) · 67618a27
- 2026-12-31 01:35 · T12 · recette · barre : ⟲ sans libellé jusqu'à 1800 px dans certains cas, légende de la jauge masquée plus tôt ; à juger à l'écran et au vidéoprojecteur · -
- 2026-12-31 01:35 · T12 · review · passe 2 lancée (Sonnet) · 67618a27
- 2026-12-31 02:01 · T12 · review · passe 2 (Sonnet) : 1 Important corrigé (textes perdus sans volet lié) ; règle CSS bornée et testée par 3 cas, relue par l'orchestrateur, pas de passe 3 ; CI attendue · 75650aad
- 2026-12-31 02:22 · T12 · CI · verte · 75650aad
- 2026-12-31 02:22 · T12 · fusion · PR #389 MERGED · e2b47ee6
- 2026-12-31 02:23 · T11 · PR · version 2.10.0, #391 (notes assemblées, 12 fragments) ; rejeu des lots 5, 7, 8, 13, 17 sur main lancé · e2b47ee6
- 2026-12-31 02:23 · run · integration-local · récapitulatif écrit ; reste CI de la version, rejeu, accord de release · e2b47ee6
- 2026-12-31 02:33 · run · integration-local · lots 5, 7, 8, 13, 17 rejoués sur main : 764 vérifications, 0 échec · e2b47ee6
- 2026-12-31 02:39 · run · fusion · version 2.10.0 (#391) fusionnée, MERGED vérifié ; CI de main attendue avant tout tag · 82acc34b
- 2026-12-31 02:45 · run · décision · Anaël, informé que seuls la CI de main et son accord manquaient : « continue le run jusqu'à la release » ; publication après CI verte · 82acc34b
- 2026-12-31 08:50 · run · fusion · PR #390 (REVIEW.md) fusionnée à la demande d'Anaël, MERGED vérifié · -
- 2026-12-31 08:50 · run · release · v2.10.0 publiée (tag annoté, CI de main verte) · 82acc34b
- 2026-12-31 08:50 · run · ménage · worktrees et branches locales du lot après la fusion de #392 ; fin du run · -
