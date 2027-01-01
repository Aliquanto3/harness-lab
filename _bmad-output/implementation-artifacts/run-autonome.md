# Run autonome du lot U : retours d'Anaël du 2026-12-31

Spec : `_bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md` (14 stories, maquettes U7 et U13 validées). Base : `main` cc66c4d1 (2.10.0 + C1, C2, C4). État sur la branche `chore/etat-run-2026-12-31` (worktree `../hl-etat`), jamais dans une PR de story. Lot T terminé : `run-autonome-lot-t-2026-12-30.md`. Run J à Q en pause : `run-autonome-j-q-2026-12-20.md`.

## Périmètre

| Périmètre | Epics | Note |
|---|---|---|
| Dans le run | Lot U (U1 à U15) | U15 : suite complète, version, cahier de recette T + U ; release publiée seulement après accord d'Anaël |
| Hors run | Lots J à Q, lot I | en pause |

Au plus 5 stories en développement et 7 agents actifs (poste saturé à 6 et 8 le 2026-12-31) ; un seul E2E à la fois.

## Règles

- Chaîne : `dev-story` → PR poussée (la CI part) → `second-avis` → `reviewer` avec l'état de la CI → CI verte → fusion en squash, `MERGED` vérifié. ★ : dev sur Opus.
- Consignes communes aux agents : `../hl-outils/consignes.md`. Verrou E2E : `../hl-outils/e2e_lock.py`. Journal : `../hl-outils/j.sh`. CI : `../hl-outils/ci.sh`. Fusion : `../hl-outils/fusion.sh`.
- Mise à jour d'une branche par `git merge origin/main`, jamais de push forcé.
- Poste : portable Dumas. RAM libre et pool non paginé relevés avant chaque lancement ; pool au-delà de 6 Go : journaliser et prévenir. Worktrees `../hl-w1` à `hl-w7` réutilisés.
- Quota : lire `~/.claude/cost-kit/quota.json` avant chaque lancement.
- Suite complète : la CI de branche (Windows et Ubuntu). Local : contrôle rapide, tests ciblés, E2E nommés.
- Arrêt seulement pour une décision de produit ou une ressource à activer, avec notification. Minuterie de secours toujours en fond.

## Contrats partagés en cours

