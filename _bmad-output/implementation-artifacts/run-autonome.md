# Run autonome budget mémoire et fournisseurs cloud (2026-12-18)

Specs : `spec-budget-memoire-adapte-au-poste.md` (stories B1 à B4) et
`spec-fournisseurs-cloud-catalogue.md` (stories C1 à C6), plus le correctif D1 du scénario E2E
`diagnostic`. Enchaînement par story : dev-story → second-avis → reviewer → PR → CI verte →
fusion. Fichier d'état sur la branche `chore/etat-run-2026-12-18` (worktree
`../harness-lab-etat`), jamais dans les PR de story.

## Périmètre

| Périmètre | Epics | Note |
|-----------|-------|------|
| Dans le run | Correctif D1, budget mémoire B1 à B4, fournisseurs cloud C1 à C6 | Base `main` 02edf7cc (v2.2.0) |
| Hors run | Déploiement sur serveur web | Entrée de `deferred-work.md` du 2026-12-18, à cadrer |

Au plus 3 stories en développement à la fois

## Sprint 1 — Budget mémoire et fournisseurs cloud

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V0 | D1 · B1 · C1 ★ · D2 | — |
| V1 | B2 · C2 · C4 | B2 ← B1 ; C2 ← C1 ; C4 ← D1 |
| V2 | B3 ★ · C3 | B3 ← B2 ; C3 ← C2 |
| V3 | B4 · C6 | B4 ← B3, C4 ; C6 ← C2 |
| V4 | C5 ★ | C5 ← C3, C4, B4 |

| Story | Objet | Fichiers principaux |
|-------|-------|---------------------|
| D2 | Barre commune trop large à 1280 px en projection (E2E `gemini_shape`), découvert par D1 | CSS/JS de la barre commune |
| D1 | E2E `diagnostic` : « Test réussi » absent sur le faux modèle cloud (échoue sur `main` depuis 440b4592) | `tools/e2e/run_e2e.py`, faux fournisseur |
| B1 | T1 plafond proportionnel (25 % de la RAM totale, 4 096 Mo minimum) | `config.py`, textes, `tests/test_memory_budget.py` |
| B2 | T2 détection GPU et ligne `mémoire` du diagnostic | `models/gpu.py`, `session/diagnostic.py`, `config.py` (`MemoryBudget.gpus`) |
| B3 | T3 + T4 répartition RAM / VRAM et contrôle du budget (à risque : fiche relue avant le code) | `models/servers.py`, `models/load_registry.py`, textes |
| B4 | T5 fiche modèle « dont X en mémoire vidéo », E2E | page Modèles, `tools/e2e/` |
| C1 | T1 + T2 `CloudProvider`, héritage, clé par fournisseur, OpenRouter, `allowed_hosts` (à risque : fiche relue avant le code) | `config.py`, `harness-lab.toml` |
| C2 | T3 lecture des listes, cache, événement | `models/cloud_catalog.py` |
| C3 | T4 + T5 + T6 du catalogue au `CloudModel`, prix inconnu, empreinte | `config.py`, `greenops.py`, session |
| C4 | F12 densité de la page Modèles (vue compacte, bascule, groupes repliables) | `diagnostic.html` et son script, E2E |
| C5 | T7 cartes fournisseurs, menu, « Actualiser », textes en/de, E2E (transverse, revue Opus) | `diagnostic.html`, routes web, E2E |
| C6 | T9 flux « liste des modèles » sur la page Sécurité | page Sécurité |

## Règles et décisions

- Fichiers partagés : `config.py` (B1, B2, C1, C3 dans des zones distinctes ; rebase avant revue), textes `content/` (clés par préfixe : `config.budget.*` et `models.load_registry.*` pour B, `models.cloud.*` / `models.providers.*` pour C), page Modèles (C4 puis B4 puis C5, jamais deux dans la même vague), `tools/e2e/run_e2e.py` (D1 puis C4 puis B4 puis C5).
- CI = pytest sur Windows et Ubuntu en 4 groupes, pas d'E2E : E2E locaux par tranches de 4 à 6 scénarios, jamais deux à la fois, après la CI verte de la story.
- Pas de suite complète en local pendant le run (CI de branche).
- Arrêts prévus pour Anaël : recette sur carte graphique (B, T7 de la spec) et clé OpenRouter (C, vérification finale avec de vraies clés). Le reste avance pendant l'attente.

