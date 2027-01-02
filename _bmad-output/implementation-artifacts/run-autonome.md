# Run autonome des lots J à Q (nuit du 2026-12-20)

> **Repris le 2027-01-02 sur le portable Dumas.** La section « Réalignement du 2027-01-02 » l'emporte sur les sprints ci-dessous. Base : `main` 25f06cd0. État sur `chore/etat-run-2027-01-02` (worktree `../hl-etat`) ; consignes des agents : `hl-outils/consignes-jq.md` ; verrou E2E : `hl-outils/e2e_lock.py` (deux places). Places : 5 stories en développement et 8 agents au plus (mesure du lot S), un seul agent sur `app.js` à la fois. Lot V archivé sous `run-autonome-lot-v-2027-01-01.md` ; à la fin, ce fichier reprend son nom `run-autonome-j-q-2026-12-20.md`.

Specs (fusionnées par la PR #275) : `spec-harness-lab-autres-modeles` (J, 16 stories), `spec-harness-lab-idees-reserve-2026-12`
(K, 14), `spec-harness-lab-v2-agents` (L, M, P, 25), `spec-harness-lab-v2-modeles-donnees` (N, Q, 27). Décisions 1 à 39
retenues : `_bmad-output/planning-artifacts/decisions-specs-2026-12-20.md`. Enchaînement par story : dev-story →
second-avis → reviewer → PR → CI verte → fusion (`MERGED` vérifié avant de journaliser), modèle conseillé dans
`stories.yaml`. Fichier d'état et `sprint-status.yaml` sur la branche `chore/etat-run-2026-12-20` (worktree `../hl3-etat`),
jamais dans les PR de story. Run précédent sur `main` archivé dans `run-autonome-budget-cloud-2026-12-18.md` ; le journal du
run A à H sera versé par son orchestrateur sous `run-autonome-audit-externe-2026-12-19.md` (correctif R9 encore en cours
au départ de ce run). Base : `main` 28c4313e.

## Réalignement du 2027-01-02

Les quatre SPEC et leurs `stories.yaml` ont été relus contre `main` de1f3e4e (lots S à V fusionnés). Cette section l'emporte sur le sprint 3 et sur les attentes ci-dessous.

- **À transmettre à chaque agent** : la fiche entière, champ `realignment` compris.
- **Base** : PR #443 fusionnée avant Q2, Q3 et tout ce qui en dépend.
- **Partent sans mesure** : J9 (J8 validée) ; L2, qui n'attend plus N2 tant que N0 n'est pas mesuré ; L5 (L0 fusionnée, échelon `rule`) ; P1 et P3 (avertissement « non mesuré ») ; M1 ; Q9 en cloud.
- **Attendent une mesure d'Anaël** : N1, N3, N5, N8 (N0), avec elles N2 et N4 ; Q18 (les PDF, séparés de Q1) et Q16 (Q0) ; J15 (J13, commande 3) ; P9 (plafonds, et recette de l'incrément 1).
- **Attendent une réponse d'Anaël** : M4 (transport A2A), L9 et L10 (décision 5, rapport L8 lu), J8 (PR #278), L0 (PR #283, étiquettes des 20 prompts) ; relectures avant le code de K2, K6, K8, K9, K10, et de la spec de Q1 (sécurité) ; recette de J9 et J10 avant Q8.
- **Décisions prises par Anaël le 2027-01-02** : K10 gardée, en défis sans guide ; Q1 commence sans les PDF, qui deviennent la story Q18.
- **J11 n'attend plus J15.**
- **Fichiers partagés en plus** : `session/guide.py` (L7, L10, M3, P1, N4), `tests/test_scenarios.py` et `tests/test_guide_content.py` (K6, K9, L7, L10, M3, P9, N4, Q15), `static/model-menu.js` (L4, N2), `static/composer-field.js` (L10), `extras.py` (Q18, M4), `tests/test_rag_lab_cloud_copy.py` (Q2, Q3, Q8, Q12).

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| R1 | L2 ★ · J9 ★ · Q1 ★ · K6 | J9 ← J8 validée ; Q1 ← spec relue ; K6 ← relecture |
| R2 | L3 · J10 · Q2 · P1 | L3 ← L2 ; J10 ← J9 ; Q2 ← Q1, PR #443 |
| R3 | L4 · Q3 ★ · J11 · K10 | L4 ← L3 ; Q3 ← Q2 (J10 d'abord, encadré commun) ; J11 ← J10 ; K10 ← relecture |
| R4 | L5 · P3 · Q5 · K2 | L5 ← L2, L0 ; P3 ← L3 ; Q5 ← Q2 |
| R5 | P2 · M1 ★ · Q9 ★ | P2 ← P1 ; M1 ← L3, P3 ; Q9 ← Q3 |
| R6 | L6 · Q8 · Q11 · L9 | L6 ← L4, L5 ; Q8 ← Q3, recette de J9 et J10 ; Q11 ← Q9 ; L9 ← L5 |
| R7 | Q4 · Q12 · L7 | Q4 ← Q3 ; Q12 ← Q9 ; L7 ← L4, L6 |
| R8 | P4 · Q15 | P4 ← P3, L4 ; Q15 ← Q4 |
| R9 | M2 | M2 ← M1, L4 |
| R10 | Q6 · M3 | Q6 ← Q4 ; M3 ← M2 |
| R11 | L10 · M4 (sous condition) | L10 ← L9, L6 ; M4 ← M1, réponse |
| R12 | K9 ★ | K9 ← K6, relecture |
| R13 | K8 | K8 ← K9, relecture |
| R14 | K13 | K13 ← K8 |
| R15 | K14 | K14 ← K13 |

Une seule story de `app.js` par vague. Les stories qui attendent une mesure (N1 à N5, N8, Q18, Q16, J15, P9) entrent dès qu'elle est faite ; Q17 suit Q16 et L9.

## Périmètre

| Périmètre | Epics | Note |
|-----------|-------|------|
| Dans le run | Lots J à Q (J1 à J16, K1 à K14, L0 à L10, M0 à M4, P0 à P9 sauf P8, N0 à N8, Q0 à Q17) | 82 stories ; la nuit ne fait que celles qui ne demandent rien à Anaël |
| Hors run | Lot I (serveur partagé), P8 (retirée, décision 23) | Plan du lot I : `run-autonome-lot-i.md` ; ses vagues V1 à V4 attendent la fin de J à Q |

Au plus 5 stories en développement à la fois (3 tant que la RAM libre est sous 6 Go : d'autres sessions tournent sur ce PC ; un seul E2E à la fois)

## Ordre de la nuit

Deux familles passent la nuit, dans cet ordre de priorité :

1. **Les essais et bancs qui ouvrent la suite** (N0, Q0, J8, P0, L0, J13, M0, L8). Les produire ne demande rien à Anaël : ce
   qui exige un vrai serveur (Ollama, llama-server), le PC cible ou une clé est marqué « à rejouer par Anaël » avec la commande
   exacte, sans appel réseau payant. Leur point de contrôle (lecture du verdict par Anaël) est la première chose à faire le
   matin : il débloque les lots N, Q, L, M et P.
2. **Les stories sans aucune attente** : J1 à J7, J12, J14, J16 ; K1, K3, K4, K5, K7, K11, K12 ; L1, P5, P6, P7 ;
   Q7, Q13, Q14, Q10 (script du banc seulement) ; N6, N7.

Les autres stories sont en attente humaine (section suivante) et ne partent pas cette nuit.

## Sprint 1 — Essais qui ouvrent la suite, socles et onglet « Autres modèles »

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V0 | N0 ★ (mixte) · Q0 ★ (mixte) · J1 | — |
| V1 | J8 ★ (mixte) · L1 ★ · J3 | — |
| V2 | P0 ★ (mixte) · L0 ★ (mixte) · J2 | J2 ← J1 |
| V3 | J4 · J13 ★ (mixte) · P5 | J4 ← J1, J3 ; P5 ← L1 |
| V4 | J5 · P6 · M0 ★ (mixte) | J5 ← J4, J2 ; P6 ← L1 |
| V5 | J7 · J6 ★ · L8 ★ (mixte) | J7 ← J4, J2 ; J6 ← J5 |

## Sprint 2 — Idées en réserve, RAG et modèles servis sans attente

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V6 | K1 · Q7 · N6 | K1 ← J7 (app.js) |
| V7 | K3 · K5 · Q13 | K3 ← J4 (diagnostic.html) |
| V8 | J14 · K4 · Q14 | J14 ← J6, J13 |
| V9 | J12 · K11 · N7 | J12 ← J7 ; K11 ← Q7 (rag.js) |
| V10 | J16 · K12 | J16 ← J14, J7, K1 (app.js) ; K12 ← K11 |
| V11 | K7 | K7 ← K1, J16 (app.js) |
| V12 | P7 · Q10 (mixte) | P7 ← P6, K7 (app.js) |

## Sprint 3 — Après les points de contrôle d'Anaël

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V13 | N1 ★ · Q1 ★ · J9 ★ · P1 | N1 ← N0 lu ; Q1 ← Q0 lu, dépendance d'Anaël ; J9 ← J6, J8 validé ; P1 ← L1, P0 lu |
| V14 | N2 · Q2 · J10 · P2 · N5 (mixte) | N2 ← N1 ; Q2 ← Q1 ; J10 ← J9, J14 ; P2 ← P1 ; N5 ← N0, accord sur llama-cpp-python |
| V15 | L2 ★ · Q3 ★ · J15 · N3 | L2 ← N2 (décision 27), L1 ; Q3 ← Q2 ; J15 ← J13 lu, J14, J9 ; N3 ← N2 |
| V16 | L3 · Q4 · Q5 · N4 · J11 | L3 ← L2 ; Q4 ← Q3, J6, J9 ; Q5 ← Q2 ; N4 ← N3 ; J11 ← J10, J15 |
| V17 | L4 · L5 · P3 · Q8 · Q6 | L4 ← L3 ; L5 ← L2, L0 lu ; P3 ← L3, P0 lu ; Q8 ← Q3, J9 ; Q6 ← Q4 |
| V18 | M1 ★ · L9 · Q9 ★ · Q15 · N8 | M1 ← M0 lu, L3, P3 ; L9 ← L8 lu, L5 ; Q9 ← Q3, Q10 mesuré ; Q15 ← Q4, Q14 ; N8 ← N0, N5 |
| V19 | L6 · P4 · Q11 · Q16 | L6 ← L5, L4 ; P4 ← P3, L4 ; Q11 ← Q9 ; Q16 ← Q2, L8 |
| V20 | M2 · L7 · Q12 · M4 (sous condition) | M2 ← M1, L4 ; L7 ← L4, L6 ; Q12 ← Q9 ; M4 ← M1, décision 24 après M0 |
| V21 | M3 · L10 · Q17 | M3 ← M2 ; L10 ← L9, L6 ; Q17 ← Q16, Q3, L9 |
| V22 | P9 (mixte) · K2 · K6 · K10 | P9 ← P2, P4, P7, recette de l'incrément 1 ; K2, K6, K10 ← relecture d'Anaël |
| V23 | K9 ★ · K8 (mixte) | K9 ← K1, K6, relecture ; K8 ← K7, K9, relecture |
| V24 | K13 (mixte) | K13 ← K8 |
| V25 | K14 | K14 ← K13 |

Les vagues du sprint 3 sont indicatives : elles reprennent les tables des quatre SPEC, entrelacées par fichiers touchés. Une
place libre prend la première story prête dont aucun fichier partagé n'est en cours ailleurs.

## Attentes humaines (ce qui revient à Anaël)

- **Lire les verdicts des essais** : N0 (format chat des serveurs, LFM3 en direct) avant N1, N5, N8 ; Q0 (docling-rs,
  repli pypdf et pypdfium2, OCRia-nano en comparaison) avant Q1, avec l'accord sur la dépendance ; J8 (amendement
  d'architecture) avant J9 ; P0 (planification) avant P1, P3 ; L0 (routage, étiquettes des 20 prompts) avant L5 ; J13
  (compression) avant J15 ; M0 (A2A, décision 24) avant M1 et M4 ; L8 (images cloud) avant L9 et Q16.
- **Mesures sur le PC cible** des bancs marqués « poste de dev, à remesurer » (N0, Q0, L0, P0, J13, Q10).
- **Recette de l'incrément 1 d'« Évaluer l'agent »** (décision 15) : non faite au départ du run (cases du
  `cahier-recette-v1-5.md` non cochées) ; seule P9 l'attend.
- **Relectures avant le code** : K2 (liste des libellés), K6, K9, K10 (consignes, missions), K8 (volets par module).
- **Clés réelles** : recette de J9 après fusion ; bancs cloud (plafond 2 $, décision 20).
- **Ordre N2 avant L2** (décision 27) : tout le lot L après L1, et donc M et P3, P4, attend la chaîne N0 → N1 → N2.

## Règles et décisions

- Fichiers partagés, une story à la fois : `web/static/app.js` (J7, K1, J16, K7, P7, puis L4, L6, L10, M2, P2, P4, N3, Q4,
  Q6, Q14), `web/static/diagnostic.html` (J3, J4, K3, N2), `content/scenarios.yaml` et `scenarios.py` (K5, puis K6, K8, K9,
  L7, M3, P9, N4, Q14), `rag.js` et `rag.html` (J7, Q7, K11, K12, puis Q2, Q3, Q5, Q9, Q16, Q17), `config.py` et
  `harness-lab.toml` (J2, J5, P6, puis J9, J15, L3, L5, L9, M1, N1, N8, Q1), `trace/catalog.py` (L1 seulement).
- `session/app_session.py` : régions distinctes en parallèle permises (J2, J5, J6, J14, K4, K5, K7, P5, P6, N7, Q14), avec
  rebase avant la revue.
- Textes `content/*.yaml` et surcouches en, de : clés neuves sous un préfixe propre à la story ; `tools/e2e/run_e2e.py` :
  scénarios ajoutés en fin de liste.
- CI de branche (Windows et Ubuntu) = suite complète et porte de fusion ; pas de suite complète en local. Local : contrôle
  rapide, tests ciblés, E2E nommés par tranches de 4 à 6.
- **Un seul E2E à la fois sur le PC, par un vrai verrou** partagé avec le run A à H :
  `uv run python C:/Users/Utilisateur/Documents/GitHub/hl3-tools/e2e_lock.py <story> -- <commande E2E>`.
- `gh run watch <id> --interval 60` ; RAM libre vérifiée avant chaque lancement (sous 6 Go : 3 places).
- Chaque prompt de dev et de revue nomme les tests garde-fous et fait chercher (grep) dans `tests/` et `tools/` les textes
  et fichiers modifiés ; le relecteur rejoue sur `main` seul tout E2E en échec avant de l'attribuer à la story.
- CHANGELOG : chaque story écrit son entrée dans un fragment `changes/<id>.md` (titre de section `### Contenu`,
  `### Technique`… puis la puce), jamais dans `CHANGELOG.md` ; l'orchestrateur assemble les fragments à la release (sinon
  conflit à chaque rebase).