- **Fenêtre commune** (U12 crée, les suivantes l'emploient) : `static/dialog.js`, `openDialog({ title, body, opener })` où `body` est un nœud ou une fonction qui le construit à l'ouverture ; croix, Échap, focus rendu à `opener`.
- **Tableau coût et empreinte** (U5 crée ; U7, U9, U10 l'emploient) : `static/footprint-table.js`, `footprintTable({ columns, rows })`, lignes à pictogramme (durée, coût, électricité, carbone, eau si donnée). Valeur absente : « non mesuré », jamais 0. Modèle local : « 0 $ d'API ».
- **Eau** (D3, documentation publique d'EcoLogits lue le 2026-12-31) : `impacts.wcf` existe (valeur ou fourchette), usage seul (centre de données et production électrique), fabrication non comptée ; unité à confirmer par l'essai du calcul (litres attendus). Locale : CodeCarbon, eau « non mesuré » sauf preuve du contraire.
- **Vocabulaire** : « vecteur » et « attention » (U8), jamais « fiche » ni « regarder » dans les titres de l'Atelier LLM.

## Recettes à faire par Anaël

Au fil du journal (lignes « recette »), puis cahier unique T + U à la fin (U15).

## Brief

- **Tâche du run** : « Lance le lot U en run autonome d'après _bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md. Maquettes U7 et U13 validées, C4 fusionnée. »
- **Reprise** : relire ce fichier, `../hl-outils/consignes.md`, puis `gh pr list` et `git worktree list`.

## Sprint 1 — Lot U

| Vague | Stories en parallèle | Après | Fichiers |
|---|---|---|---|
| V0 | U1 · U2 · U12 · U8 ★ | — | U1 glossary.yaml ; U2 app.js, app.css ; U12 mcp.js, dialog.js ; U8 llm-transfo.js |
| V1 | U3 · U4 ★ · U13 ★ | U3 ← U2 ; U4 ← U2 ; U13 ← U1 | U3 app.js ; U4 bar.js, model-menu.js, other-models.js ; U13 glossary.js |
| V2 | U5 ★ · U6 ★ · U11 | U5 ← U4 ; U6 ← U4 ; U11 ← U8 | U5 bar.js, footprint-table.js ; U6 other-models.js, installation ; U11 llm-structured.js |
| V3 | U7 ★ · U9 | U7 ← U5 ; U9 ← U5, U8 | U7 agent-eval.js, site-nav.js ; U9 llm.js |
| V4 | U10 · U14 | U10 ← U9 ; U14 ← U8 | U10 llm.js ; U14 llm-transfo.js |
| V5 | U15 (mixte) | U15 ← U1, U2, U3, U4, U5, U6, U7, U8, U9, U10, U11, U12, U13, U14 | docs/, version |

## Journal

- 2026-12-31 12:42 · run · décision · run du lot U lancé sur main cc66c4d1 ; 13,4 Go libres, pool 3,30 Go, quota vert (7 jours : 1 %) ; U1, U2, U12, U8 · cc66c4d1
- 2026-12-31 12:42 · U1 · dev · lancé (Sonnet), sans cadrage · cc66c4d1
- 2026-12-31 12:42 · U2 · dev · lancé (Sonnet), sans cadrage · cc66c4d1
- 2026-12-31 12:42 · U12 · dev · lancé (Sonnet), sans cadrage · cc66c4d1
- 2026-12-31 12:42 · U8 · dev · lancé (Opus), sans cadrage · cc66c4d1
- 2026-12-31 12:43 · U5 · décision · eau affichée pour le cloud (EcoLogits, usage seul), « non mesuré » en local · cc66c4d1
- 2026-12-31 12:43 · U6 · dev · fiche écrite, relecture lancée (Opus) avant le code · cc66c4d1
- 2026-12-31 12:46 · U6 · attente humaine · fiche relue et corrigée (11 constats) ; 2 questions de produit posées, non bloquantes avant la fusion de U6 · —
- 2026-12-31 12:47 · U6 · décision · Anaël : Qwen3.5-2B et le témoin inclus, pas les deux plus grands ; fiche complétée · —
- 2026-12-31 12:48 · U6 · décision · CodeCarbon (greenops) nommé dans la fiche, avec un test dédié, à la demande d'Anaël · —
- 2026-12-31 12:49 · U1 · dev · fini, 767 tests ciblés, 102 vérifications E2E · 301a164c
- 2026-12-31 12:49 · U1 · PR · #399 ouverte · 301a164c
- 2026-12-31 12:49 · U1 · second-avis · lancé (Haiku) · 301a164c
- 2026-12-31 12:49 · U1 · recette · titres bilingues ajoutés par le dev : Harness, Reranking, Guardrail, Prompt injection, Replay, Benchmark ; à relire · -
- 2026-12-31 12:49 · U13 · dev · lancé (Opus), sans cadrage, empilé sur la branche de U1 · 301a164c
- 2026-12-31 12:50 · run · décision · plafond porté à 5 développements (12,7 Go libres, pool 3,44 Go, à 4 développements) ; U4 avancée, zones de fichiers distinctes de U2 · -
- 2026-12-31 12:50 · U4 · dev · lancé (Opus), sans cadrage · cc66c4d1
- 2026-12-31 12:51 · run · décision · Anaël : U11 lancée en parallèle, 6 développements · -
- 2026-12-31 12:51 · U11 · dev · lancé (Opus), sans cadrage · cc66c4d1
- 2026-12-31 12:52 · U1 · second-avis · 0 medium, 6 low ; revue dès la fin de la CI · 301a164c
- 2026-12-31 13:05 · U8 · dev · fini, 1304 tests ciblés, 283 vérifications E2E · 7a0b2f32
- 2026-12-31 13:05 · U8 · PR · #401 ouverte · 7a0b2f32
- 2026-12-31 13:05 · U8 · second-avis · lancé (Haiku) · 7a0b2f32
- 2026-12-31 13:05 · U8 · recette · lire le film à vitesse normale jusqu'aux couches 25 et 27, en français puis en allemand ; annonce au lecteur d'écran · -
- 2026-12-31 13:05 · U1 · CI · verte avant revue · 301a164c
- 2026-12-31 13:05 · U1 · review · lancé (Opus) · 301a164c
- 2026-12-31 13:13 · U8 · second-avis · 1 medium (« Ralenti » non annoncé si le film arrive sur la couche clé par Suivant ou le curseur), 3 low ; revue dès la fin de la CI · 7a0b2f32
- 2026-12-31 13:14 · U13 · dev · fini, 408 tests ciblés après la dernière retouche, 110 vérifications E2E · 28311bd9
- 2026-12-31 13:14 · U13 · PR · #402 ouverte (contient U1) · 28311bd9
- 2026-12-31 13:14 · U13 · second-avis · lancé (Haiku) · 28311bd9
- 2026-12-31 13:14 · U13 · recette · briques estompées à 28 % par le filtre : à juger au vidéoprojecteur ; aucune brique choisie à l'ouverture · -
- 2026-12-31 13:14 · U14 · dev · lancé (Sonnet), sans cadrage, empilé sur la branche de U8 · 7a0b2f32
- 2026-12-31 13:17 · U13 · second-avis · 0 medium, 3 low (carte ouverte non redessinée, briques estompées muettes au lecteur d'écran, brique absente du volet) ; revue dès la fin de la CI · 28311bd9
- 2026-12-31 13:17 · U11 · dev · fini, 939 tests ciblés, 294 vérifications E2E · 9ebdc73a
- 2026-12-31 13:17 · U11 · PR · #403 ouverte · 9ebdc73a
- 2026-12-31 13:17 · U11 · second-avis · lancé (Haiku) · 9ebdc73a
- 2026-12-31 13:17 · U11 · recette · avec un vrai modèle local, regarder les deux réponses s'écrire puis « Arrêter » pendant chacune · -
- 2026-12-31 13:17 · U11 · report · coût et empreinte de ces deux appels non mesurés : à prendre dans U9 (tableau de U5) · -
- 2026-12-31 13:20 · U11 · second-avis · 0 medium, 2 low (écran bloqué « en cours » si une exception empêche l'événement de fin ; cause brute du serveur local affichée) ; revue dès la fin de la CI · 9ebdc73a
- 2026-12-31 13:22 · U8 · CI · verte avant revue · 7a0b2f32
- 2026-12-31 13:22 · U8 · review · lancé (Opus) · 7a0b2f32
- 2026-12-31 13:27 · U12 · dev · fini, 704 tests ciblés, 321 vérifications E2E · 55ea77db
- 2026-12-31 13:27 · U12 · PR · #405 ouverte · 55ea77db
- 2026-12-31 13:27 · U12 · second-avis · lancé (Haiku) · 55ea77db
- 2026-12-31 13:27 · U12 · décision · deux boutons voisins « Reconnecter » et « Se reconnecter » : à réunir en un seul pendant la revue · -
- 2026-12-31 13:32 · U11 · CI · verte avant revue · 9ebdc73a
- 2026-12-31 13:32 · U11 · review · lancé (Opus) · 9ebdc73a
- 2026-12-31 13:35 · U13 · CI · verte avant revue · 28311bd9
- 2026-12-31 13:36 · U13 · review · lancé (Opus) · 28311bd9
- 2026-12-31 13:50 · run · blocked · redémarrage du PC à la demande d'Anaël : agents arrêtés, travail commité ; détail dans reprise-lot-u.md · -
- 2026-12-31 13:50 · U11 · review · passe 1 interrompue, correctif non testé poussé ; à finir · fcae3886
- 2026-12-31 13:50 · U12 · CI · rouge (test_web_tokens : rgb( en dur dans pages.css, ubuntu et windows) · 55ea77db
- 2026-12-31 13:50 · U1 · review · passe 1 (Opus) : 0 Important, 1 nit corrigé ; E2E à rejouer, CI attendue · 8353596d
- 2026-12-31 13:51 · run · capitalisation · Proposé pour REVIEW.md : panneau flottant à 390 px, son en-tête et « Fermer » ne passent pas sous la barre du haut repliée · -
- 2026-12-31 13:51 · U8 · review · passe 1 interrompue : 1 medium corrigé, 2 E2E à rejouer · c32c0982
- 2026-12-31 13:51 · run · blocked · prêt pour le redémarrage : 8 branches poussées, 0 agent actif · -
- 2026-12-31 14:42 · run · décision · reprise après redémarrage : 22,3 Go libres, pool 0,76 Go, quota jaune à 2 % (épuisement estimé le 2027-01-04) ; 5 développements, 7 agents au plus · 1f131250
- 2026-12-31 14:42 · U1 · CI · verte · 8353596d
- 2026-12-31 14:42 · U8 · CI · verte, fin de la passe 1 relancée (Opus) · c32c0982
- 2026-12-31 14:42 · U11 · CI · rouge (3 groupes), fin de la passe 1 relancée (Opus) · fcae3886
- 2026-12-31 14:42 · U12 · review · lancé (Opus), corrige d'abord la CI · 55ea77db
- 2026-12-31 14:42 · U13 · review · passe 1 reprise (Opus) · 28311bd9
- 2026-12-31 14:42 · U4 · dev · relancé (Opus, agent neuf) · 084c260d
- 2026-12-31 14:42 · U2 · dev · relancé (Sonnet, agent neuf) · aa4b0ea7
- 2026-12-31 14:44 · U1 · CI · verte · 8353596d
- 2026-12-31 14:44 · U1 · fusion · PR #399 MERGED · e3d5ac53
- 2026-12-31 14:44 · U1 · recette · E2E rejoués : 102 vérifications, 0 échec · 8353596d
- 2026-12-31 14:44 · U14 · dev · relancé (Sonnet, agent neuf) · 631e34fc
- 2026-12-31 14:57 · U14 · dev · fini, 940 tests ciblés, 244 vérifications E2E · f87053aa
- 2026-12-31 14:57 · U14 · PR · #406 ouverte (contient U8) · f87053aa
- 2026-12-31 14:57 · U14 · second-avis · lancé (Haiku) · f87053aa
- 2026-12-31 14:59 · U14 · second-avis · 1 medium (exemple écrit à la main non signalé au pas 2, où le reste est mesuré), 3 low ; revue dès la fin de la CI · f87053aa
- 2026-12-31 15:17 · U14 · CI · verte avant revue ; revue lancée (Opus) · f87053aa
- 2026-12-31 15:18 · U8 · review · passe 1 (Opus) finie : 1 medium et 2 low corrigés, 132 vérifications E2E, 0 échec ; correctif couvert par l'E2E et rejoué par un second relecteur, pas de passe 2 · c32c0982
- 2026-12-31 15:18 · U8 · CI · verte · c32c0982
- 2026-12-31 15:18 · U8 · fusion · PR #401 MERGED · a894f541
- 2026-12-31 15:18 · U8 · report · antérieur : en allemand et en projection, 6e valeur du tableau du vecteur coupée à 1600 et 1366 px (défile) ; à traiter dans U15 · -
- 2026-12-31 15:26 · U4 · dev · fini, 921 tests ciblés, 472 vérifications E2E · c7323c64
- 2026-12-31 15:26 · U4 · PR · #407 ouverte ; second avis lancé (Haiku) · c7323c64
- 2026-12-31 15:26 · U4 · recette · fournisseur absent de la barre (survol seulement) ; modèles cloud sans clé gardés au menu avec leur raison · -
- 2026-12-31 15:26 · U5 · dev · lancé (Opus), sans cadrage, empilé sur la branche de U4 · c7323c64
- 2026-12-31 15:30 · U4 · second-avis · 2 medium (largeur minimale du bouton étendue à tous les états, seuil E2E relevé), 5 low ; revue dès la fin de la CI · c7323c64
- 2026-12-31 15:39 · U2 · dev · fini, 828 tests ciblés, 596 vérifications E2E · 1d536efa
- 2026-12-31 15:39 · U2 · PR · #408 ouverte ; second avis lancé (Haiku) · 1d536efa
- 2026-12-31 15:39 · U2 · report · à 390 px la page défile en largeur et la barre du bas est tronquée (vu aussi par U4, antérieur) : à traiter dans U15 · -
- 2026-12-31 15:39 · U3 · dev · lancé (Sonnet), sans cadrage, empilé sur la branche de U2 · 1d536efa
- 2026-12-31 15:41 · U13 · review · passe 1 (Opus) : 3 Important corrigés (briques estompées illisibles, 0,28 porté à 0,65 ; carte ouverte non mise à jour ; Raisonnement dit éteint à tort), 126 vérifications E2E ; passe 2 (Sonnet) sur le correctif à la fin de la CI · dc389f1c
- 2026-12-31 15:41 · U13 · recette · écart à la maquette : briques estompées à 65 % au lieu de 28 %, pour rester lisibles ; à juger au vidéoprojecteur · -
- 2026-12-31 15:41 · U13 · capitalisation · Proposé pour REVIEW.md : élément estompé mais cliquable, texte à 4,5:1 opacité comprise (_contrast_sweep saute opacity < 1) · -
- 2026-12-31 15:42 · U14 · review · passe 1 (Opus) : 1 medium et 1 low corrigés (exemple signalé comme écrit à la main ; attention et place des mots), 64 vérifications E2E ; textes seuls, pas de passe 2, CI attendue · 5677afc0
- 2026-12-31 15:43 · U2 · second-avis · 1 medium (bandeau sur les pastilles des commandes grisées), 7 low ; revue dès la fin de la CI · 1d536efa
- 2026-12-31 15:43 · U6 · dev · lancé (Opus), fiche relue et décisions validées, empilé sur la branche de U4 · c7323c64
- 2026-12-31 15:43 · U4 · CI · verte avant revue ; revue lancée (Opus) · c7323c64
- 2026-12-31 15:45 · U11 · review · passe 1 (Opus) : CI rouge corrigée (banc de test), 1 low corrigé ; 150 et 49 vérifications, 0 échec ; pas de passe 2, CI attendue · 223a5e89
- 2026-12-31 15:45 · U11 · décision · fausse alerte sur la clé d'API : le test trouvait « 6789 » dans les microsecondes d'une heure ; aucune clé ne sort, test corrigé · -
- 2026-12-31 15:45 · U11 · capitalisation · Proposé pour REVIEW.md : fausse clé d'un test, jamais quatre chiffres (une date ou une durée les contient au hasard) · -
- 2026-12-31 15:55 · U12 · review · passe 1 (Opus) : 3 Important corrigés (couleur en dur, double bouton de reconnexion, focus perdu à la fermeture), 5 low corrigés ; 136 et 75 vérifications E2E, 0 échec ; passe 2 (Sonnet) sur le correctif après la CI · f58ab1c4
- 2026-12-31 15:55 · U12 · recette · « Agrandir le schéma » absent ; à 1366 × 768, choix différent, le volet défile de 40 px · -
- 2026-12-31 15:55 · U12 · capitalisation · Proposé pour REVIEW.md : dialog.js, E2E avec ouvreur redessiné ou disparu et bulle ouverte dedans ; un état « changé » se compare à la valeur en vigueur, jamais à un drapeau · -
- 2026-12-31 15:55 · U13 · CI · verte ; passe 2 lancée (Sonnet) sur le correctif · dc389f1c
- 2026-12-31 15:59 · U13 · review · passe 2 (Sonnet) : aucun constat, 571 tests ciblés · dc389f1c
- 2026-12-31 15:59 · U13 · CI · verte · dc389f1c
- 2026-12-31 15:59 · U13 · fusion · PR #402 MERGED · 26e41708
- 2026-12-31 15:59 · U2 · CI · verte avant revue ; revue lancée (Opus) · 1d536efa
- 2026-12-31 16:02 · U14 · CI · verte · 5677afc0
- 2026-12-31 16:02 · U14 · fusion · PR #406 MERGED · 410404b5
- 2026-12-31 16:08 · U11 · CI · verte · 223a5e89
- 2026-12-31 16:08 · U11 · fusion · PR #403 MERGED · 00eb8ef4
- 2026-12-31 16:08 · U12 · CI · verte ; passe 2 lancée (Sonnet) sur le correctif · f58ab1c4
- 2026-12-31 16:11 · U12 · review · passe 2 (Sonnet) : 0 Important, 2 low laissés (choix après rechargement sans connexion ; focus d'une 2e fenêtre sans ouvreur), 565 tests ciblés · f58ab1c4
- 2026-12-31 16:11 · U12 · CI · verte · f58ab1c4
- 2026-12-31 16:11 · U12 · fusion · PR #405 MERGED · 102b5bf5
- 2026-12-31 16:45 · U5 · dev · fini, PR #409 empilée sur U4, tests ciblés et E2E verts ; second avis lancé (Haiku) · 08bf397f
- 2026-12-31 16:45 · U5 · recette · bouton en allemand et vers 840 px ; notes sous le tableau ; vrai clic « Installer » CodeCarbon puis un appel local mesuré · -
- 2026-12-31 16:45 · U7 · dev · lancé (Opus), maquette validée, empilé sur la branche de U5 · 08bf397f
- 2026-12-31 16:45 · U9 · dev · lancé (Sonnet), empilé sur la branche de U5 · 08bf397f
- 2026-12-31 16:48 · U5 · second-avis · 2 medium (mélange et total partiel non signalés sur le bouton étroit), 5 low ; décision : un signe court toujours visible ; revue après la CI et la revue de U4 · 08bf397f
- 2026-12-31 16:50 · U4 · review · passe 1 (Opus) : 1 medium corrigé (« Réinitialiser » hors de la barre à 768 px, volet lié et modèle distant), 2 low corrigés ; 314 vérifications E2E, 0 échec ; correctif d'une seule règle CSS, mesuré et couvert par l'E2E : pas de passe 2, CI attendue · 2904f12a
- 2026-12-31 16:50 · U4 · report · à 390 px, la page (déjà trop large de 260 px sur main) gagne 52 px en modèle distant : correctif de U15 · -
- 2026-12-31 16:50 · U4 · capitalisation · Proposé pour REVIEW.md : barre du bas, mesurer aussi 768 px volet lié et modèle distant ; comparer à main avant de relever un seuil E2E · -
- 2026-12-31 16:56 · U3 · dev · fini, PR #410 empilée sur U2, 671 tests ciblés, E2E verts ; second avis lancé (Haiku) · 5cced563
- 2026-12-31 16:56 · U3 · recette · seuls les 4 scénarios du module 1 ont un parcours guidé, donc le bouton « Scénario suivant » ; les autres gardent la flèche · -
- 2026-12-31 16:58 · U5 · CI · finie ; revue lancée (Opus) · 08bf397f
- 2026-12-31 17:00 · U3 · second-avis · 2 medium (contrôles à 390 px affaiblis), 3 low ; revue dès la fin de la CI · 5cced563
- 2026-12-31 17:04 · U4 · CI · verte · 2904f12a
- 2026-12-31 17:04 · U4 · fusion · PR #407 MERGED · 22829cd8
- 2026-12-31 17:04 · U2 · review · passe 1 (Opus) : 2 Important corrigés (bandeau sur les raisons des commandes grisées ; croix pendant l'annulation qui perdait le brouillon), 243 vérifications E2E, 0 échec ; passe 2 (Sonnet) lancée pendant la CI · 429e1370
- 2026-12-31 17:04 · U2 · report · antérieurs, low : aller sur RAG et revenir perd le bandeau « Annuler » ; à 390 px, raison et message d'état se chevauchent · -
- 2026-12-31 17:04 · U2 · capitalisation · Proposé pour REVIEW.md : élément flottant près de la barre du bas, ne couvre ni commandes ni .d1-reason ni .top-status, à 390 px aussi · -
- 2026-12-31 17:09 · U6 · dev · fini, PR #411, contient U4 ; tests ciblés et E2E verts, uv et téléchargements simulés ; second avis lancé (Haiku) · e6e95cac
- 2026-12-31 17:09 · U6 · recette · poste neuf : « Tout installer » réel, Qwen utilisable sans relancer, CodeCarbon mesure un appel local sans relancer ; « Arrêter » efface le fichier en cours (pas de reprise) ; fenêtre modale au premier lancement · -
- 2026-12-31 17:14 · U3 · CI · finie ; revue lancée (Opus) · 5cced563
- 2026-12-31 17:16 · U6 · second-avis · 1 medium (tests qui remplacent des fonctions internes), 3 low ; aucun défaut de sécurité trouvé ; revue dès la fin de la CI · e6e95cac
- 2026-12-31 17:25 · U2 · CI · rouge, 1 test sur Windows (test_security_module, serveur MCP public pendant un piège) : aucun outil appelé côté serveur, seul un événement d'envoi arrive pendant le tour ; job relancé, cause à établir · 429e1370
- 2026-12-31 17:25 · U15 · dev · à traiter : test_a_public_mcp_server_enabled_during_the_trap_sends_nothing, événement outbound_request en trop une fois (sans doute celui de tools/list livré en retard) : prouver la cause, corriger le test ou l'application · -
- 2026-12-31 17:30 · U6 · CI · finie ; revue lancée (Opus) · e6e95cac
- 2026-12-31 17:40 · U3 · review · passe 1 (Opus) : 1 medium (contrôle de l'avertissement) et 1 low (double demande) corrigés, 104 vérifications E2E, 0 échec ; pas de passe 2, CI attendue ; fusion après U2 · c8dfb24f
- 2026-12-31 17:40 · U3 · capitalisation · Proposé pour REVIEW.md : deux clics pendant l'envoi ne font qu'une demande ; avertissement vérifié visible (elementFromPoint) à 390 px et en projection · -
- 2026-12-31 17:42 · U2 · review · passe 2 (Sonnet) : aucun Important, 379 tests ciblés ; test MCP du piège instable reproduit en local (1 sur 6) · 429e1370
- 2026-12-31 17:42 · U15 · dev · correctif avancé, à part : test du piège MCP instable, cause à prouver (Opus), branche fix/test-piege-mcp · 22829cd8
- 2026-12-31 17:42 · U2 · CI · verte · 429e1370
- 2026-12-31 17:42 · U2 · fusion · PR #408 MERGED · 58610e61
- 2026-12-31 17:57 · U3 · CI · verte · c8dfb24f
- 2026-12-31 17:57 · U3 · fusion · PR #410 MERGED · d8db7070
- 2026-12-31 18:00 · U6 · review · passe 1 (Opus) : 1 high corrigé (une erreur imprévue bloquait la séance ; même défaut antérieur dans « Tout télécharger »), 2 medium et 4 low corrigés ; 159 vérifications E2E, 0 échec ; passe 2 (Opus) lancée pendant la CI · 022785ff
- 2026-12-31 18:00 · U15 · dev · à traiter : « Tout installer », signe d'activité et durée écoulée pendant l'installation d'un composant (jusqu'à 10 min) · -
- 2026-12-31 18:00 · U6 · capitalisation · Proposé pour REVIEW.md : branche except d'un fil de travail, la faire échouer pour de vrai dans un test ; l'état revient et le bilan dit l'échec · -
- 2026-12-31 18:06 · U6 · review · passe 2 (Opus) : aucun Important, 3 tests ajoutés (deux refus, disque plein), 450 tests ciblés ; CI attendue · 7fb65b8b
- 2026-12-31 18:06 · U15 · dev · à traiter : « Arrêter » de « Tout télécharger » doit dire que le fichier en cours est effacé, comme « Tout installer » · -
- 2026-12-31 18:07 · U9 · dev · fini, PR #412 (contient U5, U2, U4), 978 tests ciblés, 316 vérifications E2E ; second avis lancé (Haiku) · 38443d3b
- 2026-12-31 18:07 · U9 · recette · avec un vrai modèle local et CodeCarbon : chiffres des trois tableaux ; lisibilité de « Le texte jusqu'ici » en projection · -
- 2026-12-31 18:07 · U10 · dev · en attente du redémarrage du PC (pool noyau 4,4 Go) · -
- 2026-12-31 18:12 · U5 · review · passe 1 (Opus) : 3 medium corrigés (signe « * » sur un total partiel ou mêlé ; chiffres coupés à 768 px ; coupés en projection à 1620 px), 4 low corrigés ; 258 vérifications E2E, 0 échec ; passe 2 (Sonnet) lancée, avec barre_du_bas et h5 à rejouer · ad1ab7da
- 2026-12-31 18:12 · U5 · capitalisation · Proposé pour REVIEW.md : route E2E avec route.fetch(), retirer par unroute_all(behavior=wait), jamais unroute seul · -
- 2026-12-31 18:12 · U9 · second-avis · 1 medium (« Générer » n'emploie pas le tableau commun, critère 4 incomplet), 4 low ; revue après la fusion de U5 · 38443d3b
- 2026-12-31 18:18 · U15 · decision · test du piège MCP : aucune fuite ; l'événement en trop est la réouverture d'un flux par le SDK (GET sans corps) ; test et affichage corrigés, 32 répétitions sans échec, PR #414 ; second avis lancé (Haiku) · 396a500a
- 2026-12-31 18:20 · U9 · CI · verte ; revue après le redémarrage du PC (pool noyau 5,05 Go) · 38443d3b
- 2026-12-31 18:22 · U15 · second-avis · #414 : aucun envoi d'outil n'échappe au tour ni au journal ; medium antérieur rejeté (la réouverture du flux part aussi pendant un piège, mais sans donnée et journalisée) ; fusion dès CI verte · 396a500a
- 2026-12-31 18:22 · U15 · dev · à traiter : tests/test_mcp.py ReopenedStream, deux boucles while sans délai maximal · -
- 2026-12-31 18:23 · U7 · dev · fini, PR #413 (contient U5 et sa revue), 261 vérifications E2E, 0 échec ; second avis lancé (Haiku) · e00fea11
- 2026-12-31 18:23 · U15 · dev · à traiter : E2E projection_pages, « /rag#build : Construire affiché » échoue aussi sur main en fr · -
- 2026-12-31 18:23 · U7 · recette · trois essais avec un vrai modèle ; « Choisir cette fenêtre » ; page en projection ; barre entre 640 et 840 px ; l'écran dit « modèle ou prompt », pas « brique » (écart à la maquette) · -
- 2026-12-31 18:28 · U6 · CI · verte · 7fb65b8b
- 2026-12-31 18:28 · U6 · fusion · PR #411 MERGED · 9e6b447e
- 2026-12-31 18:28 · U7 · second-avis · 1 medium (total d'eau partiel non dit), 3 low dont la comparaison d'un cas interrompu ; revue après le redémarrage · e00fea11
- 2026-12-31 18:35 · U15 · CI · verte · 396a500a
- 2026-12-31 18:35 · U15 · fusion · PR #414 MERGED · 87c74c0e
- 2026-12-31 18:38 · U5 · review · passe 2 (Sonnet) : aucun Important, 139 vérifications E2E, 0 échec ; 2 low laissés · ad1ab7da
- 2026-12-31 18:38 · U5 · CI · verte · ad1ab7da
- 2026-12-31 18:38 · U5 · fusion · PR #409 MERGED · 3e4bf8c4
- 2026-12-31 18:41 · U9 · review · main fusionné après redémarrage du PC, revue lancée (Opus) · 1a4af114
- 2026-12-31 18:41 · U7 · review · main fusionné, revue lancée (Opus) · 12d66174
- 2026-12-31 18:41 · U10 · dev · lancé (Sonnet), empilé sur la branche de U9 · 1a4af114
- 2026-12-31 18:42 · U15 · dev · correctifs reportés lancés (Opus), branche fix/u15-reports : 390 px, « Tout installer », « Tout télécharger », test_mcp, projection_pages · 3e4bf8c4
- 2026-12-31 19:03 · U7 · review · passe 1 (Opus) : 3 Important corrigés (eau partielle, comparaison de cas interrompus, serveur muet), 3 low ; 82 et 36 vérifications E2E, 0 échec ; passe 2 (Sonnet) lancée pendant la CI · c7cb9ec2
- 2026-12-31 19:03 · U7 · capitalisation · Proposé pour REVIEW.md : une somme ou une comparaison affichée dit ce qui lui manque (appels sans mesure, essais non lancés ou en nombre différent) · -
- 2026-12-31 19:08 · U7 · review · passe 2 (Sonnet) : aucun Important, 700 tests ciblés ; fusion dès CI verte · c7cb9ec2
- 2026-12-31 19:08 · U15 · dev · à traiter : s_glossary oublie la page /evaluation ; page Évaluation ouverte sur un serveur muet pendant une exécution : ni étape 2 ni annonce de fin après reprise · -
- 2026-12-31 19:12 · U9 · review · passe 1 (Opus) : aucun Important (« Générer » avait déjà son tableau), 5 low corrigés ; 245 vérifications E2E, 0 échec ; fusion dès CI verte · caa6ddef
- 2026-12-31 19:13 · U9 · capitalisation · Proposé pour REVIEW.md : clic qui change des réglages avant sa requête, tester le refus 409, réglages et résultats reviennent · -
- 2026-12-31 19:23 · U7 · CI · verte · c7cb9ec2
- 2026-12-31 19:23 · U7 · fusion · PR #413 MERGED · 646978d0
- 2026-12-31 19:28 · U9 · CI · verte · caa6ddef
- 2026-12-31 19:29 · U9 · fusion · PR #412 MERGED · 883d5fe9
- 2026-12-31 19:38 · U15 · dev · cahier de recette T + U rédigé, 40 cas, PR #415 ; quatre cas à vérifier après la fusion de U10 et des correctifs · 978f1791
- 2026-12-31 19:53 · U15 · dev · correctifs reportés finis, PR #416 : 996 tests ciblés, 395 vérifications E2E, 0 échec ; second avis lancé (Haiku) · dbd0009d
- 2026-12-31 19:53 · U15 · report · à 390 px, volets côte à côte très étroits, boutons coupés (« Volets » permet d'en masquer) ; hors lot U · -
- 2026-12-31 19:57 · U15 · second-avis · #416 : 1 medium (glossaire au-dessus du bandeau « Annuler » sur petit écran), 7 low ; revue dès la fin de la CI · dbd0009d
- 2026-12-31 19:57 · U10 · dev · fini, PR #417 (main dedans), 801 tests ciblés, 164 vérifications E2E, 0 échec ; second avis lancé (Haiku) · 6a95184d
- 2026-12-31 19:57 · U10 · recette · accolade à 390 px et en projection ; tableau du Raisonnement avec un vrai modèle qui raisonne ; énergie avec CodeCarbon ; en allemand à 390 px en projection le tableau coupe des mots · -
- 2026-12-31 19:58 · U15 · review · #416, passe 1 lancée (Opus) pendant la CI · dbd0009d
- 2026-12-31 20:00 · U10 · second-avis · 3 medium (chiffres perdus pour une réponse arrêtée ou en erreur), 4 low ; décision : aucune mesure connue ne disparaît ; revue lancée (Opus) · 6a95184d
- 2026-12-31 20:21 · U10 · review · passe 1 (Opus) : 3 medium (chiffres perdus d'une réponse arrêtée ou en erreur) et 6 low corrigés ; 972 tests, 300 vérifications E2E, 0 échec ; choix validé : un appel refusé avant toute réponse n'a pas de tableau ; passe 2 et CI en cours · a61ca0b0
- 2026-12-31 20:21 · U10 · report · exception inattendue du moteur en plein appel : l'Atelier n'affiche ni coût ni empreinte, « Dépense » les compte (_run_lab), antérieur au lot · -
- 2026-12-31 20:21 · U10 · capitalisation · Proposé pour REVIEW.md : mesure déplacée d'une ligne vers un tableau, vérifier aussi l'appel arrêté, en erreur et refusé ; un coût connu ne disparaît jamais · -
- 2026-12-31 20:27 · U15 · review · passe 1 (Opus) : 2 medium (« Annuler » masqué par le glossaire ; conversation écrasée en mode focus sur téléphone) et des low corrigés ; 1217 tests, 279 vérifications E2E, 0 échec ; passe 2 et CI en cours · 2f8ea40e
- 2026-12-31 20:27 · U15 · report · hors mode focus à 360 et 390 px, la Vue humain fait 27 à 60 px et le champ de message sort de l'écran (antérieur) : disposition empilée, story à part à proposer · -
- 2026-12-31 20:27 · U15 · capitalisation · Proposé pour REVIEW.md : panneau flottant ou z-index changé, « Annuler » reste cliquable à 390 et 800 px ; barre qui change de hauteur, mesurer conversation et champ à 360 px · -
- 2026-12-31 20:28 · U15 · e2e · parcours complet lancé sur l'assemblage main + U10 + U15 (hl-w3, 131 scénarios) ; les tranches touchées par une passe 2 seront rejouées · 87b31ef1
- 2026-12-31 20:38 · U10 · review · passe 2 (Sonnet) : aucun Important, 972 tests ; CI verte · a61ca0b0
- 2026-12-31 20:38 · U10 · CI · verte · a61ca0b0
- 2026-12-31 20:38 · U10 · fusion · PR #417 MERGED · 1d925233
- 2026-12-31 20:48 · U15 · e2e · tranche 7, security_module : course dans le contrôle, pas dans le lot (la page montre l'état du serveur, puis repasse un instant par les états passés du flux ; le contrôle s'arrêtait au premier affichage) ; à stabiliser dans la PR de version · 87b31ef1
- 2026-12-31 20:48 · U15 · report · page Sécurité : à l'ouverture, la carte du trio repasse un instant par ses états passés (relecture du flux), antérieur, low · -
- 2026-12-31 20:49 · U15 · review · passe 2 (Sonnet) : 1 low corrigé (« Chargement… » restait sous le message d'indisponibilité du RAG), 1090 tests, 81 vérifications E2E ; CI à attendre · 778fd1f3
- 2026-12-31 20:49 · U15 · report · téléphone, mode focus : la conversation ne suit sans doute plus seule la réponse (lu, non joué) ; nouvel essai de « Tout installer » sans test · -
- 2026-12-31 21:01 · U15 · e2e · tranche 12, ui_language : défaut réel, total « Dépense » coupé en français à 1401 px et à 1440 px en projection (croisement U5 et U7) ; correctif lancé (hl-w6, fix/depense-1440) · 87b31ef1
- 2026-12-31 21:01 · VERSION · dev · release/v2.11.0 (hl-w4) : contrôle security_module stabilisé, 3 passages sur 3 verts · -
- 2026-12-31 21:06 · U15-CORRECTIFS · CI · verte · 778fd1f3
- 2026-12-31 21:06 · U15-CORRECTIFS · fusion · PR #416 MERGED · a844bff6
- 2026-12-31 21:17 · U15 · dev · cahier de recette finalisé (42 cas, 4 h 19), quatre cas vérifiés dans l'application avec un faux modèle ; reste au vrai matériel : installation et téléchargement réels, CodeCarbon · b8d11b25
- 2026-12-31 21:19 · RECETTE · CI · verte · b8d11b25
- 2026-12-31 21:19 · RECETTE · fusion · PR #415 MERGED · f2a8b1d8
- 2026-12-31 21:45 · U15 · dev · PR #418 : total « Dépense » entier de 768 à 1920 px sur sept pages (cause : U5 et U7 ensemble) ; l'Atelier LLM en projection ne défile plus en largeur vers 911 px ; second avis lancé · 6ee35004
- 2026-12-31 21:48 · U15 · second-avis · #418 : 3 medium, 3 low ; revue lancée (Opus) · 6ee35004
- 2026-12-31 22:02 · U15 · e2e · tranche 25, rag_lab_decision : échec intermittent, clic « Ajouter » sans effet dans Construire ; 3 rejeux isolés verts, cause en recherche (hl-w1, fix/rag-ajout-etape) · 87b31ef1
- 2026-12-31 22:06 · U15 · e2e · parcours complet : 131 scénarios, 4740 vérifications réussies, 5 en échec (3 causes : contrôle Sécurité corrigé, total « Dépense » #418, clic « Ajouter » du RAG en recherche) ; tranches 7, 12 et 25 à rejouer sur la version finale · 87b31ef1
- 2026-12-31 22:20 · U15 · dev · PR #419 : palette du RAG recréée à chaque redessin (retour de /api/diagnostic après l'ouverture), clic ou choix perdu ; antérieur au lot ; 217 vérifications E2E, 1095 tests, 0 échec ; retouche, second avis lancé · f67106f3
- 2026-12-31 22:23 · U15 · second-avis · #419 : aucun medium, 4 low laissés (antérieurs ou test) ; retouche, pas de revue ; fusion dès CI verte · f67106f3
- 2026-12-31 22:41 · U15-RAG · CI · verte · f67106f3
- 2026-12-31 22:41 · U15-RAG · fusion · PR #419 MERGED · 3eb6c2fd
- 2026-12-31 22:58 · U15 · review · #418, passe 1 (Opus) : 3 medium (« 2 Ablehnungen » coupait encore le total ; mots réduits sans nécessité en projection ; contrôle pendant un tour) et 6 low corrigés ; 581 vérifications E2E, 759 tests, 0 échec ; passe 2 et CI en cours · a79fdcfb
- 2026-12-31 22:58 · U15 · capitalisation · Proposé pour REVIEW.md : barre du haut mesurée avec de vrais textes (« 2 refus », allemand), jamais un texte écrit par le test ; un mot ne cède à son symbole que là où il ne tient pas (1280, 1366, 1440, 1920 px) · -
- 2026-12-31 23:18 · VERSION · e2e · tranches 1 et 3 vertes (Sécurité, RAG) ; tranche 2 : ui_language vert, c1_tous_scenarios 2 échecs sur 744 (texte au survol resté sur deux suggestions après agrandissement, code inchangé depuis le 2026-12-21), rejoué deux fois · fa42d96d
- 2026-12-31 23:20 · U15 · review · #418, passe 2 (Sonnet) : aucun Important, 706 tests ; CI verte · a79fdcfb
- 2026-12-31 23:20 · U15-DEPENSE · CI · verte · a79fdcfb
- 2026-12-31 23:20 · U15-DEPENSE · fusion · PR #418 MERGED · 54c4f54a
- 2026-12-31 23:21 · VERSION · pr · #420, version 2.11.0 sur main 54c4f54a ; CI et derniers E2E en cours ; tag et release après accord d'Anaël · e0ade3ab
- 2026-12-31 23:38 · VERSION · CI · verte · e0ade3ab
- 2026-12-31 23:39 · VERSION · fusion · PR #420 MERGED · 823da3e8
- 2026-12-31 23:39 · VERSION · e2e · tranches 4 et 5 vertes (527 vérifications) ; c1_tous_scenarios vert 2 fois sur 2 : instable (bulle au survol en retard après agrandissement), antérieur, low · e0ade3ab
- 2026-12-31 23:50 · VERSION · release · v2.11.0 publiée le 2026-12-31 avec l'accord d'Anaël (« publie maintenant »), étiquette sur 823da3e8, contenu identique à la PR 420 dont la CI est verte · 823da3e8
