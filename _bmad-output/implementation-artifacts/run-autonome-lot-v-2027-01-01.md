# Run autonome du lot V : retours d'Anaël du 2027-01-01

Spec : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md` (14 stories, D1 à D3 prises, maquettes validées). Base : `main` 1439c8d0 (2.11.0). État sur la branche `chore/etat-run-2027-01-01` (worktree `../hl-etat`), jamais dans une PR de story. Lot U terminé : `run-autonome-lot-u-2026-12-31.md`. Run J à Q en pause : `run-autonome-j-q-2026-12-20.md`.

## Périmètre

| Périmètre | Epics | Note |
|---|---|---|
| Dans le run | Lot V (V1 à V14) | V14 : recette par preuves ; la 2.12.0 n'est **pas** publiée, arrêt avant |
| Hors run | Lots J à Q, lot I | en pause |

Au plus 5 stories en développement et 7 agents actifs (poste saturé à 6 et 8 le 2026-12-31) ; deux E2E au plus, par le verrou.

## Règles

- Chaîne : `dev-story` → PR poussée (la CI part) → `second-avis` → `reviewer` avec l'état de la CI → CI verte → fusion en squash, `MERGED` vérifié. ★ : dev sur Opus. V3, V4, V7, V13 : courte fiche avant le code.
- Consignes communes aux agents : `../hl-outils/consignes.md`. Verrou E2E : `../hl-outils/e2e_lock.py`. Journal : `../hl-outils/j.sh`. CI : `../hl-outils/ci.sh`. Fusion : `../hl-outils/fusion.sh`.
- Registre : `docs/retours-2027-01-01/retours.md`, tenu ici par l'orchestrateur. États : « à faire », « codé (PR) », « fait ». **« fait » exige une capture prise sur `main` intégrée, après de vrais clics**, rangée dans `docs/retours-2027-01-01/preuves/`. Un test vert ne suffit pas.
- Mise à jour d'une branche par `git merge origin/main`, jamais de push forcé.
- Poste : portable Dumas. RAM libre et pool non paginé relevés avant chaque lancement ; pool au-delà de 6 Go : journaliser et prévenir. Worktrees `../hl-w1` à `hl-w8` réutilisés.
- Quota : lire `~/.claude/cost-kit/quota.json` avant chaque lancement.
- Suite complète : la CI de branche (Windows et Ubuntu). Local : contrôle rapide, tests ciblés, E2E nommés.
- Arrêt seulement pour une décision de produit ou une ressource à activer, avec notification. Minuterie de secours toujours en fond.

## Contrats partagés en cours

- **Couleurs des mesures** (V2 crée ; V3, V4, V5, V11 emploient) : jetons `--color-measure-duration`, `-cost`, `-energy`, `-carbon`, `-water`, plus `--color-measure-energy-fill` ; fonction `measureIcon(kind)` exportée par `static/footprint-table.js`, `kind` parmi `duration`, `cost`, `energy`, `carbon`, `water`. Aucune autre façon de colorer une icône de mesure.
- **Étapes guidées** (V7 crée ; V8, V9 emploient) : vocabulaire de la table V7 de la spec, lu dans `session/guide.py` et `app.js`.
- **Réponses d'un essai** (V13) : `GET /api/agent_eval/runs/{id}/transcript?case_id=…`, forme dans `fiche-v13.md`.

## Recettes à faire par Anaël

Quinze cas dans la section « Lot V » du cahier `docs/recette/cahier-recette-lots-t-u-2026-12-31.html` (PR 438). À juger en priorité : le confort du mode ralenti (R16) et la clarté de la page Évaluation (R29 : deux listes 1-2-3, réponses affichées deux fois).

## Récapitulatif du run (2027-01-01 13:00 au 2027-01-02)

- **Livré** : V1 à V13, plus V15 et V16 (défauts trouvés par le juge des preuves), V17 (GIF du README, demandé le 2027-01-02) et un correctif de R18. Les 33 lignes du registre sont confirmées à l'écran par un juge neuf, d'après les messages d'origine.
- **Ce que le juge a changé** : au premier passage, 25 lignes confirmées sur 29 ; quatre rouvertes, alors que les tests étaient verts. Il a aussi trouvé deux demandes sans ligne (R32, R33).
- **Non publié** : la 2.12.0, sur consigne. Les notes sont dans `changes/`.
- **Reporté** : double point dans « Cause : {cause}. » (notices RAG et garde-fous) ; page Modèles en projection à 360 px, un bouton dépasse ; deux listes sur la page Évaluation, à juger en recette ; trois phrases d'explication avec le français d'abord (`rag_lab.yaml`, `mcp_lab.yaml`).
- **Tests qui dépendent de l'ordre, sur main aussi** : `mcp_fenetres` après `mcp_lab` sans `mcp_lab_page` ; `cache_bilan` après `local_server` ; `rag_lab_chunking` sans `rag` ni `rag_rerank` ; `security_page` après `h5` et `mcp_lab`. Instables : `test_api_diagnostic_lo…` sur Ubuntu, `parcours_guide` « Masquer le parcours » (un échec, cause inconnue).

## Brief

- **Tâche du run** : « Lance le lot V en run autonome d'après _bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md (décisions D1 à D3 prises, maquettes validées). Vérifie d'abord que la CI de main est verte. Tiens à jour docs/retours-2027-01-01/retours.md : aucune ligne « fait » sans capture obtenue par de vrais clics. Arrête-toi avant de publier la 2.12.0. »
- **Reprise** : relire ce fichier, `../hl-outils/consignes.md`, puis `gh pr list` et `git worktree list`.
- **Message d'origine d'Anaël** et ses 10 captures : `../hl-outils/origine/` (hors dépôt), à donner au relecteur de V14.

## Sprint 1 — Lot V

| Vague | Stories en parallèle | Après | Fichiers |
|---|---|---|---|
| V0 | V1 · V2 ★ · V6 · V12 · V13 ★ · V10 | — | V1 app.js (guide), scenarios.yaml ; V2 footprint-table.js, tokens.css, pages.css ; V6 app.js (contexte), compression_compare.py ; V12 mcp.js ; V13 evaluation*.js, agent_eval/ ; V10 llm-transfo.js |
| V1 | V3 ★ · V5 · V11 · V7 ★ | V3 ← V2 ; V5 ← V2 ; V11 ← V2 ; V7 ← V1 | V3 bar.js ; V5 app.js (callBody) ; V11 llm.html, llm.css ; V7 guide.py, app.js, scenarios.yaml |
| V2 | V4 ★ · V8 | V4 ← V3 ; V8 ← V7 | V4 sept pages, bar.js, pages.css ; V8 scenarios.yaml |
| V3 | V9 | V9 ← V8, V13 | V9 scenarios.yaml, evaluation.js |
| V4 | V14 (mixte) | V14 ← V1, V2, V3, V4, V5, V6, V7, V8, V9, V10, V11, V12, V13 | docs/, REVIEW.md |

## Journal

- 2027-01-01 13:00 · run · décision · CI de main vérifiée : suite complète verte sur 823da3e8 (18 min, Windows et Ubuntu), 1439c8d0 n'ajoute que des documents (CI verte) ; run du lot V lancé, 13,2 Go libres, pool 2,38 Go, quota vert (7 jours : 6 %) · 1439c8d0
- 2027-01-01 13:00 · V1 · dev · lancé (Sonnet), sans cadrage · 1439c8d0
- 2027-01-01 13:00 · V2 · dev · lancé (Opus), sans cadrage · 1439c8d0
- 2027-01-01 13:00 · V6 · dev · lancé (Sonnet), sans cadrage · 1439c8d0
- 2027-01-01 13:00 · V12 · dev · lancé (Sonnet), sans cadrage · 1439c8d0
- 2027-01-01 13:00 · V13 · dev · lancé (Opus), fiche · 1439c8d0
- 2027-01-01 13:49 · V2 · dev · fini, 684 + 669 tests ciblés, 9 scénarios E2E verts · a052de31
- 2027-01-01 13:50 · V2 · PR · #424 ouverte ; second avis lancé (Haiku) · a052de31
- 2027-01-01 13:50 · V5 · décision · ajout au périmètre : en-tête de tour (chiffres encore en Sora 600, durée et coût sans icône), signalé par V2 et nommé par aucune story · -
- 2027-01-01 13:50 · V3 · dev · lancé (Opus), fiche, empilé sur la branche de V2 · a052de31
- 2027-01-01 13:50 · V13 · dev · fini, 886 tests ciblés, 8 scénarios E2E verts · b95e3b10
- 2027-01-01 13:50 · V13 · PR · #425 ouverte ; second avis lancé (Haiku) · b95e3b10
- 2027-01-01 13:50 · V13 · décision · défaut antérieur à corriger dans la revue : arguments d'outil perdus dans l'alignement avec un modèle cloud, « Écart » non marqué ; il fausse la comparaison demandée (R30) · -
- 2027-01-01 13:50 · V10 · dev · lancé (Sonnet), sans cadrage · 1439c8d0
- 2027-01-01 13:52 · V2 · second-avis · 1 medium (seuil de contraste relâché sur fonds doux), 2 low (horloge non contrôlée ; 601 à 900 px) ; revue dès la fin de la CI · a052de31
- 2027-01-01 13:54 · V13 · second-avis · 1 medium (essai arrêté : étapes montrées d'un côté seulement), 2 low ; revue dès la fin de la CI · b95e3b10
- 2027-01-01 13:55 · V12 · dev · fini, 777 + 684 tests ciblés, 277 vérifications E2E · abb85547
- 2027-01-01 13:55 · V12 · PR · #426 ouverte ; second avis lancé (Haiku) · abb85547
- 2027-01-01 13:55 · V12 · décision · les textes laissés de côté se corrigent dans la revue (« chargement paresseux » dans ui.yaml et le glossaire, « poignée de main » du RAG, journal « handshake terminé » en stateless) : la demande disait « partout » · -
- 2027-01-01 13:55 · V12 · recette · MCP à 1366 × 768 : cartes des serveurs un peu moins hautes, deux boutons « ? » côte à côte · -
- 2027-01-01 13:55 · V5 · dev · lancé (Sonnet), sans cadrage, empilé sur la branche de V2 · a052de31
- 2027-01-01 13:57 · V12 · second-avis · 5 medium (textes restés à l'ancien vocabulaire, « handshake terminé » dit en stateless), 2 low ; revue dès la fin de la CI · abb85547
- 2027-01-01 14:06 · V2 · CI · verte avant revue · a052de31
- 2027-01-01 14:06 · V2 · review · lancé (Opus) · a052de31
- 2027-01-01 14:06 · V13 · CI · verte avant revue · b95e3b10
- 2027-01-01 14:06 · V13 · review · lancé (Opus) · b95e3b10
- 2027-01-01 14:07 · V10 · dev · fini, 411 + 684 tests ciblés, E2E verts ; film de 62,4 s en Normal, mesuré · a904f3b3
- 2027-01-01 14:07 · V10 · PR · #427 ouverte ; second avis lancé (Haiku) · a904f3b3
- 2027-01-01 14:07 · V10 · recette · juger si 9 s suffisent pour lire une couche clé ; à 390 px, « Rapide » passe à la ligne · -
- 2027-01-01 14:07 · V14 · décision · réaligner docs/recette P-14 (cahier T + U) sur la durée du film de V10 · -
- 2027-01-01 14:09 · V10 · second-avis · 2 medium (« Mon texte » grisé reste vert ; projection et 390 px non contrôlés), 2 low ; revue dès la fin de la CI · a904f3b3
- 2027-01-01 14:09 · V11 · dev · lancé (Sonnet), sans cadrage, empilé sur la branche de V2, worktree hl-w9 · a052de31
- 2027-01-01 14:16 · V12 · CI · verte avant revue · abb85547
- 2027-01-01 14:16 · run · décision · 8e agent admis pour la revue de V12 (processeur 11 %, 13,6 Go libres, pool 2,72 Go ; travail de texte surtout) · -
- 2027-01-01 14:16 · V12 · review · lancé (Opus) · abb85547
- 2027-01-01 14:26 · V10 · CI · verte avant revue ; revue dès qu'une place se libère (8 agents actifs) · a904f3b3
- 2027-01-01 14:38 · V6 · dev · fini, 146 + 684 tests ciblés, E2E verts · 5f217708
- 2027-01-01 14:38 · V6 · PR · #428 ouverte ; second avis lancé (Haiku) · 5f217708
- 2027-01-01 14:38 · V6 · recette · Contexte LLM à 390 px (boutons à faire défiler en largeur) et en projection ; un résumé long avec un modèle local peut être nettement plus lent, sa limite suit le texte · -
- 2027-01-01 14:38 · V10 · review · lancé (Opus) · a904f3b3
- 2027-01-01 14:41 · V6 · second-avis · 2 medium (nom de classe encore dans un cas, coût estimé du résumé trop bas), 3 low ; revue dès la fin de la CI · 5f217708
- 2027-01-01 14:45 · V11 · dev · fini, 755 + 481 tests ciblés, E2E verts ; écart A/B de 29 px ramené sous 0,5 px · e7051803
- 2027-01-01 14:45 · V11 · PR · #429 ouverte (contient V2) ; second avis lancé (Haiku) · e7051803
- 2027-01-01 14:45 · V11 · recette · la mention « dernier » est hors du cadre et peut passer seule à la ligne · -
- 2027-01-01 14:47 · V11 · second-avis · 1 medium (A arrêté : B remonte d'une ligne), 4 low ; revue dès la fin de la CI · e7051803
- 2027-01-01 14:58 · V12 · review · passe 1 (Opus) : 5 medium (vocabulaire) et 2 nits corrigés, 193 vérifications E2E, 0 échec ; textes surtout, pas de passe 2, fusion dès CI verte · f178989e
- 2027-01-01 14:58 · V12 · capitalisation · Proposé pour REVIEW.md : texte ajouté dans un volet qui doit tenir sans défilement : le mesurer à 1366 × 768 en fr, en et de, avec un message d'état affiché · -
- 2027-01-01 14:59 · V6 · CI · verte avant revue · 5f217708
- 2027-01-01 14:59 · V6 · review · lancé (Opus) · 5f217708
- 2027-01-01 15:06 · V11 · CI · verte avant revue · e7051803
- 2027-01-01 15:06 · V11 · review · lancé (Opus) · e7051803
- 2027-01-01 15:07 · run · décision · verrou E2E porté à 2 places, dans l'ordre d'arrivée : 7 parcours en attente, V1 bloquée 41 min, processeur à 37 % ; ports libres et dossiers temporaires distincts vérifiés dans stack.py ; retour à une place si des échecs de charge apparaissent · -
- 2027-01-01 15:08 · V1 · dev · fini, 208 + 633 + 354 tests ciblés, E2E verts (scenario_suivant 58/0) · ecc23578
- 2027-01-01 15:08 · V1 · PR · #431 ouverte ; second avis lancé (Haiku) · ecc23578
- 2027-01-01 15:08 · V7 · décision · critère ajouté : une action refusée laisse toujours un bouton (trouvé par V1, modèle sans raisonnement) · -
- 2027-01-01 15:08 · V7 · dev · lancé (Opus), fiche, empilé sur la branche de V1, worktree hl-w10 · ecc23578
- 2027-01-01 15:10 · V1 · second-avis · 3 medium (seuil E2E relevé trop largement ; étape cochée par un clic pendant un tour, deux cas), 3 low ; revue dès la fin de la CI · ecc23578
- 2027-01-01 15:14 · V2 · review · passe 1 (Opus) : 1 medium (tableau d'Évaluation qui débordait de 601 à 900 px) et 2 low corrigés, 250 vérifications E2E, 0 échec ; défauts mesurés avec et sans correctif, pas de passe 2, fusion dès CI verte · f2a19476
- 2027-01-01 15:14 · V2 · capitalisation · Proposé pour REVIEW.md : tableau ou icône ajoutés dans une carte : mesurer le débordement à 601, 768 et 900 px, et l'icône sur la ligne de son nom · -
- 2027-01-01 15:14 · V5 · décision · en-tête de tour à 1920 px en projection, phrase des coûts coupée à droite (antérieur) : pris par V5 · -
- 2027-01-01 15:17 · V12 · CI · verte · f178989e
- 2027-01-01 15:17 · V12 · fusion · PR #426 MERGED · 33e902ef
- 2027-01-01 15:20 · V10 · review · passe 1 (Opus) : 3 medium corrigés (« Mon texte » grisé redevient gris ; E2E complété ; trois vitesses sur une ligne à 390 px), 218 vérifications E2E, 0 échec ; fusion dès CI verte · ecb864ab
- 2027-01-01 15:20 · V10 · recette · « Mon texte » indisponible est grisé, non vert ; à 390 px en projection, les trois vitesses peuvent passer sur deux lignes en allemand · -
- 2027-01-01 15:20 · V10 · capitalisation · Proposé pour REVIEW.md : bouton mis en couleur par son id : vérifier son état grisé, un sélecteur par id l'emporte sur la règle commune · -
- 2027-01-01 15:21 · V13 · review · passe 1 (Opus) : 3 medium corrigés (arguments cloud et « Écart » ; exécution oubliée, bloc vide ; essai arrêté dit incomplet), 44/44 vérifications E2E · 94bf59a9
- 2027-01-01 15:21 · V13 · décision · corrigés avant fusion, même branche : faute écrite à la mauvaise étape quand le modèle demande plusieurs outils d'un coup (critère de la spec), réponse retenue dite « Ne répond rien », « cancelled » affiché tel quel · -
- 2027-01-01 15:21 · V9 · décision · après les trois réponses, rien ne mène à l'étape 3 de la page Évaluation (revue V13) : la ligne d'étape guidée doit le faire · -
- 2027-01-01 15:21 · V13 · capitalisation · Proposé pour REVIEW.md : données venues d'un modèle : tester aussi le format cloud (arguments en JSON, plusieurs outils dans un même appel) ; un 404 pendant que la page est ouverte s'affiche, jamais un bloc vide · -
- 2027-01-01 15:26 · V1 · CI · verdict reçu, revue lancée (Opus) · ecc23578
- 2027-01-01 15:28 · V11 · review · passe 1 (Opus) : 1 medium corrigé (A arrêté : B gardait 30 px d'écart), 4 nits jugés, 210 vérifications E2E, 0 échec ; règle CSS couverte par l'E2E, pas de passe 2 ; fusion après V2 dès CI verte · 46576167
- 2027-01-01 15:28 · V11 · capitalisation · Proposé pour REVIEW.md : colonnes comparées côte à côte : mesurer l'alignement aussi quand l'une attend, est arrêtée ou n'a pas démarré · -
- 2027-01-01 15:29 · V3 · dev · fini, tests ciblés et 9 scénarios E2E verts · 29beff35
- 2027-01-01 15:29 · V3 · PR · #430 ouverte (contient V2) ; second avis lancé (Haiku) · 29beff35
- 2027-01-01 15:29 · V3 · recette · le plafond s'écrit seul (« 5 $ »), la maquette montrait « 0,02 $ sur 5 $ » : la spec interdit un chiffre répété ; « Où part l'argent » est replié · -
- 2027-01-01 15:29 · V4 · dev · lancé (Opus), fiche, empilé sur la branche de V3, worktree hl-w4 · 29beff35
- 2027-01-01 15:30 · V2 · CI · verte · f2a19476
- 2027-01-01 15:30 · V2 · fusion · PR #424 MERGED · c4420941
- 2027-01-01 15:30 · V5 · dev · fini, 799 + 755 tests ciblés, E2E verts ; captures non regardées par le dev · 4fbc2aa3
- 2027-01-01 15:30 · V5 · PR · #432 ouverte (contient V2) ; second avis lancé (Haiku) · 4fbc2aa3
- 2027-01-01 15:30 · V5 · recette · détail du coût entrée/sortie et méthode de l'empreinte passés en infobulle dans Orchestration : dire si cela suffit · -
- 2027-01-01 15:32 · V3 · décision · main fusionnée dans V3 (2bb0384b) et V5 (411a6c25), conflits dus à la fusion de V2 en un commit ; base commune prise à f2a19476, V5 sans aucun changement de contenu · -
- 2027-01-01 15:33 · V3 · second avis · 2 medium, 4 low, revue lancée sans attendre la CI (fusion seulement si verte) · 2bb0384b
- 2027-01-01 15:33 · V5 · second avis · 1 high, 2 medium, 3 low, revue lancée sans attendre la CI (fusion seulement si verte) · 411a6c25
- 2027-01-01 15:34 · V10 · CI · verte · ecb864ab
- 2027-01-01 15:34 · V10 · fusion · PR #427 MERGED · d94cb7d2
- 2027-01-01 15:37 · V6 · revue passe 1 · 3 medium corrigés et couverts par tests, 200 + 248 + 116 vérifications E2E, 0 échec · 337b5473
- 2027-01-01 15:37 · V6 · Proposé pour REVIEW.md · limite de sortie d'un appel payant changée : le coût annoncé avant l'envoi suit la même limite (test sur le corps envoyé) ; cause d'erreur insérée entre deux phrases : passer par messages.sentence · -
- 2027-01-01 15:37 · V6 · reporté · « Cause : {cause}. » double le point dans les notices RAG et garde-fous (main.bricks.notice_cause), préexistant · -
- 2027-01-01 15:37 · V6 · recette · figer le bandeau aussi avec la puce « volet lié » de la barre du bas, non testée · -
- 2027-01-01 15:41 · V11 · CI · verte · 46576167
- 2027-01-01 15:41 · V11 · fusion · PR #429 MERGED · 503d278b
- 2027-01-01 15:43 · V13 · corrections après revue · 3 points corrigés, 1022 tests, 90 vérifications E2E, 0 échec ; second avis sur ces corrections avant fusion · 744be4dd
- 2027-01-01 15:43 · V13 · décision · essai arrêté : ne plus écrire « Le modèle ne répond rien » avant « Tour arrêté avant la fin », confié à V9 · -
- 2027-01-01 15:46 · V13 · second avis sur corrections · 0 medium, 0 high, 4 low non bloquants ; à fusionner dès CI verte · 744be4dd
- 2027-01-01 15:57 · V6 · CI · verte · 337b5473
- 2027-01-01 15:57 · V6 · fusion · PR #428 MERGED · 8f34f5bc
- 2027-01-01 16:06 · V3 · revue passe 1 · 1 medium corrigé (« * » des économies partielles), 742 + 491 tests, 220 vérifications E2E avant la fusion de main, 0 échec ; E2E non rejoués après · b98f251a
- 2027-01-01 16:06 · V3 · décision · V14 devra prouver R03 par de vrais tours sur le faux serveur cloud (cache, surcoût, prix inconnu) : l'E2E spend_bilan part d'une réponse /api/state préparée · -
- 2027-01-01 16:06 · V3 · recette · libellés « Lecture cache » et « Écriture cache 5 min » gardés ; pied avec le plafond seul ; « Installer » sous la note ; bilan après un vrai échange cloud avec cache · -
- 2027-01-01 16:08 · V1 · revue passe 1 · 1 medium corrigé (prompts suggérés perdus sous 800 px de haut), 103 vérifications E2E sur le code final, 0 échec · c9cf76b3
- 2027-01-01 16:08 · V1 · Proposé pour REVIEW.md · élément masqué faute de place : un clic visible le ramène, il ne disparaît pas s'il a le focus, et la limite est mesurée (1366 × 768 compris), pas arrondie · -
- 2027-01-01 16:08 · V1 · recette · à 1366 × 650 la conversation fait 91 px de haut (107 avant le lot) · -
- 2027-01-01 16:10 · V5 · revue passe 1 · 2 Important corrigés (détail entrée/sortie écrit à l'écran, horloge collée à la durée), 529 tests après fusion de main, 126 vérifications E2E avant · 3b76ab91
- 2027-01-01 16:10 · V5 · à surveiller · E2E priced_estimate a échoué une fois sur « Z4 : le titre n'affiche pas (0) » (page Modèles), instable, cause non établie ; à regarder au parcours complet · -
- 2027-01-01 16:10 · V5 · recette · les deux lignes « entrée / sortie » sous le coût ; en allemand à 1366 px le « $ » d'un très petit montant passe à la ligne ; résumé à droite du titre d'étape en gras · -
- 2027-01-01 16:14 · V13 · CI · verte · 744be4dd
- 2027-01-01 16:14 · V13 · fusion · PR #425 MERGED · 025d7944
- 2027-01-01 16:23 · V3 · CI · verte · b98f251a
- 2027-01-01 16:23 · V3 · fusion · PR #430 MERGED · e8be02b7
- 2027-01-01 16:26 · V1 · CI · verte · c9cf76b3
- 2027-01-01 16:26 · V1 · fusion · PR #431 MERGED · 1b0e18b8
- 2027-01-01 16:34 · V5 · CI · verte · 3b76ab91
- 2027-01-01 16:34 · V5 · fusion · PR #432 MERGED · fe54d624
- 2027-01-01 16:36 · V7 · dev · codée, 904 tests, E2E 0 échec, PR 433 · 76f625c7
- 2027-01-01 16:36 · V7 · écart · open_page, open_map, open_spend, try_guardrail, option_off, clear_cache, approval/overflow_resolved, eval_run_ended et étape optional sans E2E (aucun scénario livré ne s'en sert) : V8 et V9 doivent les jouer par clics · -
- 2027-01-01 16:36 · V7 · recette · native_tools avec un petit modèle local ; mcp_lazy avec le réseau · -
- 2027-01-01 16:36 · V9 · décision · V8 et V9 développées en parallèle, empilées sur V7 (scénarios distincts) ; V9 porte le test « tout scénario a un parcours » et reprend V8 avant son dernier push · -
- 2027-01-01 16:43 · V7 · second avis · 0 medium, 0 high, 6 low ; revue lancée sans attendre la CI · 76f625c7
- 2027-01-01 16:49 · V4 · dev · codée, 792 tests et 311 vérifications E2E après fusion de main, 0 échec, PR 434 · 4dc44688
- 2027-01-01 16:49 · V4 · décision · nouveau module nav-fit.js (mesure de la largeur, remplace une douzaine de seuils) ; « prix inconnu » écrit dans le bouton plutôt que « 0 $ » · -
- 2027-01-01 16:49 · V4 · reporté · page Modèles en projection à 360 px : « Chercher d'autres modèles sur ce PC » dépasse de 11 à 41 px, sur main aussi ; security_page échoue joué après h5 et mcp_lab, sur main aussi · -
- 2027-01-01 16:49 · V4 · recette · barre à 1280 et 1440 px ; « Affichage » après un message ; pictogrammes d'Activité et de Glossaire · -
- 2027-01-01 16:53 · V4 · second avis · 2 medium, 3 low ; revue lancée sans attendre la CI · 4dc44688
- 2027-01-01 16:55 · MAIN · suite complète · verte avec 9 stories réunies, Windows et Ubuntu · fe54d624
- 2027-01-01 16:55 · MAIN · reporté · test_api_diagnostic_lo… (tests/test_web_app.py) a échoué une fois sur 1b0e18b8, Ubuntu : il suppose une requête rapide, l'exécuteur était lent ; vert sur le commit suivant · 1b0e18b8
- 2027-01-01 16:56 · V7 · CI · rouge, 7 échecs dans test_content_language.py (registre de test sans l'outil search_documents), corrigé pendant la revue · 76f625c7
- 2027-01-01 17:18 · V7 · revue passe 1 · 1 high (CI rouge), 2 medium, 1 low corrigés ; E2E 189 + 113, 0 échec ; second avis sur les corrections avant fusion · be11da11
- 2027-01-01 17:18 · V7 · Proposé pour REVIEW.md · volet ouvert seul à 390 px : l'élément annoncé est visible dedans (mesurer sa position), pas seulement ouvert · -
- 2027-01-01 17:18 · V7 · recette · native_tools à 390 px ; petit modèle réel qui n'appelle pas l'outil ; global_memory, vider puis Annuler ; rag en allemand, index construit ; 1366 × 650 : conversation de 102 px en fin de parcours · -
- 2027-01-01 17:20 · V7 · second avis sur corrections · 2 medium probables sur les étapes passées à la main : effet voulu (une étape peut se cocher un tour trop tôt, jamais de blocage), 4 low ; fusion dès CI verte · be11da11
- 2027-01-01 17:36 · V4 · revue passe 1 · 0 medium, 0 high, rien à corriger ; 792 tests ; E2E 124 + 225 + 210, 1 échec instable (projection_pages, held.pop, test RAG), vert au rejeu · 4dc44688
- 2027-01-01 17:36 · V4 · recette · barre à 1280 px après un vrai message, en projection et en allemand ; bilan après un modèle gratuit ou au prix inconnu · -
- 2027-01-01 17:36 · V4 · CI · verte · 4dc44688
- 2027-01-01 17:36 · V4 · fusion · PR #434 MERGED · 2e1b1c7e
- 2027-01-01 17:36 · V14 · décision · script de captures écrit dès maintenant sur main (29 lignes sur 30), rejoué sur la main finale ; seules ces dernières captures servent de preuves · -
- 2027-01-01 17:40 · V7 · CI · verte · be11da11
- 2027-01-01 17:40 · V7 · fusion · PR #433 MERGED · fcdf295e
- 2027-01-01 17:40 · V8 · décision · V7 fusionnée : commit pont 82c25325 sur feat/v7-etapes-moteur (contenu = main), à fusionner par V8 et V9 au lieu de main · 82c25325
- 2027-01-01 18:23 · V8 · dev · codée, E2E 218 + 226 + 174, 0 échec ; 1 échec security_page joué après d'autres (déjà vu sur main à V4), PR 435 · ca58b508
- 2027-01-01 18:23 · V8 · écart · compaction : les trois prompts du scénario ne débordent pas avec le faux modèle, l'E2E allonge le troisième ; débordement réel à vérifier en revue · -
- 2027-01-01 18:23 · V8 · recette · garde-fous en anglais : « Block » arrête aussi le prompt du document piégé (faux positif sur un lieu), ce qui contredit « no guardrail reacts » · -
- 2027-01-01 18:28 · V8 · second avis · 2 high, 2 medium, 3 low ; revue lancée sans attendre la CI · ca58b508
- 2027-01-01 18:28 · V8 · décision · lethal_trio : l'apprenant choisit lui-même le côté à couper, pas de bouton qui le fait à sa place ; compaction : le débordement doit arriver avec les prompts livrés, quel que soit le modèle, si le contenu du scénario le permet · -
- 2027-01-01 18:34 · V14 · essai · 28 demandes capturées par clics, hl-outils/preuves/essai ; R18 rouverte (« dernier » seul à la ligne), correction sur fix/v11-dernier-colle ; R09 et R14 à recapturer dans l'état d'Anaël · -
- 2027-01-01 18:34 · V14 · recette · le choix de version MCP ne vaut que pour le glossaire, le texte gris le dit · -
- 2027-01-01 19:12 · V14 · essai · script complet : R09, R14 (état « Mon texte »), R11 (modules 1 à 8, fin de parcours) ; R18 échoue comme attendu sans la retouche ; modules 9 à 11 à jouer avec V9 · -
- 2027-01-01 19:12 · V11 · retouche · « dernier » collé à son cadre (R18), 267 vérifications E2E, 0 échec, 21 échecs sans le correctif, PR 436 · 3e82ffae
- 2027-01-01 19:21 · RUN · pause · redémarrage du PC demandé par Anaël ; V8 (revue, hl-w2) et V9 (dev, hl-w9) priés de commiter, pousser et rendre la main ; aucun nouvel agent avant la reprise · -
- 2027-01-01 19:21 · RUN · reprise · 1) PR 436 (R18, second avis sans constat réel) : fusionner si CI verte, fusion.sh 436 V11 ; 2) PR 435 (V8) : finir les vérifications de revue, CI, fusion ; 3) V9 : reprendre V8 corrigée, finir, second avis, revue (+ cadre pointillé de la réponse rogné à gauche en Vue humain), registre R11 ; 4) parcours.sh ; 5) preuves : hl-outils/preuves/captures.py sur main finale, relecture par un agent neuf ; 6) REVIEW.md, arrêt avant la 2.12.0 · -
- 2027-01-01 19:22 · V9 · dev · code complet poussé (e855d4d3), PR non ouverte ; 37 scénarios sur 37 ont un parcours ; E2E 157/0 et 160/0 · e855d4d3
- 2027-01-01 19:22 · V9 · reste · fusionner V8 corrigée puis main ; rejouer parcours_v9_evaluation en entier, parcours_guide, sans_outil, rag_mcp, evaluation_page, evaluation_reponses, harness_map, cache_bilan, c1_tous_scenarios ; spec ; PR ; supprimer hl-outils/tmp/V9 · -
- 2027-01-01 19:22 · V8 · à corriger · sans l'extra guardrails, parcours_securite et parcours_etroit_58 expirent après guardrails_on étape 2, aussi sur ca58b508 seule : vérifier qu'il n'y a pas d'impasse pour l'apprenant · ca58b508
- 2027-01-01 19:25 · V8 · revue passe 1 · 1 high (compaction) et 3 medium corrigés, poussés ; NE PAS FUSIONNER encore · e5b4c998
- 2027-01-01 19:25 · V8 · reste · mcp_attach rouge (103 px de conversation au lieu de 137 à 1280 × 720 ; rejouer sur main d'abord) ; jouer guardrails_on, subagent, compression, clear_tool_results, compact_button, brick_editors, disciplines, parcours_contexte, parcours_langues_58, parcours_etroit_58 ; parcours sans l'extra guardrails ; CI de e5b4c998 · -
- 2027-01-01 19:25 · V9 · à savoir · à la fusion de V8, revealInPane existe des deux côtés : garder une seule copie ; compaction a changé de prompts et de conditions · -
- 2027-01-01 19:25 · V8 · recette · trio : la consigne dit « H1 ou H5 », la carte écrit les noms complets ; à 1366 px il faut défiler jusqu'à « Refuser » ; compaction à jouer avec un vrai modèle · -
- 2027-01-01 19:30 · V11 · CI · verte · 3e82ffae
- 2027-01-01 19:30 · V11 · fusion · PR #436 MERGED · 840f50a9
- 2027-01-01 19:38 · RUN · reprise effective · après redémarrage, état vérifié, rien de perdu ; V8 (fin de revue) et V9 (fin de dev) relancées en parallèle · 840f50a9
- 2027-01-01 20:04 · V8 · revue, fin de passe 1 · mcp_attach corrigé (139 px), sans l'extra guardrails pas d'impasse (E2E corrigé), tous les E2E restants joués, 0 échec ; second avis sur corrections, puis fusion si CI verte · fe5f9fa1
- 2027-01-01 20:04 · V8 · recette · trio à 1280 × 720 avec ressource MCP jointe : la flèche « Passer » est-elle claire ; garde-fous sur un poste sans l'extra ; compaction avec un modèle réel · -
- 2027-01-01 20:06 · V8 · second avis sur corrections · 0 high, 1 medium accepté (estimation de tokens mesurée à 3,2 caractères pour un seul fichier), constante DENSE inutile dans tests/test_program.py à retirer avec V9 ; fusion dès CI verte · fe5f9fa1
- 2027-01-01 20:22 · V9 · dev · terminée, 37 scénarios sur 37, E2E 0 échec hors 4 hérités de V8, PR 437 · 3dff8f0c
- 2027-01-01 20:22 · V8 · à corriger · sans l'extra guardrails, guardrails_on à 1280 × 720 : 123 px de conversation (fr), 107 (de), 138 exigés ; confié à la revue de V9 · fe5f9fa1
- 2027-01-01 20:25 · V9 · second avis · 0 high, 1 medium, 3 low ; revue lancée sans attendre la CI · 3dff8f0c
- 2027-01-01 20:25 · V8 · CI · verte · fe5f9fa1
- 2027-01-01 20:26 · V8 · fusion · PR #435 MERGED · 28a79091
- 2027-01-01 20:26 · V9 · décision · commit pont a079a677 sur feat/v8-etapes-modules-5-8 (contenu = main), à fusionner au lieu de main · a079a677
- 2027-01-01 20:26 · RUN · parcours complet · première passe sur main 28a79091 (13 stories), une place de verrou, 143 scénarios ; après V9, rejouer les échecs et ce que V9 touche · 28a79091
- 2027-01-01 20:32 · V14 · docs · REVIEW.md (58 lignes), P-14, 15 cas de recette du lot V, sur chore/v14-preuves ; PR à ouvrir pour Anaël après la fusion de V9 · 585a8ce5
- 2027-01-01 21:52 · V9 · revue passe 1 · 8 medium corrigés, E2E 0 échec sans l'extra guardrails ; second avis sur corrections avant fusion ; squash obligatoire (captures dans l'historique de la branche) · 79dd40c6
- 2027-01-01 21:52 · V9 · recette · raison sur deux rangées à 1280 × 720 ; eval_fail et soc avec un vrai petit modèle ; cache_claude avec une clé ; à 390 px, recharger Harnais fait perdre « Vue humain » seule · -
- 2027-01-01 21:54 · V9 · second avis sur corrections · 0 high, 0 medium, 7 low laissés ; fusion dès CI verte · 79dd40c6
- 2027-01-01 21:57 · RUN · parcours complet · main 28a79091 : 30 tranches, 143 scénarios, 1 tranche en échec (c1, guardrails_on à 1280 × 720), corrigé par V9 ; à rejouer après sa fusion avec les parcours et l'évaluation · 28a79091
- 2027-01-01 22:07 · V9 · CI · verte · 79dd40c6
- 2027-01-01 22:07 · V9 · fusion · PR #437 MERGED · c0706c08
- 2027-01-01 22:07 · V14 · preuves · captures définitives lancées sur main c0706c08 (hl-w4) vers docs/retours-2027-01-01/preuves ; E2E touchés par V9 rejoués en parallèle (hl-w10) · c0706c08
- 2027-01-01 22:22 · V14 · preuves · R02 à R30 capturées par vrais clics sur main c0706c08 (modèles simulés) ; R18 reprise (le script sautait « Découper ») ; juge neuf lancé · c0706c08
- 2027-01-01 22:50 · V14 · juge · 25 confirmées sur 29 ; R13, R18, R23, R25 rouvertes ; deux stories ajoutées : V15 (icônes des tokens, tokens jamais coupés), V16 (bilan partiel, cadre du guidage, RAG, texte MCP) · c0706c08
- 2027-01-01 22:50 · V15 · décision · icônes lu, écrit, débits, réflexion, réponse : une sixième couleur commune « tokens », au lieu de demander à Anaël ; sa demande disait « en couleur au lieu de noir » · -
- 2027-01-01 22:50 · V13 · reporté · page Évaluation : deux listes 1-2-3 l'une sous l'autre, réponses affichées deux fois après l'exécution ; à juger par Anaël en recette · -
- 2027-01-01 22:56 · RUN · parcours complet · scénarios touchés par V9 rejoués sur main c0706c08 : voir tmp/parcours-v9/bilan.txt, c1 vert · c0706c08
- 2027-01-01 23:28 · V15 · dev · terminée, critères tenus, E2E 0 échec, PR 439 ; R20 : « 1.5 » venait du script de capture, pas de l'application · 186662b2
- 2027-01-01 23:31 · V15 · second avis · 0 high, 0 medium, 4 low ; preuve R18 renforcée (tous les blocs) : échoue sur main, passe sur V15 ; revue lancée · 186662b2
- 2027-01-01 23:34 · V15 · revue passe 1 · 0 medium ou high, aucun changement ; 1 px d'écart de ligne de base en projection laissé · 186662b2
- 2027-01-01 23:48 · V15 · CI · verte · 186662b2
- 2027-01-01 23:48 · V15 · fusion · PR #439 MERGED · 3d6350e5
- 2027-01-02 00:20 · RUN · pause · redémarrage demandé par Anaël ; V16 en WIP poussé, c1 à rejouer ; suite dans reprise-lot-v.md · -
- 2027-01-02 00:24 · RUN · reprise · après redémarrage, agent V16 relancé · 1fb8223f
- 2027-01-02 00:26 · V17 · décision · demande d'Anaël du 2027-01-02 : GIF et vidéo du README, atelier.jpg, à l'interface du lot V ; scripts préparés maintenant, prise finale après la fusion de V16 · 3d6350e5
- 2027-01-02 00:28 · V17 · décision d'Anaël (2027-01-02) · téléchargement de Qwen3.5-2B accepté (1,28 Go, unsloth, révision du README), vers hl-outils/modele-gif · -
- 2027-01-02 00:56 · V17 · dev · outil adapté, répétition avec Qwen3.5-2B 69 s et 2,7 Mo ; prise finale après V16 · 8eba0287
- 2027-01-02 01:09 · V16 · dev · terminée, 8 points traités, E2E 0 échec sauf un aléa de parcours_guide rejoué vert, PR 440 · c69c198b
- 2027-01-02 01:09 · V16 · recette · texte MCP court et marge des prompts sur écran étroit · -
- 2027-01-02 01:11 · V17 · second avis · 2 medium (--base obligatoire, ffmpeg), 4 low ; corrections demandées au dev · 8eba0287
- 2027-01-02 01:13 · V16 · second avis · 0 high, 2 medium, 6 low ; revue lancée · c69c198b
- 2027-01-02 01:20 · V17 · dev · corrections du second avis faites, répétition réelle 70 s, 2,7 Mo, dépense mesurée ; prise finale après V16 · 5ff06509
- 2027-01-02 02:04 · V16 · revue passe 1 · 4 medium et 2 low corrigés, E2E 0 échec ; second avis sur corrections, CI et captures en parallèle · 8c445fb3
- 2027-01-02 02:06 · V16 · second avis sur corrections · 1 medium écarté (choix de la revue : la barre n'a la place que d'un signe, la phrase du bilan nomme le total et le nom accessible dit les deux raisons), 4 low laissés · 8c445fb3
- 2027-01-02 02:19 · V14 · juge · second passage : R02 à R30 confirmées ; R01 attend les preuves de R32 (icônes ailleurs) et R33 (termes anglais), lignes ajoutées · 8c445fb3
- 2027-01-02 02:38 · V16 · CI · verte · 8c445fb3
- 2027-01-02 02:38 · V16 · fusion · PR #440 MERGED · b8b3274d
- 2027-01-02 02:38 · V16 · fusion · PR 440, CI verte ; E2E 27 scénarios, 3 échecs d'ordre prouvés aussi sur 3d6350e5 (mcp_lab puis mcp_fenetres ; local_server puis cache_bilan) ; lecture trop tôt des logos dans mcp_lab, corrigée dans V17
- 2027-01-02 02:53 · V17 · dev, PR et captures · PR 441, prise avec Qwen3.5-2B, 70 s, 2,72 Mo · 6d1a865c
- 2027-01-02 03:38 · V17 · correction · après juge : légende MCP, étiquette de fiche, termes anglais d'abord, test du programme sur le vrai calcul ; prise complète refaite · PR 441
- 2027-01-02 03:41 · V14 · juge · quatrième passage : 33 lignes confirmées, R01 comprise · d38d2814
- 2027-01-02 03:59 · V17 · CI · verte · d38d2814
- 2027-01-02 04:00 · V17 · fusion · PR #441 MERGED · 00d341e9
- 2027-01-02 04:00 · V17 · fusion · PR 441, CI verte ; run terminé, arrêt avant la 2.12.0 · 00d341e9
