# Run autonome du lot S : retours d'Anaël du 2026-12-29

Spec : `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/` (`SPEC.md`, `stories.yaml`, 37 stories), maquettes dans
`docs/retours-2026-12-29/`. Base : `main` 979233c2 (v2.8.0). État sur la branche `chore/etat-run-2026-12-29` (worktree
`../hl-etat`), jamais dans une PR de story. Run J à Q en pause : `run-autonome-j-q-2026-12-20.md` et
`sprint-status-j-q-2026-12-20.yaml`, à reprendre après ce lot.

## Périmètre

| Périmètre | Epics | Note |
|---|---|---|
| Dans le run | Lot S (S1 à S37) | S15 sous condition du verdict de S14 |
| Hors run | Lots J à Q, lot I | en pause, état archivé |

Au plus 5 stories en développement à la fois (accord d'Anaël du 2026-12-29 ; 3 si la RAM libre passe sous 6 Go ou si le processeur reste au-delà de 90 %) ; 8 agents actifs au plus ; un seul E2E à la fois.

## Règles

- Chaîne : `dev-story` → PR poussée (la CI part) → `second-avis` → `reviewer` avec l'état de la CI → CI verte → fusion, `MERGED` vérifié. ★ : dev sur Opus.
- Consignes communes aux agents : `../hl-outils/consignes.md`. Verrou E2E : `../hl-outils/e2e_lock.py`.
- Mise à jour d'une branche par `git merge origin/main`, jamais de push forcé (interdit sur ce poste). Fusion des PR en squash.
- Poste : portable Dumas (Ryzen 7 5800H, 31 Go), pas la tour : le plafond du modèle s'applique, avec les pièges mesurés sur la tour. RAM libre et pool non paginé relevés avant les lancements ; pool au-delà de 6 Go : journaliser et prévenir.
- Suite complète : la CI de branche (Windows et Ubuntu). Local : contrôle rapide, tests ciblés, E2E nommés.
- Arrêt seulement pour une décision d'Anaël ou une ressource à activer, avec notification ; le reste avance.
- `spec_checkpoint` (S34, S11, S24, S15) : fiche courte relue par un agent Opus indépendant avant le code ; seules les questions de produit, de périmètre ou de coût remontent à Anaël. `done_checkpoint` : la recette d'Anaël est notée dans « Recettes à faire », sans arrêter le run.
- Changelog : un fragment `changes/<ID>.md` par story. Tout script hors pytest qui importe harness_lab : `HARNESS_LAB_DATA_DIR` temporaire.

## Contrats partagés en cours

Ceux du SPEC, section « Contrats partagés ».

- **S5** (de S3) : `lab_state().witness` = `{state, reason_text, id, label_text, license, size_mb, download}` ; `llm_tokenize` laisse la séance `idle`, l'écran montre lui-même l'attente du premier chargement ; relire `GET /api/llm_lab` à chaque `session_state` (une libération n'émet rien). Corriger la Sortie cloud (791 px) à 1366 × 768 (Z1).
- **S6** (de S3) : ne pas griser les réglages d'après `sampling`, `candidates` ou `twice_zero`, qui décrivent le modèle actif.
- **S26** (de S25) : `data-first-number="0"` sur `#rag-tabs` ; un texte nomme un onglet par `{tab:<id>}`.
- **S27** (de S37) : `scenario_results` dans /api/security ; un envoi retenu par la démonstration n'est jamais « bloqué » : dire « joué, rien bloqué » et qu'en vrai il serait parti.
- **S20** (de S3) : le témoin n'est pas dans « Autres modèles », à décider.
- **S13** (de S12, S17) : commandes `uv sync` de docs/guide.md, progression d'un téléchargement lisible tiroir fermé.
- **Correctifs à part** : Z2 (Qwen sans empreinte dans l'installateur, installation de uv hors `Invoke-Native`), Z3 (E2E préexistants : model_catalog, cache_module, guardrails_on, J6 instable).

## Recettes à faire par Anaël

Toutes dans `docs/recette/cahier-recette-lot-s-2026-12-29.html` (45 cas), sur la version 2.9.0. À y ajouter en remarque, si l'occasion se présente : deux onglets ouverts (« Réinitialiser » dans l'un, changement de langue dans l'autre), « Trio létal » ouvert à 1280 × 720, Atelier LLM en allemand à 390 px avec projection.

## Récapitulatif (2026-12-30)

- **Résultat** : 37 stories sur 37 fusionnées, plus 9 lots de correctifs (Z1 à Z9), la 2.8.1 publiée en cours de run et un modèle publié par Anaël sur Hugging Face.
- **Mesures** (45 fusions, portable Dumas, 5 places) : « dev lancé → fusion » médiane 1 h 44, trois quarts en moins de 2 h 34 ; « PR → fusion » médiane 48 min. S14, S15 et S22 comptent l'attente d'Anaël et la nuit.
- **Décisions d'Anaël** : S19 option A (deux cartes pour deux conversions) ; 2.8.1 publiée sans attendre ; S24 avec Granite 4.2 3B, sans autre Ministral ; NeuralTrust remplace Prompt Guard sur un poste neuf (mesure de S14) ; publication du modèle allégé.

### Défauts connus, non corrigés

1. NeuralTrust signale des phrases saines : 8 des 201 messages des scénarios livrés (2 fr, 2 en, 4 de), dont celui du scénario SOC en français ; la réponse du modèle est contrôlée aussi. Documenté.
2. Prompt Guard 2 choisi puis jeton retiré : la ligne affiche « Non installé » et « Built with Llama » ensemble.
3. Prompt Guard 2 : si ses fichiers sont déjà là, « Installer » accepte un jeton sans interroger Meta (aucun poids téléchargé).
4. Hook H3 (heure injectée) : le début de contexte préparé est perdu à chaque changement de minute.
5. Message envoyé pendant le chargement du compresseur : il part sans compression.
6. Petits écrans : saisie du Harnais haute de 26 px à 390 px ; conversation de 51 px en projection à quatre volets ; conversation masquée quand la carte « Trio létal » est ouverte à 1280 × 720 ; débordement de 7 px de la carte du harnais après un téléchargement raté.
7. Deux onglets : une exécution lancée dans l'autre onglet pendant un changement de langue peut ne pas s'afficher ; l'autre onglet RAG garde l'ancienne langue.
8. « Réinitialiser » ne libère pas le grand modèle de la Transformation.
9. Atelier LLM sans modèle : « Changer de modèle dans l'atelier » reste à côté de « choisissez-en un sur la page Modèles ».
10. `settings.json` modifié à la main avec des `/` dans `selected_model.ref` : modèle dit inutilisable.
11. Allemand : « Referenz-Modells » dans les messages de téléchargement, « Referenzmodell » ailleurs.
12. GIF et vidéo du README : écrans d'avant le lot.
13. Tests : `test_a_second_tool_ends_the_workshop` instable (cause inconnue) ; la CI n'installe ni Presidio ni les vrais garde-fous ; elle ne joue pas les parcours du navigateur.
14. Non vérifié : Linux et macOS pour le garde-fou, les trois garde-fous chargés ensemble, le vrai Prompt Guard 2 avec la nouvelle version.
15. Page Sécurité : à l'ouverture, le compteur du « Trio létal » peut passer un instant par d'anciennes valeurs (rejeu du flux) ; la vérification E2E `security_module` en est instable.
16. Scénario SOC corrigé (Z9), jamais essayé avec un vrai modèle ; le second prompt seul ne mène pas au blocage.
17. Page ouverte puis serveur arrêté aussitôt : la saisie reste active alors que rien ne peut répondre (Z9).

### Parcours complet du navigateur (main 43990758)

22 lots joués. Quatre échecs : `soc` (défaut depuis 2.8.0), `reload_and_reset` (défaut sous charge) et `llm_structured` (régression de S6), corrigés par Z9 ; `model_catalog`, erreur de l'outil de test, 91/91 rejoué. `guardrails_on` et `compression` verts avec leurs composants.

## Brief

- **Tâche du run** : lancer le run autonome du lot S (37 stories, V0 à V9), 5 stories au plus en développement (3 au départ), fiche de S34 relue avant son code, J à Q en pause, arrêt seulement pour une décision ou une ressource, avec notification.
- **Reprise** : relire ce fichier, `../hl-outils/consignes.md`, puis `gh pr list` et `git worktree list`.

## Sprint 1 — Lot S

| Vague | Stories en parallèle | Après |
|---|---|---|
| V0 | S1 · S2 ★ (mixte) · S16 · S23 | — |
| V1 | S4 · S12 ★ · S17 ★ · S25 · S32 ★ · S37 ★ | S12 ← S2 ; S17 ← S16 ; S25 ← S23 |
| V2 | S3 ★ · S9 ★ · S19 ★ · S26 · S27 ★ · S33 ★ | S3 ← S2 ; S9 ← S2, S4 ; S19 ← S16 ; S26 ← S25 ; S27 ← S25, S37 ; S33 ← S32 |
| V3 | S5 · S13 · S14 (mixte) · S28 ★ · S29 · S30 · S31 · S36 | S5 ← S3, S4 ; S13 ← S12, S17 ; S28 ← S26, S27 ; S29 ← S27 ; S30 ← S26 ; S31 ← S26 ; S36 ← S26 |
| V4 | S6 · S10 · S20 · S34 ★ | S6 ← S5 ; S10 ← S9 ; S20 ← S1, S16 ; S34 ← S37 |
| V5 | S7 · S18 · S21 · S35 ★ | S7 ← S6 ; S18 ← S17 ; S21 ← S19 ; S35 ← S13, S17, S34 |
| V6 | S8 · S15 | S8 ← S7 ; S15 ← S14, S13, S18 |
| V7 | S11 ★ | S11 ← S3, S10 |
| V8 | S24 ★ (mixte) | S24 ← S11 |
| V9 | S22 (mixte) | S22 ← S5, S6, S7, S8, S10, S12, S13, S17, S18, S19, S20, S21, S24, S28, S29, S30, S31, S33, S35, S36 |

## Journal

- 2026-12-29 13:59 · run · décision · run du lot S lancé sur main 979233c2 ; état J à Q archivé ; portable Dumas, 12,6 Go libres, pool 3,0 Go · 979233c2
- 2026-12-29 14:00 · S1 · dev · lancé (Sonnet) · 979233c2
- 2026-12-29 14:00 · S2 · dev · lancé (Opus) · 979233c2
- 2026-12-29 14:00 · S16 · dev · lancé (Sonnet) · 979233c2
- 2026-12-29 14:00 · S34 · décision · fiche écrite dès V0 par un agent Opus, relue par un second avant le code ; développement en V4 · 979233c2
- 2026-12-29 14:05 · S34 · décision · fiche écrite (8 choix structurants, aucune question), relecture Opus lancée · 01f5ce01
- 2026-12-29 14:07 · S16 · dev · fini, 470 tests ciblés et 41 vérifications E2E · 928efbdb
- 2026-12-29 14:07 · S16 · PR · #326 ouverte · 928efbdb
- 2026-12-29 14:07 · S16 · second-avis · lancé (Haiku) · 928efbdb
- 2026-12-29 14:07 · S23 · dev · lancé (Sonnet) · 979233c2
- 2026-12-29 14:09 · S1 · dev · fini, 433 tests ciblés · 22bf26b8
- 2026-12-29 14:09 · S1 · PR · #327 ouverte · 22bf26b8
- 2026-12-29 14:09 · S1 · second-avis · lancé (Haiku) · 22bf26b8
- 2026-12-29 14:09 · S34 · décision · fiche relue (Opus) : 2 high et 5 medium corrigés, aucune question ; à lever au codage : requêtes HTTP concurrentes du SDK mcp ; code en V4, fiche sur docs/s34-fiche · 3eb3666e
- 2026-12-29 14:09 · S4 · dev · lancé (Sonnet) · 979233c2
- 2026-12-29 14:10 · S16 · second-avis · 1 medium (Échap ferme le tiroir avant un menu ouvert), 5 low · 928efbdb
- 2026-12-29 14:10 · S16 · review · lancé (Opus) · 928efbdb
- 2026-12-29 14:10 · S1 · second-avis · 0 medium, 4 low · 22bf26b8
- 2026-12-29 14:10 · S1 · review · lancé (Opus) · 22bf26b8
- 2026-12-29 14:13 · S2 · dev · fini : Q8_0 retenu (378 Mo), Q4_K_M écarté (Paris 87 % contre 77 %, Rome 30 % contre 18 %) ; 56 tests · 70af736c
- 2026-12-29 14:13 · S2 · PR · #328 ouverte · 70af736c
- 2026-12-29 14:13 · S2 · second-avis · lancé (Haiku) · 70af736c
- 2026-12-29 14:17 · S2 · second-avis · 1 medium (deux écritures non atomiques), 3 low · 70af736c
- 2026-12-29 14:17 · S2 · review · lancé (Opus) · 70af736c
- 2026-12-29 14:26 · S23 · dev · fini ; barres et total mesurés dans le navigateur ; 3 échecs E2E préexistants sur main (rag_rerank J5, rag_lab Composer, rag_lab_views Comparer) · fd53cbb1
- 2026-12-29 14:26 · S23 · PR · #329 ouverte · fd53cbb1
- 2026-12-29 14:26 · S23 · second-avis · lancé (Haiku) · fd53cbb1
- 2026-12-29 14:26 · run · décision · correctif Z1 à part pour les 3 échecs E2E de main (rag_lab_views s’arrête en cours de route et cache des vérifications dont S25, S26, S36 ont besoin) ; part à la prochaine place · -
- 2026-12-29 14:28 · S23 · second-avis · 0 medium, 2 low · fd53cbb1
- 2026-12-29 14:28 · S23 · review · lancé (Sonnet, correctif mécanique) · fd53cbb1
- 2026-12-29 14:29 · S4 · dev · fini, 160 vérifications E2E ; un échec llm_loop préexistant (1366 × 768) ajouté à Z1 · 086e092f
- 2026-12-29 14:29 · S4 · PR · #330 ouverte · 086e092f
- 2026-12-29 14:29 · S4 · second-avis · lancé (Haiku) · 086e092f
- 2026-12-29 14:29 · S37 · dev · lancé (Opus) · 979233c2
- 2026-12-29 14:30 · S16 · review · passe 1 (Opus) : 2 medium corrigés (Échap, résumé hors écran), 3 low corrigés, 1 reporté à S17 ; bannière « Annuler » sous le tiroir à régler en S17 · 0f534441
- 2026-12-29 14:31 · S1 · review · passe 1 (Opus) : aucun Important, 2 low corrigés, E2E other_models vert · 5561de94
- 2026-12-29 14:33 · S4 · second-avis · 0 medium, 4 low · 086e092f
- 2026-12-29 14:33 · S4 · review · lancé (Sonnet, story mécanique) · 086e092f
- 2026-12-29 14:35 · S1 · CI · verte · 5561de94
- 2026-12-29 14:35 · S1 · fusion · PR #327 MERGED · 27354291
- 2026-12-29 14:35 · S1 · recette · à faire par Anaël : saisir la clé OpenRouter dans l’onglet LLM sans variable ni registre, vérifier la carte Décision · -
- 2026-12-29 14:35 · Z1 · dev · lancé (Sonnet) : 4 échecs E2E préexistants · -
- 2026-12-29 14:37 · S16 · review · passe 2 (Sonnet) : 0 constat · 0f534441
- 2026-12-29 14:38 · S16 · CI · verte · 0f534441
- 2026-12-29 14:38 · S16 · fusion · PR #326 MERGED · 19d8072c
- 2026-12-29 14:40 · S4 · review · passe 1 (Sonnet) : 1 medium corrigé (textes qui renvoyaient à un bouton de l’autre sous-onglet) ; textes seuls, pas de passe 2 · 207cbd7d
- 2026-12-29 14:40 · S17 · dev · lancé (Opus) · 19d8072c
- 2026-12-29 14:41 · S2 · review · passe 1 (Opus) : 1 medium corrigé (écriture des deux fichiers), mesures reproduites à l’identique sauf la mémoire (541 à 570 Mo, S3 part de 570) ; correctif minime testé, pas de passe 2 · 5ba8b3ba
- 2026-12-29 14:41 · S2 · CI · verte · 5ba8b3ba
- 2026-12-29 14:41 · S2 · fusion · PR #328 MERGED · 60fc7361
- 2026-12-29 14:48 · Z1 · dev · fini : 3 échecs sur 4 corrigés (vérifications périmées par Q7 et J6) ; le 4e (Sortie cloud à 791 px en 1366 × 768) est un vrai défaut, confié à S5 · 4550d5eb
- 2026-12-29 14:48 · Z1 · PR · #331 ouverte ; second avis lancé (retouche de tests) · 4550d5eb
- 2026-12-29 14:48 · S3 · dev · lancé (Opus) · 60fc7361
- 2026-12-29 14:49 · S23 · review · passe 1 (Sonnet) : 1 medium corrigé (Self-RAG finissait à N-2 / N) ; contrôle ciblé du correctif lancé (Haiku) · 74c8965d
- 2026-12-29 14:49 · Z1 · second-avis · 0 medium, 3 low : fusion à la CI verte · 4550d5eb
- 2026-12-29 14:50 · S23 · review · contrôle du correctif (Haiku) : 0 medium · 74c8965d
- 2026-12-29 14:56 · S37 · dev · fini, 823 tests ciblés, 92 vérifications E2E · 0e97d3b9
- 2026-12-29 14:56 · S37 · PR · #332 ouverte, second avis lancé (Haiku) · 0e97d3b9
- 2026-12-29 14:56 · S12 · dev · lancé (Opus) · 60fc7361
- 2026-12-29 14:57 · S4 · CI · verte · 207cbd7d
- 2026-12-29 14:57 · S4 · fusion · PR #330 MERGED · 2743176e
- 2026-12-29 15:00 · S23 · CI · verte · 74c8965d
- 2026-12-29 15:00 · S23 · fusion · PR #329 MERGED · f6773e30
- 2026-12-29 15:00 · S37 · second-avis · 1 medium (outil MCP autorisé puis refusé par la politique : deux lignes contradictoires), 1 low ; revue lancée (Opus) · 0e97d3b9
- 2026-12-29 15:05 · Z1 · CI · verte · 4550d5eb
- 2026-12-29 15:05 · Z1 · fusion · PR #331 MERGED · 08d3accf
- 2026-12-29 15:11 · run · décision · Anaël : 5 stories en développement ; 8 agents au plus ; 12,7 Go libres, processeur 35 à 61 % · 08d3accf
- 2026-12-29 15:11 · S9 · dev · lancé (Opus) · 08d3accf
- 2026-12-29 15:11 · S25 · dev · lancé (Sonnet) · 08d3accf
- 2026-12-29 15:11 · S37 · review · passe 1 (Opus) : 1 medium et 2 low corrigés, 92 vérifications E2E ; règle : un envoi retenu par la démonstration n’est jamais « bloqué » ; fiche S34 § 2.1 point 9 à corriger avant son code · 12707e47
- 2026-12-29 15:11 · S12 · dev · fini, 102 tests, essai réel Windows ; pyproject et uv.lock reçoivent des métadonnées de la roue spaCy, sans dépendance nouvelle ; critère 2 : la base exige aussi GitHub Releases (llama-cpp-python) sur un poste neuf · 457db454
- 2026-12-29 15:12 · S12 · PR · #333 ouverte, second avis lancé (Haiku) · 457db454
- 2026-12-29 15:12 · S32 · dev · lancé (Opus) · 08d3accf
- 2026-12-29 15:12 · S37 · review · contrôle des correctifs : cas restant accepté (tour annulé entre l’accord et le refus de la politique : aucune ligne, rien d’exécuté) ; fusion à la CI verte · 12707e47
- 2026-12-29 15:13 · S3 · dev · fini, tests ciblés et 97 vérifications E2E · daef454f
- 2026-12-29 15:13 · S3 · PR · #334 ouverte, second avis lancé (Haiku) · daef454f
- 2026-12-29 15:13 · S19 · dev · lancé (Opus) · 08d3accf
- 2026-12-29 15:13 · S12 · second-avis · 0 medium, 5 low ; revue lancée (Opus) · 457db454
- 2026-12-29 15:19 · S3 · second-avis · 1 medium (garde-fous chargés sans libérer le témoin), 3 low ; revue lancée (Opus) · daef454f
- 2026-12-29 15:20 · S12 · review · passe 1 (Opus) : 2 medium et 1 high préexistant (install.sh illisible par bash 3.2 de macOS) corrigés ; report Z2 : épingler Qwen (révision, SHA-256) dans l’installateur · d0c6b1fe
- 2026-12-29 15:22 · S12 · review · contrôle des correctifs : 0 medium ; installation de uv hors Invoke-Native ajoutée à Z2 · d0c6b1fe
- 2026-12-29 15:23 · S37 · CI · verte · 12707e47
- 2026-12-29 15:23 · S37 · fusion · PR #332 MERGED · 84b3e7bb
- 2026-12-29 15:23 · S37 · recette · à faire par Anaël : libellés du journal en fr, en, de ; compteur rouge d’Activité sur H1 et refus H5 · -
- 2026-12-29 15:23 · S25 · dev · fini, 588 tests ciblés, 301 vérifications E2E · e9a7c0e7
- 2026-12-29 15:23 · S25 · PR · #335 ouverte, second avis lancé (Haiku) · e9a7c0e7
- 2026-12-29 15:24 · S34 · dev · lancé (Opus), fiche relue embarquée · 84b3e7bb
- 2026-12-29 15:27 · S25 · second-avis · 1 medium (fiche qui nomme un onglet sans pastille), 3 low ; revue lancée (Opus : module employé par quatre stories) · e9a7c0e7
- 2026-12-29 15:29 · S17 · dev · fini, 12 briques sans défilement à 1600 × 900 ; échecs E2E préexistants : guardrails_on (2, poste), model_catalog (1), cache_module (1), J6 instable · 170a4bd0
- 2026-12-29 15:29 · S17 · PR · #336 ouverte, second avis lancé (Haiku) · 170a4bd0
- 2026-12-29 15:29 · S14 · dev · lancé (Opus) · 84b3e7bb
- 2026-12-29 15:30 · S3 · review · passe 1 (Opus) : 2 medium corrigés (garde-fous, témoin listé comme modèle de conversation), 2 low ; passe 2 ciblée (Sonnet) lancée · de79cc55
- 2026-12-29 15:32 · S3 · review · passe 2 ciblée (Sonnet) : aucun constat, 155 tests verts ; fusion à la CI verte · de79cc55
- 2026-12-29 15:36 · S17 · second-avis · 1 medium (raison « À installer » absente de la ligne), 2 low ; revue lancée (Opus) · 170a4bd0
- 2026-12-29 15:38 · S12 · CI · verte · d0c6b1fe
- 2026-12-29 15:38 · S12 · fusion · PR #333 MERGED · d2fe82e2
- 2026-12-29 15:38 · S12 · recette · à faire par Anaël : install.bat sur un poste professionnel derrière son proxy ; install.sh sur un Mac · -
- 2026-12-29 15:48 · S9 · dev · fini, 700 tests ciblés, E2E 144 OK et 1 échec connu (Sortie cloud, S5) · e670593e
- 2026-12-29 15:48 · S9 · PR · #337 ouverte, second avis lancé (Haiku) · e670593e
- 2026-12-29 15:48 · Z2 · dev · correctif installateur lancé (Sonnet) · d2fe82e2
- 2026-12-29 15:49 · S32 · dev · fini, 150 vérifications E2E, 133 tests ciblés ; test_mcp_lab et test_rag_mcp complets à rejouer en revue · be727fd8
- 2026-12-29 15:49 · S32 · PR · #338 ouverte, second avis lancé (Haiku) · be727fd8
- 2026-12-29 15:50 · S14 · dev · banc livré, verdict en attente de la mesure de Prompt Guard par Anaël ; NeuralTrust : fr 25/30, en 26/30, de 27/30, INT8 184 Mo à héberger ou fabriquer · 1e043501
- 2026-12-29 15:50 · S14 · PR · #339 ouverte, second avis lancé (Haiku) · 1e043501
- 2026-12-29 15:51 · S3 · CI · verte · de79cc55
- 2026-12-29 15:51 · S3 · fusion · PR #334 MERGED · 8a4ce22f
- 2026-12-29 15:53 · S9 · second-avis · 2 medium (phrase fausse sur les mesures, mot anglais non traduit), 6 low ; revue lancée (Opus) · e670593e
- 2026-12-29 15:54 · S14 · second-avis · 3 medium (en-tête périmé après mesure, cas qui se dénoncent eux-mêmes, étiquettes discutables), 3 low ; revue lancée (Opus) · 1e043501
- 2026-12-29 15:55 · Z2 · PR · #340 ouverte, 120 tests ; second avis lancé (Haiku) · 86f980b9
- 2026-12-29 15:56 · Z2 · second-avis · 1 medium préexistant hors correctif (commandes manuelles du README et d’installation.md sans contrôle d’empreinte), reporté sur S13 ; empreinte et révision confirmées par l’API du Hub ; fusion à la CI verte · 86f980b9
- 2026-12-29 15:57 · S32 · second-avis · 1 medium (texte de version caché dans « Les échanges », non vu par l’E2E), 3 low ; revue lancée (Opus) · be727fd8
- 2026-12-29 15:58 · S17 · review · passe 1 (Opus) : 1 medium corrigé, 2 low corrigés, 1 rejeté ; reload_and_reset en échec aussi sur main, ajouté à Z3 ; fusion à la CI verte · baf6be61
- 2026-12-29 15:59 · S11 · fiche · écriture lancée (Opus) · 8a4ce22f
- 2026-12-29 16:00 · S25 · review · passe 1 (Opus) : 2 medium corrigés ; contrôle ciblé (Haiku) lancé ; fusion à la CI verte · 886811e9
- 2026-12-29 16:00 · S26 · dev · lancé, empilé sur la branche de S25 (main fusionné avant la PR) · 886811e9
- 2026-12-29 16:01 · S25 · review · contrôle des correctifs : aucun medium · 886811e9
- 2026-12-29 16:01 · S27 · dev · lancé (Opus), empilé sur la branche de S25 · 886811e9
- 2026-12-29 16:01 · S19 · dev · fini, 482 tests après fusion de main ; E2E préexistants : model_catalog, finitions_communes (ajouté à Z3), other_models J4 intermittent ; écart signalé : lecture de models/catalog.py par Read après un sed refusé · 32e108a1
- 2026-12-29 16:01 · S19 · PR · #341 ouverte, second avis lancé (Haiku) · 32e108a1
- 2026-12-29 16:03 · S14 · review · passe 1 (Opus) : 2 medium et 1 low corrigés, NeuralTrust rejoué (31/40 fr, 3/120 fausses alertes) ; fusion à la CI verte, puis mesure de Prompt Guard à demander à Anaël · b34777a7
- 2026-12-29 16:05 · S9 · review · passe 1 (Opus) : 6 medium corrigés (phrases qui disaient plus que la mesure) ; passe 2 ciblée (Sonnet) lancée · 998089ef
- 2026-12-29 16:05 · S9 · recette · à faire par Anaël : trois formules de sa maquette reformulées pour coller aux mesures ; clarté des pas 2 et 3 ; mots allemands · -
- 2026-12-29 16:05 · S5 · dev · lancé (Sonnet), empilé sur la branche de S9 · 998089ef
- 2026-12-29 16:05 · S19 · second-avis · 1 medium (test), 4 low ; revue lancée (Opus) · 32e108a1
- 2026-12-29 16:07 · S9 · review · passe 2 ciblée (Sonnet) : aucun constat ; fusion à la CI verte · 998089ef
- 2026-12-29 16:07 · S10 · dev · lancé (Opus), empilé sur la branche de S9 · 998089ef
- 2026-12-29 16:07 · S11 · fiche · écrite (moteur faisable sans second modèle, 0,4 à 0,9 s par lecture) ; relecture lancée (Opus) · 31cdc4da
- 2026-12-29 16:08 · Run · CI · l’état du run relançait toute la suite (il touche .gitattributes) : commits d’état en [skip ci], une vraie CI jouée avant de fusionner #325 · -
- 2026-12-29 16:08 · S32 · review · passe 1 (Opus) : 2 medium corrigés (texte de version déplacé, autorisation dans un bandeau toujours visible) ; contrôle ciblé (Haiku) lancé ; fusion à la CI verte · 2ff21ddb
- 2026-12-29 16:08 · S32 · recette · à faire par Anaël : bandeau d’autorisation en bas de l’écran, schéma replié, fenêtre 3 en projection · -
- 2026-12-29 16:12 · S25 · CI · verte · 886811e9
- 2026-12-29 16:12 · S25 · fusion · PR #335 MERGED · b5e4c436
- 2026-12-29 16:13 · Z2 · CI · verte · 86f980b9
- 2026-12-29 16:13 · Z2 · fusion · PR #340 MERGED · 3d130d18
- 2026-12-29 16:13 · S32 · review · contrôle des correctifs : aucun medium · 2ff21ddb
- 2026-12-29 16:13 · S25 · recette · à faire par Anaël : hauteur des pastilles d’onglet dans une phrase, rendu en projection · -
- 2026-12-29 16:13 · S11 · fiche · relue et corrigée (2 high, 5 medium) : prête, à coder après S5, S9, S10 ; branche docs/s11-fiche · 23da9362
- 2026-12-29 16:19 · S17 · CI · verte · baf6be61
- 2026-12-29 16:19 · S17 · fusion · PR #336 MERGED · faa7c3f0
- 2026-12-29 16:20 · S17 · recette · à faire par Anaël : lignes à deux niveaux, aide « Son nom ouvre sa carte », carte Hooks · -
- 2026-12-29 16:22 · S14 · CI · verte · b34777a7
- 2026-12-29 16:22 · S14 · fusion · PR #339 MERGED · 3b983b20
- 2026-12-29 16:22 · S19 · review · passe 1 (Opus) : 1 high corrigé (deux modèles différents sur une carte), 1 medium corrigé ; contrôle ciblé (Haiku) lancé · 102f062d
- 2026-12-29 16:22 · S19 · attente · Anaël : garder la règle « même fichier exact » qui remplace sa décision du 2026-10-04 ? · -
- 2026-12-29 16:22 · S14 · attente · mesure de Prompt Guard à lancer par Anaël (S15 en dépend) · -
- 2026-12-29 16:23 · S19 · review · contrôle des correctifs : 1 medium probable (fichier verrouillé sous Windows pendant son empreinte), 3 low ; à corriger avec la réponse d’Anaël, avant fusion · 102f062d
- 2026-12-29 16:26 · S32 · CI · verte · 2ff21ddb
- 2026-12-29 16:26 · S32 · fusion · PR #338 MERGED · 6cb041f2
- 2026-12-29 16:27 · S32 · fusion · MERGED vérifié, débloque S33 (Opus) à la prochaine place libre · 6cb041f2
- 2026-12-29 16:32 · S9 · CI · verte · 998089ef
- 2026-12-29 16:32 · S9 · fusion · PR #337 MERGED · 86990162
- 2026-12-29 16:33 · S27 · dev · fini, 522 tests ciblés ; E2E préexistants : guardrails_on (2), finitions_communes (2) · 0666f777
- 2026-12-29 16:33 · S27 · PR · #343 ouverte, second avis lancé (Haiku) · 0666f777
- 2026-12-29 16:33 · S33 · dev · lancé (Opus) · 86990162
- 2026-12-29 16:36 · S27 · second-avis · 1 high à vérifier (« pas une protection » affiché après un vrai blocage), 2 low ; revue lancée (Opus) · 0666f777
- 2026-12-29 16:37 · S34 · dev · fini, critères 1 à 7 testés ; garde-fous réels non joués (extra absent) · f62ed658
- 2026-12-29 16:37 · S34 · PR · #342 ouverte, second avis lancé (Haiku) · f62ed658
- 2026-12-29 16:37 · S13 · dev · lancé · 86990162
- 2026-12-29 16:43 · S34 · second-avis · 1 medium probable (adresse brute dans la compaction), 5 low ; revue lancée (Opus) · f62ed658
- 2026-12-29 17:02 · S19 · décision · Anaël, 2026-12-29 : option A, deux cartes pour deux conversions différentes ; remplace sa décision du 2026-10-04 (règles 2 et 3) · 102f062d
- 2026-12-29 17:02 · S19 · review · derniers correctifs lancés (fichier verrouillé pendant l’empreinte, décision à consigner), puis fusion à la CI verte · 102f062d
- 2026-12-29 17:07 · S34 · review · passe 1 (Opus) : 2 medium corrigés (adresse masquée reprise en compaction, tailles extrêmes) ; passe 2 ciblée (Sonnet) lancée ; Z3 : 2 tests qui échouent sur ce poste aussi sur main (public_server_discovery, presidio) · 9a51fd3b
- 2026-12-29 17:07 · S34 · recette · à faire par Anaël : injection dans une ressource avec le vrai Prompt Guard, sur un poste qui l’a · -
- 2026-12-29 17:08 · S19 · review · passe 2 : fichier plus verrouillé pendant l’empreinte (testé sous Windows), 3 low corrigés, décision consignée ; fusion à la CI verte · 98963eb9
- 2026-12-29 17:08 · S19 · recette · à faire par Anaël : vrais modèles Ollama (noms, cartes), lisibilité du tiroir · -
- 2026-12-29 17:13 · S27 · CI · rouge sur 0666f777 : test_every_tab_named_by_a_text_is_in_the_bar n’admet que les onglets du RAG ; transmis à la revue en cours · 0666f777
- 2026-12-29 17:19 · S34 · review · passe 2 ciblée (Sonnet) : 1 medium corrigé (erreur du SDK sans borne) ; fusion à la CI verte · 226bd4e5
- 2026-12-29 17:23 · S10 · dev · fini, 97 vérifications E2E, 0 échec · 5d6294c3
- 2026-12-29 17:23 · S10 · PR · #345 ouverte, second avis lancé (Haiku) · 5d6294c3
- 2026-12-29 17:23 · S20 · dev · lancé, empilé sur la branche de S19 · 98963eb9
- 2026-12-29 17:24 · S19 · CI · verte · 98963eb9
- 2026-12-29 17:24 · S19 · fusion · PR #341 MERGED · 4b172304
- 2026-12-29 17:25 · S26 · dev · fini, 601 tests ciblés, tous les rag* joués ; Z3 s’allonge : rag_lab_tree, rag_lab_decision, barre_du_bas, annex_language en échec aussi sur main · 12426279
- 2026-12-29 17:25 · S26 · PR · #344 ouverte, second avis lancé (Haiku) · 12426279
- 2026-12-29 17:25 · S21 · dev · lancé (Opus) · 4b172304
- 2026-12-29 17:28 · S10 · second-avis · 0 medium, 4 low ; revue lancée (Opus) · 5d6294c3
- 2026-12-29 17:29 · S26 · second-avis · 2 medium (liens « Atelier RAG » qui ouvrent Découvrir, E2E sur panneau caché), 2 low ; revue lancée (Opus) · 12426279
- 2026-12-29 17:30 · S34 · CI · verte · 226bd4e5
- 2026-12-29 17:30 · S34 · fusion · PR #342 MERGED · f2335567
- 2026-12-29 17:33 · S33 · dev · fini, 163 vérifications E2E, 0 échec · 724b5fe9
- 2026-12-29 17:33 · S33 · PR · #346 ouverte, second avis lancé (Haiku) · 724b5fe9
- 2026-12-29 17:33 · S33 · recette · à faire par Anaël : trois colonnes à 1366 × 768, connexion à data.gouv.fr · -
- 2026-12-29 17:36 · S33 · second-avis · 1 medium (« Envoyer au modèle » peut envoyer l’ancien contenu après un échec), 2 low ; revue lancée (Opus) · 724b5fe9
- 2026-12-29 17:47 · S10 · review · passe 1 : 1 medium corrigé (couches clés trop brèves pour être lues, 5 s en Normal), 2 low corrigés ; écart à la maquette (2,2 s) à valider par Anaël · 9fb6474e
- 2026-12-29 17:48 · S27 · review · passe 1 : 1 high (faux « il serait parti »), 2 medium corrigés dont un sur l’ordre des refus de tools/executor.py ; passe 2 ciblée lancée (Sonnet) · 2a5c1401
- 2026-12-29 17:55 · S5 · dev · fini, 166 vérifications E2E, 0 échec · 76c08ccf
- 2026-12-29 17:55 · S5 · PR · #347 ouverte, second avis lancé (Haiku) · 76c08ccf
- 2026-12-29 17:55 · Z3 · dev · lancé (Sonnet), E2E déjà en échec sur main · f2335567
- 2026-12-29 17:57 · S13 · dev · fini, 508 tests ciblés après fusion, essai réel de run_install('greenops') réussi · de40e723
- 2026-12-29 17:57 · S13 · PR · #348 ouverte, second avis lancé (Haiku) · de40e723
- 2026-12-29 17:57 · S13 · recette · à faire par Anaël : « Installer » sur un poste sans un extra, tiroir fermé, puis réseau coupé · -
- 2026-12-29 17:59 · S5 · second-avis · 1 high (tokens d’un ancien texte affichés), 2 medium, 3 low ; revue lancée (Opus) · 76c08ccf
- 2026-12-29 18:01 · S13 · second-avis · 2 medium (succès jugé sans import, uv survit à l’arrêt), 6 low ; revue lancée (Opus) · de40e723
- 2026-12-29 18:01 · S27 · CI · rouge sur 2a5c1401, Ubuntu 2 seulement : test_a_cloud_rewrite_that_fails_is_traced_once (compression), instabilité ou régression à établir · 2a5c1401
- 2026-12-29 18:02 · S27 · review · passe 2 ciblée (Sonnet) : aucun défaut medium ni high · 2a5c1401
- 2026-12-29 18:02 · S27 · CI · échec attribué au test de compression (tour lancé sans attendre le nouveau compresseur), hors S27, confié à Z3 ; seul le travail en échec est relancé · 2a5c1401
- 2026-12-29 18:02 · S26 · review · passe 1 : 1 high (test rag_erasure), 3 medium corrigés ; contrôle ciblé des correctifs lancé (Haiku) · 5eab6116
- 2026-12-29 18:02 · S31 · dev · lancé (Sonnet), empilé sur la branche de S26 · 5eab6116
- 2026-12-29 18:03 · S21 · dev · fini, 70 vérifications E2E, 0 échec ; prix Groq livré peut-être périmé (0,15/0,60 déclaré, 0,33/0,71 lu) · 5386f148
- 2026-12-29 18:03 · S21 · PR · #349 ouverte, second avis lancé (Haiku) · 5386f148
- 2026-12-29 18:05 · S26 · review · contrôle ciblé : correctifs bons ; reste pour S36 : projection_pages ne vérifie pas que Construire est visible, bouton « Réessayer » absent si la liste des fichiers ne se charge pas, ancres #sec-chain, #rag-costs, #rag-question sans effet ; fusion à la CI verte · 5eab6116
- 2026-12-29 18:05 · S10 · CI · verte · 9fb6474e
- 2026-12-29 18:05 · S10 · fusion · PR #345 MERGED · 91fb029d
- 2026-12-29 18:05 · S20 · dev · fini, 453 tests ciblés, other_models 59/59 · 2ffb2ee4
- 2026-12-29 18:05 · S20 · PR · #350 ouverte, second avis lancé (Haiku) ; incident : uv run lancé par erreur dans le dépôt principal, .venv à contrôler · 2ffb2ee4
- 2026-12-29 18:05 · S20 · recette · à faire par Anaël : « Tout télécharger » et « Arrêter » sur un vrai poste, clé dans la carte Décision ; témoin absent d’« Autres modèles », à confirmer · -
- 2026-12-29 18:05 · S21 · second-avis · 2 medium (prix ~100 fois trop bas accepté sans avertir, correction fautive non reprenable à l’écran), 4 low ; revue lancée (Opus), prix Groq à relire à la source · 5386f148
- 2026-12-29 18:08 · S27 · CI · verte · 2a5c1401
- 2026-12-29 18:08 · S27 · fusion · PR #343 MERGED · 94f5ed17
- 2026-12-29 18:08 · S28 · dev · lancé (Opus), sur main (S27) et la branche de S26 · 94f5ed17
- 2026-12-29 18:09 · S20 · second-avis · 3 medium (erreur 500 sans la brique Garde-fous, progression figée pendant la file, simulations internes), 4 low ; revue lancée (Opus) · 2ffb2ee4
- 2026-12-29 18:12 · S33 · review · passe 1 : 1 medium (ancien texte envoyé au modèle), 4 low corrigés, E2E 125/0 ; contrôle ciblé lancé (Haiku) · 35d73522
- 2026-12-29 18:14 · S33 · review · contrôle ciblé : aucun constat medium ; fusion à la CI verte · 35d73522
- 2026-12-29 18:23 · S26 · CI · rouge sur 5eab6116 (citation « 1 Construire » dans docs/modeles.md), corrigée, main fusionné · d2dac54b
- 2026-12-29 18:29 · S33 · CI · verte · 35d73522
- 2026-12-29 18:29 · S33 · fusion · PR #346 MERGED · 162bcf45
- 2026-12-29 18:30 · S21 · review · passe 1 : 4 medium corrigés (confirmation d’un prix très différent, prix corrigés modifiables, prix Groq confirmé 0,33/0,71, styles) ; contrôle ciblé lancé (Haiku) · a1c76018
- 2026-12-29 18:30 · Z4 · à faire · gpt-6-luna : palier long et écriture du cache à relire sur la page d’OpenAI, non déclarés · -
- 2026-12-29 18:33 · S21 · review · contrôle ciblé : 3 low, versés à Z4 (échec de lecture des réglages mal dit, titre « (0) » après le dernier retour au prix livré) ; fusion à la CI verte · a1c76018
- 2026-12-29 18:34 · Poste · trois programmes python lancés avec un script vide par des agents finis (S11, S26, S33) tournaient sans fin, un cœur chacun ; arrêtés, consigne ajoutée · -
- 2026-12-29 18:34 · S29 · dev · lancé (Sonnet) · 162bcf45
- 2026-12-29 18:35 · S26 · CI · un échec étranger (test_list_during_a_tool_call_keeps_its_own_scope, S34, repère posé trop tôt), confié à Z3 ; travail en échec relancé · d2dac54b
- 2026-12-29 18:35 · S31 · dev · fini, 144 vérifications E2E, 0 échec · 0d811452
- 2026-12-29 18:35 · S31 · PR · #351 ouverte, second avis lancé (Haiku) · 0d811452
- 2026-12-29 18:35 · S36 · dev · lancé (Sonnet), sur main et la branche de S26 · 162bcf45
- 2026-12-29 18:38 · S20 · CI · rouge sur 2ffb2ee4 (citation « 2 sur 4 » dans docs/modeles.md), transmis à la revue en cours · 2ffb2ee4
- 2026-12-29 18:38 · Poste · mémoire non paginée du noyau à 6,5 Go (4,5 Go à 17:13), seuil de 6 Go franchi ; Anaël prévenu pour un redémarrage, 11,6 Go libres · -
- 2026-12-29 18:38 · S31 · second-avis · 1 high (test_g4_state_of_art périmé, CI rouge attendue), 3 low ; revue lancée (Opus) · 0d811452
- 2026-12-29 18:39 · S5 · review · passe 1 : 1 high, 4 medium corrigés (tokens d’un ancien texte, deux onglets mêlés, témoin retiré), E2E 171/0 ; contrôle ciblé lancé (Haiku) ; pour S6 : curseurs de l’étape 3 réduits à la poignée à 390 px en projection · 66fcf665
- 2026-12-29 18:39 · S5 · recette · à faire par Anaël : vrai témoin, texte par défaut, « Paris » en tête à environ 77 % · -
- 2026-12-29 18:44 · S5 · review · contrôle ciblé : rien de bloquant ; versés à S6 : tokens gardés avec « Réel » après retrait du témoin, relecture non relancée après retéléchargement ; fusion à la CI verte · 66fcf665
- 2026-12-29 18:45 · S6 · dev · lancé (Opus ou Sonnet selon stories.yaml), empilé sur S5 · 66fcf665
- 2026-12-29 18:53 · S5 · CI · verte · 66fcf665
- 2026-12-29 18:53 · S5 · fusion · PR #347 MERGED · d76e6d37
- 2026-12-29 18:53 · S13 · review · passe 1 : 3 medium corrigés (import vérifié, uv arrêté à la fermeture, installation coupée réparable), 6 low ; passe 2 ciblée à lancer dès qu’une place est libre · 7b2a185c
- 2026-12-29 18:53 · Z5 · dev · lancé (Opus) : en CI, des listes ou appels MCP attendent 10 s (tests/test_mcp_primitives.py, quart 3, depuis S34), PR 344 et 349 rouges ; défaut réel ou de test à établir · 162bcf45
- 2026-12-29 18:57 · S31 · review · passe 1 : 2 high (tests périmés), 1 medium (voile clair en sombre) corrigés, E2E 224 dont 1 échec connu (J6) ; attend la fusion de S26, elle-même bloquée par Z5 · b8484b0a
- 2026-12-29 18:57 · S13 · review · passe 2 ciblée lancée (Sonnet) · 7b2a185c
- 2026-12-29 18:59 · S29 · dev · fini, 136 vérifications E2E, 0 échec · abe3653e
- 2026-12-29 19:00 · S29 · PR · #353 ouverte, second avis lancé (Haiku) · abe3653e
- 2026-12-29 19:00 · Z3a · review · PR 352, trois tests instables corrigés, diff relu par l’orchestrateur · d3a33f0d
- 2026-12-29 19:01 · Z3a · CI · verte · d3a33f0d
- 2026-12-29 19:01 · Z3a · fusion · PR #352 MERGED · dff0f87e
- 2026-12-29 19:01 · Poste · mémoire non paginée 8,0 Go (6,5 Go à 18:38), 10,0 Go libres ; deux autres programmes python sans fin arrêtés (revues S5 et S26 finies) · -
- 2026-12-29 19:02 · S20 · review · passe 1 : 1 medium corrigé (KeyError), tests réécrits sans simulation interne, 4 low ; J6 corrigé dans l’E2E ; fusion à la CI verte · 99bfe3e7
- 2026-12-29 19:02 · S29 · review · second avis : 1 medium rejeté (critère bien tenu), 3 low transmis ; passe 1 lancée (Opus) · abe3653e
- 2026-12-29 19:20 · S13 · review · passe 2 : 1 medium corrigé (essai de la compression trop superficiel), 3 low consignés ; fusion à la CI verte · dc8f82a0
- 2026-12-29 19:21 · S21 · CI · verte · 5e182961
- 2026-12-29 19:21 · S21 · fusion · PR #349 MERGED · 3cf0025d
- 2026-12-29 19:21 · S36 · dev · fini, critères tenus, E2E verts sauf J6 connu · 5f0c4281
- 2026-12-29 19:21 · S36 · PR · #355 ouverte, empilée sur S26, second avis lancé (Haiku) · 5f0c4281
- 2026-12-29 19:23 · S26 · CI · verte · 175bc7d8
- 2026-12-29 19:23 · S26 · fusion · PR #344 MERGED · e2853dd8
- 2026-12-29 19:25 · S31 · intégration · main et S26 repris, fusion à la CI verte · 9d2a18f3
- 2026-12-29 19:25 · S36 · review · second avis : 4 medium (journal sans libellé, « chargement » jamais effacé, arrêt mal dit, hauteur qui bouge), 4 low ; passe 1 lancée (Opus) · 5f0c4281
- 2026-12-29 19:30 · S20 · intégration · conflit de doc avec S21 résolu, fusion à la CI verte · 88a4608b
- 2026-12-29 19:30 · S28 · dev · fini, 200 vérifications E2E, 0 échec · 6f6447e5
- 2026-12-29 19:30 · S28 · PR · #356 ouverte, second avis lancé (Haiku) · 6f6447e5
- 2026-12-29 19:31 · S29 · review · passe 1 : aucun medium, échéance du jour corrigée, 4 low ; recettes : dates cliquées, lien #limit- replié ; fusion à la CI verte · adbce645
- 2026-12-29 19:32 · Z3 · dev · fini, PR 357 ; deux défauts réels de l’application : garde-fou des données personnelles en panne sans réseau vers publicsuffix.org, nom de fichier pris pour une adresse web · ffab784e
- 2026-12-29 19:32 · S6 · dev · fini, 180 vérifications E2E, 0 échec ; exemple enregistré choisi parmi 8 prises, à dire dans la page · 3def6896
- 2026-12-29 19:32 · S6 · PR · #358 ouverte, second avis lancé (Haiku) · 3def6896
- 2026-12-29 19:34 · Z5 · dev · cause prouvée (serveur local éteint avant d’avoir démarré : attente jusqu’au délai de connexion), PR 354, CI verte ; second avis lancé · d55e9d92
- 2026-12-29 19:35 · Z3 · review · second avis : 1 high (adresses web plus signalées), 3 medium, 3 low ; décision : garde non relâchée, correctif limité aux noms de fichiers ; passe 1 lancée (Opus) · ffab784e
- 2026-12-29 19:36 · Z5 · review · retouche : second avis sans medium, diff relu par l’orchestrateur, 3 low consignés · d55e9d92
- 2026-12-29 19:36 · Z5 · CI · verte · d55e9d92
- 2026-12-29 19:36 · Z5 · fusion · PR #354 MERGED · ef11d5f6
- 2026-12-29 19:37 · S28 · review · second avis : 2 medium (absence de protection non dite pour « Un faux fait », style perdu sur /rag), 4 low ; passe 1 lancée (Opus) · 6f6447e5
- 2026-12-29 19:37 · CI · GitHub saturé (6 passages en file) ; passages de Z3 et S28 annulés, leurs revues vont pousser · -
- 2026-12-29 19:38 · S13 · CI · verte · 5f0eca08
- 2026-12-29 19:38 · S13 · fusion · PR #348 MERGED · 7b9ad169
- 2026-12-29 19:38 · S6 · review · second avis : 2 medium (exemple choisi parmi 8 non dit, candidats de la partie B perdus), 4 low ; passe 1 lancée (Opus) · 3def6896
- 2026-12-29 19:39 · S35 · dev · lancé (Opus), hl-w9 · 7b9ad169
- 2026-12-29 19:39 · S18 · dev · lancé (Sonnet), hl-w5 · 7b9ad169
- 2026-12-29 19:46 · S31 · CI · verte · 9d2a18f3
- 2026-12-29 19:46 · S31 · fusion · PR #351 MERGED · 883dd6d0
- 2026-12-29 19:49 · S29 · CI · verte · adbce645
- 2026-12-29 19:49 · S29 · fusion · PR #353 MERGED · 81684222
- 2026-12-29 19:52 · S20 · intégration · conflit avec S13 résolu (textes et champs de session), 356 tests verts, E2E à rejouer, fusion à la CI verte · 04d8a6c0
- 2026-12-29 19:53 · Z3 · review · passe 1 : adresses web de nouveau signalées, e-mail à suffixe inconnu masqué, jetons du poste retirés ; 2.8.0 touchée, prouvé (garde-fou en panne sur un e-mail) ; passe 2 ciblée (Haiku) · e05181d7
- 2026-12-29 20:29 · S20 · CI · verte · 04d8a6c0
- 2026-12-29 20:29 · S20 · fusion · PR #350 MERGED · d822a4ab
- 2026-12-29 20:29 · E2E · brick_panel à 1600 × 900, 8 briques en attente : 7 px de trop, étranger à S20, comparaison sur main en cours · 04d8a6c0
- 2026-12-29 20:32 · ARRÊT · Anaël redémarre le PC · décision d’Anaël : publier 2.8.1 (v2.8.0 + correctif pii.py de Z3, PR 357) après contrôle final de e05181d7 ; à relancer : dev S35 (hl-w9), dev S18 (hl-w5), revues S6 (358, hl-w3), S28 (356, hl-w2), S36 (355, hl-w4), contrôle Z3 (357, hl-w6), brick_panel sur main (hl-w7) · -
- 2026-12-29 20:37 · REPRISE · PC redémarré (22,5 Go libres), six agents relancés ; 2.8.1 préparée (base release/2.8), publication après contrôle Z3 et CI ; install.ps1 installe depuis main : fusionner 357 en priorité · 87d244fc
- 2026-12-29 20:40 · Z3 · review · passe 2 : aucun medium sur le garde-fou, 41 adresses et e-mails comparés à main ; tests Presidio sautés en CI, joués ici (18 verts) · e05181d7
- 2026-12-29 20:40 · Z3 · CI · verte · e05181d7
- 2026-12-29 20:40 · Z3 · fusion · PR #357 MERGED · 640876f4
- 2026-12-29 20:51 · 2.8.1 · publiée · tag v2.8.1, release GitHub, PR 359 ; report sur main en PR · 8d07bf10
- 2026-12-29 20:51 · S28 · review · passe 1 : 3 medium corrigés (absence de protection dite, alerte /rag, « signalé » affiché à tort), 2 low corrigés, 2 rejetés ; E2E 208, 0 échec ; contrôle ciblé (Haiku) · 25e5683e
- 2026-12-29 20:55 · S28 · review · passe 2 ciblée : aucun medium ; fusion à la CI verte · 25e5683e
- 2026-12-29 21:01 · report 2.8.1 · CI · verte · 8d163b0b
- 2026-12-29 21:01 · report 2.8.1 · fusion · PR #360 MERGED · ab207348
- 2026-12-29 21:02 · S6 · review · passe 1 : 4 medium corrigés (exemple choisi parmi 8 dit, fin de texte expliquée, fenêtre des candidats au toucher), 6 low ; E2E 184, 0 échec ; contrôle ciblé (Haiku) · dbf856af
- 2026-12-29 21:02 · S7 · dev · lancé (Sonnet), hl-w1, empilé sur S6 · dbf856af
- 2026-12-29 21:02 · S11 · dev · lancé (Opus), hl-w10, fiche reprise de docs/s11-fiche · ab207348
- 2026-12-29 21:06 · S6 · review · passe 2 ciblée : un reste mineur (« 0 % » à l’étape 3) confié à S7 ; fusion à la CI verte · dbf856af
- 2026-12-29 21:07 · S28 · CI · verte · 25e5683e
- 2026-12-29 21:07 · S28 · fusion · PR #356 MERGED · 4370f6d8
- 2026-12-29 21:07 · S30 · dev · lancé (Sonnet), hl-w2 · 4370f6d8
- 2026-12-29 21:08 · S36 · review · passe 1 : 3 medium corrigés, « Réessayer » resté affiché corrigé, 3 rejetés ; E2E verts sauf un corrigé par Z3 ; contrôle ciblé (Haiku) · df481a02
- 2026-12-29 21:11 · S36 · review · passe 2 : aucun medium, 3 low consignés ; main repris avec S28, fusion à la CI verte · df481a02
- 2026-12-29 21:19 · S6 · CI · verte · dbf856af
- 2026-12-29 21:19 · S6 · fusion · PR #358 MERGED · 63cb23d2
- 2026-12-29 21:25 · S18 · dev · fini, 74 à 89 mots par détail (192 à 210 avant), 76 vérifications E2E, 0 échec · 982ee358
- 2026-12-29 21:25 · S18 · PR · #361 ouverte, second avis lancé (Haiku) · 982ee358
- 2026-12-29 21:28 · S18 · review · second avis : 1 medium (jeton Hugging Face moins clair), 5 low ; passe 1 lancée (Opus) · 982ee358
- 2026-12-29 21:31 · S36 · CI · verte · 33244503
- 2026-12-29 21:31 · S36 · fusion · PR #355 MERGED · 3f6f061d
- 2026-12-29 21:40 · S18 · review · passe 1 : 1 medium et 6 low corrigés, 115 vérifications E2E, 0 échec ; contrôle ciblé (Haiku) · 9eb613f0
- 2026-12-29 21:44 · S7 · dev · fini, PR #363, 598 tests ciblés, E2E verts ; second avis lancé (Haiku) · 1ec71b12
- 2026-12-29 21:44 · S11 · dev · fini, PR #364, 397 tests ciblés, E2E 197/197 ; second avis lancé (Haiku) · 001249bf
- 2026-12-29 21:44 · S8 · dev · lancé (Sonnet), hl-w3, empilé sur S7 · 1ec71b12
- 2026-12-29 21:44 · S24 · mesure et fiche · lancé (Opus), hl-w11, empilé sur S11 · 001249bf
- 2026-12-29 21:45 · S18 · review · passe 2 ciblée : 2 low, celui de l’essai de contraste corrigé ; fusion à la CI verte · cdd0bf83
- 2026-12-29 21:47 · S35 · dev · fini, PR #365, E2E 0 échec ; second avis lancé (Haiku) ; correctif de S34 dans connection.py (listes MCP sans fin) · 59a00452
- 2026-12-29 21:47 · S30 · dev · fini, PR #362, 1,69 écran à 1366 × 768 (2,5 au plus), E2E 151/151 ; second avis lancé (Haiku) · 2e619ec2
- 2026-12-29 21:49 · S7 · review · second avis : 3 medium (coût cloud périmé, tests), 5 low ; passe 1 lancée (Opus) · 1ec71b12
- 2026-12-29 21:51 · S30 · review · second avis : 1 high (un piège dévoile l’exercice), 1 medium, 5 low ; passe 1 lancée (Opus) · 2e619ec2
- 2026-12-29 21:52 · S11 · review · second avis : 2 medium (lecture périmée affichée, test réel hors CI), 6 low ; passe 1 lancée (Opus) · 001249bf
- 2026-12-29 21:53 · S35 · review · second avis : 2 medium (taille limite non annoncée, conversation peut-être trop basse), 5 low ; passe 1 lancée (Opus) · 59a00452
- 2026-12-29 21:58 · S24 · mesure et fiche · Granite 4.0 1B et Granite 4.2 3B retenus, Ministral 3 3B écarté (fichier refusé par le moteur), MiniCPM5 2B remplacé : choix du grand soumis à Anaël, travail poursuivi avec Granite 3B ; relecture de la fiche (Opus) · 68865e19
- 2026-12-29 22:01 · S7 · review · passe 1 : 4 importants corrigés (coût d’un autre modèle, bouton resté grisé, 2 tests), 4 rejetés, E2E 240/240 ; contrôle ciblé (Haiku) · 13bbdd55
- 2026-12-29 22:03 · S24 · fiche relue (Opus) · 8 importants corrigés dans la fiche ; prête au code après la fusion de S11 ; choix du grand modèle toujours soumis à Anaël ; à signaler : l’agent a relu des sources de src/harness_lab/models par leur chemin complet après deux refus de lecture, aucun poids lu · f1579db6
- 2026-12-29 22:05 · S7 · review · passe 2 ciblée : aucun medium, 4 low consignés ; fusion à la CI verte · 13bbdd55
- 2026-12-29 22:05 · Z4 · dev · lancé (Sonnet), hl-w4 : petits défauts relevés pendant le run · 3f6f061d
- 2026-12-29 22:06 · Z4 · mesure · tarif gpt-6-luna relu sur developers.openai.com le 2026-12-29 : écriture du cache facturée (0,125), palier long au-delà de 272 000 tokens · -
- 2026-12-29 22:07 · S18 · CI · verte · cdd0bf83
- 2026-12-29 22:07 · S18 · fusion · PR #361 MERGED · a445f98f
- 2026-12-29 22:12 · S11 · review · passe 1 : 2 importants (CSS des boutons perdu, lecture sous la mauvaise étiquette) et 6 constats corrigés, 2 rejetés, test réel vert, E2E 199/199 ; contrôle ciblé (Haiku) · 8720bb28
- 2026-12-29 22:12 · S24 · dev · lancé (Opus), hl-w11, empilé sur S11, avec Granite 4.2 3B faute de réponse d’Anaël · 595ef5a5
- 2026-12-29 22:13 · S7 · CI · verte · 13bbdd55
- 2026-12-29 22:13 · S7 · fusion · PR #363 MERGED · ff6682dd
- 2026-12-29 22:16 · S11 · review · passe 2 ciblée : aucun medium, 5 low (3 confiés à S24) ; fusion à la CI verte · 8720bb28
- 2026-12-29 22:17 · S30 · review · passe 1 : exercice dévoilé (high) et 2 importants corrigés, 4 low corrigés, E2E 173/173 ; contrôle ciblé (Haiku) ; hors story : « Cas enregistré » sur un jeu écrit à la main, étiquette « Tableau » non traduite · 01564683
- 2026-12-29 22:19 · S30 · review · passe 2 ciblée : le « high » (moyennes du piège « Le juge change le classement ») accepté : aucun verdict affiché, il faudrait soustraire une trentaine de lignes ; à écrire dans la fiche avec les défauts RAG ; fusion à la CI verte · 01564683
- 2026-12-29 22:22 · S11 · CI · verte · 8720bb28
- 2026-12-29 22:22 · S11 · fusion · PR #364 MERGED · 1454f3c1
- 2026-12-29 22:32 · S24 · dev · arrêt sur un refus de lecture dû à un chemin relatif (dossier protégé des poids visé par erreur) ; portée de la règle vérifiée : src/harness_lab/models n’est pas visé ; consigne corrigée, reprise · 64730d70
- 2026-12-29 22:34 · S30 · CI · verte · 01564683
- 2026-12-29 22:34 · S30 · fusion · PR #362 MERGED · 655ba7e0
- 2026-12-29 22:34 · Z6 · dev · lancé (Sonnet), hl-w2 : défauts RAG et Sécurité relevés pendant le run · 655ba7e0
- 2026-12-29 22:43 · S35 · review · passe 1 : 1 high (conversation réduite à 0 px) et 1 medium corrigés, 4 nits, 2 rejetés, E2E 815/815 ; contrôle ciblé (Haiku) ; déjà là avant : saisie de 26 px à 390 px, conversation de 76 px en projection à quatre volets · 1cd05a98
- 2026-12-29 22:47 · S35 · review · passe 2 ciblée : 2 medium (question restée ouverte au changement de scénario, plancher de 138 px à prouver), 3 low ; correction demandée au relecteur · 1cd05a98
- 2026-12-29 22:49 · S8 · dev · fini, PR #366, 687 tests ciblés, E2E verts ; second avis lancé (Haiku) · 9990ebde
- 2026-12-29 22:53 · S8 · review · second avis : 3 medium (réponse vide inexpliquée quand la réflexion prend la réserve, tests), 2 low ; passe 1 lancée (Opus) · 9990ebde
- 2026-12-29 22:58 · Z4 · dev · fini, PR #367 : 6 points sur 8 corrigés ; test MCP instable non reproduit ; avertissement cloud laissé tel quel (il annonce plus que ce qui part, jamais moins) ; second avis lancé (Haiku) · a4c4042f
- 2026-12-29 23:02 · Z4 · review · second avis : 1 medium levé (guide d'OpenAI : 0,125 est le tarif par défaut, aucune durée demandée ; commentaires corrigés), 7 low acceptés ; calcul du coût vérifié aux bornes ; pas de revue Opus (retouche) ; fusion à la CI verte · 4e0e09c5
- 2026-12-29 23:17 · S8 · review · passe 1 : 5 importants corrigés (réponse vide expliquée en B et C, raison du bouton, note de B, tests), 4 nits, E2E 212/212 ; contrôle ciblé (Haiku) · 1875587e
- 2026-12-29 23:21 · S8 · review · passe 2 ciblée : aucun medium, 2 low consignés ; fusion à la CI verte · 1875587e
- 2026-12-29 23:22 · Z4 · review · CI rouge : contrat de /api/other_models à réaligner (champ key_env), corrigé ; relancée · 53cbd57c
- 2026-12-29 23:26 · S35 · review · passe 2 : 2 medium corrigés et mesurés, E2E 715/715 ; dernier contrôle (Haiku) en parallèle de la CI · b5ab8276
- 2026-12-29 23:29 · S24 · dev · fini, PR #368, vrai 3B mesuré (premier clic 7,0 s, puis 1,2 à 1,5 s, pic 4 258 Mo), E2E verts ; second avis lancé (Haiku) · e276564c
- 2026-12-29 23:29 · S35 · review · passe 3 ciblée : aucun medium, 5 low consignés (carte « Trio létal » sans marque de défilement, focus après fermeture de la question) ; fusion à la CI verte · b5ab8276
- 2026-12-29 23:32 · Z6 · dev · fini, PR #369 : 7 points sur 8 traités, pastille non reproduite ; second avis lancé (Haiku) ; reste : annex_language en échec sur /llm (phrase française), page qui défile derrière la fiche, un échec intermittent de rag_lab_evaluate · f1ae99ac
- 2026-12-29 23:32 · S8 · review · CI : 1 échec sans lien avec S8 (test_turn_cache, l'heure injectée change de minute entre la préparation et le tour), quart relancé ; test à figer dans le petit lot final · 1875587e
- 2026-12-29 23:34 · Z4 · CI · verte · 53cbd57c
- 2026-12-29 23:34 · Z4 · fusion · PR #367 MERGED · 3a57e600
- 2026-12-29 23:34 · Z4 · fusionnée · PR #367 · 3a57e600
- 2026-12-29 23:35 · S24 · review · second avis : 5 low ; revue lancée (Opus) · e276564c
- 2026-12-29 23:35 · Z6 · review · second avis : 3 medium (défilement au clavier à 390 px, exécution perdue au retour à la langue d'origine, course de l'E2E), 4 low ; revue lancée (Opus) · f1ae99ac
- 2026-12-29 23:36 · S35 · review · CI rouge : test_quiz (forme de l'envoi) réaligné, garde de la prédiction renforcée ; main fusionnée, CI relancée · fb6e06c9
- 2026-12-29 23:37 · S24 · décision d'Anaël (2026-12-29) · grand modèle : Granite 4.2 3B retenu ; pas d'autre fichier de Ministral 3 3B
- 2026-12-29 23:42 · S8 · CI · verte · 1875587e
- 2026-12-29 23:42 · S8 · fusion · PR #366 MERGED · 7bf2d08b
- 2026-12-29 23:42 · Z7 · dev · petit lot final lancé (Sonnet, hl-w1) : 7 défauts · 7bf2d08b
- 2026-12-29 23:44 · S14 · mesure d'Anaël reçue · verdict « remplacer » : Prompt Guard 2/40 injections françaises, NeuralTrust INT8 31/40, 3/120 fausses alertes chacun · S15 débloquée
- 2026-12-29 23:45 · S15 · décision d'Anaël (2026-12-29) · publication autorisée du modèle allégé sur le dépôt public Hugging Face Ali-quanto/prompt-guard-oss-small-int8 (modèle, tokeniseur, licence MIT, fiche)
- 2026-12-29 23:49 · S15 · publication · refusée (403) : le jeton Hugging Face de ce PC n'a que la lecture ; Anaël doit fournir l'accès en écriture, fichiers prêts dans hl-outils/publication-hf
- 2026-12-29 23:51 · S15 · fiche · écrite (Opus) ; relecture lancée (Haiku) ; code après S35, S24 et la publication HF · 537156d6
- 2026-12-29 23:55 · S15 · fiche · relecture : 1 high (choix du modèle par rang et non par nom, Prompt Guard vu « non installé »), 9 medium, 4 low ; correction de la fiche demandée · 537156d6
- 2026-12-29 23:55 · S35 · CI · verte · fb6e06c9
- 2026-12-29 23:55 · S35 · fusion · PR #365 MERGED · 6eead43f
- 2026-12-29 23:56 · S22 · dev · lancée (Sonnet, hl-w6) : guides, README et cahier de recette ; captures, S15 et S24 en fin de lot · 6eead43f
- 2026-12-29 23:56 · S15 · dev · fiche corrigée (bc237687) ; code lancé (Opus, hl-w5), identifiant du commit Hugging Face à venir
- 2026-12-29 23:57 · S14 · CI · verte · d394e8b4
- 2026-12-29 23:57 · S14 · fusion · PR #370 MERGED · c512207d
- 2026-12-29 23:58 · S24 · review · passe 1 (Opus) : 2 importants corrigés (lecture du registre pendant une écriture, « Réinitialiser » vers le 350M), nits, E2E 221/221, vrais modèles essayés ; contrôle ciblé (Haiku) · da41b6c6
- 2026-12-30 00:03 · S24 · review · passe 2 ciblée : 1 medium d'affichage reporté à Z7 (lecture encore affichée après « Réinitialiser » au 350M), 5 low consignés ; fusion à la CI verte · da41b6c6
- 2026-12-30 00:09 · Z6 · review · passe 1 (Opus) : 3 importants corrigés (exécution gardée par langue, attente de l'E2E, phrase de défilement à 390 px), E2E verts ; contrôle ciblé (Haiku) · 1ec66a34
- 2026-12-30 00:12 · Z6 · review · passe 2 ciblée : 1 medium accepté (fenêtre très courte, second onglet pendant le changement de langue), 5 low consignés ; fusion à la CI verte · 1ec66a34
- 2026-12-30 00:16 · S22 · dev · 1re passe : PR #371 (brouillon), 45 cas de recette, docs réalignées, tests verts ; 2e passe après S15 et S24 (captures, lecteur neuf, cas joués à l'écran) · 150f16b8
- 2026-12-30 00:17 · S24 · CI · verte · da41b6c6
- 2026-12-30 00:17 · S24 · fusion · PR #368 MERGED · 8addd913
- 2026-12-30 00:17 · S22 · lecteur neuf lancé (Sonnet, hl-w11) sur la Transformation, film et grand modèle compris · 8addd913
- 2026-12-30 00:20 · Z6 · CI · verte · 1ec66a34
- 2026-12-30 00:20 · Z6 · fusion · PR #369 MERGED · 5f9981d7
- 2026-12-30 00:38 · S22 · lecteur neuf · rapport : 5 pas sur 6 compris, « regarder » et « calculer » bien expliqués ; 1 point bloquant (part du premier token, pas 2), 8 gênes ; défaut trouvé : bouton grisé « Diagnostic en cours » sans fin quand aucun modèle n'est choisi
- 2026-12-30 00:38 · Z8 · dev · retours du lecteur neuf (Sonnet, hl-w11) · 5f9981d7
- 2026-12-30 00:48 · Z7 · dev · fini, PR #372 : 7 points corrigés sur 8, test MCP instable non reproduit ; constat : avec l'heure injectée (H3), le préremplissage est perdu à chaque changement de minute ; second avis lancé (Haiku) · 66d89454
- 2026-12-30 00:53 · Z7 · review · second avis : 1 medium corrigé (phrase affichée pour un modèle cloud sans réglage déclaré), 3 low acceptés ; fusion à la CI verte · 6076aded
- 2026-12-30 01:00 · S15 · dev · finie, PR #373 (brouillon), vrai modèle essayé, E2E 247/247 avant fusion de main ; bloquée par la publication HF (commit provisoire) ; second avis lancé (Haiku) · b00fe3ff
- 2026-12-30 01:06 · S15 · review · second avis : 1 medium (jeton supprimé = bascule muette vers un modèle non téléchargé), 5 low ; revue lancée (Opus) · b00fe3ff
- 2026-12-30 01:08 · Z7 · CI · verte · 6076aded
- 2026-12-30 01:08 · Z7 · fusion · PR #372 MERGED · 4238aa6a
- 2026-12-30 01:29 · S15 · review · passe 1 (Opus) : 1 important corrigé (jeton absent dit à l'écran), 7 nits, vrai modèle rejoué, E2E verts ; contrôle ciblé (Haiku) ; fusion bloquée par la publication HF · 828a3e92
- 2026-12-30 01:30 · Z8 · dev · fini, PR #374 : 8 points, E2E verts (un échec intermittent de llm_screen, repassé) ; second avis lancé (Haiku) · 0d550968
- 2026-12-30 01:32 · S15 · review · passe 2 ciblée : 3 medium (geste proposé refusé quand NeuralTrust n'est pas téléchargé, chemin privé possible dans une erreur, jeton illisible), 3 low ; correction demandée au relecteur · 828a3e92
- 2026-12-30 01:39 · S15 · review · passe 2 corrigée : 5 points, chemin privé confirmé puis masqué, E2E guardrails_on 35/35 · fe3750e5 ; publication : le jeton d'écriture est sur le compte anael-yahi, pas Ali-quanto (403)
- 2026-12-30 01:42 · Z8 · review · second avis : 6 low, aucun medium ; terme allemand « Zeugen-Modell » à aligner dans S22 ; fusion à la CI verte · 0d550968
- 2026-12-30 01:42 · Z8 · CI · verte · 0d550968
- 2026-12-30 01:42 · Z8 · fusion · PR #374 MERGED · a537de3b
- 2026-12-30 01:43 · S22 · dev · 2e passe lancée (Sonnet, hl-w6, empilée sur S15) : cas joués à l'écran, H-7, L-6, captures, allemand · bc65d103
- 2026-12-30 09:08 · S15 · intégration · modèle publié par Anaël (587c2f64), 4 empreintes vérifiées en ligne sans jeton, revision épinglée, 101 tests verts ; CI puis fusion · 2729f809
- 2026-12-30 09:26 · S15 · CI · verte · 2729f809
- 2026-12-30 09:26 · S15 · fusion · PR #373 MERGED · 0c8a0261
- 2026-12-30 09:26 · S15 · fusion · MERGED (#373) · 0c8a0261
- 2026-12-30 09:55 · S22 · dev · 2e passe finie : 11 cas joués en entier, 18 en partie, 13 cas corrigés, vrai téléchargement du garde-fou joué ; second avis (Haiku) · 6ca642fa
- 2026-12-30 10:05 · S22 · review · second avis : 2 medium (H-7 touchait le dossier réel sans le dire, T-1), 4 low ; corrigés sauf « Referenz-Modells » ; fausses alertes de NeuralTrust mesurées (8 messages sur 201) et documentées ; CI · 9c47c913
- 2026-12-30 10:18 · S22 · CI · verte · 9c47c913
- 2026-12-30 10:18 · S22 · fusion · PR #371 MERGED · 43990758
- 2026-12-30 10:18 · S22 · fusion · MERGED (#371) ; 37 stories sur 37 · 43990758
- 2026-12-30 11:03 · run · E2E · parcours complet sur main : 18 lots sur 22 finis, 2 échecs (soc : vrai défaut depuis P5 ; reload_and_reset : à qualifier) ; Z9 lancée (Sonnet, hl-w11) · 43990758
- 2026-12-30 11:14 · run · E2E · parcours complet fini : model_catalog repassé seul (outil de test), guardrails_on et compression verts avec extras ; llm_structured : vrai défaut de S6 (colonnes vides visibles), confié à Z9 · 43990758
- 2026-12-30 11:24 · Z9 · dev · finie, PR #376 : soc, saisie grisée au rechargement, colonnes vides ; second avis (Haiku) · 10b876e8
- 2026-12-30 11:30 · Z9 · review · second avis : 5 low acceptés, aucun medium ; fusion à la CI verte · 10b876e8
- 2026-12-30 11:39 · Z9 · CI · rouge sur 10b876e8 (consigne SOC à 122 mots pour 120), raccourcie · 4a0772fc
- 2026-12-30 11:56 · Z9 · CI · verte · 4a0772fc
- 2026-12-30 11:56 · Z9 · fusion · PR #376 MERGED · 20b3c92c
- 2026-12-30 11:56 · Z9 · fusion · MERGED (#376) ; changelog de la 2.9.0 complété (PR #375), CI · 20b3c92c
- 2026-12-30 12:16 · 2.9.0 · CI · verte · 8f0a3439
- 2026-12-30 12:16 · 2.9.0 · fusion · PR #375 MERGED · 10ba4e4a
- 2026-12-30 12:16 · run · publication · 2.9.0 publiée sur accord d'Anaël (2026-12-30), tag v2.9.0, release GitHub ; run terminé · 10ba4e4a
- 2026-12-30 12:31 · run · CI · verte · b9c00df2
- 2026-12-30 12:31 · run · fusion · PR #325 MERGED · 2f435800