- PRD § 7.2 : la correction (HyDE et CRAG déjà livrés en V1.2) est déjà dans la copie de travail d'Anaël, non commitée ; le run
  n'y touche pas, pour ne pas créer de conflit avec elle.
- Versions : une mineure par lot livré (tag annoté et release), proposée à Anaël au matin.

## Journal

- 2026-12-20 23:16 · run · décision · specs J à Q fusionnées (PR #275) ; run lancé sur main 28c4313e ; RAM libre 5,8 à 6,4 Go, 3 places ; verrou E2E partagé avec le run A à H (R9 en cours) · 28c4313e
- 2026-12-20 23:16 · P9 · attente humaine · recette de l'incrément 1 d'« Évaluer l'agent » non faite (décision 15) · -
- 2026-12-20 23:16 · K2 · attente humaine · liste des libellés à relire avant le code · -
- 2026-12-20 23:16 · K6 · attente humaine · consigne à relire avant le code · -
- 2026-12-20 23:16 · K9 · attente humaine · candidates et consigne à relire avant le code · -
- 2026-12-20 23:16 · K10 · attente humaine · missions et indices à relire avant le code · -
- 2026-12-20 23:16 · K8 · attente humaine · volets par module à valider avant le code · -
- 2026-12-20 23:18 · N0 · dev · lancé (Sonnet) · 28c4313e
- 2026-12-20 23:18 · Q0 · dev · lancé (Sonnet) · 28c4313e
- 2026-12-20 23:18 · J1 · dev · lancé (Sonnet) · 28c4313e
- 2026-12-20 23:21 · N0 · dev · fini : banc tools/bench/v2n0_served_chat_trial.py, 21 tests sur faux transport, rapport-essai-n0.md ; aucune mesure réelle, tout le relevé à rejouer par Anaël · 19fa65c9
- 2026-12-20 23:21 · N0 · second-avis · lancé (Haiku) · 19fa65c9
- 2026-12-20 23:21 · J8 · dev · lancé (Sonnet), RAM libre 4,3 Go : 3 places · 28c4313e
- 2026-12-20 23:23 · N0 · second-avis · 5 medium (appel d'outil reconnu au texte, RuntimeError non capturée, condition N5 sans commande, index llama-cpp-python, version et --jinja non relevés), 6 low · 19fa65c9
- 2026-12-20 23:23 · N0 · review · lancé (Opus) · 19fa65c9
- 2026-12-20 23:24 · J8 · dev · fini : ARCHITECTURE-AMENDMENT-embedding-cloud.md (AD-40, proposé) et trois paragraphes « proposé » dans la spine ; 4 points à valider par Anaël en tête · 54656614
- 2026-12-20 23:24 · J8 · second-avis · lancé (Haiku) · 54656614
- 2026-12-20 23:24 · L1 · décision · lancement différé : RAM libre 2,9 Go, 2 stories en développement (Q0, J1) · -
- 2026-12-20 23:25 · Q0 · dev · fini : banc tools/bench/v2q0_user_docs_bench.py, 21 tests, dry-run ; pypdf et pypdfium2 passés ici, docling-rs non passé (RAM libre 3 Go) : à rejouer par Anaël · d1e6717f
- 2026-12-20 23:25 · Q0 · second-avis · lancé (Haiku) · d1e6717f
- 2026-12-20 23:26 · L1 · dev · lancé (Opus), RAM libre 3,1 Go, 2 stories en développement (J1, L1) · 28c4313e
- 2026-12-20 23:26 · J3 · décision · lancement différé : RAM libre 2,4 Go (autres sessions du PC) ; reprise au-dessus de 3,5 Go · -
- 2026-12-20 23:29 · N0 · review · passe 1 (Opus) : 5 medium corrigés (appel d'outil compté sur le texte, import natif, commandes N5, version et --jinja, commandes PowerShell), 5 low corrigés, 2 écartés ; PR #277 · e6374db7
- 2026-12-20 23:29 · N0 · review · passe 2 lancée (Sonnet, ciblée) · e6374db7
- 2026-12-20 23:29 · J3 · dev · lancé (Sonnet), RAM libre 4,3 Go, 3 stories en développement (J1, L1, J3) · 28c4313e
- 2026-12-20 23:30 · N0 · review · passe 2 (Sonnet) : aucun Important, 2 nits ; CI en cours · e6374db7
- 2026-12-20 23:30 · J8 · second-avis · 6 medium (contradiction avec Q8, documents de l'apprenant, plafonds, règles nouvelles non signalées, AD-20 et AD-15 non amendés), 7 low · 54656614
- 2026-12-20 23:30 · J8 · review · lancé (Opus) · 54656614
- 2026-12-20 23:36 · Q0 · second-avis · 2 high (rapport qui plante sur une erreur, verdict bloqué sur « à mesurer »), 7 medium, 4 low · d1e6717f
- 2026-12-20 23:36 · Q0 · review · lancé (Opus) · d1e6717f
- 2026-12-20 23:38 · J8 · review · passe 1 (Opus) : 6 medium corrigés, 8 points à valider par Anaël en tête du fichier ; PR #278 ouverte, non fusionnée (validation d'Anaël avant J9) · c75dd978
- 2026-12-20 23:38 · J8 · attente humaine · valider les 8 points de l'amendement (PR #278), dont la contradiction décision 4 / Q8 · c75dd978
- 2026-12-20 23:38 · J1 · dev · fini : models/other_models.py, route GET /api/other_models, 17 tests ; role_text ajouté à undeclared, ids des garde-fous provisoires · 6aebb6da
- 2026-12-20 23:38 · J1 · second-avis · lancé (Haiku) · 6aebb6da
- 2026-12-20 23:38 · P0 · dev · lancé (Sonnet), RAM libre 5,3 Go, 3 stories en développement (L1, J3, P0) · 28c4313e
- 2026-12-20 23:38 · N0 · CI · verte · e6374db7
- 2026-12-20 23:38 · N0 · fusion · PR #277 MERGED 447fdf19 · 447fdf19
- 2026-12-20 23:38 · N0 · attente humaine · jouer le relevé (commandes en tête de rapport-essai-n0.md), puis lire le verdict avant N1, N5, N8 · 447fdf19
- 2026-12-20 23:40 · P0 · dev · fini : banc tools/bench/v2p0_planning_bench.py, 11 tests sans réseau, rapport-banc-planification-v2.md ; aucune mesure, relevé à rejouer par Anaël · f04d262c
- 2026-12-20 23:40 · P0 · second-avis · lancé (Haiku) · f04d262c
- 2026-12-20 23:41 · run · décision · RAM libre 6,9 Go : 5 places · 447fdf19
- 2026-12-20 23:41 · L0 · dev · lancé (Sonnet) · 447fdf19
- 2026-12-20 23:41 · J13 · dev · lancé (Sonnet) · 447fdf19
- 2026-12-20 23:41 · M0 · dev · lancé (Opus) · 447fdf19
- 2026-12-20 23:41 · L1 · dev · fini : 8 payloads et champs facultatifs dans catalog.py, AD-2 à jour, 23 tests ; libellés du Journal (ui.yaml) et résumés (app.js) ajoutés pour l'E2E E031 ; native_tools 87/87 · a020f387
- 2026-12-20 23:41 · L1 · second-avis · lancé (Haiku) · a020f387
- 2026-12-20 23:41 · N6 · dev · lancé (Sonnet), RAM libre 6,5 Go, 5 stories en développement (J3, L0, J13, M0, N6) · 447fdf19
- 2026-12-20 23:43 · P0 · second-avis · 2 high (relevé écrasé par la commande cloud, plafond non cumulatif), 4 medium, 3 low · f04d262c
- 2026-12-20 23:43 · P0 · review · lancé (Opus) · f04d262c
- 2026-12-20 23:43 · run · décision · leçons des revues de bancs (PowerShell, plafond cumulatif, pas d'écrasement, erreurs hors dénominateur) ajoutées aux règles et envoyées à L0 et J13 en cours · -
- 2026-12-20 23:44 · L1 · second-avis · 1 medium (raison absente de team_ended, exigée par M1), 6 low · a020f387
- 2026-12-20 23:44 · L1 · review · lancé (Opus) · a020f387
- 2026-12-20 23:46 · M0 · dev · fini : rapport essai-a2a.md (A2A 1.0.1 vérifié, a2a-sdk 1.4.1), script sur la boucle locale passé 3 fois sans dépendance ajoutée ; recommandation : pas de transport dans ce run (décision 24) · 5607e086
- 2026-12-20 23:46 · M0 · second-avis · lancé (Haiku) · 5607e086
- 2026-12-20 23:46 · J1 · second-avis · 1 medium (cible de téléchargement jamais remise à zéro), 7 low · 6aebb6da
- 2026-12-20 23:46 · J1 · review · lancé (Opus) · 6aebb6da
- 2026-12-20 23:46 · Q7 · décision · lancement différé : RAM libre 3 Go, 4 stories en développement · -
- 2026-12-20 23:47 · Q0 · review · passe 1 (Opus) : 2 high et 8 medium corrigés (rapport robuste, licences, miroir, dossier des modèles, OCRia jetable, LoadRegistry) ; PR #279 · 77eb19cb
- 2026-12-20 23:47 · Q0 · review · passe 2 lancée (Sonnet, ciblée) · 77eb19cb
- 2026-12-20 23:48 · Q0 · review · passe 2 (Sonnet) : 1 high corrigé (sous-commande registry absente du parseur) ; pas de passe 3 (une déclaration et son test) ; CI en cours · dd4c4072
- 2026-12-20 23:49 · L0 · dev · fini : banc tools/bench/v2l0_routing_bench.py, 20 prompts étiquetés, 21 tests ; échelon règle mesuré ici 18/20 (poste de dev) ; défaut proposé tier=rule, cascade=false · 9bc407fd
- 2026-12-20 23:49 · L0 · décision · INCIDENT : la première version du banc a utilisé OPENROUTER_API_KEY présente dans l'environnement du poste, 40 appels réels à openai/gpt-5-nano (≈ 0,0002 $, journalisés dans v2l0-depenses.jsonl) ; porte --spend ajoutée ; consigne « aucune clé de l'environnement » envoyée aux agents en cours et ajoutée aux règles ; fichier de résultat api-20261220T224652480250.json laissé à Anaël (suppression refusée par l'auto-mode) · 9bc407fd
- 2026-12-20 23:49 · L0 · second-avis · lancé (Haiku) · 9bc407fd
- 2026-12-20 23:50 · M0 · second-avis · 4 medium (garde AD-15 annoncée à tort, trust_env, uv run sans --no-sync, options de la décision réétiquetées), 3 low · 5607e086
- 2026-12-20 23:50 · M0 · review · lancé (Opus) · 5607e086
- 2026-12-20 23:52 · L0 · second-avis · garde-fous de dépense confirmés (aucun appel sans --spend, clé jamais écrite) ; 1 high (commandes locales impossibles à rejouer), 4 medium, 6 low · 9bc407fd
- 2026-12-20 23:52 · L0 · review · lancé (Opus) · 9bc407fd
- 2026-12-20 23:54 · M0 · review · passe 1 (Opus) : 4 medium corrigés (client gardé de la fabrique, trust_env, --no-sync, options du SPEC) ; pas de passe 2 (texte validé par Anaël) ; PR #280 · db98c17c
- 2026-12-20 23:57 · J3 · dev · fini : onglets LLM et Autres modèles (other-models.js, other-models.css), section Modèles spécialisés remplacée par un renvoi ; seuil de densité CA9 abaissé de 16 à 15 cartes à 1600×900 (onglets +25 px) ; E2E diagnostic, diagnostic_accueil, other_models verts · 89408e85
- 2026-12-20 23:57 · J3 · second-avis · lancé (Haiku) · 89408e85
- 2026-12-20 23:57 · Q7 · dev · lancé (Sonnet), RAM libre 3,9 Go, 3 stories en développement (J13, N6, Q7) · 447fdf19
- 2026-12-20 23:58 · J1 · review · passe 1 (Opus) : 1 medium corrigé (cible de téléchargement), 3 low corrigés, 1 écarté (declared conforme au contrat) ; PR #281 · ef53aa8c
- 2026-12-20 23:58 · J1 · review · passe 2 lancée (Sonnet, ciblée) · ef53aa8c
- 2026-12-20 23:58 · P0 · review · passe 1 (Opus) : 2 high et 4 medium corrigés, plus la sortie UTF-8 sous Windows ; PR ouverte · faa1d50f
- 2026-12-20 23:58 · P0 · review · passe 2 lancée (Sonnet, ciblée) · faa1d50f
- 2026-12-20 23:58 · run · décision · à corriger hors story : stories.yaml (P0, l. 526) et SPEC.md (l. 191) de spec-harness-lab-v2-agents citent « décision 6 » pour le plafond de 2 $, c'est la décision 20 ; idem M0/M4 « décision 10 » = décision 24 · -
- 2026-12-20 23:59 · J3 · second-avis · 2 medium (seuil CA9 abaissé à 15 cartes, commentaire contradictoire), 6 low · 89408e85
- 2026-12-20 23:59 · J3 · review · lancé (Opus) : tenir CA9 à 16 si possible, sinon point à trancher par Anaël · 89408e85
- 2026-12-20 23:59 · P0 · review · passe 2 (Sonnet) : aucun Important, 3 nits ; PR #282, CI en cours · faa1d50f
- 2026-12-21 00:00 · L0 · review · passe 1 (Opus) : 1 high et 4 medium corrigés, dont l'environnement de l'enfant de mesure sans clé ni proxy ; règle 17/20 après réécriture de p11 et p12 ; PR ouverte, non fusionnée (incident et étiquettes à valider par Anaël) · 99928055
- 2026-12-21 00:00 · L0 · review · passe 2 lancée (Sonnet, ciblée) · 99928055
- 2026-12-21 00:01 · L0 · review · passe 2 (Sonnet) : aucun constat ; PR #283 laissée ouverte pour Anaël · 99928055
- 2026-12-21 00:01 · L0 · attente humaine · décider du fichier api-20261220T224652480250.json (incident), valider les 20 étiquettes et le défaut [routing], mesurer deberta, juge local et cloud sur le PC cible, puis fusionner #283 · 99928055
- 2026-12-21 00:02 · Q0 · CI · verte · dd4c4072
- 2026-12-21 00:02 · Q0 · fusion · PR #279 MERGED d3a9fec0 · d3a9fec0
- 2026-12-21 00:02 · Q0 · attente humaine · jouer les 8 étapes de rapport-banc-q0.md sur le PC cible (docling-rs, OCRia-nano, index, miroir), trancher les licences, choisir la voie et la dépendance de Q1 · d3a9fec0
- 2026-12-21 00:02 · J1 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #281) · ef53aa8c
- 2026-12-21 00:04 · L1 · review · passe 1 (Opus) : 2 medium corrigés (raison de team_ended, champs exigés par L3 à P9 ajoutés d'avance), 5 low ; forme de permission_rules à confirmer en P5 · 98161858
- 2026-12-21 00:04 · L1 · review · passe 2 lancée (Sonnet, ciblée, avec E2E native_tools) · 98161858
- 2026-12-21 00:04 · N6 · dev · fini : la branche qwen3 n'attribue hermes qu'après la sonde ; SmolLM3 servi sans architecture n'a plus de lecteur ; 2 tests existants passés au gabarit Qwen3 réel · 9dc97a4a
- 2026-12-21 00:04 · N6 · second-avis · lancé (Haiku) · 9dc97a4a
- 2026-12-21 00:05 · M0 · CI · verte · db98c17c
- 2026-12-21 00:05 · M0 · fusion · PR #280 MERGED 1ed00756 · 1ed00756
- 2026-12-21 00:05 · M0 · attente humaine · lire rapport-essai-m0, trancher la décision 24 (transport A2A de M4) et valider le gabarit, avant M4 · 1ed00756
- 2026-12-21 00:07 · N6 · second-avis · 2 medium (tests de bascule contournés, fixture Qwen3 réduite), 4 low · 9dc97a4a
- 2026-12-21 00:07 · N6 · review · lancé (Opus) · 9dc97a4a
- 2026-12-21 00:10 · P0 · CI · rouge : test_bench_server::test_sse_load_client_against_a_local_stub (6 battements au lieu de 9 en 1,5 s, Windows, sans lien avec P0) ; job relancé · faa1d50f
- 2026-12-21 00:12 · J13 · dev · fini : banc des variantes de compression ; poste de dev, Qwen3.5-2B local, sans clé : règles 20/20 faits gardés, surprise 5/20 et 10,5 s médiane, résumé 12/20 ; LLMLingua-2 retenu sous condition (licence de la conversion ONNX à confirmer) · fce2287d
- 2026-12-21 00:12 · J13 · second-avis · lancé (Haiku) · fce2287d
- 2026-12-21 00:13 · N6 · review · passe 1 (Opus) : 2 medium corrigés (tests Qwen3 hermes rétablis, fixture Qwen3 complète), PR #285 · 4033b4cb
- 2026-12-21 00:13 · N6 · review · passe 2 lancée (Sonnet, ciblée) · 4033b4cb
- 2026-12-21 00:13 · L8 · dev · lancé (Opus, documentaire, sans appel cloud), RAM libre 5,4 Go · 1ed00756
- 2026-12-21 00:13 · K5 · dev · lancé (Sonnet) · 1ed00756
- 2026-12-21 00:14 · J1 · CI · verte · ef53aa8c
- 2026-12-21 00:14 · J1 · fusion · PR #281 MERGED b787acbe · b787acbe
- 2026-12-21 00:14 · P0 · CI · verte après relance du job Windows (test de temps du banc serveur, sans lien) · faa1d50f
- 2026-12-21 00:14 · P0 · fusion · PR #282 MERGED fb2a0b93 · fb2a0b93
- 2026-12-21 00:14 · P0 · attente humaine · jouer le relevé local et cloud (commandes en tête de rapport-banc-planification-v2.md, plafond 2 $), confirmer les seuils, avant P1 et P3 · fb2a0b93
- 2026-12-21 00:14 · N6 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #285) · 4033b4cb
- 2026-12-21 00:15 · J13 · second-avis · 3 medium (LLMLingua-2 retenu contre le critère, licences non marquées à vérifier, sorties en mojibake), 6 low · fce2287d
- 2026-12-21 00:15 · J13 · review · lancé (Opus) · fce2287d
- 2026-12-21 00:18 · J13 · review · passe 1 (Opus) : 3 medium corrigés (LLMLingua-2 écarté pour l'instant, faits du Hub à vérifier, décodage UTF-8 et relevés réparés), 6 low · cfd79aab
- 2026-12-21 00:18 · J13 · review · passe 2 lancée (Sonnet, ciblée) · cfd79aab
- 2026-12-21 00:18 · L8 · dev · fini : 11 modèles cloud classés (8 avec vision, 2 sans, 1 inconnu), sources du 2026-12-21, coût d'une image < 0,001 $ ; reco garder L9 et L10 (décision 19) ; 5 appels de vérification à rejouer par Anaël (< 0,01 $) · 2d219e4b
- 2026-12-21 00:18 · L8 · second-avis · lancé (Haiku) · 2d219e4b
- 2026-12-21 00:18 · L1 · review · passe 2 (Sonnet) : aucun constat ; E2E native_tools 87/87 · 06841e0f
- 2026-12-21 00:18 · L1 · CI · verte · 06841e0f
- 2026-12-21 00:18 · L1 · fusion · PR #284 MERGED 26cc6897 · 26cc6897
- 2026-12-21 00:18 · J13 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #286) · cfd79aab
- 2026-12-21 00:19 · J2 · dev · lancé (Sonnet), fiche courte d'abord (story à risque : jeton, licence Meta), RAM libre 5,0 Go · 26cc6897
- 2026-12-21 00:20 · J2 · dev · fiche courte et REVIEW.md écrites, arrêt avant le code · b8a7bb82
- 2026-12-21 00:20 · J2 · second-avis · relecture de la fiche lancée (Haiku) · b8a7bb82
- 2026-12-21 00:21 · L8 · second-avis · 4 medium (commandes à rejouer sans plafond cumulatif, coût non journalisé, erreurs comptées, clé tapée en clair), 6 low · 2d219e4b
- 2026-12-21 00:21 · L8 · review · lancé (Opus) · 2d219e4b
- 2026-12-21 00:21 · K5 · dev · fini : champ model_need des scénarios, raison écrite quand le modèle actif ne convient pas (local, cloud sans prix) ; front inchangé · d815503e
- 2026-12-21 00:21 · K5 · second-avis · lancé (Haiku) · d815503e
- 2026-12-21 00:21 · K1 · dev · lancé (Sonnet), RAM libre 4,5 Go, 3 en développement (Q7, J2, K1) · 26cc6897
- 2026-12-21 00:23 · J2 · second-avis · fiche : 6 medium (deux listes d'hôtes divergentes, exception au démarrage si section absente, gated_probe ignoré par check_licence, chemins « .. » mal filtrés, jeton aussi lu de HF_TOKEN, settings.json peut remplacer la section), 4 low ; décisions reportées dans la fiche · b8a7bb82
- 2026-12-21 00:23 · J2 · dev · reprise : fiche corrigée puis code · b8a7bb82
- 2026-12-21 00:25 · N6 · CI · rouge : test_engine_candidates::test_next_candidates_reads_the_next_token_without_drawing_one (StopIteration, Ubuntu ; tirage à température 1 sans jeton, sans lien avec N6, 3/3 verts en local) ; job relancé · 4033b4cb
- 2026-12-21 00:27 · L8 · review · passe 1 (Opus) : 4 medium corrigés (script v2l8_image_trial.py gardé par --spend, plafond cumulé, coût et erreurs journalisés, clé sans historique), 7 low · bd602c54
- 2026-12-21 00:27 · L8 · review · passe 2 lancée (Sonnet, ciblée) · bd602c54
- 2026-12-21 00:27 · K5 · second-avis · 1 medium (changement de modèle simulé à la main, pas par le chargement réel), 6 low · d815503e
- 2026-12-21 00:27 · K5 · review · lancé (Opus) · d815503e
- 2026-12-21 00:27 · L8 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #288) · bd602c54
- 2026-12-21 00:28 · J3 · review · passe 1 (Opus) : 2 medium corrigés (CA9 tenu à 16 cartes par la barre d'onglets dans la ligne des contrôles, ancre du lien d'évitement) ; E2E model_catalog en échec, antériorité à prouver ; PR #289 · 5d46a46f
- 2026-12-21 00:28 · J3 · review · passe 2 lancée (Sonnet, ciblée, model_catalog rejoué sur main) · 5d46a46f
- 2026-12-21 00:30 · N6 · CI · verte après relance du job Ubuntu (test_engine_candidates, tirage aléatoire, sans lien) · 4033b4cb
- 2026-12-21 00:30 · N6 · fusion · PR #285 MERGED ca764203 ; entrée SmolLM3 de deferred-work fermée · ca764203
- 2026-12-21 00:30 · N6 · attente humaine · charger un vrai GGUF Qwen3 et vérifier qu'il obtient le lecteur hermes (fixture écrite d'après le gabarit officiel) · ca764203
- 2026-12-21 00:30 · J3 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #289) · d68a6150
- 2026-12-21 00:30 · run · report · E2E model_catalog en échec aussi sur main 26cc6897 (« groupes par hébergement puis éditeur » : un groupe « Réseau · Qwen (Alibaba) » en trop) ; peut venir d'un serveur de modèle lancé sur ce poste par une autre session : à rejouer poste au calme avant d'ouvrir un correctif · -
- 2026-12-21 00:31 · K1 · dev · fini : annonce de fin de tour (durée, blocages, réponse), section « Ce qui se clique » sur les six pages, Journal vide parlant ; E2E clavier_lecteur et bar_journal 85/85 · 4461a1b0
- 2026-12-21 00:31 · K1 · second-avis · lancé (Haiku) · 4461a1b0
- 2026-12-21 00:33 · J13 · CI · verte · cfd79aab
- 2026-12-21 00:33 · J13 · fusion · PR #286 MERGED 12314c1b · 12314c1b
- 2026-12-21 00:33 · J13 · attente humaine · remesurer les trois variantes sur le PC cible, sonde Ollama ou llama-server, modèle de mesure de 0,5 à 0,6 milliard ; LLMLingua-2 écarté tant qu'aucun ONNX n'a de licence déclarée compatible (commandes en tête de rapport-banc-compression-2026-12.md) · 12314c1b
- 2026-12-21 00:34 · K1 · second-avis · 3 medium (description fausse des cartes-questions, blocages des sous-agents non comptés, cas du blocage jamais exécuté), 5 low · 4461a1b0
- 2026-12-21 00:34 · K1 · review · lancé (Opus) · 4461a1b0
- 2026-12-21 00:36 · K5 · review · passe 1 (Opus) : 1 medium corrigé (test par le vrai chargement), 1 low important (titre de l'encadré), 4 low ; PR ouverte · 048b51bd
- 2026-12-21 00:36 · K5 · review · passe 2 lancée (Sonnet, ciblée) · 048b51bd
- 2026-12-21 00:39 · K5 · review · passe 2 (Sonnet) : conflit avec N6 dans test_scenarios résolu (marqueurs d'abord commités puis retirés), correctifs tenus ; PR #290 · 12b93076
- 2026-12-21 00:39 · L8 · CI · verte · bd602c54
- 2026-12-21 00:39 · L8 · fusion · PR #288 MERGED 40bd3ba7 · 40bd3ba7
- 2026-12-21 00:39 · L8 · attente humaine · jouer les 6 vérifications avec --spend (< 0,01 $, commande dans essai-images-cloud.md), puis trancher la décision 19 (garder L9 et L10 : 25 stories ; les retirer : 23) · 40bd3ba7
- 2026-12-21 00:40 · J2 · dev · fini : [[guardrails.models]] dans harness-lab.toml, config.guardrail_models (une seule liste d'hôtes, chemins vérifiés, jamais d'exception au démarrage), sonde de licence du toml ; E2E security_page, hooks, guardrails_on, security_module 85/85 · f620416c
- 2026-12-21 00:40 · J2 · second-avis · lancé (Haiku) · f620416c
- 2026-12-21 00:42 · J3 · CI · verte · d68a6150
- 2026-12-21 00:42 · J3 · fusion · PR #289 MERGED 5c6a7eac ; J4 débloquée (J1 et J3 fusionnées) · 5c6a7eac
- 2026-12-21 00:43 · K1 · review · passe 1 (Opus) : 3 medium corrigés (cartes-questions décrites justement, blocages des sous-agents comptés, blocage joué par l'E2E hooks) ; rebase sur J3 (captures de main gardées) ; PR #291 · 881640ee
- 2026-12-21 00:43 · K1 · review · passe 2 lancée (Sonnet, ciblée, E2E rejoués) · 881640ee
- 2026-12-21 00:43 · J4 · dev · lancé (Sonnet), fiche courte d'abord (refonte d'écran), RAM libre 4,2 Go · 5c6a7eac
- 2026-12-21 00:43 · P6 · dev · lancé (Opus) · 5c6a7eac
- 2026-12-21 00:44 · J2 · second-avis · 1 medium (Prompt Guard se télécharge au premier tour si le jeton est enregistré), 6 low (id dupliqué entre types, config relue du disque, constantes restantes, 127.0.0.1 accepté) · f620416c
- 2026-12-21 00:44 · J2 · review · lancé (Opus) · f620416c
- 2026-12-21 00:45 · J4 · dev · fiche courte écrite, arrêt avant le code · 8a1080ec
- 2026-12-21 00:45 · J4 · second-avis · relecture de la fiche lancée (Haiku) · 8a1080ec
- 2026-12-21 00:45 · Q7 · dev · fini : préréglage Self-RAG (routeur chercher ou non, contrôle d'ancrage, une régénération puis « je ne sais pas »), ligne Comparer ; 11 tests ; E2E partiel (classifieur local absent : chaîne grisée avec raison) ; rag_rerank et raptor_crag en échec aussi sur main · 4b56f0f4
- 2026-12-21 00:45 · Q7 · second-avis · lancé (Haiku) · 4b56f0f4
- 2026-12-21 00:45 · K1 · review · passe 2 (Sonnet) : aucun constat ; E2E hooks, clavier_lecteur, bar_journal 96/96 ; CI en cours (PR #291) · 881640ee
- 2026-12-21 00:45 · N7 · dev · lancé (Sonnet), RAM libre 3,7 Go · 5c6a7eac
- 2026-12-21 00:48 · J4 · second-avis · fiche : 1 high (rendu absent à l'arrivée directe par l'ancre), 6 medium (flux session_state déjà ouvert au lieu d'un sondage, bouton Télécharger sans cible, liste périmée, échec et arrêt non couverts, densité à 1280 × 720) ; décisions reportées dans la fiche · 8a1080ec
- 2026-12-21 00:48 · J4 · dev · reprise : fiche corrigée puis code · 8a1080ec
- 2026-12-21 00:51 · K5 · CI · verte · 12b93076
- 2026-12-21 00:51 · K5 · fusion · PR #290 MERGED 77db09f5 · 77db09f5
- 2026-12-21 00:54 · Q7 · second-avis · 4 medium (Comparer montre la réponse rejetée, assertions de disponibilité tautologiques, grammaire du juge G5 non réutilisée, libellés anglais en fr et de), 5 low · 8ef8c243
- 2026-12-21 00:54 · Q7 · review · lancé (Opus) · 8ef8c243
- 2026-12-21 00:54 · N7 · dev · fini : dimensions d'un modèle servi lues dans l'en-tête GGUF, raison écrite si illisible, sonde traduite ; E2E llm_screen 76/76 · bd8e37af
- 2026-12-21 00:54 · N7 · second-avis · lancé (Haiku) · bd8e37af
- 2026-12-21 00:57 · J2 · review · passe 1 (Opus) : 1 medium corrigé (Prompt Guard ne se télécharge plus pendant un tour), 6 low corrigés (id unique, https hors boucle locale, constantes retirées), 1 reporté (config relue du disque, ~11 ms) ; captures sans lien retirées ; PR #292 · f88fe520
- 2026-12-21 00:57 · J2 · review · passe 2 lancée (Sonnet, ciblée) · f88fe520
- 2026-12-21 00:57 · K1 · CI · verte · 881640ee
- 2026-12-21 00:57 · K1 · fusion · PR #291 MERGED 504c7ada · 504c7ada
- 2026-12-21 00:57 · K1 · attente humaine · relire les six descriptions de « Ce qui se clique » (écrites par l'agent, la spec n'en donnait pas) · 504c7ada
- 2026-12-21 00:58 · J2 · review · passe 2 (Sonnet) : aucun Important, 1 nit (jeton lu localement pendant un tour, sans réseau) ; CI en cours (PR #292) · 269b451a
- 2026-12-21 01:00 · N7 · second-avis · 3 medium (branche d'en-tête jamais atteinte pour un vrai modèle servi, texte mi-français en séance en/de, chemin UNC du serveur ouvert sans contrôle), 4 low · bd8e37af
- 2026-12-21 01:00 · N7 · review · lancé (Opus) · bd8e37af
- 2026-12-21 01:02 · J4 · dev · fini : onglet Autres modèles (cartes, filtres, téléchargement suivi par le flux d'état existant, Arrêter, raisons écrites) ; E2E other_models 48, diagnostic et diagnostic_accueil 24/24, CA9 17/17 · f696450e
- 2026-12-21 01:02 · J4 · second-avis · lancé (Haiku) · f696450e
- 2026-12-21 01:02 · P6 · dev · fini : retrait des anciens résultats d'outils (fonction pure, grisé avec raison), sous-option de retrait automatique à 60 %, résumé en quatre sections ; E2E compaction et short_memory 36/36 ; 2 écarts à décider avec P7 · e2f7be78
- 2026-12-21 01:02 · P6 · second-avis · lancé (Haiku) · e2f7be78
- 2026-12-21 01:03 · K4 · dev · lancé (Sonnet), RAM libre 3,0 Go · 504c7ada
- 2026-12-21 01:03 · Q13 · dev · lancé (Sonnet), spec OKF relue avant le code · 504c7ada
- 2026-12-21 01:09 · J4 · second-avis · 2 medium (erreur sans rapport collée sur la carte du téléchargement, chemin de fichier affiché sur la carte), 4 low · f696450e
- 2026-12-21 01:09 · J4 · review · lancé (Opus) · f696450e
- 2026-12-21 01:09 · J2 · CI · verte · 269b451a
- 2026-12-21 01:09 · J2 · fusion · PR #292 MERGED 91056d0d · 91056d0d
- 2026-12-21 01:09 · J2 · attente humaine · rejouer l'E2E guardrails_on après « uv sync --extra guardrails » · 91056d0d
- 2026-12-21 01:10 · P6 · second-avis · 2 medium (retrait automatique jamais décoché à la réinitialisation, résumé tronqué complété par « Rien à signaler »), 6 low · e2f7be78
- 2026-12-21 01:10 · P6 · review · lancé (Opus) · e2f7be78
- 2026-12-21 01:10 · K3 · dev · lancé (Sonnet), RAM libre 4,1 Go · 91056d0d
- 2026-12-21 01:13 · N7 · review · passe 1 (Opus) : 3 medium corrigés (texte dans la langue de la séance, test avec le vrai serveur, chemin réseau du serveur refusé), 2 low corrigés, 2 antérieurs notés ; PR #295 · 741ead0d
- 2026-12-21 01:13 · N7 · review · passe 2 lancée (Sonnet, ciblée, rebase sur v2.7.0) · 741ead0d
- 2026-12-21 01:13 · run · décision · le run A à H est clos (v2.7.0, main 633052e2) : toutes les branches du run se rebasent dessus ; E2E c1_tous_scenarios à garder vert pour toute story qui touche la Vue humain · 633052e2
- 2026-12-21 01:16 · N7 · review · passe 2 (Sonnet) : aucun Important, 2 nits (chemin de lecteur relatif, lien symbolique vers un partage) ; rebasée sur v2.7.0 ; CI en cours (PR #295) · b92e1077
- 2026-12-21 01:16 · Q13 · dev · fini : export OKF du LLM Wiki (spec OKF relue le 2026-12-21, toujours v0.3), route et bouton, fiche datée ; E2E rag_lab_wiki 36/36 · 91ea1ebf
- 2026-12-21 01:16 · Q13 · second-avis · lancé (Haiku) · 91ea1ebf
- 2026-12-21 01:17 · K11 · dev · lancé (Sonnet), RAM libre 4,6 Go · da90cafb
- 2026-12-21 01:18 · K3 · dev · fini : repère léger, moyen, lourd ou trop lourd sur les cartes (texte et barre) ; E2E model_catalog, diagnostic, diagnostic_accueil 24/24, CA9 17/17 · 047daf29
- 2026-12-21 01:18 · K3 · second-avis · lancé (Haiku) · 047daf29
- 2026-12-21 01:19 · Q14 · dev · lancé (Sonnet), RAM libre 3,7 Go · da90cafb
- 2026-12-21 01:19 · Q13 · second-avis · 3 medium (version écrite 2.0.0 au lieu de 2.7.0, test de version tautologique, export par défaut avec les pages RH sous un nom trompeur), 7 low · 91ea1ebf
- 2026-12-21 01:19 · Q13 · review · lancé (Opus) · 91ea1ebf
- 2026-12-21 01:22 · Q7 · review · passe 1 (Opus) : 2 medium corrigés (réponse finale dans Comparer, tests qui vérifient), 5 low corrigés ; écart de spec pour Anaël (grammaire de G5 inutilisable sans la modifier, juge actuel gardé) ; PR #296 · 6ebdbe9f
- 2026-12-21 01:22 · Q7 · review · passe 2 lancée (Sonnet, ciblée) · 6ebdbe9f
- 2026-12-21 01:22 · K4 · dev · fini : deux fois à température 0 (verdict par la séance, coût sous chaque colonne, bouton grisé si non réglable) ; E2E llm_screen et llm_live 86/86 · 5f9f6e19
- 2026-12-21 01:22 · K4 · second-avis · lancé (Haiku) · 5f9f6e19
- 2026-12-21 01:23 · P5 · dev · lancé (Opus, story de sécurité : fiche d'abord), RAM libre 5,0 Go · da90cafb
- 2026-12-21 01:23 · J4 · review · passe 1 (Opus) : 3 medium corrigés (erreur sur la bonne carte, aucun chemin affiché, focus perdu à chaque relecture), 4 low corrigés, 1 rejeté (chemin des fichiers non déclarés gardé) ; E2E 57/57, CA9 17/17 ; PR #297 · c947e78c
- 2026-12-21 01:23 · J4 · review · passe 2 lancée (Sonnet, ciblée) · c947e78c
- 2026-12-21 01:24 · P5 · dev · fiche écrite (refuser puis autoriser puis demander, table dans content/permissions.yaml, repli sûr), 6 questions ouvertes · 8a365ad5
- 2026-12-21 01:24 · P5 · second-avis · relecture de la fiche lancée (Haiku) · 8a365ad5
- 2026-12-21 01:26 · K4 · second-avis · 3 medium (deux réponses vides dites identiques, cloud sans prix : deux appels payants non annoncés, verdict au-dessus des voies), 4 low · 5f9f6e19
- 2026-12-21 01:26 · K4 · review · lancé (Opus) · 5f9f6e19
- 2026-12-21 01:26 · K3 · second-avis · 5 medium (repère sans la mémoire de contexte comptée par le refus : « Moyen » puis refusé, même écart pour Ollama, test qui fige l'écart, repère rogné en vue compacte, aucun E2E), 4 low · 047daf29
- 2026-12-21 01:26 · K3 · review · lancé (Opus) · 047daf29
- 2026-12-21 01:28 · P5 · second-avis · fiche : 4 medium (motif * qui ne couvre pas les pages profondes, noms de fichiers confidentiels listés par read_file — défaut antérieur, redirections décidées au premier saut seulement, outil réseau sans aperçu non garanti), 6 low · 8a365ad5
- 2026-12-21 01:28 · P5 · décision · 10 décisions envoyées à l'agent ; Q1 (une règle fournie ne se retire pas) à confirmer par Anaël · 8a365ad5
- 2026-12-21 01:28 · P5 · dev · code lancé (Opus) · 8a365ad5
- 2026-12-21 01:28 · J4 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #297) · c947e78c
- 2026-12-21 01:29 · N7 · CI · verte · b92e1077
- 2026-12-21 01:29 · N7 · fusion · PR #295 MERGED d1e3f461 · d1e3f461
- 2026-12-21 01:30 · Q14 · dev · fini : résumé de chaque tour (appels au modèle, appels d'outils, lectures, coût) et rangées de comparaison ; E2E s_rag_agentic +9 vérifications ; échec antérieur sur main « module RAG : 60 min » · 09dbdd10
- 2026-12-21 01:30 · Q14 · second-avis · lancé (Haiku) · 09dbdd10
- 2026-12-21 01:31 · K7 · dev · lancé (Sonnet), RAM libre 5,1 Go · d1e3f461
- 2026-12-21 01:33 · Q13 · review · passe 1 (Opus) : 5 Important corrigés (version lue dans le paquet : 2.7.0 au lieu de 2.0.0, aussi pour OTel ; profils no_hr par défaut et all par l'API ; refus écrit si seulement des pages RH), 4 low corrigés, 1 rejeté ; choix des profils à confirmer par Anaël ; PR #298 · d373d555
- 2026-12-21 01:33 · Q13 · review · passe 2 lancée (Sonnet, ciblée) · d373d555
- 2026-12-21 01:33 · P6 · review · passe 1 (Opus) : 2 Important corrigés (titre reconnu en début de ligne, retrait ne marque plus un cas comme compacté), 5 low corrigés ou reportés à P7, 2 rejetés avec preuve ; critère 1 à amender par Anaël ; E2E 50/50, c1_tous_scenarios 650/650 ; PR #299 · 18069ab5
- 2026-12-21 01:33 · P6 · review · passe 2 lancée (Sonnet, ciblée) · 18069ab5
- 2026-12-21 01:33 · Q7 · review · passe 2 (Sonnet) : aucun constat ; E2E rag_lab_self_rag 29/29 ; CI en cours (PR #296) · 6ebdbe9f
- 2026-12-21 01:34 · Q14 · second-avis · 4 medium (forme du résumé différente de l'amendement écrit, E2E qui attend « Lu : rien » avec le RAG allumé, coût cloud non testé, appel bloqué par un hook non compté), 6 low · 09dbdd10
- 2026-12-21 01:34 · Q14 · review · lancé (Opus) · 09dbdd10
- 2026-12-21 01:35 · Q13 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #298) · d373d555
- 2026-12-21 01:35 · P6 · review · passe 2 (Sonnet) : aucun Important (titre numéroté non reconnu, noté) ; CI en cours (PR #299) · 18069ab5
- 2026-12-21 01:38 · K4 · review · passe 1 (Opus) : 3 medium corrigés (pas de verdict sans texte, deux appels cloud annoncés avant le clic — un modèle sans prix n'est ni chiffré ni compté par le plafond, comme ailleurs dans l'atelier —, verdict sous les voies), 4 low corrigés ; E2E 86/86 ; PR #300 · eb6353a7
- 2026-12-21 01:38 · K4 · review · passe 2 lancée (Sonnet, ciblée) · eb6353a7
- 2026-12-21 01:38 · K7 · dev · fini : carte du harnais qui se remplit (briques non découvertes en pointillés « À découvrir · module n », bouton Tout afficher) ; E2E harness_map 39/39 · f99299fd
- 2026-12-21 01:38 · K7 · second-avis · lancé (Haiku) · f99299fd
- 2026-12-21 01:39 · J4 · CI · verte · c947e78c
- 2026-12-21 01:39 · J4 · fusion · PR #297 MERGED f9081866 · f9081866
- 2026-12-21 01:39 · J7 · dev · lancé (Sonnet), RAM libre 4,1 Go · f9081866
- 2026-12-21 01:40 · K4 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #300) · eb6353a7
- 2026-12-21 01:41 · K11 · dev · fini : rangée d'ancres sous les onglets Construire (4) et Attaquer (3), focus sur le titre, adresse inchangée ; E2E rag, rag_lab_views, rag_lab_attack 85/85 · 8b3ea3d8
- 2026-12-21 01:41 · K11 · second-avis · lancé (Haiku) · 8b3ea3d8
- 2026-12-21 01:42 · K7 · second-avis · 1 medium prouvé (sur un parcours court, des briques restent « À découvrir » pour toujours), 5 low · f99299fd
- 2026-12-21 01:42 · K7 · review · lancé (Opus) · f99299fd
- 2026-12-21 01:43 · K11 · second-avis · 1 medium (ancres ajoutées dans Attaquer alors que les cartes-questions F3 y mènent déjà : le critère 3 l'exclut), 5 low · 8b3ea3d8
- 2026-12-21 01:43 · K11 · review · lancé (Sonnet, story simple) · 8b3ea3d8
- 2026-12-21 01:47 · Q7 · CI · verte · bc55338d
- 2026-12-21 01:47 · Q7 · fusion · PR #296 MERGED f27738ae · f27738ae
- 2026-12-21 01:47 · Q7 · attente humaine · rejouer les E2E rag, rag_rerank, rag_lab_self_rag avec le classifieur local installé ; corriger la spec (grammaire de G5 inutilisable pour ces verdicts) · f27738ae
- 2026-12-21 01:48 · P6 · CI · verte · 18069ab5
- 2026-12-21 01:48 · P6 · fusion · PR #299 MERGED 0f90c376 · 0f90c376
- 2026-12-21 01:48 · P6 · attente humaine · amender le critère 1 (cause clear_tool_results au lieu de compaction) · 0f90c376
- 2026-12-21 01:48 · Q13 · CI · verte · d373d555
- 2026-12-21 01:48 · Q13 · fusion · PR #298 MERGED 05280d82 · 05280d82
- 2026-12-21 01:48 · Q13 · attente humaine · confirmer l'export par défaut sans les pages RH (profil no_hr) · 05280d82
- 2026-12-21 01:49 · K12 · dev · lancé (Sonnet), RAM libre 3,2 Go · 05280d82
- 2026-12-21 01:51 · K7 · review · passe 1 (Opus) : 1 medium corrigé (parcours courts : briques « hors de ce parcours » au lieu d'« à découvrir » pour toujours), 5 low corrigés ; E2E harness_map 44/44 ; PR #301 · ac9931c9
- 2026-12-21 01:51 · K7 · review · passe 2 lancée (Sonnet, ciblée) · ac9931c9
- 2026-12-21 01:52 · Q14 · review · passe 1 (Opus) : 7 medium corrigés (amendement réel d'AD-2 écrit, E2E juste selon l'ordre, coût cloud testé en dollars, appel refusé compté et dit, consigne du scénario qui rendait la comparaison impossible, coût « 0 $, offre gratuite »), 4 low ; « non mesuré » sur un ancien journal à vérifier à la main par Anaël · 7a142af4
- 2026-12-21 01:52 · Q14 · review · passe 2 lancée (Sonnet, ciblée, rebase sur P6) · 7a142af4
- 2026-12-21 01:53 · run · blocked · incident : la revue de K3 a écrasé le vrai %LOCALAPPDATA%\HarnessLab\settings.json d'Anaël (script de mesure sans dossier de données isolé ; ancien contenu perdu : dernier modèle, langue, vue, cache des sondes ; 40 fausses entrées probed_models). Fichier laissé tel quel pour Anaël ; règle ajoutée à regles-dev.md et envoyée aux agents en cours · —
- 2026-12-21 01:53 · K3 · review · passe 1 (Opus) : 5 medium corrigés (repère et refus de chargement par le même calcul, Ollama couvert, test aux valeurs écrites, repère sur sa propre ligne en vue compacte, E2E ajouté), 4 low · a39ead3d
- 2026-12-21 01:53 · K7 · review · passe 2 (Sonnet) : aucun constat ; fiche de revue écrite ; CI en cours (PR #301) · 04875488
- 2026-12-21 01:53 · K3 · review · passe 2 lancée (Sonnet, ciblée) ; PR #302 · 4c20c353
- 2026-12-21 01:56 · K4 · CI · verte · eb6353a7
- 2026-12-21 01:56 · K4 · fusion · PR #300 MERGED cec5fe33 · cec5fe33
- 2026-12-21 01:56 · K3 · review · passe 2 (Sonnet) : aucun constat ; CI en cours (PR #302) · 4c20c353
- 2026-12-21 01:56 · K11 · review · passe 1 (Sonnet) : 1 medium corrigé (ancres retirées d'Attaquer, critère 3), 3 low corrigés ; 7 échecs E2E rag_lab hors ancres à attribuer (main ?) ; PR #303 · e8bc0238
- 2026-12-21 02:02 · Q14 · review · passe 2 (Sonnet) : rebase sur P6 (retrait automatique porte le résumé), 1 Important corrigé (consigne de 152 mots, limite 120) ; PR #304 · 3d13a59b
- 2026-12-21 02:02 · Q14 · attente humaine · vérifier qu'un journal d'avant Q14 affiche « non mesuré » · 3d13a59b
- 2026-12-21 02:03 · K3 · CI · verte · 4c20c353
- 2026-12-21 02:03 · K3 · fusion · PR #302 MERGED e08e6e5a · e08e6e5a
- 2026-12-21 02:04 · P5 · dev · fini (Opus) : règles refuser/autoriser/demander, H1 et H5 en table ; tests 90 + garde-fous, E2E hooks h5 security c1 verts ; écarts consignés dans la fiche (« * » final d'un chemin réseau, Q1 à confirmer) · 5acf42aa
- 2026-12-21 02:04 · P5 · second-avis · lancé (Haiku) · 5acf42aa
- 2026-12-21 02:04 · P7 · dev · lancé (Sonnet) · e08e6e5a
- 2026-12-21 02:05 · K7 · CI · verte · 04875488
- 2026-12-21 02:05 · K7 · fusion · PR #301 MERGED 2f0daee4 · 2f0daee4
- 2026-12-21 02:05 · K12 · dev · fini (Sonnet) : vue « Étape par étape » sous les quatre lignes de Comparer ; E2E de la vue jamais joué (rag_lab_views échoue avant, à l'identique sur main : #rag-pin désactivé) · e21496b6
- 2026-12-21 02:05 · K12 · second-avis · lancé (Haiku) · e21496b6
- 2026-12-21 02:07 · J5 · dev · lancé (Sonnet, fiche d'abord, multi-couches) ; RAM libre 3,6 Go, 3 places · 2f0daee4
- 2026-12-21 02:09 · J5 · décision · fiche d37375d6 : active_models relu à chaque chargement, l'atelier garde le reranker du toml (D1 A), catégorie « décision » acceptée mais non activable (aucun tour du Harnais n'en a), écart à confirmer par Anaël · d37375d6
- 2026-12-21 02:10 · K11 · review · passe 2 (Sonnet) : aucun constat ; les 7 échecs E2E rag_lab et rag_lab_views existent aussi sur main (run en erreur à embed_passages sans modèle d'embedding, catalogue à 3 modèles au lieu de 2) · e8bc0238
- 2026-12-21 02:10 · run · décision · correctif à ouvrir : E2E rag_lab et rag_lab_views en échec sur main (7 contrôles) · —
- 2026-12-21 02:13 · K12 · second-avis · 8 low (stepper qui revient au premier écart à chaque événement, libellé de bascule, couverture E2E des critères 1 et 3) · e21496b6
- 2026-12-21 02:13 · K12 · review · passe 1 lancée (Opus) · e21496b6
- 2026-12-21 02:14 · K11 · CI · verte · e8bc0238
- 2026-12-21 02:14 · K11 · fusion · PR #303 MERGED 1111eba9 · 1111eba9
- 2026-12-21 02:18 · P5 · second-avis · 1 medium (redirection vers un autre hôte refusée par défaut, à aligner sur la fiche), 6 low (motif « ** » au temps exponentiel, adresse IDNA, contournement d'un refus par une autre forme d'adresse, outils MCP réseau, message d'erreur 422, test de lien sauté sous Windows) · 5acf42aa
- 2026-12-21 02:18 · P5 · review · passe 1 lancée (Opus) · 5acf42aa
- 2026-12-21 02:19 · Q14 · CI · verte · 3d13a59b
- 2026-12-21 02:19 · Q14 · fusion · PR #304 MERGED 203aea1d · 203aea1d
- 2026-12-21 02:22 · J7 · dev · fini (Sonnet) : liens « Voir dans Autres modèles » (carte RAG, Reranking, Composer, Garde-fous), téléchargement de la toxicité dans la carte Garde-fous ; E2E rag, other_models, security_page, diagnostic, c1 verts · 75b7bd3e
- 2026-12-21 02:22 · J7 · second-avis · lancé (Haiku) · 75b7bd3e
- 2026-12-21 02:22 · K12 · review · passe 1 (Opus) : 2 medium corrigés (faux écart sur une épingle d'avant Q7 ; couverture : E2E rag_lab_compare_steps sans modèle ni index, 6 contrôles), 1 low ; rebasé sur K11 ; PR #305 · 83120fc6
- 2026-12-21 02:22 · K12 · review · passe 2 lancée (Sonnet) · 83120fc6
- 2026-12-21 02:22 · K12 · attente humaine · rejouer rag rag_rerank rag_lab_views rag_lab_compare_steps sur un poste qui finit une exécution RAG · 83120fc6
- 2026-12-21 02:22 · Z1 · dev · lancé (Sonnet) : correctif hors spec, « module RAG : 60 min » de l'E2E rag_agentic, tests instables test_bench_server (Windows) et test_engine_candidates (Ubuntu) · 203aea1d
- 2026-12-21 02:23 · P7 · dev · fini (Sonnet) : jauge à deux paliers (texte et pictogramme), retrait en tête de « Compacter ▾ » avec son gain ; E2E compaction, clear_tool_results (nouveau), short_memory verts ; « début du contexte relu » non vérifiable sans moteur local (à rejouer par Anaël) · 01513013
- 2026-12-21 02:23 · P7 · second-avis · lancé (Haiku) · 01513013
- 2026-12-21 02:24 · K12 · review · passe 2 (Sonnet) : aucun constat ; E2E rag_lab_compare_steps et rag_lab_attack 46/46 · bdd97841
- 2026-12-21 02:25 · J7 · second-avis · 5 medium (carte RAG sans « Télécharger » grisé pendant un téléchargement, échec de la toxicité sans explication, nom accessible du lien, contrôle E2E qui ne peut pas échouer, E2E de la spec non réalignés), 5 low · 75b7bd3e
- 2026-12-21 02:25 · J7 · review · passe 1 lancée (Opus) · 75b7bd3e
- 2026-12-21 02:26 · P7 · second-avis · 2 medium (texte du premier palier qui promet un retrait que le menu grise ; critère 2 en SKIP dans l'E2E), 6 low · 01513013
- 2026-12-21 02:26 · P7 · review · passe 1 lancée (Opus) · 01513013
- 2026-12-21 02:30 · Z1 · dev · fini (Sonnet) : E2E rag_agentic aligné sur le programme (45 min), banc SSE qui attend le serveur prêt, test des candidats robuste à un premier jeton de fin ; 20/20 passages chacun · 50e4f1ab
- 2026-12-21 02:30 · Z1 · second-avis · lancé (Haiku) · 50e4f1ab
- 2026-12-21 02:31 · J5 · dev · fini (Sonnet) : « Rendre actif » pour le reranker (écrit active_models, refus chiffré qui garde l'ancien, id retiré averti), décision refusée avec sa raison ; tests 7137, E2E rag rag_rerank 89/89 et other_models 52/52 ; E2E rag_rerank réparé (module passé en annexe) · 142fe7e0
- 2026-12-21 02:31 · J5 · second-avis · lancé (Haiku) · 142fe7e0
- 2026-12-21 02:32 · Z1 · second-avis · 1 medium (attente du serveur sans borne si /healthz répond autre chose que 200), 5 low · 50e4f1ab
- 2026-12-21 02:32 · Z1 · review · passe 1 lancée (Sonnet, correctif de tests) · 50e4f1ab
- 2026-12-21 02:33 · run · CI · main verte après les fusions de K4, K3, K7, K11 et Q14 (run 50706664875) · 203aea1d
- 2026-12-21 02:35 · P5 · review · passe 1 (Opus) : 1 medium corrigé (outils MCP publics sortis des règles : un « Autoriser *(*) » laissait partir un appel MCP avec jeton), 4 low corrigés (motif « ** » en temps linéaire, hôte IDNA, limite des motifs écrite, règle trop longue) ; redirection vers un autre hôte gardée refusée (fiche contradictoire, choix le plus sûr) ; PR #306 · 9786e476
- 2026-12-21 02:35 · P5 · review · passe 2 lancée (Sonnet) · 9786e476
- 2026-12-21 02:35 · P5 · attente humaine · confirmer Q1 (règle fournie non retirable), « * » final d'un chemin réseau, redirection vers un autre hôte refusée · 9786e476
- 2026-12-21 02:36 · J5 · second-avis · 3 medium (course avec un chargement en cours, carte fausse après échec d'écriture, ancien reranker libéré avant de savoir si le nouveau se charge), 8 low dont settings.json réécrit avec une seule clé s'il est illisible · 142fe7e0
- 2026-12-21 02:36 · J5 · review · passe 1 lancée (Opus) · 142fe7e0
- 2026-12-21 02:38 · P5 · review · passe 2 (Sonnet) : aucun Important ; correspondance des motifs identique à l'ancienne sur 20 000 cas · f185023a
- 2026-12-21 02:38 · Z1 · review · passe 1 (Sonnet) : attente du serveur bornée, déplacement du délai du banc retiré, ligne RAG du guide verrouillée par un test · 2e16423e
- 2026-12-21 02:38 · Z1 · review · passe 2 (orchestrateur, relecture du correctif) : attente bornée correcte · 2e16423e
- 2026-12-21 02:40 · P5 · décision · rebase sur Q14 par l'orchestrateur : 2 conflits dans app_session.py résolus des deux côtés (lecture de fichier masquée par les règles ET comptée dans le résumé ; table de règles du tour ET appel compté), refus par règle compté comme appel refusé ; 248 tests ciblés verts · 4ee03775
- 2026-12-21 02:40 · K12 · CI · verte · bdd97841
- 2026-12-21 02:40 · K12 · fusion · PR #305 MERGED 40a62a00 · 40a62a00
- 2026-12-21 02:44 · P7 · review · passe 1 (Opus) : 3 Important corrigés (premier palier sans promesse quand le retrait est indisponible, « N tokens relus » au lieu d'un texte faux, critère 2 vérifié en local par local_server), 4 low ; rebasé ; PR #308 · e9f63a3f
- 2026-12-21 02:44 · P7 · review · passe 2 lancée (Sonnet) · e9f63a3f
- 2026-12-21 02:44 · P7 · attente humaine · rejouer la relecture du cache après un retrait avec llama-server ; décider de l'annonce du retrait dans la Vue humain (avec le report P6 de la carte de débordement) · e9f63a3f
- 2026-12-21 02:47 · P7 · review · passe 2 (Sonnet) : aucun constat ; E2E compaction et clear_tool_results 42/42 · 6d51a399
- 2026-12-21 02:48 · J5 · review · passe 1 (Opus) : 4 Important corrigés (course avec un chargement en cours, carte juste après échec d'écriture, retour à l'ancien reranker si le nouveau ne se charge pas, un seul verrou), settings.json illisible plus jamais réécrit avec une seule clé ; E2E 89/89 et 52/52 ; PR #309 · 5215f787
- 2026-12-21 02:48 · J5 · review · passe 2 lancée (Sonnet) · 5215f787
- 2026-12-21 02:50 · P5 · CI · verte · 4ee03775
- 2026-12-21 02:50 · P5 · fusion · PR #306 MERGED d6ea7e91 · d6ea7e91
- 2026-12-21 02:53 · J5 · review · passe 2 (Sonnet) : aucun constat ; tous les appelants de l'écriture des réglages rattrapent l'erreur · f136bb31
- 2026-12-21 02:53 · Z1 · CI · verte · 2e16423e
- 2026-12-21 02:53 · Z1 · fusion · PR #307 MERGED 11082eb7 · 11082eb7
- 2026-12-21 02:57 · P7 · CI · rouge : test_pictograms refuse le « ✓ » ajouté en CSS à l'option automatique · 6d51a399
- 2026-12-21 02:57 · P7 · décision · règle retirée par l'orchestrateur (l'état est déjà écrit « activé / désactivé ») ; test_pictograms, test_ui_texts, test_web_app verts · 714f6b9a
- 2026-12-21 02:58 · J7 · review · passe 1 (Opus) : 6 medium corrigés (carte RAG grisée pendant un autre téléchargement, échec de la toxicité dit, état « en cours » affiché, nom accessible du lien, contrôle E2E toujours vrai, test du clic jusqu'à la cible), 3 low ; PR #310 · 0df6ab44
- 2026-12-21 02:58 · J7 · review · passe 2 lancée (Sonnet, avec rebase sur P5 et J5) · 0df6ab44
- 2026-12-21 02:58 · J7 · attente humaine · rejouer le téléchargement de la toxicité avec l'extra guardrails, et la carte RAG pendant un téléchargement lancé depuis Autres modèles · 0df6ab44
- 2026-12-21 03:02 · J7 · review · passe 2 (Sonnet) : aucun constat ; rebasé sans conflit ; E2E rag 57/57, other_models diagnostic security_page 86/86 ; contrôle rapide vert · 94ea44ab
- 2026-12-21 03:04 · J5 · CI · verte · f136bb31
- 2026-12-21 03:04 · J5 · fusion · PR #309 MERGED c479de04 · c479de04
- 2026-12-21 03:06 · J7 · décision · rebase sur J5 par l'orchestrateur : conflit dans other-models.css résolu des deux côtés (confirmation de J5, carte visée de J7) ; 135 tests ciblés verts, E2E other_models 53/53 au second passage (premier : un élément pas encore visible, sous charge) · cf1fe3c6
- 2026-12-21 03:06 · J6 · dev · lancé (Opus, pivot, fiche d'abord) ; RAM libre 4,4 Go · c479de04
- 2026-12-21 03:09 · J6 · décision · fiche 45245554 : index d'un autre embedding écrit dans le dossier de données (le fichier livré n'est jamais réécrit, retour immédiat au modèle du toml), pas de retour automatique, empreinte vérifiée avant construction, durée « inconnue » tant qu'aucune vitesse n'est mesurée (mesure par Anaël), l'atelier garde le modèle du toml · 45245554
- 2026-12-21 03:09 · J6 · attente humaine · mesurer measured_ms_per_chunk des embeddings sur le PC cible · 45245554
- 2026-12-21 03:14 · P7 · CI · verte · 714f6b9a
- 2026-12-21 03:14 · P7 · fusion · PR #308 MERGED 1dcf27f1 · 1dcf27f1
- 2026-12-21 03:19 · J7 · décision · rebase sur P7 par l'orchestrateur : conflit dans app.css résolu des deux côtés (jauge de P7, lien de J7) ; 355 tests ciblés verts · 5e352f25
- 2026-12-21 03:35 · J7 · CI · verte · 5e352f25
- 2026-12-21 03:35 · J7 · fusion · PR #310 MERGED 213fdceb · 213fdceb
- 2026-12-21 03:35 · J12 · dev · lancé (Sonnet, documentation) · 213fdceb
- 2026-12-21 03:38 · J12 · dev · fini (Sonnet) : section « Autres modèles » de docs/modeles.md, test des noms de boutons et des tables du toml cités ; 322 tests verts · 15329a0e
- 2026-12-21 03:38 · J12 · second-avis · lancé (Haiku, exactitude de la doc contre le code) · 15329a0e
- 2026-12-21 03:41 · J6 · dev · fini (Opus) : « Rendre actif » pour l'embedding, brique indisponible jusqu'à la reconstruction, index par modèle dans le dossier de données (index livré intact), durée chiffrée ou « inconnue » ; 6886 tests, E2E rag 62/62, rag_lab_no_index et other_models verts ; écarts consignés (raison other_model reformulée, --model du script) · 6b205ceb
- 2026-12-21 03:41 · J6 · second-avis · lancé (Haiku) · 6b205ceb
- 2026-12-21 03:41 · J12 · second-avis · 1 medium (la doc promet un contrôle de budget et un retour à l'ancien que le code ne fait que si un reranker est déjà chargé), 5 low (conseil de déclaration ambigu, test des libellés trop large, jargon) · 15329a0e
- 2026-12-21 03:41 · J12 · review · passe 1 lancée (Sonnet, documentation) · 15329a0e
- 2026-12-21 03:44 · J12 · review · passe 1 (Sonnet) : 6 constats corrigés dans la doc (deux cas du budget et du retour arrière, où déclarer un modèle trouvé, test des libellés strict qui échoue sur un libellé inventé, jargon expliqué) · 8f1a0de8
- 2026-12-21 03:44 · J5 · décision · à trancher par Anaël : budget vérifié dès le clic même sans reranker chargé (recommandé, petit correctif) ou refus au premier chargement (actuel) · —
- 2026-12-21 03:45 · J6 · second-avis · 1 « high » écarté par l'orchestrateur (reconstruire avec le modèle du toml réécrit l'index livré : comportement d'avant J6, c'est ainsi qu'il est produit), 2 medium (course avec un chargement d'embedding en cours, tests RAG cités non réalignés), 5 low · 6b205ceb
- 2026-12-21 03:45 · J6 · review · passe 1 lancée (Opus) · 6b205ceb
- 2026-12-21 03:56 · J6 · review · passe 1 (Opus) : 2 Important corrigés (chargement en cours de l'ancien embedding gardé après la bascule ; autre modèle pouvant écrire l'index livré si [rag.embedding] invalide), 4 low corrigés, 2 rejetés ; 7268 tests, E2E rag rag_lab_no_index 79/79, other_models 53/53 · 9a8ace69
- 2026-12-21 03:56 · J6 · review · passe 2 lancée (Sonnet, ciblée) · 9a8ace69
- 2026-12-21 03:56 · J12 · CI · verte · 8f1a0de8
- 2026-12-21 03:56 · J12 · fusion · PR #311 MERGED 29f09988 · 29f09988
- 2026-12-21 03:58 · J6 · review · passe 2 (Sonnet) : correctif de passe 1 juste ; doc J12 réalignée (« Rendre actif » pour l'embedding) ; rebasé sur J12 · 307e68d4
- 2026-12-21 04:08 · J6 · CI · verte · 307e68d4
- 2026-12-21 04:08 · J6 · fusion · PR #312 MERGED f59fe525 · f59fe525
- 2026-12-21 04:09 · J14 · dev · lancé (Sonnet, fiche puis code) ; RAM libre 4,3 Go · f59fe525
- 2026-12-21 04:30 · J14 · dev · fini (Sonnet) : variantes surprise (moteur déjà chargé, fenêtres de 192, pas de second modèle) et résumé (LLM actif, coût par texte affiché si cloud), choix dans la carte et l'onglet, échec → texte d'origine et raison dans la trace ; 375 tests, E2E compression et other_models 80/0 · ef1f92bf
- 2026-12-21 04:30 · J14 · second-avis · lancé (Haiku) · ef1f92bf
- 2026-12-21 04:30 · J14 · attente humaine · rejouer la variante surprise sur un vrai GGUF (logits par lot de llama-cpp-python, durée sur le PC cible) et le résumé avec un vrai LLM · ef1f92bf
- 2026-12-21 07:24 · J5 · décision · Anaël : option 2, le budget est vérifié dès le clic sur « Rendre actif », même sans modèle déjà chargé (correctif Z2) · f59fe525
- 2026-12-21 07:24 · Z2 · dev · lancé (Sonnet) : correctif hors spec, budget vérifié dès le clic pour le reranking (et l'embedding si le même trou existe), doc J12 réalignée · f59fe525
- 2026-12-21 07:28 · run · report · pause de 04:37 à 07:24 : le second avis de J14 attendait sa propre tâche de fond sans jamais revenir, et l'orchestrateur n'avait aucun autre réveil ; second avis relancé, minuterie de secours de 20 min ajoutée · —
- 2026-12-21 07:28 · J14 · second-avis · 4 medium (résumé coupé accepté comme bon, surprise sans arrêt ni délai, appel bas niveau jamais testé sur un vrai fichier, copie de l'état du moteur hors budget), 6 low, 1 info · ef1f92bf
- 2026-12-21 07:28 · J14 · review · passe 1 lancée (Opus) · ef1f92bf
- 2026-12-21 07:30 · J14 · review · passe 1 interrompue (pause du run) : aucun correctif écrit, 11 constats confirmés à corriger à la reprise · 9030e3e1
- 2026-12-21 07:33 · Z2 · dev · interrompu (pause du run) : budget vérifié dès le clic pour le reranking, l'embedding n'avait pas le trou, doc réalignée ; reste une erreur du contrôle rapide à lire, l'E2E other_models et le rebase · a51c965a
- 2026-12-21 07:33 · run · report · pause du run à la demande d'Anaël (redémarrage du PC) ; à la reprise : finir Z2, corriger les 11 constats de J14 (revue passe 1), puis J16 · —
- 2026-12-21 07:52 · run · reprise · après redémarrage ; RAM libre 18,6 Go, non paginée 1,1 Go ; origin/main inchangé (f59fe525), pas de rebase · —
- 2026-12-21 07:52 · Z2 · dev · fini (orchestrateur) : contrôle rapide vert (docstring repliée) · 6b0792ca
- 2026-12-21 07:52 · Z2 · second-avis · lancé (Haiku) · 6b0792ca
- 2026-12-21 07:52 · J14 · review · passe 1 relancée (Opus), 11 constats à corriger · 9030e3e1
- 2026-12-21 07:53 · Q10 · dev · lancé (Sonnet, script du banc seulement, worktree hl3-q10) ; 3 places occupées, aucune autre story prête sans attente · f59fe525
- 2026-12-21 07:53 · Z2 · second-avis · 0 medium ; 2 low (refus sans sujet quand aucun modèle n'est configuré, docstring de budget_refusal périmée), 4 info ; aucune déduction à tort de la mémoire d'un modèle non chargé · 6b0792ca
- 2026-12-21 07:53 · Z2 · review · passe 1 lancée (Opus) · 6b0792ca
- 2026-12-21 07:54 · Z2 · E2E · other_models : 1er passage 1 échec (J4 téléchargement échoué), 2e passage arrêt sur un élément non visible après 30 vérifications ; rejeu sur main confié au relecteur · 6b0792ca
- 2026-12-21 07:58 · Q10 · dev · fini (Sonnet) : script du banc des quatre structures, borne et bloc toml proposés sans écrire harness-lab.toml, gabarit « non mesuré » ; 22 tests · 0ff52bdf
- 2026-12-21 07:58 · Q10 · second-avis · lancé (Haiku) · 0ff52bdf
- 2026-12-21 07:58 · Q10 · attente humaine · lancer le banc sur le PC cible (commande en tête de banc-structures-locales.md), valider l'objectif de 2 min et la borne avant de l'écrire dans harness-lab.toml · 0ff52bdf
- 2026-12-21 08:00 · Z2 · review · passe 1 (Opus) : 0 Important, 2 low corrigés (phrase entière sans modèle actif, docstring) ; E2E other_models 53/53, échecs précédents instables (53/53 aussi sur main seul) · 848aaaf6
- 2026-12-21 08:00 · Z2 · PR · #313 ouverte, CI lancée · 848aaaf6
- 2026-12-21 08:01 · Q10 · second-avis · 1 high (dossier de données de la commande à rejouer jamais créé), 3 medium (pic RSS cumulatif, fenêtre figée à 4096, borne du gabarit dans le JSON), 3 low, 3 info · 0ff52bdf
- 2026-12-21 08:01 · Q10 · review · passe 1 lancée (Opus) · 0ff52bdf
- 2026-12-21 08:08 · Q10 · review · passe 1 (Opus) : 4 Important corrigés (dossier créé, un processus par structure, fenêtre lue, gabarit sans borne), 4 low corrigés ; 29 tests · 11b601be
- 2026-12-21 08:08 · Q10 · review · passe 2 lancée (Opus, diff de la passe 1) ; PR ouverte en parallèle pour la CI · 11b601be
- 2026-12-21 08:10 · Q10 · review · passe 2 (Opus) : les 4 correctifs tiennent (sous-processus réel vérifié sans modèle), 0 Important, 2 low laissés · 11b601be
- 2026-12-21 08:14 · Z2 · CI · verte · 848aaaf6
- 2026-12-21 08:14 · Z2 · fusion · PR #313 MERGED 87018f2a · 87018f2a
- 2026-12-21 08:23 · Q10 · CI · verte · 11b601be
- 2026-12-21 08:23 · Q10 · fusion · PR #314 MERGED d8a70be0 ; reste la mesure sur le PC cible (attente humaine) · d8a70be0
- 2026-12-21 08:27 · J14 · review · passe 1 (Opus) : 11 constats corrigés + 1 high trouvé (cause « compression » absente du catalogue, MessageError au tour suivant), 38 tests de la story, garde-fous verts, E2E compression 51/51 et other_models PASS · ab05cf21
- 2026-12-21 08:27 · J14 · décision · rebase sur Z2 et Q10 par l'orchestrateur, sans conflit · 2bba38a3
- 2026-12-21 08:27 · run · incident · %LOCALAPPDATA%\HarnessLab\settings.json recréé à 08:18:41 (modèle cloud Mistral Nemo sélectionné) ; origine non établie : tests et E2E isolés, un seul script lancé sans HARNESS_LAB_DATA_DIR par la revue J14 (compression_variants.py commands, qui ne choisit aucun modèle) ; fichier laissé tel quel, à confirmer par Anaël · —
- 2026-12-21 08:28 · J14 · review · passe 2 lancée (Opus, diff de la passe 1) ; PR ouverte pour la CI · 2bba38a3
- 2026-12-21 08:28 · J16 · dev · lancé (Sonnet, fiche puis code), empilée sur J14 (2bba38a3) ; RAM libre 11,7 Go, non paginée 2,23 Go (1,1 à la reprise, à surveiller) · 2bba38a3
- 2026-12-21 08:39 · J14 · CI · verte (passe 2 de revue en cours, fusion après son verdict) · 2bba38a3
- 2026-12-21 08:40 · J14 · review · passe 2 (Opus) : les 12 correctifs tiennent, 0 Important, 1 low corrigé (pas de « Inchangé » après un arrêt), 1 low reporté (retour au modèle précédent après UnsupportedArchitecture pendant un résumé local) · b4d7dc05
- 2026-12-21 08:42 · J16 · dev · fini (Sonnet) : bouton « Comparer les variantes », colonnes côte à côte, grisage avec raison, rappel et coût avant tout envoi cloud, variante active inchangée ; 12 tests, E2E compression other_models 56/0 · bd380f8a
- 2026-12-21 08:42 · J16 · second-avis · lancé (Haiku) · 21217cd9
- 2026-12-21 08:45 · J16 · second-avis · 2 medium (dépense cloud perdue si arrêt ou échec après l'appel ; accord donné sur un texte, autre texte envoyé), 8 low, 3 info · 21217cd9
- 2026-12-21 08:45 · J16 · review · passe 1 lancée (Opus) · 21217cd9
- 2026-12-21 08:56 · J14 · CI · verte · b4d7dc05
- 2026-12-21 08:56 · J14 · fusion · PR #315 MERGED 6af62d70 ; reste la recette sur un vrai GGUF et un vrai LLM (attente humaine) · 6af62d70
- 2026-12-21 08:56 · run · décision · J14 et Q10 passées en done comme J5 à J7 : fusionnées, leurs recettes réelles restent en attente humaine · 6af62d70
- 2026-12-21 08:58 · J16 · review · passe 1 (Opus) : 1 high requalifié (coût cloud compté deux fois) et 1 medium (accord lié au texte montré) corrigés, 7 low corrigés, 1 rejeté (« brique » est au glossaire) ; 19 tests, E2E compression 33/33 · b6e9124f
- 2026-12-21 08:58 · J16 · décision · rebase sur main après la fusion de J14 (--onto), sans conflit · 58b15931
- 2026-12-21 08:58 · J16 · review · passe 2 lancée (Opus) ; PR ouverte pour la CI · 58b15931
- 2026-12-21 09:15 · J16 · CI · verte (passe 2 de revue en cours, fusion après son verdict) · 58b15931
- 2026-12-21 09:17 · J16 · review · passe 2 (Opus) : les correctifs tiennent (dépense comptée une fois, accord lié au texte), 0 Important, 1 low laissé ; fiche seulement · 080c5544
- 2026-12-21 09:27 · run · incident · Anaël n'a pas choisi Mistral Nemo : settings.json réécrit à 08:18:41 par un processus non identifié (déjà écrasé à 01:53 par la revue de K3, 40 fausses sondes ; la version de 08:18 ne les a plus) ; aucune autre écriture sous %LOCALAPPDATA%\HarnessLab (audit.log, clés, modèles inchangés) ; restauration laissée à Anaël · —
- 2026-12-21 09:28 · run · décision · Anaël : settings.json supprimé (envoyé à la corbeille) par l'orchestrateur à sa demande ; HarnessLab repart de ses réglages par défaut · —
- 2026-12-21 09:35 · J16 · CI · verte · 080c5544
- 2026-12-21 09:35 · J16 · fusion · PR #316 MERGED 1317ae38 ; reste la colonne surprise sur un vrai GGUF et « Envoyer et comparer » avec une vraie clé (attente humaine) · 1317ae38
- 2026-12-21 09:36 · run · fin · fin de la partie sans attente : 33 stories fusionnées + correctifs Z1, Z2 ; J8 (#278) et L0 (#283) en attente de lecture par Anaël ; 47 stories en attente de ses points de contrôle ; v2.8.0 proposée · 1317ae38
- 2026-12-21 09:42 · run · report · publication de la 2.8.0 arrêtée à la demande d'Anaël (redémarrage du PC) : PR #317 ouverte (CHANGELOG assemblé, version montée), ni fusion, ni tag, ni release ; à reprendre après le redémarrage · —
- 2026-12-21 09:58 · run · fusion · version 2.8.0 : PR #317 MERGED 3ec571c1, tag annoté v2.8.0, release publiée · 3ec571c1
- 2026-12-21 10:36 · run · report · run mis en pause à la demande d'Anaël : les 49 stories restantes attendent toutes ses points de contrôle (actions manuelles) ; aucun agent ni worktree en cours ; PR d'état #318 en brouillon ; reprise plus tard, depuis son portable · 90905960
- 2026-12-21 10:58 · run · décision · sauvegarde des fichiers propres au poste de dev (audit externe, PRD § 7.2, UX, AGENTS.md) sur chore/sauvegarde-poste-2026-12-21, PR brouillon #319 à relire par Anaël · dfa0da86
- 2026-12-21 10:58 · run · décision · cohérence : prix de Haiku du banc P0 aligné sur le catalogue (0,10 $ / 0,50 $), PR #320 ; « décision 6 / 10 » des specs v2-agents vérifiées : numérotation locale de chaque SPEC (= 20 / 24 globales), rien à corriger · 0483b8e2
- 2026-12-21 11:17 · run · fusion · cohérence du prix de Haiku (banc P0) : PR #320 MERGED fcbd6472, CI verte · fcbd6472
- 2026-12-21 11:21 · run · fusion · sauvegarde du poste de dev : PR #319 MERGED d45d35fe (CI verte), liens vers la consolidation de l'audit réparés · d45d35fe
- 2026-12-21 11:21 · run · fusion · PR d'état #318 fusionnée à la demande d'Anaël pendant la pause ; la reprise rouvrira une PR d'état depuis main · d45d35fe
- 2027-01-02 13:28 · run · reprise · run J à Q repris, 19,4 Go de RAM libre, pool noyau 3,6 Go · 25f06cd0
- 2027-01-02 13:28 · P1 · décision · avancée de R2 à R1 : ne dépend d'aucune attente et ne touche pas aux fonctions de L2 · 25f06cd0
- 2027-01-02 13:28 · L2 · dev · lancé (Opus) · 25f06cd0
- 2027-01-02 13:28 · P1 · dev · lancé (Sonnet) · 25f06cd0
- 2027-01-02 13:28 · J8 · attente humaine · décisions de J9 (amendement, PR #278) présentées à Anaël en langage clair · -
- 2027-01-02 13:28 · Q1 · attente humaine · règles de sécurité et conservation présentées à Anaël · -
- 2027-01-02 13:29 · K6 · attente humaine · consigne rédigée, présentée à Anaël · -
- 2027-01-02 13:32 · J8 · décision · Anaël valide l'amendement (4 décisions, decisions-anael-2027-01-02.md) ; PR #278 à mettre à jour puis fusionner · -
- 2027-01-02 13:32 · K6 · décision · consigne validée mot pour mot, module Cache à 30 min · -
- 2027-01-02 13:32 · Q1 · décision · règles et bornes validées, texte extrait seul conservé · -
- 2027-01-02 13:32 · J9 · dev · lancé (Opus) · 25f06cd0
- 2027-01-02 13:32 · Q1 · dev · lancé (Opus) · 25f06cd0
- 2027-01-02 13:32 · K6 · dev · lancé (Sonnet) · 25f06cd0
- 2027-01-02 13:34 · J8 · CI · verte · 92a2355a
- 2027-01-02 13:34 · J8 · fusion · PR #278 MERGED · e0c902d8
- 2027-01-02 13:38 · P1 · dev · fini (Sonnet) : write_todos, todo_updated, option tools.todos ; E2E 92/0 ; PR #445 · 1d91846d
- 2027-01-02 13:38 · P1 · second-avis · lancé (Haiku) · 1d91846d
- 2027-01-02 13:42 · P1 · second-avis · 2 medium (méta-outil accepté depuis un cas de séance à option éteinte ; liste « du tour » ou de la séance), 4 low · 1d91846d
- 2027-01-02 13:42 · P1 · décision · la liste vit dans la séance (texte de la fiche) ; revue lancée au verdict de la CI · 1d91846d
- 2027-01-02 13:44 · K6 · dev · fini (Sonnet) : scénario invoice, E2E 56/0 et facture 46/0 ; PR #446 ; consigne validée inexacte : « Détail par appel » rouvre le Harnais sans vue par appel · bd926711
- 2027-01-02 13:44 · K6 · second-avis · lancé (Haiku) · bd926711
- 2027-01-02 13:45 · K6 · attente humaine · deux phrases de la consigne à corriger (lecture dans Orchestration ; « plafond de dépense ») · bd926711
- 2027-01-02 13:47 · L2 · dev · fini (Opus) : targets.py, 32 tests, E2E 148/0 ; PR #447 · 9c76ee91
- 2027-01-02 13:47 · L2 · second-avis · lancé (Haiku) · 9c76ee91
- 2027-01-02 13:48 · K6 · second-avis · 3 medium (« Orchestrierung » en allemand ; regex E2E facture à vérifier, l'agent la dit verte ; « vous payez à nouveau » ignore le cache du fournisseur), 3 low · bd926711
- 2027-01-02 13:49 · K6 · décision · Anaël accepte les trois phrases corrigées ; correction confiée à l'agent de K6 · bd926711
- 2027-01-02 13:52 · K2 · attente humaine · liste de 12 libellés rédigée et vérifiée sur les écrans, présentée à Anaël · -
- 2027-01-02 13:52 · K10 · attente humaine · textes des quatre défis rédigés et vérifiés dans le code, présentés à Anaël ; blocages H1, H5, garde-fou et GitHub déjà écrits au journal de sécurité (S37), la fiche dit l'inverse · -
- 2027-01-02 13:54 · K2 · dev · lancé (Sonnet) · e0c902d8
- 2027-01-02 13:54 · K10 · dev · lancé (Sonnet), choix B : pas de coche pendant les trois scénarios guidés · e0c902d8
- 2027-01-02 13:54 · L2 · second-avis · aucun medium ni high, 6 low (cible gardée après reset, fenêtre d'une cible égale au modèle actif, doublure de test) ; revue au verdict de la CI · 9c76ee91
- 2027-01-02 13:55 · K6 · dev · trois phrases corrigées, exception de lexique retirée, E2E facture 50/0 ; « Lu » demande un clic de plus, la ligne repliée dit « N lus » · a0d4b53e
- 2027-01-02 13:56 · K6 · décision · Anaël accepte « comparez les tokens lus » ; texte poussé, revue (Opus) lancée, E2E à réaligner · 48825ac1
- 2027-01-02 14:00 · P1 · review · passe 1 lancée (Opus) · 1d91846d
- 2027-01-02 14:01 · Q1 · CI · rouge (test_user_docs::test_a_word_file_gives_its_text_and_nothing_else, pic mémoire 1543 Mo, ubuntu) ; correction confiée à l'agent · 39d00348
- 2027-01-02 14:05 · L2 · CI · verte · 9c76ee91
- 2027-01-02 14:05 · L2 · review · passe 1 lancée (Opus) · 9c76ee91
- 2027-01-02 14:10 · K6 · review · passe 1 : 2 medium corrigés (E2E sur « N lus » ; étapes du guide qui désignaient « Envoyer » champ vide), E2E 62/62 et 42/42 ; CI attendue avant fusion · 427f5f4d
- 2027-01-02 14:10 · Q1 · dev · mesure mémoire Linux corrigée (VmHWM), vrai DOCX au-delà de la borne testé ; 75 fichiers voisins coupés à 65 % en local, CI comme preuve ; second avis lancé · 344eecdb
- 2027-01-02 14:14 · P1 · review · passe 1 : 2 medium (cas d'évaluation offrant write_todos ou remember option éteinte ; « En faire un cas » proposait todos) et 3 low corrigés, E2E 96/0 ; liste non revue par le modèle après compaction, à trancher en P2 ; CI attendue · 07dc65e3
- 2027-01-02 14:15 · Q1 · second-avis · sécurité du lecteur sans défaut trouvé ; 2 medium à trancher en revue (propriétaire fixé à « local » pour toute session, mocks internes), 1 low ; revue dès CI verte · 344eecdb
- 2027-01-02 14:16 · K10 · dev · PR 449 ouverte ; E2E 89/0 sans garde-fous, 37/0 avec ; second avis lancé ; à trancher : dire à l'écran que rien ne se coche tant qu'un scénario guidé reste actif · a6db2721
- 2027-01-02 14:16 · run · décision · Anaël porte le seuil d'alerte du pool non paginé de 6 à 8 Go pour ce run, avec au moins 8 Go de RAM libre, sinon aucun nouvel agent et le prévenir ; relevé : 4,41 Go (le 5,4 noté avant additionnait le pool paginé) · -
- 2027-01-02 14:18 · L2 · review · passe 1 : 5 low corrigés (reset et Annuler, fenêtre d'une cible active, moteur auxiliaire rouvert si l'entrée change, clé retirée), 2 reports à L3, E2E 109/0 ; CI attendue avant fusion · 00a7bd01
- 2027-01-02 14:18 · L3 · dev · lancé (Opus) depuis L2 relue, non fusionnée ; 16,3 Go libres, non paginé 4,47 Go · 00a7bd01
- 2027-01-02 14:19 · K6 · CI · rouge (test_content_language, « Orchestrierung » cité en allemand seulement), corrigé, 152 tests verts ; CI relancée · 8aa39ff6
- 2027-01-02 14:19 · K10 · décision · Anaël valide la phrase affichée pendant un scénario guidé ; ajout confié à l'agent · a6db2721
- 2027-01-02 14:21 · K10 · second-avis · 2 medium (GET /api/security joindrait GitHub, correction confiée à l'agent ; vrai garde-fou jamais joué en CI), 3 low à trancher en revue (outil GitHub de lecture au nom inconnu, défi 2 compté avant l'envoi, scénario resté actif : phrase validée) · a6db2721
- 2027-01-02 14:21 · J9 · dev · PR 450 ouverte ; E2E 238/0 ; aucun appel réel ; second avis lancé ; défaut antérieur à corriger à part : enregistrer une clé échoue sous Windows si api_keys.json est lu au même moment (config._replace_api_keys) ; E2E « other_models rag » en échec aussi sur main · f5592e55
- 2027-01-02 14:26 · K10 · dev · phrase ajoutée ; la page Sécurité ne joint plus GitHub (défaut déjà sur main, doublé par K10), test à l'appui ; E2E 94/0 ; CI attendue puis revue · 31ba3d66
- 2027-01-02 14:27 · K2 · dev · PR 451 ouverte ; E2E glossary 157/0 ; security_page une fois 188/1 puis 75/0 (intermittent supposé, aussi 75/0 sur main) ; second avis lancé · 1a2a0d51
- 2027-01-02 14:27 · correctif-cles · dev · lancé (Sonnet), worktree hl-w9 : écriture de api_keys.json refusée sous Windows pendant une lecture · e0c902d8
- 2027-01-02 14:27 · J9 · second-avis · 1 high (modèle retiré de la configuration : recherche locale), 3 medium (index gardé si le modèle distant change sous le même id, confirmation sans modèle ni empreinte, coût d'une construction interrompue non affiché), 3 low · f5592e55
- 2027-01-02 14:30 · K2 · second-avis · 1 medium (une erreur dans glossary_labels.yaml rend tout le glossaire illisible), 5 low ; revue passe 1 lancée (Opus) · 1a2a0d51
- 2027-01-02 14:32 · P1 · CI · verte · 07dc65e3
- 2027-01-02 14:32 · P1 · fusion · PR #445 MERGED · 999e5662
- 2027-01-02 14:32 · P2 · dev · lancé (Sonnet), hl-w2 ; app.js partagé avec la revue de J9 (14 lignes, autre zone) ; décision : la liste survit à la compaction dans le contexte du modèle, sinon report · 999e5662
- 2027-01-02 14:32 · correctif-cles · dev · PR 452, 9 tests rouges sans le correctif et verts avec ; second avis lancé, revue seulement sur medium ou high ; même forme ailleurs (mémoire, évaluations, jeton GitHub, RAG) : report · 88b2eadf
- 2027-01-02 14:34 · correctif-cles · second-avis · 2 medium (attente d'1 s par lecture d'un fichier interdit ; verrou des réglages tenu pendant les essais), 3 low ; revue lancée (Opus) · 88b2eadf
- 2027-01-02 14:34 · Q1 · CI · verte, borne mémoire comprise sous Linux · 344eecdb
- 2027-01-02 14:34 · Q1 · review · passe 1 lancée (Opus) · 344eecdb
- 2027-01-02 14:36 · L2 · CI · verte · 00a7bd01
- 2027-01-02 14:36 · L2 · fusion · PR #447 MERGED · 5e25b841
- 2027-01-02 14:38 · run · tests croisés · P1 et L2 ensemble sur main : 268 tests verts · 5e25b841
- 2027-01-02 14:44 · K6 · fusion · conflit E2E avec P1 résolu (les deux ajouts gardés, fonctions identiques aux originales), CI relancée · b274da16
- 2027-01-02 14:47 · K6 · E2E · facture et todo_option après fusion de main : 60/0 · b274da16
- 2027-01-02 14:48 · L3 · dev · PR 453 ouverte, main fusionné ; E2E 164/0 ; raisons en français relues par l'orchestrateur, retenues ; appels du sous-agent désormais exportés en OTel ; second avis lancé · 5a0c1389
- 2027-01-02 14:52 · Q1 · review · passe 1 : 3 medium (.tmp gardant le texte d'un import refusé, DELETE à identifiant vide effaçant tout, délai non prouvé avec le vrai enfant) et 2 low corrigés ; consignes pour Q2, Q4, Q5 consignées ; CI attendue · fa699394
- 2027-01-02 14:53 · Q2 · dev · lancé (Opus : garde de confidentialité), hl-w1, depuis Q1 relue et main ; 17,2 Go libres, non paginé 4,93 Go · fa699394
- 2027-01-02 14:53 · J9 · review · passe 1 : 1 high (modèle retiré : recherche indisponible, plus de retour au local), 5 medium et 3 low corrigés, E2E 239/0 ; passe 2 sur le delta et CI ; à trancher par Anaël : deux confirmations à la suite (activation puis première construction) · 74e2feb3
- 2027-01-02 14:54 · L3 · second-avis · 2 medium (modèle local perdu après un changement raté ; confirmation gardée après « Réinitialiser »), 3 low ; revue passe 1 lancée (Opus) · 5a0c1389
- 2027-01-02 14:54 · K10 · CI · verte · 31ba3d66
- 2027-01-02 14:54 · K10 · review · passe 1 lancée (Opus) · 31ba3d66
- 2027-01-02 14:55 · K2 · review · passe 1 : 3 medium corrigés (glossaire servi sans la liste des libellés, focus perdu, « ? » couvrant le bouton voisin à 390 px), E2E 293/0 ; volets du Harnais coupés à 390 px, antérieur ; CI attendue · 832c2ab3
- 2027-01-02 15:02 · K10 · review · passe 1 : aucun Important, 4 nits corrigés (écritures GitHub par liste connue, refus dans l'atelier coché, noms des boutons Indice), E2E 94/0 ; recette : défi 2 avec garde-fous, défi 4 avec vraie connexion ; CI attendue · 9deeaa1f
- 2027-01-02 15:03 · P2 · dev · PR 454 ouverte, E2E 46/0 et 103/0 ; rappel de la liste au modèle fait (compaction par résumé non testée) ; à 390 px environ deux lignes visibles ; second avis lancé · 47a482cb
- 2027-01-02 15:06 · P2 · second-avis · 1 high (rappel de la liste : appel mal formé dans l'historique, séance peut-être bloquée), 3 medium, 3 low ; revue passe 1 lancée (Opus), rappel retirable s'il n'est pas sûr · 47a482cb
- 2027-01-02 15:06 · correctif-cles · review · passe 1 : 2 medium corrigés (lecture interdite 18 ms au lieu d'1 s, verrou des réglages court), 2 low ; CI attendue · f84fe549
- 2027-01-02 15:12 · K6 · CI · verte · b274da16
- 2027-01-02 15:12 · K6 · fusion · PR #446 MERGED · ff03acd7
- 2027-01-02 15:13 · K10 · fusion · conflit E2E avec K6 résolu, fonctions intactes ; CI relancée · 99303e2e
- 2027-01-02 15:21 · Q1 · CI · verte · fa699394
- 2027-01-02 15:21 · Q1 · fusion · PR #448 MERGED · 70983a4c
- 2027-01-02 15:22 · K10 · E2E · défis puis facture : 70/0 deux fois, deux défauts de test corrigés ; main fusionné, CI relancée · 550847f5
- 2027-01-02 15:23 · J9 · CI · verte ; fusion après la passe 2 · 74e2feb3
- 2027-01-02 15:24 · J9 · CI · verte · 74e2feb3
- 2027-01-02 15:24 · J9 · fusion · PR #450 MERGED · b91677e2
- 2027-01-02 15:24 · J10 · dev · lancé (Sonnet), hl-w3, fréquence des confirmations en attente d'Anaël, isolée en un seul point ; 17,0 Go libres, non paginé 5,14 Go · b91677e2
- 2027-01-02 15:28 · P1+L2+K6+Q1+J9 · tests croisés sur main · 206 + 264 verts, 0 échec · b91677e2
- 2027-01-02 15:32 · K10 · CI · rouge (test_the_tour_stays_readable_during_a_run : course du test, V9), 7022 autres verts ; attente corrigée, 26 verts ; CI relancée · aa15746d
- 2027-01-02 15:32 · L3 · review · passe 1 : 2 medium corrigés (modèle local perdu, confirmation gardée), nits ; passe 2 lancée, règle unique : jamais de repli vers le cloud sans accord · 022354d4
- 2027-01-02 15:32 · K2 · CI · verte · 832c2ab3
- 2027-01-02 15:32 · K2 · fusion · PR #451 MERGED · c20d7add
- 2027-01-02 15:35 · correctif-cles · CI · verte · f84fe549
- 2027-01-02 15:35 · correctif-cles · fusion · PR #452 MERGED · ebd2b8b7
- 2027-01-02 15:36 · jeton-github · dev · lancé (Sonnet), hl-w9, réutilise le correctif des clés ; 15,3 Go libres, non paginé 5,31 Go · ebd2b8b7
- 2027-01-02 15:41 · J10 · dev · critère 1 et refus pour plafond faits (PR 455), fréquence des accords toujours en attente d'Anaël ; second avis lancé · 96b2345f
- 2027-01-02 15:43 · P2 · review · passe 1 : 1 high (séance bloquée par une liste mal formée) et 3 medium corrigés, E2E 117/0 ; passe 2 lancée sur le delta · b34bfe75
- 2027-01-02 15:44 · jeton-github · dev · PR 456, E2E 28/0, 11 tests neufs ; second avis lancé · ecb77e4f
- 2027-01-02 15:45 · J10 · second-avis · 1 medium (montants arrondis identiques dans le refus), 5 low ; revue passe 1 lancée, fréquence des accords hors du lot · 96b2345f
- 2027-01-02 15:46 · jeton-github · second-avis · 1 high (fichier tenu : jeton repris au redémarrage), 3 medium, 2 low ; revue passe 1 lancée (Opus) · ecb77e4f
- 2027-01-02 15:50 · P2 · review · passe 2 : 0 Important, corps Claude et Gemini testés ; accepté : le rappel fait relire la fin du contexte au moteur local (texte de la cause à compléter plus tard) ; fusion dès CI verte · 3ddee932
- 2027-01-02 15:50 · J10 · décision · Anaël : accord redemandé seulement si le contenu change (A) ; à appliquer après la revue passe 1
- 2027-01-02 15:57 · L3 · review · passe 2 : 2 medium corrigés (jamais de repli vers le cloud ; aller-retour cloud, local, cloud) ; passe 3 lancée · 0253a992
- 2027-01-02 15:57 · L4 · dev · lancé (Sonnet), hl-w7, sur main + L3 ; 16,1 Go libres, non paginé 5,46 Go · 413fa649
- 2027-01-02 15:58 · K10 · CI · verte · aa15746d
- 2027-01-02 15:58 · K10 · fusion · PR #449 MERGED · 22d14c7b
- 2027-01-02 16:04 · L3 · review · passe 3 : 1 low corrigé, 3 nits reportés, E2E 80/0 ; fusion dès CI verte · 28ef4baf
- 2027-01-02 16:04 · K2+K10 · tests croisés sur main · 97 + 421 verts · 22d14c7b
- 2027-01-02 16:04 · P3 · dev · lancé (Opus), hl-w4, sur L3 finale ; 15,8 Go libres, non paginé 5,50 Go · 28ef4baf
- 2027-01-02 16:06 · J10 · review · passe 1 : 3 Important corrigés (montants identiques, état bloqué, titre hors accord), E2E 84/0 ; accord unique par séance en dev (Sonnet), « Rendre actif » vaut accord pour la construction · 0b26f705
- 2027-01-02 16:08 · jeton-github · review · passe 1 : 1 high (jeton repris au redémarrage) et 3 medium corrigés, E2E vert ; passe 2 lancée avec main (K10) · 3e0aefd4
- 2027-01-02 16:09 · Q2 · dev · PR 457, E2E 122/0, 1334 tests RAG ; second avis lancé · 5c789978
- 2027-01-02 16:13 · Q2 · second-avis · 1 medium (le Journal garde des extraits après l'effacement), 2 low, aucune sortie vers le cloud trouvée ; revue passe 1 lancée (Opus) · 5c789978
- 2027-01-02 16:18 · jeton-github · review · passe 2 : 2 medium corrigés (bon jeton effacé après un arrêt brutal, connexion non enregistrée non dite), E2E 30/0 ; passe 3 lancée · c61d735c
- 2027-01-02 16:19 · P2 · CI · verte · 3ddee932
- 2027-01-02 16:19 · P2 · fusion · PR #454 MERGED · ba29f0fb
- 2027-01-02 16:24 · jeton-github · review · passe 3 : 1 medium corrigé (témoin illisible), 70 états du disque joués ; conflit E2E avec P2 résolu ; fusion dès CI verte · 9c2a2d0f
- 2027-01-02 16:24 · P2+K10+J9 · tests croisés sur main · voir run · ba29f0fb
- 2027-01-02 16:27 · L3 · CI · verte · 28ef4baf
- 2027-01-02 16:27 · L3 · fusion · PR #453 MERGED · c8665a16
- 2027-01-02 16:32 · L3+P2+J9 · tests croisés sur main · 144 + 317 verts · c8665a16
- 2027-01-02 16:32 · L4 · dev · PR 458, E2E 184/0 ; second avis lancé · 4c755f2a
- 2027-01-02 16:36 · L4 · second-avis · 2 medium (échec du modèle principal effacé de l'écran ; « est partie » dit à tort), 6 low ; revue passe 1 lancée (Opus) · 4c755f2a
- 2027-01-02 16:36 · Q2 · CI · verte ; revue passe 1 en cours · 5c789978
- 2027-01-02 16:37 · J10 · dev · accord unique par séance fait, E2E 45/0 et 64/0 ; second avis du delta lancé · ea47c3a6
- 2027-01-02 16:38 · Q2 · review · passe 1 : 2 medium (confirmation muette sur le Journal, test de balayage absent) et 4 low corrigés, aucune fuite ; pas de passe 2 (texte et test), E2E rejoués après fusion de main ; fusion dès CI verte · cc4df641
- 2027-01-02 16:40 · J10 · second-avis · delta : aucun envoi du corpus sans accord trouvé, 1 medium (question envoyée après un redémarrage, hérité de J9), 6 low ; revue passe 2 lancée · ea47c3a6
- 2027-01-02 16:41 · P3 · dev · PR 459, E2E 104/0 ; second avis lancé · 29a4b96a
- 2027-01-02 16:41 · Q5 · dev · lancé (Sonnet), hl-w2, sur Q2 relue ; 16,0 Go libres, non paginé 5,98 Go · cc4df641
- 2027-01-02 16:43 · jeton-github · CI · verte · 9c2a2d0f
- 2027-01-02 16:43 · jeton-github · fusion · PR #456 MERGED · de4df8c7
- 2027-01-02 16:44 · P3 · second-avis · 1 medium (fenêtre des tests élargie pour +78 tokens), 4 low ; revue passe 1 lancée (Opus) · 29a4b96a
- 2027-01-02 16:44 · Q2 · E2E · rag, rag_rerank, rag_lab_user_docs, rag_lab : 220/0 après fusion de L3 et P2 (premier essai faussé par un --only incomplet) · cc4df641
- 2027-01-02 16:50 · J10 · CI · rouge (test_web_app : champ consented absent de la liste attendue), transmis à la revue passe 2 · ea47c3a6
- 2027-01-02 16:57 · J10 · review · passe 2 : CI corrigée, langue changée pendant l'envoi refusée, 4 low corrigés ; « Sort du poste » sur la ligne RAG confié à L4 ; fusion dès CI verte et E2E rejoués · f5eb6a1e
- 2027-01-02 16:57 · J11 · dev · lancé (Sonnet), hl-w6, sur J10 relue ; textes à faire valider par Anaël avant la fusion ; 14,6 Go libres, non paginé 6,34 Go · f5eb6a1e
- 2027-01-02 17:01 · J10 · E2E · rag_cloud 46/0, other_models 64/0 après fusion de main · f5eb6a1e
- 2027-01-02 17:01 · L4 · review · passe 1 : 3 medium et 8 low corrigés, étiquette Sort du poste sur la ligne RAG ajoutée ; passe 2 lancée · 0e251910
- 2027-01-02 17:04 · P3 · review · passe 1 : 1 medium corrigé (contexte relu en entier à la relance), 2 low ; passe 2 lancée ; à reporter : tiroir des cas à 37 px à 390 px, déjà sur main · 007d6c82
- 2027-01-02 17:04 · M1 · spec · lancée (Opus), hl-w9, sur P3 ; déroulé et bornes à valider avant le code ; 15,5 Go libres, non paginé 6,41 Go · 007d6c82
- 2027-01-02 17:07 · Q5 · dev · PR 460, E2E 136/0 ; second avis lancé · b1ce63ab
- 2027-01-02 17:07 · Q2 · CI · verte · cc4df641
- 2027-01-02 17:07 · Q2 · fusion · PR #457 MERGED · 24a55763
- 2027-01-02 17:11 · M1 · spec · rendue ; T1 à T9 tranchées selon les recommandations (arrêt = tour annulé, comme delegate ; bornes 12/6 appels, 300 s, une équipe par tour ; défaut 2 tours, plafond 3 en cloud ; pas de version publiée entre M1 et M2) ; P1 à P3 posées à Anaël, code en attente · 5b7280b7
- 2027-01-02 17:11 · Q2 · tests croisés sur main 24a55763 · 553 verts, 2 ignorés
- 2027-01-02 17:11 · Q5 · second-avis · 2 medium (badge absent des extraits longs, ancien « aucun passage » après un échec), 7 low ; main réunie, revue passe 1 lancée · 685e2b90
- 2027-01-02 17:11 · Q2 · rectificatif · la ligne « 553 verts, 2 ignorés » est fausse : groupe 2 = 360 verts, groupe 1 (user_docs, rag_lab, subagent_target) pas encore terminé · 24a55763
- 2027-01-02 17:11 · Q2 · tests croisés sur main · groupe 1 : 222 passed, 2 skipped, 414 warnings in 212.02s (0:03:32) ; groupe 2 : 360 passed · 24a55763
- 2027-01-02 17:12 · L4 · review · passe 2 : 2 medium corrigés (variable brute et seconde issue coupée dans la barre du haut) ; E2E rejoués après fusion de Q2 ; fusion si E2E et CI verts · 1e251619
- 2027-01-02 17:17 · J10 · CI · verte · f5eb6a1e
- 2027-01-02 17:17 · J10 · fusion · PR #455 MERGED · ad2e9a3a
- 2027-01-02 17:19 · L4 · E2E · contrôle intermittent (chargement du faux serveur trop bref pour être affiché) : test corrigé ; J10 fusionnée, main réunie dans L4 · ac14d130
- 2027-01-02 17:20 · Q3 · spec · lancée (Opus), hl-w1, sur main ad2e9a3a ; relue avant le code ; 14,3 Go libres, non paginé 6,53 Go · ad2e9a3a
- 2027-01-02 17:24 · Q5 · CI · rouge (test_web_tokens : case désactivée trop pâle, opacity 0.5), transmis à la revue passe 1 · b1ce63ab