## Journal

- 2026-12-18 20:16 · run · décision · run lancé, base main 02edf7cc, vagues V0 à V4 · 02edf7cc
- 2026-12-18 20:17 · D1 · dev · lancé · 02edf7cc
- 2026-12-18 20:17 · B1 · dev · lancé · 02edf7cc
- 2026-12-18 20:17 · C1 · décision · relecture de la spec lancée (second-avis) avant le code · 02edf7cc
- 2026-12-18 20:20 · C1 · décision · spec relue : 15 constats (3 high), règles ajoutées en « Fiche C1 » de la spec ; points C2 (error_text masqué) et C3 (appelants de cloud_model, selected_model {provider, model}, slug injectif, sampling non hérité du catalogue) gardés pour ces stories · c2793d30
- 2026-12-18 20:20 · C1 · dev · lancé (Opus) · c2793d30
- 2026-12-18 20:26 · D1 · dev · fini : déclencheur du faux fournisseur périmé depuis le renommage HarnessLab (tools/e2e/fake_openai.py), diagnostic 2× vert · 786fb4e3
- 2026-12-18 20:26 · D1 · second-avis · lancé · 786fb4e3
- 2026-12-18 20:26 · B1 · dev · fini : plafond 25 % RAM totale, budget_mb = 4096 du gabarit mis en commentaire · 5ad92dd0
- 2026-12-18 20:26 · B1 · second-avis · lancé · 5ad92dd0
- 2026-12-18 20:26 · D2 · décision · nouvelle story : barre commune 1312 px pour 1262 à 1280 px (gemini_shape), défaut masqué par D1 · 02edf7cc
- 2026-12-18 20:26 · D2 · dev · lancé · 02edf7cc
- 2026-12-18 20:26 · B2 · dev · lancé, empilée sur B1 · 5ad92dd0
- 2026-12-18 20:26 · D1 · second-avis · 1 low (sonde en/de non reconnue) · 786fb4e3
- 2026-12-18 20:26 · D1 · review · low corrigé (déclencheur fr/en/de), relu par l'orchestrateur (une ligne de faux serveur) · 14ce9a78
- 2026-12-18 20:26 · D1 · PR · #186 ouverte · 14ce9a78
- 2026-12-18 20:27 · B1 · second-avis · 1 medium (texte « budget_mb » quand RAM dispo nulle), 2 tests manquants, 1 low · 5ad92dd0
- 2026-12-18 20:27 · B1 · review · lancé (Opus) · 5ad92dd0
- 2026-12-18 20:32 · B1 · review · 1 medium et 2 tests corrigés, note de version ajoutée · 1d67a661
- 2026-12-18 20:32 · B1 · PR · #187 ouverte · 1d67a661
- 2026-12-18 20:34 · B2 · dev · fini, rebasée sur B1 revue (1d67a661), 142 tests ciblés verts · c62adb13
- 2026-12-18 20:34 · B2 · second-avis · lancé · c62adb13
- 2026-12-18 20:34 · D2 · dev · fini : écarts de la barre réduits sous 1400 px (pages.css), corrige aussi annex_language (allemand, déjà rouge sur main) · 3cb9eedf
- 2026-12-18 20:34 · D2 · second-avis · lancé · 3cb9eedf
- 2026-12-18 20:34 · B3 · décision · relecture de la spec lancée (second-avis) avant le code · c62adb13
- 2026-12-18 20:35 · D2 · second-avis · 1 medium (projection allemande non mesurée), 3 low · 3cb9eedf
- 2026-12-18 20:35 · D2 · review · lancé (Sonnet, story mécanique) · 3cb9eedf
- 2026-12-18 20:35 · D1 · CI · verte (8/8) · 14ce9a78
- 2026-12-18 20:35 · D1 · fusion · #186 fusionnée (squash) · 14b2e321
- 2026-12-18 20:35 · C4 · dev · lancé · 14b2e321
- 2026-12-18 20:36 · C4 · dev · lancé (base 14b2e321) · 14b2e321
- 2026-12-18 20:36 · B2 · second-avis · 3 low, rien de medium · c62adb13
- 2026-12-18 20:36 · B2 · review · lancé (Opus) · c62adb13
- 2026-12-18 20:36 · B3 · décision · spec relue : 12 constats (5 high) ; un modèle servi résident n'est jamais refusé (AD-8), F4 est le vrai sujet ; fiche B3 écrite (VRAM relue à chaque chargement, carte la plus libre, sinon tout en RAM), lancement après la revue B2 (gpu.py commun) · c62adb13
- 2026-12-18 20:40 · C1 · dev · fini, rebasée sur main ; 7 modèles effectifs figés en fixture, 4 fichiers de tests réalignés · 0825e991
- 2026-12-18 20:40 · C1 · second-avis · lancé · 0825e991
- 2026-12-18 20:40 · C2 · dev · lancé, empilée sur C1 · 0825e991
- 2026-12-18 20:41 · B1 · CI · verte (8/8) · 1d67a661
- 2026-12-18 20:41 · B1 · fusion · #187 fusionnée (squash) · bb81d2e1
- 2026-12-18 20:45 · C1 · second-avis · 5 low, rien de medium (fuite de clé, ordre, verrou, AD-15 vérifiés) · 0825e991
- 2026-12-18 20:45 · C1 · review · lancé (Opus), après rebase sur main bb81d2e1 · 0825e991
- 2026-12-18 20:49 · C4 · dev · premier jet : vue compacte et bascule OK, mais CA9 non tenu (1 carte visible sur 14 à 1 600 × 900) · af974946
- 2026-12-18 20:49 · C4 · décision · en vue compacte, « Contrôles » replié même avec avertissement (compte dans le résumé), chemin GGUF dans un bloc repliable, filtres sur une ligne ; vue détaillée inchangée ; reprise du dev · af974946
- 2026-12-18 20:52 · B2 · review · 3 low corrigés (UTF-8, délai NVML, appel unique testé) ; écart CA1 acté : la ligne mémoire gagne « Aucune carte graphique vue. » (CA5/T5) · 65591c74
- 2026-12-18 20:52 · B2 · PR · #188 ouverte, rebasée sur main après fusion de B1 · bc429fe6
- 2026-12-18 20:52 · B3 · dev · lancé (Opus), empilée sur B2, fiche B3 · f8828313
- 2026-12-18 20:52 · C2 · dev · fini, 416 tests ciblés verts · e19b6859
- 2026-12-18 20:52 · C2 · second-avis · lancé · e19b6859
- 2026-12-18 20:52 · run · décision · test_memory_budget.py::test_run_probe_kills_the_child_when_stopped instable sous charge (agents en parallèle), vert seul et sur main : à surveiller en CI · bc429fe6
- 2026-12-18 20:54 · C2 · second-avis · 2 medium (modèles inactifs/dépréciés et non-chat OpenAI non filtrés), 5 low ; revue après la revue C1 (rebase de la pile) · e19b6859
- 2026-12-18 20:56 · D2 · review · 1 medium corrigé (allemand en projection : −116 px → +41 px), 2 low corrigés, contrôle E2E ajouté (content_language) · e81ba351
- 2026-12-18 20:56 · D2 · PR · #189 ouverte, rebasée sur main · dd093144
- 2026-12-18 20:59 · B2 · CI · verte (8/8) · bc429fe6
- 2026-12-18 20:59 · B2 · fusion · #188 fusionnée (squash) · 6d31f542
- 2026-12-18 20:59 · C1 · review · aucun Important, 2 low corrigés (api_keys.json illisible jamais réécrit, catalog_path sans .. ni %) · accd7519
- 2026-12-18 20:59 · C1 · PR · #190 ouverte · accd7519
- 2026-12-18 20:59 · C2 · review · lancé (Opus), C2 rebasée sur C1 revue · ef658bf9
- 2026-12-18 20:59 · C4 · dev · fini : CA9 tenu, 14 cartes sur 14 visibles à 1 600 × 900 ; rebasée sur main · 546a8fac
- 2026-12-18 20:59 · C4 · second-avis · lancé · 546a8fac
- 2026-12-18 21:02 · C4 · second-avis · 3 medium (save_setting non atomique, libellé de bascule contradictoire au lecteur d'écran, échec bloquant non testé en E2E), 7 low · 546a8fac
- 2026-12-18 21:02 · C4 · review · lancé (Opus), rebase sur main 6d31f542 d'abord · 546a8fac
- 2026-12-18 21:05 · D2 · CI · rouge : 2 jobs Ubuntu en échec au checkout (réseau GitHub), relancés · dd093144
- 2026-12-18 21:05 · C2 · review · 3 Important corrigés (modèles retirés, non-Responses chez OpenAI, exception inattendue), 3 low · 55761892
- 2026-12-18 21:05 · C2 · PR · #191 ouverte, empilée sur #190 · 55761892
- 2026-12-18 21:05 · C3 · dev · lancé (Opus), empilée sur C2 · 55761892
- 2026-12-18 21:06 · B3 · dev · fini, rebasée sur main (B2 fusionnée) ; 6 167 tests ciblés verts · b71b00d9
- 2026-12-18 21:06 · B3 · second-avis · lancé · b71b00d9
- 2026-12-18 21:10 · D2 · CI · verte (8/8) après relance · dd093144
- 2026-12-18 21:10 · D2 · fusion · #189 fusionnée (squash) · cab775a5
- 2026-12-18 21:10 · C1 · CI · rouge : 1 job Ubuntu, téléchargement de llama-cpp-python refusé (réseau GitHub) ; PR en conflit après B2 · accd7519
- 2026-12-18 21:10 · C1 · décision · rebasée sur main (conflit d'import résolu), 5 873 tests ciblés verts, CI relancée · dccd70a0
- 2026-12-18 21:10 · B3 · second-avis · 6 low, aucun medium ; F4 prouvé sur switch_model, aucun relâchement hors F4 · b71b00d9
- 2026-12-18 21:10 · B3 · review · lancé (Opus) · b71b00d9
- 2026-12-18 21:17 · C4 · review · 3 medium corrigés (settings.json sous verrou et atomique, bascule sans aria-pressed, échec bloquant testé), 5 low corrigés, contrastes ≥ 5,68:1 · 14df2523
- 2026-12-18 21:17 · C4 · PR · #192 ouverte · 14df2523
- 2026-12-18 21:17 · C6 · dev · lancé, empilée sur C2 · 55761892
- 2026-12-18 21:18 · B3 · review · 5 low corrigés (marge pesée en F4, lecture de carte après les refus rapides, pending vidé, un seul fil de détection), 1 rejeté (fiche précisée) · d81508d3
- 2026-12-18 21:18 · B3 · PR · #193 ouverte · d81508d3
- 2026-12-18 21:18 · B4 · décision · lancement après la fusion de C4 (#192, même page) · d81508d3
- 2026-12-18 21:19 · C1 · CI · rouge : 1 job Windows, checkout en 503 (GitHub) ; 7/8 verts, job relancé · dccd70a0
- 2026-12-18 21:20 · C6 · dev · fini : ligne « Où vont mes données » ajoutée aux contrôles actifs (pas de section existante), E2E security_page 45/45 · 720ccf59
- 2026-12-18 21:20 · C6 · second-avis · lancé · 720ccf59
- 2026-12-18 21:22 · C6 · second-avis · 1 medium (flux décrit mais pas encore branché avant C5), 4 low · 720ccf59
- 2026-12-18 21:22 · C6 · décision · texte gardé au présent ; C6 fusionnée seulement avec ou après C5 · 720ccf59
- 2026-12-18 21:22 · C6 · review · lancé (Sonnet, story courte) · 720ccf59
- 2026-12-18 21:24 · C6 · review · 4 low corrigés, 1 rejeté (décision : fusion avec ou après C5) ; PR après C5 · df6f3e0a
- 2026-12-18 21:26 · C3 · dev · fini, 6 797 tests ciblés verts ; reste à C5 : menu, préselection, saisie de la clé fournisseur · 2c530056
- 2026-12-18 21:26 · C3 · second-avis · lancé · 2c530056
- 2026-12-18 21:27 · C1 · CI · verte (8/8) après relance · dccd70a0
- 2026-12-18 21:27 · C1 · fusion · #190 fusionnée (squash), #191 reciblée sur main avant · 7fa5c750
- 2026-12-18 21:27 · C2 · décision · rebasée sur main (sans les commits de C1), 186 tests ciblés verts, CI lancée · 661f7fba
- 2026-12-18 21:29 · C4 · CI · verte (8/8) · 14df2523
- 2026-12-18 21:29 · C4 · fusion · #192 fusionnée (squash) · d56a6d13
- 2026-12-18 21:29 · C3 · second-avis · 3 medium (modèle désactivé rechoisissable par le catalogue, « offre gratuite » dans l'Atelier LLM pour un prix inconnu, écriture des réglages hors verrou), 3 low · 2c530056
- 2026-12-18 21:29 · C3 · review · lancé (Opus), pile rebasée sur C2 et main d'abord · 2c530056
- 2026-12-18 21:30 · B3 · CI · verte (8/8) · d81508d3
- 2026-12-18 21:30 · B3 · fusion · #193 fusionnée (squash) · a4251b06
- 2026-12-18 21:30 · B4 · dev · lancé (base main a4251b06) · a4251b06
- 2026-12-18 21:35 · C2 · CI · verte (8/8) · 661f7fba
- 2026-12-18 21:35 · C2 · fusion · #191 fusionnée (squash) · e09d462e
- 2026-12-18 21:35 · C6 · décision · rebasée sur main (captures en conflit reprises de main), 12 tests verts ; PR avec ou après C5 · 6865445c
- 2026-12-18 21:35 · B4 · dev · fini, E2E 159/159 (faux Ollama sur GPU ajouté à la pile) · aed4a032
- 2026-12-18 21:35 · B4 · second-avis · lancé · aed4a032
- 2026-12-18 21:38 · B4 · second-avis · 1 medium à vérifier (15 cartes à 1600×900), 4 low · aed4a032
- 2026-12-18 21:38 · B4 · review · lancée (Opus) · aed4a032
- 2026-12-18 21:38 · C3 · review · passe 1 : 3 medium corrigés (modèle désactivé, prix inconnu, dernier choix sous verrou), rebasée sur main · e053e6d1
- 2026-12-18 21:39 · C3 · décision · tests ciblés après rebase : 6208 passés ; PR #194 ouverte · 21738735
- 2026-12-18 21:41 · B4 · review · passe 1 : aucun Important, 2 low corrigés (Config.gpu_off, test non chargé), CA9 15/15 · af233d1b
- 2026-12-18 21:41 · B4 · décision · PR #195 ouverte · af233d1b
- 2026-12-18 21:44 · C5 · décision · spec relue avant le code : 15 ambiguïtés tranchées par l'orchestrateur, découpage C5a back / C5b front (C5b après les contrats JSON de C5a) · 6e801773
- 2026-12-18 21:44 · C5a · dev · lancé (Opus, base C3) · 6e801773
- 2026-12-18 21:51 · C3 · CI · verte (8/8) · 21738735
- 2026-12-18 21:51 · C3 · fusion · #194 fusionnée (squash) · 60b29a98
- 2026-12-18 21:51 · B4 · CI · verte (8/8) · af233d1b
- 2026-12-18 21:51 · B4 · fusion · #195 fusionnée (squash), main vérifié (317 tests ciblés) · 18825305
- 2026-12-18 21:51 · B · attente humaine · recette sur carte graphique (T7) possible sur main 18825305, notifiée à Anaël ; le run continue sur C5 · 18825305
- 2026-12-18 21:55 · C5a · dev · fini, 6070 tests ciblés, contrats JSON figés ; rebasée sur main · 1baa664f
- 2026-12-18 21:55 · C5a · second-avis · lancé · 1baa664f
- 2026-12-18 21:55 · C5b · dev · lancé (empilée sur C5a) · 1baa664f
- 2026-12-18 21:55 · C6 · décision · rebasée sur main · e9f809c9
- 2026-12-18 21:57 · C5a · second-avis · aucune fuite de clé ; 5 low (course actualisation/clé, 404 avant 409, sources de config, perf, test d'ordre) · 1baa664f
- 2026-12-18 21:57 · C5a · review · lancée (Opus) · 1baa664f
- 2026-12-18 22:01 · C5a · review · passe 1 : 1 medium corrigé (course lecture de liste / nouvelle clé), 3 low corrigés, contrats inchangés · f239d9ae
- 2026-12-18 22:01 · C5a · décision · PR #196 ouverte ; revue passe 2 lancée sur le correctif · f239d9ae
- 2026-12-18 22:18 · C5a · review · passe 2 : rien d'Important, 1 low corrigé (compteur après écriture de la clé), 1 reporté (clé par modèle) · 8125013a
- 2026-12-18 22:18 · C5a · CI · verte (8/8) · 8125013a
- 2026-12-18 22:18 · C5a · fusion · #196 fusionnée (squash), le front actuel reste fonctionnel · 99e33568
- 2026-12-18 22:25 · C5b · dev · fini, E2E cloud_catalog diagnostic model_switch model_catalog 140/0, security content_language local_server 79/0 ; rebasée sur main · 36315a97
- 2026-12-18 22:25 · C5b · second-avis · lancé · 36315a97
- 2026-12-18 22:27 · C5b · second-avis · sécurité et échappement sans défaut ; 2 medium (CA9 non asserté dans cloud_catalog, tranches themes/markdown/context_window non rejouées), 3 low · 36315a97
- 2026-12-18 22:27 · C5b · review · lancée (Opus) · 36315a97
- 2026-12-18 22:32 · C5b · review · passe 1 : aucun Important, 3 low corrigés ; E2E cloud_catalog 45/0, diagnostic+model_catalog 79/0, themes+markdown+context_window 82/0 · 0526f028
- 2026-12-18 22:32 · C5b · décision · PR #197 ouverte · 0526f028
- 2026-12-18 22:49 · C5b · CI · verte (8/8) · 0526f028
- 2026-12-18 22:49 · C5b · fusion · #197 fusionnée (squash) · d58cddb1
- 2026-12-18 22:49 · C6 · décision · rebasée sur main après C5b ; 2 tests de guillemets en/de rouges (règle venue avec C5b), corrigés ; E2E security 22/0 ; PR #198 · adfc79d6
- 2026-12-18 22:57 · C6 · CI · verte (8/8) · adfc79d6
- 2026-12-18 22:57 · C6 · fusion · #198 fusionnée (squash) · c7d224d7
- 2026-12-18 22:57 · run · décision · toutes les stories fusionnées ; vérification finale : CI de main + 86 scénarios E2E par tranches de 6 · c7d224d7
- 2026-12-18 23:24 · run · CI · main verte (8/8) · c7d224d7
- 2026-12-18 23:24 · run · décision · passe E2E complète : 86 scénarios, ~1 900 vérifications, 32 échecs dans 9 tranches ; tri régression / préexistant / instable contre la release 2.2.0, correctif D3 lancé · c7d224d7
- 2026-12-18 23:24 · D3 · dev · lancé (Opus) · c7d224d7
- 2026-12-19 00:02 · D3 · dev · fini : 3 régressions corrigées (résumé cloud_catalog_updated C2, 8 flux security_page C6, compteur à 1272 px C4) ; 13 rag_lab* = faux échecs de découpage (prérequis rag/rag_rerank) ; 5 préexistants · 1b55407d
- 2026-12-19 00:02 · D3 · second-avis · 5 low (nom du fournisseur, raison en français, commentaire CSS) · 1b55407d
- 2026-12-19 00:02 · D3 · review · lancée (Sonnet) · 1b55407d
- 2026-12-19 00:05 · D3 · review · passe 1 (Sonnet) : nom du fournisseur dans le résumé, commentaire CSS ; raison en français reportée ; E2E 123/1 (préexistant) · d587d5ca
- 2026-12-19 00:05 · D3 · décision · PR #199 ouverte · d587d5ca
- 2026-12-19 00:24 · D3 · CI · verte (8/8, après relance d'un délai dépassé du test d'installeur sans rapport) · d587d5ca
- 2026-12-19 00:24 · D3 · fusion · #199 fusionnée (squash) · 5a0a501e
- 2026-12-19 00:24 · run · décision · run terminé : 13 PR fusionnées (#186 à #199 sauf #185) ; restent à Anaël la recette GPU (T7) et la vérification avec les vraies clés Mistral et OpenRouter · 5a0a501e
