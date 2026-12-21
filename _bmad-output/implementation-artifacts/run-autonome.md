# Run autonome des lots A à H : après l'audit externe du 2026-12-19

Spec : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/` (`SPEC.md`, `stories.yaml` : 48 stories, A1 à
H7), d'après `_bmad-output/planning-artifacts/sprint-change-proposal-2026-12-19-audit-externe.md`. Enchaînement par
story : dev-story → second-avis → reviewer → PR → CI verte → fusion, avec le modèle conseillé dans `stories.yaml`
(Opus pour C3, E1, G8, H1, H7). Fichier d'état et `sprint-status.yaml` sur une branche `chore/etat-run-…` à part
(worktree dédié), jamais dans les PR de story. Run précédent archivé dans `run-autonome-budget-cloud-2026-12-18.md`.

**État : run repris le 2026-12-19 à 22:56 (section « Reprise » ci-dessous = point de départ).** Base prévue : `main` 7d9ed253
(v2.3.1).

## Périmètre

| Périmètre | Epics | Note |
|-----------|-------|------|
| Dans le run | Stories A1 à A5, B1 à B6, C1 à C6, D1 à D4, E1 à E6, F1 à F7, G1 à G8, H1 à H7 (sauf H6) | Lots A à H, 48 stories ; base `main` 7d9ed253 (v2.3.1) |
| Hors run | H6 | Dictée vocale non ouverte (décision 5). Lot I (serveur partagé) reporté après A à H (`deferred-work.md`, PRD § 7.2). |

Au plus 5 stories en développement à la fois (3 jusqu’au 2026-12-20 ; un seul E2E à la fois)

Les sous-vagues découpent les vagues V1 à V4 du SPEC par fichiers touchés : deux stories d'une même sous-vague ne
modifient aucun fichier partagé en commun (règles plus bas). La colonne « Après » donne les dépendances directes,
de fichier ou de fond (`stories.yaml`) ; les dépendances vers une vague précédente y figurent aussi.

## Sprint 1 — Savoir quoi faire et des textes justes (V1 : lots A et B)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V1a | A1 ★ (mixte) · A3 · A5 | — |
| V1b | B3 | B3 ← A3 |
| V1c | B4 | B4 ← A5, B3 |
| V1d | A2 · B1 · B5 | A2 ← A1, B4 ; B1 ← A1, B4 ; B5 ← B4 |
| V1e | A4 | A4 ← A2, B1 |
| V1f | B2 ★ | B2 ← B5, A4 |
| V1g | B6 | B6 ← B2 |

- A1 : Consigne visible au changement de scénario
- A2 : Accueil du Harnais intégré à la page
- A3 : Accueil de la page Modèles
- A4 : Ponts entre le programme et les ateliers
- A5 : Chemin conseillé dans l'atelier RAG
- B1 : Plus de notes internes dans les textes visibles
- B2 : Emplacements justes et un seul nom par objet
- B3 : Limites de sécurité justes
- B4 : Justesse technique des textes
- B5 : Dépense et installation en mots simples
- B6 : Documentation et captures de référence à jour

| Story | Fichiers principaux (partagés en gras) | Note |
|-------|----------------------------------------|------|
| A1 | **scenarios.yaml** (champ `todo_text`) et surcouches, **app.js** (bulle `scenario-info`, 3235-3300), app.css | Contrat des champs de consigne ci-dessous. E2E à 1280 × 720 et 1440 × 900, fr et de. |
| A2 | **app.js** (texte vide 1169, carte d'accueil, flèches), **ui.yaml** `main` (321), index.html, app.css | Lien vers le préliminaire F7 ajouté par F7, pas ici. |
| A3 | `diagnostic.html` (script de page en ligne 293 : il n'y a pas de `diagnostic.js`), harness-lab.toml, config.py | Le modèle « pour débuter » vient de la configuration. |
| A4 | **scenarios.yaml** (champ de liens), **app.js** (fin de consigne), bricks/rag.yaml, llm.html, rag.html, mcp.html, security.html | Test : chaque lien vise une route existante. |
| A5 | rag.html, rag.js, rag_lab.yaml et surcouches | Réaligner les E2E `rag_lab*`. |
| B1 | **messages.yaml** (`session`, `tools`, `context`), **scenarios.yaml** (371, 432, 528, 583), rag_attack, rag_erasure, rag_sheets, bricks/guardrails | Nouveau test des textes visibles ; avant E3. |
| B2 | **scenarios.yaml** (598), **messages.yaml** (208, 219, 2012), **ui.yaml** `security` (2163), index.html et `meta` des six pages | Lexique arrêté, repris par E3, E4, E5 (règles). |
| B3 | **messages.yaml** `security` (2330-2350), **ui.yaml** `security` (2146, 2206), rag_attack.yaml, config.py, docs/securite.md | Réglage des outils MCP non nommés écrit (décision 10). |
| B4 | rag_lab, bricks/rag, rag_sheets, mcp_lab, llm_lab, glossary ; surcouches allemandes de **ui.yaml** (`main`, `security`) et **messages.yaml** (`session`) | Faits RAPTOR, GraphRAG, Cursor relus à la source. |
| B5 | **ui.yaml** `common` (123, 155), `diagnostic` (1833), `security` | Commandes `uv sync` dans un détail « Pour l'installateur ». |
| B6 | docs/guide.md, docs/modeles.md, docs/guide-testeur.md, tools/e2e/screenshots/ | Captures refaites une seconde fois en fin de run (règles). |

## Sprint 2 — Gestes sûrs et lisible en salle (V2 : lots D puis C)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V2a | D1 · C4 · D4 | D1 ← A4 ; C4 ← B2 ; D4 ← B2 |
| V2b | D2 | D2 ← D1 |
| V2c | D3 | D3 ← C4, D2, D4 |
| V2d | C1 (mixte) | C1 ← D3 |
| V2e | C2 | C2 ← C1 |
| V2f | C3 ★ (mixte) | C3 ← C2 |
| V2g | C5 | C5 ← C3 |
| V2h | C6 | C6 ← C5 |

- C1 : En-tête compact de la Vue humain
- C2 : Barre du bas sans troncature
- C3 : Mode projection sur les six pages et volets en scène
- C4 : Couleurs d'état, contrastes et boutons désactivés
- C5 : Finitions et composants communs
- C6 : Pictogrammes au trait à la place des émojis porteurs de sens
- D1 : Raison des options grisées écrite en clair
- D2 : Effacements annulables et choix sûrs par défaut
- D3 : Accessibilité au clavier et au lecteur d'écran
- D4 : Un nom par journal et un compteur juste

| Story | Fichiers principaux (partagés en gras) | Note |
|-------|----------------------------------------|------|
| D1 | **app.js** (1440 et inventaire), site-nav.js (79-84), rag.js, llm.js | Transverse : inventaire des `disabled` avec `title` dans le rapport. |
| D2 | **app.js** (7365, 7377, carte de validation 5046-5054, avertissement cloud 2713-2726), état de séance (Python) | Contrat d'annulation côté séance annoncé dans le rapport. |
| D3 | index.html, **app.js** (1824), security.js (60), lien d'évitement sur les six pages, **pages.css** | Points non vérifiés du § 4 de la consolidation rejoués. |
| D4 | **ui.yaml** `common` (160), `security` (2195), mcp/security_log.py, security.js | Choix « compter ou l'écrire » dans le rapport. |
| C1 | index.html, **app.js**, **pages.css** | Menu « ⋯ » au clavier ; mesure avant et après. Doit rendre de la hauteur à la zone de réponse de la Vue humain avec la ligne « À faire » de A1 : aujourd’hui 0 px à 1280 × 720 même sans la ligne, 50 px (fr) ramenés à 0 à 1440 × 900 (E2E `scenario_todo`, rapport du 2026-12-19). |
| C2 | index.html, **app.js**, **pages.css** | Suivi ouvert `deferred-work.md:970`. Place aussi les flèches ‹ › « scénario précédent / suivant » de A2 près du sélecteur de la barre du bas, avec leur raison quand elles sont grisées (décision d'Anaël du 2026-12-19, option 1). Corrige aussi l’échec E2E antérieur `ui_language` (de, 1600 × 1000, projection : sélecteur de modèle et chiffres de la jauge coupés) et le débordement de `.arch-zone-label` en de à 1440 px. |
| C3 | `panes.js` (`initProjection` y est déjà exporté, ligne 445 ; appelé par app.js:7331 et mcp.js:2601), **app.js**, mcp.js, site-nav.js, **tokens.css** (135), **pages.css** (2195), les six pages, tests/test_web_app.py:120 | Effort L, Opus. Maquette à 1280 × 720 validée avant le code. |
| C4 | **tokens.css**, app.css (2268, 2445, 2651, 4586), diagnostic.html (37-38), tests/test_web_tokens.py, DESIGN.md | Jeton `ok-soft` posé dans `tokens.css` et le frontmatter de `DESIGN.md` ensemble ; écart à la charte générique noté. |
| C5 | **pages.css** (649-658), security.html, diagnostic.html, llm.css, panes.js | Composants communs (bouton, onglets) repris par F3. |
| C6 | SVG sous `static/`, site-nav.js, **app.js** (cartes), diagnostic.html, **pages.css** | Pictogrammes en `aria-hidden`, libellé toujours écrit. |

## Sprint 3 — Programme, ateliers et état de l'art (V3 : lots E, F et G)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V3a | E3 ★ (mixte) · G1 · F1 | E3 ← B1, B2, C6 ; G1 ← C3 ; F1 ← C3 |
| V3b | F4 · G6 · G3 (mixte) | F4 ← C5 ; G3 ← C6 |
| V3c | F2 · F6 | F6 ← C3 |
| V3d | E2 · F3 · F7 | E2 ← B6, E3 ; F3 ← C5, F1 ; F7 ← E3, F4 |
| V3e | G8 (mixte) | G8 ← G1 |
| V3f | E1 (mixte) · G4 · E6 | E1 ← E2 ; G4 ← F3 ; E6 ← F7 |
| V3g | F5 · G5 | F5 ← G8 ; G5 ← F7 |
| V3h | E5 · G2 | E5 ← E1 ; G2 ← E1, G4 |
| V3i | E4 | E4 ← E5 |
| V3j | G7 | G7 ← E4, E6 |

- E1 : Module Sécurité
- E2 : Retouches de l'ordre du programme
- E3 : Consignes en trois blocs
- E4 : Glossaire relié et simple
- E5 : Scénario « Expliquer simplement » et exemples familiers
- E6 : Premier tour lisible
- F1 : Introduction de l'atelier RAG en français
- F2 : RAG / Évaluer ouvert sur la question
- F3 : RAG / Attaquer en cartes-questions, Fiches sans codes internes
- F4 : Atelier LLM plus simple
- F5 : Atelier MCP sans mots coupés
- F6 : RAG sans chemins locaux, chargement annoncé
- F7 : Préliminaire facultatif « Qu'est-ce qu'un LLM ? »
- G1 : MCP, version nommée et encadré daté
- G2 : Sécurité, repères AI Act et OWASP, trio létal
- G3 : Préréglages et prix à jour, alerte d'ancienneté
- G4 : Fiches d'état de l'art
- G5 : Démonstration des sorties structurées
- G6 : Traces OpenTelemetry de la conversation principale
- G7 : Placement d'un skill chargé présenté comme un choix
- G8 : MCP sans état sur le serveur local du glossaire

| Story | Fichiers principaux (partagés en gras) | Note |
|-------|----------------------------------------|------|
| E3 | **scenarios.yaml** et surcouches, **app.js** (bulle `scenario-info`), lecture des scénarios (Python) | Après A1, B1, B2 (lexique). Trois consignes témoins relues avant les autres. |
| E2 | **scenarios.yaml** (70-140, 514-536, commentaire 15), docs/guide.md (94-100, durées), README, tools/demo/compose.py | Tests du programme. Le préliminaire est F7. |
| E1 | **scenarios.yaml**, document piégé du corpus, hooks H1 et H5, brique Garde-fous, security.html, security.js, **ui.yaml** `security`, docs/guide.md | Effort L, Opus. Rejouable avec le faux moteur. Définit le trio létal (règles). |
| E5 | **scenarios.yaml** et surcouches, `content/skills/explain_like_ten/` | Pas de palier « Français simple ». |
| E4 | glossary.yaml et surcouches, `content/bricks/`, **scenarios.yaml** (liens `[[g:terme]]`) | Après E3, sinon ses liens sont perdus dans la réécriture des consignes. |
| E6 | **app.js** (Contexte LLM), **ui.yaml** `main` (libellé « Hors brique ») | Vérifier en local et avec le faux fournisseur cloud. |
| F1 | rag.html, rag_lab.yaml et surcouches | |
| F2 | `rag-evaluate.js` (vue Évaluer), rag_evaluation.yaml | Moyennes permises dans cette vue seulement. |
| F3 | rag.html (328-425), rag_sheets.yaml, rag_lab.yaml, rag-attack.js, rag-sheets.js | Composants communs de C5. |
| F4 | llm.js (233-236), llm_lab.yaml (514), llm.html, llm.css | Vérifier d’abord si la section répond déjà plus bas. Corrige aussi l’échec E2E antérieur `llm_screen` (légende des couleurs à l’étape 6). |
| F5 | mcp.js, mcp.css, **ui.yaml** `mcp` (1766) | E2E en projection. |
| F6 | rag.js et modules `rag-*.js`, code Python du RAG | Reproduire d'abord en direct ; sinon le dire et ne rien changer. |
| F7 | llm_lab.yaml, llm.js, **app.js** (lien depuis la carte d'accueil de A2) | Réutilise le mode « essentiel » de F4. |
| G1 | mcp/connection.py (119), mcp/lab.py (671), mcp_lab.yaml (20-25) et surcouches, mcp.js | Encadré limité aux « Faits MCP vérifiés » du SPEC, date de consultation. |
| G2 | security.html, security.js, **ui.yaml** `security`, rag_sheets.yaml (120) | Dates de l'AI Act reprises de la consolidation ; OWASP relu à la source. |
| G3 | harness-lab.toml (455-463, 556-562, 727-740), diagnostic.html (alerte), dépendance EcoLogits | Prix relus le jour de la story ; mise à jour d'EcoLogits sur accord d'Anaël. |
| G4 | fiches (rag_sheets.yaml ou fiches de composant) | Faits datés et sourcés (A2A 1.0 à confirmer). |
| G5 | models/engine.py (534), atelier LLM ou brique Outils | Lieu annoncé dans le rapport. |
| G6 | trace/otel.py, boucle principale (Python) | Conventions GenAI d'OpenTelemetry relues, version citée. |
| G7 | bricks/skills.yaml (15-21), docs/cache-de-prompt.md (31-34), assemblage du prompt (Python), **app.js** (option) | Source Anthropic « Tool use with prompt caching » relue. |
| G8 | mcp/lab.py, app_session.py (transmission du choix), mcp.js, mcp_lab.yaml et surcouches, test_mcp_lab.py, E2E MCP | Option A retenue par Anaël le 2026-12-19 : choix de révision dans l'atelier (ancienne avec poignée de main, ou 2026-07-28 sans état), révision 2026-07-28 affichée par défaut si elle fonctionne (essai : oui sur le glossaire ; sinon repli sur la poignée de main, dit à l'écran) ; mcp 2.2.0 gardée ; connection.py hors G8. Rapport d'essai : `essai-g8-2026-12-19.md`. |

## Sprint 4 — Guide et outils du formateur (V4 : lot H)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V4a | H1 ★ (mixte) | H1 ← C1, E3, G7 |
| V4b | H2 · H7 (mixte) | H2 ← H1 ; H7 ← F6, H1 |
| V4c | H4 (mixte) | H4 ← H2 |
| V4d | H3 | H3 ← H4 |
| V4e | H5 | H5 ← H7, H3 |

- H1 : Parcours guidé scripté
- H2 : Parcours éclair et progression sauvegardée
- H3 : Quiz de fin de module et « Prédire avant de voir »
- H4 : Mode formateur
- H5 : Mémo de séance exporté
- H7 : Réponses tirées des contenus du dépôt

| Story | Fichiers principaux (partagés en gras) | Note |
|-------|----------------------------------------|------|
| H1 | **scenarios.yaml** (étapes), **app.js**, état de séance (`AppSession`), module du parcours guidé | Opus. Ne clique jamais à la place de l'apprenant, sauf « Faire cette étape », écrit au Journal. |
| H2 | **app.js** (sélecteur), état de séance | Progression dans la séance, jamais dans un état global (lot I). |
| H7 | recherche BM25 de l'atelier RAG (Python), module du parcours guidé, route web | Opus. Canal séparé : ni cache, ni journal du tour, ni compteurs ; jamais les documents piégés. Reste hors de `app.js` ; sinon passe après H2. |
| H4 | **app.js**, état de séance | Notes d'animation = champ de E3. |
| H3 | questions sous `content/` et surcouches, **app.js** | Aucune note conservée hors de la séance. |
| H5 | **app.js**, état de séance, route d'export | Test : le mémo ne contient aucun texte de la conversation. |

## Règles et décisions

- **Garde-fous avant la PR** (décision d'Anaël, 2026-12-20) : chaque dev-story et chaque revue qui pousse lance, en plus
  de ses tests ciblés, `uv run pytest -q --tb=short tests/test_ui_texts.py tests/test_content_no_dev_notes.py
  tests/test_content_language.py tests/test_i18n.py` (quelques secondes). Ce sont eux qui ont fait échouer la CI de C1,
  F1 et G4 le 2026-12-20, chaque fois au prix d'un nouveau passage de CI complet.
- **Vélocité** (décision d'Anaël, 2026-12-20) : `uv run --no-project python _bmad-output/implementation-artifacts/velocite_run.py`
  calcule depuis le journal la durée de chaque story (du premier `dev` à la `fusion`), le temps par étape, les CI
  rouges et le débit de fusions par heure. À relever à chaque point d'étape et à la fin du run ; en fin de run, les
  bonnes pratiques mesurées vont dans la mémoire globale du PC.
- **Fichiers partagés** (SPEC) : `scenarios.yaml`, `app.js`, `pages.css` et `tokens.css` ne sont modifiés que par une
  story à la fois. Pour `ui.yaml` et `messages.yaml` (surcouches en et de comprises), la règle s'applique par section
  de premier niveau (`main`, `rag`, `mcp`, `diagnostic`, `security`, `common` ; `session`, `security`…) et seulement
  aux lignes existantes : une story qui ajoute des textes neufs les range sous un préfixe de clés qui lui est propre.
  Pages (`*.html` et leur script) : une story à la fois. Rebase avant revue dans tous les cas. Règle par section
  retenue par Anaël le 2026-12-19 : appliquée au fichier entier, elle mettrait en série une vingtaine de stories de
  plus.
- **Chemin critique** : 24 stories en série, surtout par `app.js` et `scenarios.yaml` (A3 → B3 → B4 → A2 → A4 → D1 →
  D2 → D3 → C1 → C2 → C3 → C5 → C6 → E3 → E2 → E1 → E5 → E4 → G7 → H1 → H2 → H4 → H3 → H5). Au rythme du run du
  2026-12-18 (environ 40 min par story, du lancement à la fusion), compter au moins 16 h, hors attentes d'Anaël.
- **Places libres** : priorité à la vague la plus ancienne. Une story d'une vague suivante prend une place libre
  seulement si aucune story d'une vague précédente n'est prête, que ses dépendances (« Après ») sont fusionnées et
  qu'aucune story en cours ne touche ses fichiers. Exemples : G6, F2 et l'essai de G8 sont libres de toute
  dépendance de fichier.
- **Contrats à fixer avant le code** (envoyés aux stories en cours dès qu'ils changent) :
  - **Champs de consigne** (A1, E3, H1, H4) : A1 crée `todo_text`, une phrase d'action par scénario, dans
    `scenarios.yaml` et ses surcouches. E3 garde ce champ pour la ligne « À faire » et ajoute les trois blocs en
    champs séparés, plus un champ de notes d'animation lu par H4 ; H1 lit les étapes du bloc « À faire ». E3 fixe les
    noms de ses champs dans son rapport et l'orchestrateur les transmet.
  - **Lexique de B2** : copié à la fusion de B2 dans `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/lexique.md`,
    transmis à E3, E4 et E5.
  - **Trio létal** : E1 l'écrit une fois dans `content/`, avec ses sources (Willison 2025-06-16 ; Beurer-Kellner et
    al. 2025-06-10) relues ; G2 réutilise cette définition pour sa carte, sans en écrire une seconde.
  - **État de séance** : progression (H2), mode formateur (H4) et mémo (H5) dans `AppSession`, jamais dans un état
    global (décision 9, lot I).
- **Points de contrôle d'Anaël** (stories marquées `(mixte)`) ; ce qui peut se préparer tôt se prépare sur une place
  libre, pour qu'Anaël réponde en une fois :
  - **A1** : lignes « À faire » relues par Anaël après la fusion (décision du 2026-12-19) : la chaîne de
    `scenarios.yaml` n'attend pas. Ses corrections sont reprises par E3, qui réécrit les consignes, ou par un
    correctif court si elles arrivent après E3.
  - **C1** : liste des actions qui passent dans le menu « ⋯ », montrée à Anaël avant le code (décision du
    2026-12-19).
  - **C3** : maquette à 1280 × 720 validée avant le code, préparable pendant V2a à V2e.
  - **E1** : déroulé du module validé avant le code, préparable pendant V3a à V3d.
  - **E3** : trois consignes témoins relues avant les autres (arrêt au milieu de la story).
  - **G3** : accord pour la mise à jour d'EcoLogits (nouvelle version d'une dépendance).
  - **G8** : rapport de l'essai d'une heure (la bibliothèque `mcp` 2.2.0 parle-t-elle le mode sans état ?), avant le
    code ; l'essai se fait sur une place libre, dès V1.
  - **H1** : déroulé du module 1 validé. **H4** : où s'affichent les notes quand l'écran est projeté. **H7** :
    périmètre indexé. Ces trois questions peuvent partir ensemble avant V4.
- **Faits externes** (B4, E1, G1 à G4, G6, G7) : relus à la source le jour de la story, date de consultation dans le
  texte ou dans un commentaire de `content/` ; sinon, ne pas les écrire.
- **Dépendances** : aucune nouvelle dépendance Python ou JS sans accord d'Anaël (G3 seulement est prévue).
- **CI et E2E** : CI de branche = pytest sur Windows et Ubuntu en 4 groupes, sans E2E. E2E en local par tranches de
  4 à 6 scénarios après la CI verte de la story, jamais deux à la fois ; RAM libre vérifiée avant de lancer des
  agents en parallèle. Pas de suite complète en local pendant le run.
- **Versions** : à la fusion de la dernière story d'un lot, version mineure suivante (2.4.0, 2.5.0…), tag annoté et
  release GitHub avec notes, par une PR `chore/version-…` à part. Ordre probable : A, B, D, C, F, E, G, puis H.
- **Fin de run** : captures de référence régénérées une seconde fois (les écrans changent avec C, E et H, après B6),
  CI de `main` et passe E2E complète par tranches de 6, puis attente d'Anaël : rejouer le prompt d'audit
  (`docs/audit-externe/prompt-audit.md`) sur la version livrée, et signaler l'écart `ok-soft` à la charte générique.

## Reprise (pause du 2026-12-19 22:49)

Base : `main` 83d94387 (v2.4.0 publiée, lot A fini). Fusionnées depuis la reprise de 20:49 : B1 (#215), A2 (#216), A4 (#217), version 2.4.0 (#218), D1 (#219). Aucun agent en cours.

1. **B2** ★ (PR #220, worktree `hl2-b2`, tête 16b27e6e, poussée) : revue passe 1 faite (constats du second avis corrigés : section b2_ui → clés sous common, « Comparer » et plafond unifiés, role="group" au lieu de toolbar) ; la revue a été arrêtée pendant sa sélection large de tests, sans rapport final. À faire : lire la section `## Revue` de la fiche `spec-b2-emplacements-un-nom-2026-12-19.md`, rebaser sur main (D1 a touché run_e2e.py), CI, E2E (`rag rag_rerank rag_lab rag_lab_views` puis `ui_language content_language accueil_harnais security_page agent_eval llm_screen`), passe 2 de revue si la passe 1 a corrigé des Important (oui : test_ui_texts), fusion. Copier le lexique final dans la PR et le transmettre à E3, E4, E5.
2. **D2** (worktree `hl2-d2`, commit local 3d7c615d « wip », non poussé, NON relu, fait sans les contrôles de commit) : dev interrompu ; fichiers touchés : messages.yaml, ui.yaml et surcouches, cloud_base.py, app_session.py, trace/catalog.py, web/app.py, nouveau session/undo.py ; pas encore app.js ni E2E. Relancer dev-story sur ce worktree avec le même prompt (objectif, contrat d'annulation côté séance, 10 s, focus Refuser / Annuler, E2E `effacement_annulable`) en lui disant de reprendre le wip (le garder ou l'amender).
3. **Après B2** : B5b (commandes `uv sync` dans « Pour l'installateur », messages.yaml section session + app.js ~1553 : après D2 pour app.js), sélecteur de langue de site-nav.js passé à `setUnavailable` (reste de D1, E2E `#language-picker` à réaligner), C4 et D4 (← B2), puis B6 (« Atelier recherche documentaire » restant dans docs/guide.md:383 et tools/demo/compose.py), version 2.5.0 (lot B).
4. **Attentes d'Anaël** : relecture des 32 lignes « À faire » de A1 (PR #208) ; relecture des noms anglais et allemands du lexique (`lexique.md`).

Règles de reprise : `git worktree prune` ; E2E jamais deux à la fois, `PYTHONUTF8=1` ; restaurer `tools/e2e/screenshots` avant tout commit de story ; seuils de temps des E2E (model_switch 3 s) fragiles quand des agents tournent : relancer seul avant de conclure ; worktree `hl2-main` (détaché, fabbfbb8) sert aux comparaisons. Échecs E2E antérieurs connus : llm_screen ×2 (F4), ui_language de 1600 × 1000 et linked_view ×3 projection zoom 150 % (C2).

## Journal

- 2026-12-19 17:31 · run · décision · plan préparé au sprint planning : 48 stories, sous-vagues V1a à V4e, run pas encore lancé ; lignes du run du 2026-12-18 archivées dans sprint-status.yaml · 7d9ed253
- 2026-12-19 17:35 · run · décision · arbitrages d'Anaël : règle des fichiers partagés par section pour ui.yaml et messages.yaml, A1 relue après fusion, point de contrôle de C1 = actions du menu « ⋯ » avant le code · 7d9ed253
- 2026-12-19 17:37 · run · décision · run lancé depuis main 7d9ed253 ; worktrees hl2-a1, hl2-a3, hl2-a5 ; état sur chore/etat-run-2026-12-19 (worktree harness-lab-etat2) · 7d9ed253
- 2026-12-19 17:37 · A1 · dev · lancé · 7d9ed253
- 2026-12-19 17:37 · A3 · dev · lancé · 7d9ed253
- 2026-12-19 17:37 · A5 · dev · lancé · 7d9ed253
- 2026-12-19 17:37 · G8 · dev · essai d'une heure lancé (rapport seulement, aucun code dans le dépôt) · 7d9ed253
- 2026-12-19 17:42 · G8 · attente humaine · essai fini : mcp 2.2.0 parle déjà la révision 2026-07-28 (client et serveur, serveur du glossaire inchangé) ; reco option A (choix de révision dans l'atelier, sans dépendance), A+ si temps (serveur HTTP) ; décision d'Anaël avant le code · 7d9ed253
- 2026-12-19 17:43 · A3 · dev · fini · a4b46e67
- 2026-12-19 17:43 · A3 · second-avis · lancé · a4b46e67
- 2026-12-19 17:43 · G6 · dev · lancé (place libre : B3 attend la fusion de A3) · 7d9ed253
- 2026-12-19 17:44 · G8 · décision · Anaël retient l'option A : choix de révision dans l'atelier, 2026-07-28 par défaut à l'affichage, sans montée de mcp ; code après G1 (V3e) · 7d9ed253
- 2026-12-19 17:45 · A3 · second-avis · 1 medium (marquage sur membre inutilisable), 5 low · a4b46e67
- 2026-12-19 17:45 · A3 · review · lancé · a4b46e67
- 2026-12-19 17:46 · G8 · décision · même décision confirmée dans la session d'audit : « je choisis A (avec la nouvelle version affichée par défaut si elle fonctionne) » ; condition remplie d'après l'essai, repli sur la poignée de main prévu sinon · 7d9ed253
- 2026-12-19 17:48 · A1 · dev · fini · 81723b0f
- 2026-12-19 17:48 · A1 · second-avis · lancé · 81723b0f
- 2026-12-19 17:49 · A3 · review · 1 medium corrigé (marquage sur source utilisable), 2 low corrigés, 3 rejetés ; PR #207 ouverte · 0e561411
- 2026-12-19 17:51 · A1 · second-avis · 2 medium (ligne et bandeau tronqués par ellipse, consigne illisible), 4 low · 81723b0f
- 2026-12-19 17:51 · A1 · review · lancé · 81723b0f
- 2026-12-19 17:51 · A5 · dev · fini · 445a01f9
- 2026-12-19 17:51 · A5 · second-avis · lancé · 445a01f9
- 2026-12-19 17:52 · G6 · dev · fini (export par route POST /api/otel/turn/export, sans bouton : app.js réservé au chemin critique) · dfde2c38
- 2026-12-19 17:52 · G6 · second-avis · lancé · dfde2c38
- 2026-12-19 17:52 · G6 · report · bouton « Exporter la trace » dans la conversation à ajouter par la prochaine story qui tient app.js sans conflit (à placer) · dfde2c38
- 2026-12-19 17:53 · G6 · second-avis · 1 medium (modèle courant au lieu du modèle du tour), 4 low · dfde2c38
- 2026-12-19 17:53 · G6 · review · lancé · dfde2c38
- 2026-12-19 17:55 · A5 · second-avis · 1 medium (« À consulter » sur Référence, gardé par décision de l'orchestrateur : Référence n'est pas une étape), 5 low · 445a01f9
- 2026-12-19 17:55 · A5 · review · lancé · 445a01f9
- 2026-12-19 17:55 · A1 · review · 2 medium corrigés (consigne à la ligne au lieu de l'ellipse), E2E de troncature ajouté ; PR #208 ouverte · 931f0c63
- 2026-12-19 17:57 · G6 · review · 1 medium corrigé (modèle du tour), appariement des outils par étape ; PR #209 ouverte · 2ff72b73
- 2026-12-19 17:59 · A5 · review · 0 Important, 4 low corrigés ; PR #210 ouverte · fe77782c
- 2026-12-19 18:00 · A3 · CI · verte (run 50513355815) · 0e561411
- 2026-12-19 18:00 · A3 · E2E · 2 échecs (diagnostic_accueil : marque attendue 1 ; diagnostic CA9 : 10 cartes visibles sur 16 à 1600 × 900) ; renvoyée au dev · 0e561411
- 2026-12-19 18:08 · G6 · CI · verte (run 50514097376) · 2ff72b73
- 2026-12-19 18:08 · G6 · fusion · PR #209 MERGED (pas d'E2E : story sans écran) · 9411e07b
- 2026-12-19 18:08 · A1 · CI · verte (run 50513933843) ; E2E en attente de la fin de ceux de A3 · 931f0c63
- 2026-12-19 18:10 · A3 · E2E · 2 échecs corrigés par le dev (marque sur faux-llama-server, bouton sur la ligne du titre, CA9 16/16) ; 29 vérifications réussies ; nouvelle CI en cours · 02ae081b
- 2026-12-19 18:10 · A1 · E2E · scenario_todo : 5 échecs (#chat de hauteur 0 aux quatre tailles, bandeau de projection décalé en de 1440) ; renvoyée au dev · 931f0c63
- 2026-12-19 18:11 · A5 · CI · verte (run 50514252601) ; E2E en attente (A1 en cours d'E2E) · fe77782c
- 2026-12-19 18:14 · A1 · E2E · scenario_todo 8/8 après correctif du contrôle ; zone de réponse de la Vue humain déjà à 0 px à 1280 × 720 sans la ligne (en-tête de 229 px) : critère « réponse visible » reporté sur C1 · dce06ee2
- 2026-12-19 18:14 · A1 · décision · fusion sans attendre C1 (la chaîne n'attend pas, décision du 2026-12-19) ; défaut existant signalé : .arch-zone-label déborde de 39 px en de à 1440 px (à prendre par C2 ou C5) · dce06ee2
- 2026-12-19 18:17 · A5 · E2E · rag, rag_rerank, rag_lab, rag_lab_views, rag_lab_sheets : 182 réussies, 0 échec · fe77782c
- 2026-12-19 18:17 · A5 · fusion · PR #210 MERGED · c6d6757f
- 2026-12-19 18:17 · F2 · dev · lancé (place libre : B3 attend A3) · c6d6757f
- 2026-12-19 18:21 · A3 · CI · verte (run 50515402345) · 02ae081b
- 2026-12-19 18:21 · A3 · fusion · PR #207 MERGED · 0dc55116
- 2026-12-19 18:21 · B3 · dev · lancé (V1b) · 0dc55116
- 2026-12-19 18:25 · A1 · CI · verte (run 50515898426) · dce06ee2
- 2026-12-19 18:25 · A1 · fusion · PR #208 MERGED ; V1a terminée · aeacf4db
- 2026-12-19 18:25 · A1 · attente humaine · relecture des lignes « À faire » (todo_text fr) par Anaël, sans bloquer la chaîne · aeacf4db
- 2026-12-19 18:29 · F2 · dev · fini · 56343455
- 2026-12-19 18:29 · F2 · second-avis · lancé · 56343455
- 2026-12-19 18:31 · F2 · second-avis · 1 medium (question posée fausse après relance d'une exécution existante), 3 low · 56343455
- 2026-12-19 18:31 · F2 · review · lancé · 56343455
- 2026-12-19 18:34 · B3 · dev · fini · b307f68b
- 2026-12-19 18:34 · B3 · second-avis · lancé · b307f68b
- 2026-12-19 18:35 · F2 · review · 1 medium corrigé (question rejouée), 2 low corrigés ; PR #211 ouverte · f5ffda67
- 2026-12-19 18:36 · B3 · second-avis · 2 medium (« plus faibles hors de l'anglais » sans source ; atelier « Attaques RAG » inexistant), 2 low ; 7 faits vérifiés dans le code · b307f68b
- 2026-12-19 18:36 · B3 · review · lancé · b307f68b
- 2026-12-19 18:43 · B3 · review · 2 medium corrigés (phrase non sourcée retirée, vrai nom de la carte « Document piégé »), test de textes interdits élargi ; PR #212 ouverte · 2a0163ba
- 2026-12-19 18:48 · F2 · CI · verte (run 50518063916) · f5ffda67
- 2026-12-19 18:48 · F2 · E2E · rag, rag_rerank, rag_lab, rag_lab_evaluate : 177 réussies, 0 échec · f5ffda67
- 2026-12-19 18:48 · F2 · fusion · PR #211 MERGED · 3f0b0392
- 2026-12-19 18:55 · B3 · CI · verte (run 50518965287) · 2a0163ba
- 2026-12-19 18:55 · B3 · E2E · rag, rag_rerank, rag_lab, rag_lab_attack, security_page : 207 réussies, 0 échec · 2a0163ba
- 2026-12-19 18:55 · B3 · fusion · PR #212 MERGED · df5607c8
- 2026-12-19 18:55 · B4 · dev · lancé (V1c) · df5607c8
- 2026-12-19 19:08 · B4 · dev · fini · c513079b
- 2026-12-19 19:08 · B4 · second-avis · lancé · c513079b
- 2026-12-19 19:11 · B4 · second-avis · 2 high (cosinus −1 à 1 alors que l'atelier borne à 0-1 ; commentaire Cursor daté sans lecture), 2 medium (dates de consultation sans URL ; température cloud sans source), 4 low · c513079b
- 2026-12-19 19:11 · B4 · décision · orchestrateur : cosinus décrit en théorie −1 à 1 et l'atelier qui ramène le négatif à 0, sans changer le code ; température cloud reformulée sans fait externe · c513079b
- 2026-12-19 19:11 · B4 · review · lancé · c513079b
- 2026-12-19 19:20 · B4 · review · 5 Important et 3 low corrigés (cosinus, Cursor, URL arXiv, température cloud, Leitplanken partout en allemand) ; PR #213 ouverte · 22ed282c
- 2026-12-19 19:41 · B4 · CI · verte (run 50522804567) · 22ed282c
- 2026-12-19 19:41 · B4 · E2E · rag*, mcp_lab : 211 réussies ; mcp_lab_page, glossary, llm_screen, ui_language, content/backend/annex_language : 181 réussies, 3 échecs déjà présents sur 7d9ed253 (v2.3.1) et df5607c8, donc hors B4 · 22ed282c
- 2026-12-19 19:41 · B4 · fusion · PR #213 MERGED · 2d63eb98
- 2026-12-19 19:41 · run · report · échecs E2E antérieurs au run : llm_screen (légende des couleurs à l'étape 6, cloud A et llama-server) → à corriger par F4 ; ui_language (de, 1600 × 1000, projection : sélecteur de modèle et chiffres de la jauge coupés) → à corriger par C2 · 2d63eb98
- 2026-12-19 19:41 · A2 · dev · lancé (V1d) · 2d63eb98
- 2026-12-19 19:41 · B1 · dev · lancé (V1d) · 2d63eb98
- 2026-12-19 19:41 · B5 · dev · lancé (V1d) · 2d63eb98
- 2026-12-19 19:45 · A2 · dev · fini · f8d9780c
- 2026-12-19 19:45 · A2 · second-avis · lancé · f8d9780c
- 2026-12-19 19:46 · B5 · dev · fini, point 3 partiel : commandes uv sync masquées au rendu sur la page Sécurité seulement (textes dans messages.yaml et app.js, tenus par B1 et A2) · 228b6342
- 2026-12-19 19:46 · B5 · second-avis · lancé · 228b6342
- 2026-12-19 19:48 · B5 · second-avis · 1 medium (le masquage remplace tout le texte, perd « relancez HarnessLab » et la liste des bibliothèques), 5 low (regex partielle, textes utilisateur touchés) · 228b6342
- 2026-12-19 19:48 · B5 · décision · orchestrateur : retirer le masquage par regex de security.js ; le point 3 (commande dans « Pour l'installateur » partout) passe dans une story courte B5b, après la fusion de B1 et A2, sur messages.yaml et app.js · 228b6342
- 2026-12-19 19:48 · B5 · review · lancé · 228b6342
- 2026-12-19 19:48 · A2 · second-avis · 3 medium (carte qui revient au rechargement, raison des flèches par-dessus les volets, barre du bas à 1280), 4 low · f8d9780c
- 2026-12-19 19:48 · A2 · review · lancé · f8d9780c
- 2026-12-19 19:51 · B5 · review · masquage retiré, « non compté » replié ; PR #214 ouverte · 7ca08a75
- 2026-12-19 19:56 · B1 · dev · fini (test de notes internes sur tout content/ ; corpus faq_mots_de_passe et projet_talvane retouchés) · 5faa2248
- 2026-12-19 19:56 · B1 · second-avis · lancé · 5faa2248
- 2026-12-19 19:59 · B5 · CI · terminée, E2E en attente (la revue de A2 lance les siens) · 7ca08a75
- 2026-12-19 20:01 · B5 · E2E · 94 réussies, 1 échec (diagnostic CA9 : 14 cartes sur 16 à 1600 × 900, bloc du plafond plus haut) ; renvoyée au dev · 7ca08a75
- 2026-12-19 20:01 · A2 · review · 3 medium corrigés + 1 trouvé par la revue (carte après Réinitialiser) ; flèches déplacées dans la Vue humain faute de place dans la barre à 1280 px ; E2E 123/124 (échec restant antérieur au run) · 09727f45
- 2026-12-19 20:01 · A2 · attente humaine · emplacement des flèches de scénario à arbitrer par Anaël · 09727f45
- 2026-12-19 20:02 · B1 · second-avis · 1 high (3 tests rag_attack cassés), 2 medium (classement rag_erasure changé par la retouche du corpus ; texte qui annonce une mesure des plafonds non faite), 6 low · 5faa2248
- 2026-12-19 20:02 · B1 · décision · orchestrateur : corpus RAG rendu à l'identique et exclu du test (documents fictifs, leur texte exact compte) ; texte des plafonds sans fait non mesuré · 5faa2248
- 2026-12-19 20:02 · B1 · review · lancé · 5faa2248
- 2026-12-19 20:16 · B5 · E2E · diagnostic, gemini_shape 61/61 après correctif ; cache_bilan, security_page 58/58 · 4724dc1b
- 2026-12-19 20:16 · B5 · CI · verte (run 50527415101) · 4724dc1b
- 2026-12-19 20:16 · B5 · fusion · PR #214 MERGED (parties 1 et 2 ; point 3 → B5b) · 4d2a749e
- 2026-12-19 20:23 · B1 · review · 4 Important corrigés (tests rag_attack, corpus rendu intact et exclu, plafonds non mesurés, ligne Prompt Guard 2 fausse), rebase sur 4d2a749e ; PR #215 ouverte · 14f22b9e
- 2026-12-19 20:35 · B1 · CI · rouge (test_context_window_setting attend « (NFR-1) ») · 14f22b9e
- 2026-12-19 20:35 · B1 · E2E · 202 réussies, 1 échec (rag_lab_attack attend « CAP-6 ») ; renvoyée à la revue · 14f22b9e
- 2026-12-19 20:37 · run · décision · pause demandée par Anaël (redémarrage du PC) ; revue de B1 arrêtée, son correctif commité et poussé ; section « Reprise » écrite · 729712af
- 2026-12-19 20:41 · A2 · décision · Anaël : option 1, flèches de scénario retirées de A2 et confiées à C2 · 09727f45
- 2026-12-19 20:50 · run · décision · reprise du run depuis main 4d2a749e ; git worktree prune · 4d2a749e
- 2026-12-19 20:50 · B1 · CI · rouge sur 729712af (ruff format, tests/test_context_window_setting.py) ; format corrigé, poussé · fcfc00d1
- 2026-12-19 20:50 · B1 · E2E · lancé (rag rag_rerank rag_lab rag_lab_attack rag_lab_sheets rag_lab_evaluate) · fcfc00d1
- 2026-12-19 20:50 · A2 · dev · lancé (retrait des flèches, option 1, puis rebase sur main) · 09727f45
- 2026-12-19 20:52 · B1 · E2E · rag, rag_rerank, rag_lab, rag_lab_attack, rag_lab_sheets, rag_lab_evaluate : 203 réussies, 0 échec ; agent_case, mcp_lab lancés · fcfc00d1
- 2026-12-19 20:52 · A2 · dev · fini (flèches retirées, rebase sans conflit sur 4d2a749e) · 78e03a19
- 2026-12-19 20:52 · A2 · second-avis · lancé (retrait) · 78e03a19
- 2026-12-19 20:54 · B1 · E2E · agent_case, mcp_lab : 74 réussies, 0 échec ; CI de fcfc00d1 en cours · fcfc00d1
- 2026-12-19 20:54 · A2 · second-avis · 0 Important, 2 low (docstring E2E corrigée ; constats caducs gardés dans la spec) · 78e03a19
- 2026-12-19 20:54 · A2 · décision · orchestrateur : pas de passe reviewer Opus sur le retrait (mécanique, 0 Important au second avis, code d'origine déjà revu) · 6a6e5990
- 2026-12-19 20:54 · A2 · E2E · lancé (accueil_harnais scenario_todo ui_language system_prompt linked_view) ; PR ouverte · 6a6e5990
- 2026-12-19 20:58 · B1 · CI · verte (8/8) · fcfc00d1
- 2026-12-19 20:58 · B1 · fusion · PR #215 MERGED · a7f834d8
- 2026-12-19 20:58 · A2 · E2E · 125 réussies, 4 échecs tous déjà sur main 4d2a749e : ui_language (de 1600 × 1000, déjà confié à C2) et linked_view ×3 (projection zoom 150 % à 840-911 px : la page défile de 34 à 105 px en largeur) · 6a6e5990
- 2026-12-19 20:58 · run · report · linked_view (projection zoom 150 %, défilement horizontal de la barre) confié à C2 avec ui_language · a7f834d8
- 2026-12-19 20:58 · A2 · décision · rebase sur a7f834d8 sans conflit, PR #216 poussée, CI en cours · c66d53cc
- 2026-12-19 21:10 · A2 · CI · verte (8/8) · c66d53cc
- 2026-12-19 21:10 · A2 · fusion · PR #216 MERGED · 95718e22
- 2026-12-19 21:10 · A4 · dev · lancé (V1e, chemin critique) · 95718e22
- 2026-12-19 21:10 · B5b · décision · orchestrateur : B5b après A4 (même fichier app.js, rendu de install_text ~1553), en parallèle de B2 · 95718e22
- 2026-12-19 21:17 · A4 · dev · fini (champ further_links {label_text, href} dans scenarios.yaml, contrat pour E3 et H1 ; workshop_link sur la carte RAG) · fa8b71ae
- 2026-12-19 21:17 · A4 · décision · orchestrateur : « Retour au Harnais » = lien « Harnais » de la barre site-nav déjà présent sur toutes les pages, rien ajouté · fa8b71ae
- 2026-12-19 21:17 · A4 · second-avis · lancé ; E2E anticipés (ponts_ateliers accueil_harnais scenario_todo rag) · fa8b71ae
- 2026-12-19 21:20 · A4 · E2E · ponts_ateliers, accueil_harnais, scenario_todo, rag : 90 réussies, 0 échec · fa8b71ae
- 2026-12-19 21:20 · A4 · second-avis · 1 high (locator .brick-workshop-link ambigu dans l'E2E MCP, deux cartes avec lien), 2 low · fa8b71ae
- 2026-12-19 21:20 · A4 · review · lancé · fa8b71ae
- 2026-12-19 21:27 · A4 · review · 1 high corrigé (locator de la carte MCP), 3 low corrigés ; E2E ponts_ateliers, mcp_lab, mcp_lab_page 76/76 ; PR #217 ouverte · 449b495c
- 2026-12-19 21:27 · A4 · décision · orchestrateur : pas de 2e passe (correctif limité au test E2E, vérifié par l'E2E) · 449b495c
- 2026-12-19 21:37 · A4 · CI · verte (8/8) · 449b495c
- 2026-12-19 21:37 · A4 · fusion · PR #217 MERGED ; lot A terminé · e650dec8
- 2026-12-19 21:37 · B2 · dev · lancé (V1f ; site-nav.js réservé à B2) · e650dec8
- 2026-12-19 21:37 · D1 · dev · lancé (place libre, V2a, chemin critique ; site-nav.js seulement après B2) · e650dec8
- 2026-12-19 21:37 · B5b · décision · orchestrateur : B5b après B2 (même section session de messages.yaml, règle par section) · e650dec8
- 2026-12-19 21:37 · run · version · PR #218 chore/version-2.4.0 ouverte (lot A) · e650dec8
- 2026-12-19 21:46 · run · version · PR #218 MERGED, tag v2.4.0 et release publiés (lot A) · fabbfbb8
- 2026-12-19 21:50 · D1 · dev · fini (module reasons.js, aria-disabled + raison écrite à côté ; site-nav.js laissé à faire après B2) · 40004164
- 2026-12-19 21:50 · D1 · second-avis · lancé ; E2E tranche 1 (raisons_grisees compact_button compaction busy_and_stop model_switch context_window) · 40004164
- 2026-12-19 21:55 · D1 · E2E · tranche 1 : 137 réussies, 0 échec ; tranche 2 (rag, llm, agent_eval) en cours · 40004164
- 2026-12-19 21:55 · D1 · second-avis · 3 medium (describedby écrasé sur le Reranking, deux interrupteurs de l'atelier LLM encore en disabled, Alt+Flèche bas ouvre un select bloqué), 3 low · 40004164
- 2026-12-19 21:55 · D1 · review · lancé (sans E2E, rejoués par l'orchestrateur) · 40004164
- 2026-12-19 21:58 · D1 · E2E · tranche 2 : 254 réussies, 3 échecs ; llm_screen ×2 antérieurs (F4) ; rag_lab « BM25 sans fusion : Lancer désactivé » dû à D1, transmis à la revue · 40004164
- 2026-12-19 21:58 · B2 · dev · fini (lexique écrit dans lexique.md ; infobulle Modèles par data-i18n-title, site-nav.js inchangé) · 2f2c3aac
- 2026-12-19 21:58 · B2 · report · « Atelier recherche documentaire » encore dans docs/guide.md:383 et tools/demo/compose.py:292 → B6 · 2f2c3aac
- 2026-12-19 21:58 · B2 · second-avis · lancé · 2f2c3aac
- 2026-12-19 22:12 · B2 · second-avis · 1 high (section b2_ui absente de test_ui_texts : 5 échecs), 3 medium (deux noms pour « Comparer », plafond de séance en fr/de, role=toolbar sans flèches), 3 low · 2f2c3aac
- 2026-12-19 22:12 · B2 · décision · orchestrateur : role="group" nommé « barre du bas » au lieu de toolbar ; vraie barre d'outils avec flèches laissée à D3 (app.js) · 2f2c3aac
- 2026-12-19 22:12 · B2 · review · lancé · 2f2c3aac
- 2026-12-19 22:21 · D1 · review · passe 1 : 5 Important corrigés (attente E2E rag_lab, describedby écrasé, toggles LLM, Alt+Flèche, import du test agent_eval), 2 low corrigés, 1 reporté, 1 rejeté ; rag rag_rerank rag_lab 163/163 ; CI verte ; PR #219 · 2a80df42
- 2026-12-19 22:21 · D1 · review · passe 2 lancée (correctifs Important) ; E2E tranches 3 et 4 en cours · 2a80df42
- 2026-12-19 22:27 · D1 · review · passe 2 : 0 Important, 1 low accepté · 53a27152
- 2026-12-19 22:27 · D1 · E2E · tranches 3 et 4 : 271 réussies ; llm_screen ×2 antérieurs (F4) ; compact_button repassé seul (lenteur pendant les tests de la revue) ; model_switch « Arrêter pendant la sonde » 3,4 à 3,9 s pour 3 s attendues, vert sur main fabbfbb8 → enquête lancée · 53a27152
- 2026-12-19 22:35 · D1 · E2E · model_switch : cause non liée à D1 (charge du poste) ; 6 passages verts sur D1 (0,2 à 1,9 s), main 1,8 à 2,4 s ; seuil de 3 s fragile sous charge · 6f3dd0ee
- 2026-12-19 22:45 · D1 · CI · verte (8/8) · 6f3dd0ee
- 2026-12-19 22:45 · D1 · fusion · PR #219 MERGED ; reste le sélecteur de langue de site-nav.js (aria-disabled + raison), à faire après B2 · 83d94387
- 2026-12-19 22:45 · D2 · dev · lancé (V2b, chemin critique) · 83d94387
- 2026-12-19 22:49 · B2 · review · arrêtée par la pause pendant la sélection large de tests ; passe 1 commitée et poussée, PR #220 ouverte · 16b27e6e
- 2026-12-19 22:49 · D2 · dev · arrêté par la pause ; travail en cours sauvé en commit local wip non relu · 3d7c615d
- 2026-12-19 22:49 · run · décision · pause demandée par Anaël (redémarrage du PC) ; section « Reprise » réécrite · 83d94387
- 2026-12-19 22:59 · run · décision · reprise après redémarrage depuis main 83d94387 ; git worktree prune · 83d94387
- 2026-12-19 22:59 · B2 · décision · rebase sur 83d94387 sans conflit, tests ciblés 302 verts, poussée · eb4f8115
- 2026-12-19 22:59 · B2 · review · passe 2 lancée (correctifs Important de la passe 1) ; E2E tranches 1 et 2 lancées · eb4f8115
- 2026-12-19 22:59 · D2 · dev · relancé depuis le wip 3d7c615d · 3d7c615d
- 2026-12-19 23:08 · B2 · E2E · rag, rag_rerank, rag_lab, rag_lab_views, rag_lab_evaluate : 185/185 ; ui_language, content_language, accueil_harnais, security_page, agent_eval, llm_screen : 177 réussies, 3 échecs antérieurs (ui_language de → C2 ; llm_screen ×2 → F4) · eb4f8115
- 2026-12-19 23:08 · B2 · review · passe 2 : 0 Important, 1 low corrigé (max_calls en/de), 1 rejeté (test_i18n instable sous charge, vert en CI) · a2524b31
- 2026-12-19 23:09 · D2 · dev · fini (wip gardé ; route POST /api/intentions/undo, 10 s, un instantané dans AppSession ; Refuser en avant, focus Annuler sur l'avertissement cloud) · a7b53dbb
- 2026-12-19 23:09 · D2 · second-avis · lancé · a7b53dbb
- 2026-12-19 23:13 · D2 · E2E · effacement_annulable reload_and_reset system_prompt h5 network_tools model_switch : 159 réussies, 2 échecs D2 (annuler après Réinitialiser ne rétablit rien ; après 10 s la route annule un ancien « Vider ») · a7b53dbb
- 2026-12-19 23:13 · D2 · second-avis · 7 medium (instantané jamais purgé, mémoire illisible, focus perdu, autre onglet, région live, capture hors verrou, changement de modèle non invalidant), 2 low · a7b53dbb
- 2026-12-19 23:13 · D2 · review · lancé · a7b53dbb
- 2026-12-19 23:20 · B2 · CI · verte (8/8) · a2524b31
- 2026-12-19 23:20 · B2 · fusion · PR #220 MERGED ; lexique final dans _bmad-output/specs/spec-harness-lab-audit-externe-2026-12/lexique.md (à transmettre à E3, E4, E5) · f9398d3c
- 2026-12-19 23:21 · C4 · dev · lancé (V2a ; DESIGN.md non modifié par la story : frontmatter ok-soft à poser par l'orchestrateur dans la copie de travail des documents de planification, non commités sur main) · f9398d3c
- 2026-12-19 23:21 · D4 · dev · lancé (V2a) · f9398d3c
- 2026-12-19 23:29 · C4 · dev · fini (ok-soft, bordures line-strong, désactivés opaques) ; frontmatter ok-soft de DESIGN.md ajouté par l'orchestrateur dans la branche (les tests de jetons le lisent) · 0bae5e57
- 2026-12-19 23:29 · C4 · report · règles de pages.css à reprendre (volets .pane en line-strong, .status-chip et state-pill en ok-soft, .pane-actions :disabled 0,4) → C5 (pages.css 649-658) · 0bae5e57
- 2026-12-19 23:29 · C4 · second-avis · lancé · 0bae5e57
- 2026-12-19 23:32 · C4 · second-avis · 2 medium (puce MCP « Déconnecté » en vert ; 5 boutons désactivés à opacité 0,6), 5 low · 0bae5e57
- 2026-12-19 23:32 · C4 · review · lancé · 0bae5e57
- 2026-12-19 23:32 · D4 · dev · fini, sauf 2 replis de index.html refusés à l'agent (consigne de l'orchestrateur, index.html libre depuis la fusion de B2) : posés par l'orchestrateur · 4c3d312c
- 2026-12-19 23:32 · D4 · décision · agent : blocages des hooks non comptés, écrit sur la carte « Qu'est-ce qui a été bloqué ? » (déjà tracés dans le journal d'audit) ; bouton « Journal » de la barre du haut renommé « Activité » · 4c3d312c
- 2026-12-19 23:40 · D4 · décision · orchestrateur : replis HTML et titres « journal de sécurité complet » alignés dans les six pages ; tests ciblés 355 verts · 6f61eb90
- 2026-12-19 23:40 · D4 · second-avis · 0 high, 1 medium (docs/securite.md périmé), 3 low · 6f61eb90
- 2026-12-19 23:40 · D4 · review · lancé (Sonnet, story de textes) · 6f61eb90
- 2026-12-19 23:43 · D4 · review · 1 medium et 2 low corrigés (docs/securite.md, ancre gardée pour docs/guide.md:29 → B6, lien « Journal de sécurité (page Sécurité) » sans « complet »), 1 rejeté (commentaires) ; PR #222 ouverte · 3bb701cd
- 2026-12-19 23:43 · D4 · E2E · en file (après l'E2E de la revue D2) · 3bb701cd
- 2026-12-19 23:50 · D4 · E2E · security_page bar_journal bar_panels hooks h5 cache_bilan : 121/121 · 3bb701cd
- 2026-12-19 23:50 · C4 · review · passe 1 : 2 Important corrigés (puce MCP déconnectée, 6 boutons désactivés à 0,6), test durci ; CI verte ; PR #221 · 6680a409
- 2026-12-19 23:50 · C4 · review · passe 2 lancée · 6680a409
- 2026-12-19 23:50 · C4 · report · DESIGN.md (copie de travail, section « Après l'audit externe », puce « Bouton désactivé ») : texte en ink-soft et non muted (4,21:1) → à poser dans les documents de planification d'Anaël · 6680a409
- 2026-12-19 23:50 · D2 · review · passe 1 : échecs E2E A et B venaient du test (aperçu relu trop tôt ; marge serveur de 1 s) ; 6 Important corrigés (mémoire illisible, focus, autres onglets et rechargement, région live, verrou, changement de modèle/fenêtre/langue), 2 low corrigés, 1 rejeté ; rebase sur f9398d3c ; E2E 99/99 ; PR #223 · 0ed16bf8
- 2026-12-19 23:50 · D2 · review · passe 2 lancée · 0ed16bf8
- 2026-12-19 23:54 · C4 · review · passe 2 : 0 Important, 3 low rejetés · 855e022e
- 2026-12-19 23:54 · D4 · CI · rouge (test_docs_links : ancre HTML gardée pour docs/guide.md:29 non reconnue ; test_engine_candidates sur ubuntu, vert en local) ; lien du guide repointé par l'orchestrateur, ancre retirée · 3bb701cd
- 2026-12-20 00:04 · C4 · E2E · themes disciplines mcp_full mcp_lab_page agent_case agent_eval : 165/165 ; raisons_grisees accueil_harnais model_switch compact_button global_memory reload_and_reset : 151/151 · 6680a409
- 2026-12-20 00:04 · C4 · CI · verte (8/8) · 855e022e
- 2026-12-20 00:04 · C4 · fusion · PR #221 MERGED ; la copie de travail harness-lab (documents de planification non commités, dont DESIGN.md) n'est plus tirée : orchestrateur sur origin/main seulement · 8f2b9c49
- 2026-12-20 00:05 · D1b · dev · lancé (sélecteur de langue de site-nav.js au motif D1) · 8f2b9c49
- 2026-12-20 00:06 · D4 · CI · verte (8/8) · 9bb2b27b
- 2026-12-20 00:06 · D4 · fusion · PR #222 MERGED (bouton « Activité » : sans réponse d'Anaël, réversible par une ligne de ui.yaml et des replis HTML) · be41d6cd
- 2026-12-20 00:06 · B6 · dev · lancé, partie documentation ; captures régénérées par l'orchestrateur après B5b (dernière story du lot B) · be41d6cd
- 2026-12-20 00:06 · run · décision · SPEC.md et stories.yaml du lot ne sont pas sur main (fichiers non suivis de la copie de travail) : les prompts donnent leur chemin absolu · be41d6cd
- 2026-12-20 00:07 · D1b · dev · fini · 67f0f82d
- 2026-12-20 00:07 · D1b · second-avis · lancé ; E2E language ui_language diagnostic content_language raisons_grisees en file · 67f0f82d
- 2026-12-20 00:09 · D1b · E2E · 93 réussies, 2 échecs : language (focus du sélecteur dans un menu fermé) dû à D1b ; ui_language de antérieur (C2) · 67f0f82d
- 2026-12-20 00:09 · D1b · second-avis · 1 high (test E2E sans ouverture du menu), 1 medium (.d1-reason sans style sur mcp, security, diagnostic), 1 low · 67f0f82d
- 2026-12-20 00:09 · D1b · review · lancé (Sonnet ; pages.css ouvert à la seule règle .d1-reason) · 67f0f82d
- 2026-12-20 00:09 · D2 · review · passe 2 : 0 constat ; CI rouge corrigée (ombre du bandeau hors jetons) ; CI verte · 065f7fcc
- 2026-12-20 00:09 · D2 · décision · rebase sur be41d6cd (C4 et D4 fusionnées) ; E2E en file · f0efb67d
- 2026-12-20 00:09 · B6 · dev · fini, documentation (guide, modèles, guide du testeur, README) ; onglet des fiches = « Référence » dans le code · cd241829
- 2026-12-20 00:09 · B6 · second-avis · lancé · cd241829
- 2026-12-20 00:10 · B6 · second-avis · 0 high, 2 medium (guide.md:28 « Journal » ; installation.md appelle la page Modèles « diagnostic »), 2 low · cd241829
- 2026-12-20 00:10 · B6 · review · lancé (Sonnet, story mécanique) · cd241829
- 2026-12-20 00:13 · D1b · review · passe 1 : 2 Important corrigés (E2E sans ouverture du menu ; .d1-reason dans pages.css), 1 low corrigé ; E2E language diagnostic mcp_lab_page security_page 81/81 ; PR #224 · 84f89962
- 2026-12-20 00:13 · D1b · review · passe 2 lancée (Sonnet) · 84f89962
- 2026-12-20 00:14 · B6 · review · passe 1 : 2 Important et 2 low corrigés (Activité, page Modèles, groupe de boutons du cache) ; PR #225 · 128e3ea2
- 2026-12-20 00:14 · B6 · review · passe 2 lancée (Sonnet) · 128e3ea2
- 2026-12-20 00:14 · B6 · review · passe 2 : 0 constat · 53eb4859
- 2026-12-20 00:14 · D2 · E2E · 264 réussies, 2 échecs reload_and_reset : infobulle du tour renommée par D4 (« journal des événements ») sans réalignement de l'E2E (défaut de main) ; réaligné dans la branche D2, relance en cours · f0efb67d
- 2026-12-20 00:14 · D1b · review · passe 2 : 0 constat · 84f89962
- 2026-12-20 00:15 · D2 · E2E · reload_and_reset effacement_annulable : 53/53 après réalignement ; autres tranches 264 réussies · aa12c75c
- 2026-12-20 00:24 · D1b · CI · verte (8/8) · 84f89962
- 2026-12-20 00:24 · D1b · fusion · PR #224 MERGED · 3596b5a0
- 2026-12-20 00:26 · B6 · CI · verte (8/8) · 53eb4859
- 2026-12-20 00:26 · B6 · fusion · PR #225 MERGED (partie documentation ; captures après B5b) · bd8d9e16
- 2026-12-20 00:30 · D2 · CI · verte (8/8) · aa12c75c
- 2026-12-20 00:30 · D2 · fusion · PR #223 MERGED (porte aussi le réalignement E2E de l'infobulle après D4) · e4874b1e
- 2026-12-20 00:31 · B5b · dev · lancé (phrase simple + commande dans « Pour l'installateur », séparées dans les données) · e4874b1e
- 2026-12-20 00:31 · D3 · décision · orchestrateur : D3 après B5b (app.js et page Sécurité partagés) · e4874b1e
- 2026-12-20 00:42 · B5b · dev · fini (install_command dans les données, install-hint.js, plus aucun « uv sync » dans content/) ; plus large que prévu : revue Opus · 011e7273
- 2026-12-20 00:42 · B5b · second-avis · lancé ; E2E compression reasoning_dropped rag_lab_decision rag_lab_mcp / security_page hooks raisons_grisees ui_language en file · 011e7273
- 2026-12-20 00:48 · B5b · E2E · compression reasoning_dropped security_page hooks raisons_grisees verts ; rag_lab_decision et rag_lab_mcp en échec, AUSSI sur main e4874b1e (régression antérieure) ; ui_language de antérieur (C2) · 011e7273
- 2026-12-20 00:48 · B5b · second-avis · 1 high (commandes nues sans « gardez vos autres extras », Headroom retiré si copiée), 1 medium (commande affichée ≠ commande exécutée --inexact), 5 low · 011e7273
- 2026-12-20 00:48 · B5b · review · lancé (Opus) · 011e7273
- 2026-12-20 00:48 · R1 · dev · lancé : réparer rag_lab_decision et rag_lab_mcp (régression sur main, cause à trouver) · e4874b1e
- 2026-12-20 00:54 · B5b · review · passe 1 : 2 Important corrigés (source unique extras.py, commande affichée = commande exécutée avec --inexact, consigne pour l'installateur), 3 low corrigés, 2 rejetés/reportés ; PR #226 · 38c4bcae
- 2026-12-20 00:54 · B5b · review · passe 2 lancée (Opus ; + --inexact dans docs/installation.md) · 38c4bcae
- 2026-12-20 00:56 · B5b · review · passe 2 : 0 Important ; --inexact dans docs/installation.md · c5bb9c01
- 2026-12-20 00:56 · B5b · décision · orchestrateur : --inexact ajouté aussi dans docs/guide.md et docs/securite.md ; E2E et CI en cours · 6406c066
- 2026-12-20 00:59 · R1 · décision · fausse alerte : rag_lab_decision et rag_lab_mcp exigent « rag rag_rerank » avant eux dans la même séance (faux modèle d'embedding) ; « rag rag_rerank rag_lab_decision rag_lab_mcp » : 104/104 sur main. Aucun correctif ; branche supprimée. Règle du run : toujours préfixer les scénarios rag_lab* par « rag rag_rerank » · e4874b1e
- 2026-12-20 01:07 · B5b · E2E · compression security_page reasoning_dropped hooks rag_alt : 74/74 ; rag rag_rerank rag_lab_decision rag_lab_mcp rag_lab : 183/183 · 6406c066
- 2026-12-20 01:07 · B5b · CI · verte (8/8) · 6406c066
- 2026-12-20 01:07 · B5b · fusion · PR #226 MERGED (« formateur » / « trainer » : sans réponse d'Anaël, réversible dans les textes) · f8715ad1
- 2026-12-20 01:08 · B6 · décision · orchestrateur : captures de tools/e2e/screenshots (144) régénérées après les lots C et D, qui changent encore l'apparence (suite E2E complète, plusieurs heures) ; noté dans les limites de la 2.5.0 · f8715ad1
- 2026-12-20 01:08 · version · 2.5.0 · PR #227 ouverte (lot B, C4, D1, D1b, D2, D4) · f8715ad1
- 2026-12-20 01:08 · D3 · dev · lancé · f8715ad1
- 2026-12-20 01:18 · version · 2.5.0 · PR #227 MERGED, tag v2.5.0, release publiée · b11af3a4
- 2026-12-20 01:30 · D3 · dev · fini (floating.js, toolbar.js, pièges de focus, lien d'évitement ×6, Mode focus nommé, aide-mémoire, § 4 : 5 corrigés, 4 reportés, 2 non reproduits) ; E2E clavier_lecteur 73/73 + 132 ; harness_map (style commun des deux boutons) en échec AUSSI avant D3 : à attribuer · 55ab440b
- 2026-12-20 01:30 · D3 · second-avis · lancé ; E2E en file (3 tranches) · 55ab440b
- 2026-12-20 01:34 · D3 · E2E · 341 réussies ; rag_lab_views en échec (clic 30 s, après rag rag_rerank) à comparer avec main ; ui_language de antérieur (C2) · 55ab440b
- 2026-12-20 01:34 · D3 · second-avis · 0 high, 3 medium (tiroir non fermé par un autre panneau ; candidats et Évaluer l'agent hors panneau unique ; Échap de la séquence RAG sans garde dialog), 3 low · 55ab440b
- 2026-12-20 01:34 · D3 · review · lancé (Opus) · 55ab440b
- 2026-12-20 01:50 · D3 · review · passe 1 : 1 Important corrigé (Échap RAG sans garde dialog), 2 low corrigés, 3 rejetés (tiroir = surface d'édition, garde son texte) ; CI verte ; E2E 172/172 ; PR #228 · 675ba8d9
- 2026-12-20 01:50 · D3 · review · passe 2 lancée (Sonnet) · 675ba8d9
- 2026-12-20 01:50 · R2 · dev · lancé : rag_lab_views en échec sur main b11af3a4 (clic 30 s, après rag rag_rerank) · b11af3a4
- 2026-12-20 01:50 · C1 · attente humaine · répartition des commandes de l'en-tête de la Vue humain (menu « ⋯ ») proposée à Anaël · b11af3a4
- 2026-12-20 01:51 · D3 · review · passe 2 : 0 constat · 93457737
- 2026-12-20 01:53 · R2 · dev · fini : test dépendant de l'ordre (« Revenir à la chaîne livrée » caché hors Composer), une ligne ; aucun commit fautif ; 92/92 ; PR #229 · eae8ef67
- 2026-12-20 01:53 · R2 · décision · orchestrateur : correctif d'une ligne de test, relu par l'orchestrateur (diff vérifié), sans second avis ni revue · eae8ef67
- 2026-12-20 01:59 · D3 · CI · verte (8/8) · 93457737
- 2026-12-20 01:59 · D3 · fusion · PR #228 MERGED · 6b0e790f
- 2026-12-20 01:59 · run · décision · lot D terminé (D1 à D4) ; toute la suite dépend de C1 (attente d'Anaël) ; maquettes C1 et C3 préparées pendant l'attente (docs/audit-externe/maquettes/, copie de travail d'Anaël) · 6b0e790f
- 2026-12-20 02:06 · R2 · fusion · PR #229 MERGED (CI verte 8/8) · b716c6a0
- 2026-12-20 02:09 · C1 · attente humaine · maquettes prêtes (docs/audit-externe/maquettes/c1-entete-vue-humain-2026-12-20.html, c3-projection-2026-12-20.html, copie de travail d'Anaël) ; C1 seul rend 53 px de conversation à 1280 × 720 (cible 138) : 3 questions C1 et 3 questions C3 posées à Anaël · b716c6a0
- 2026-12-20 06:50 · C1 · décision · Anaël : « Rejouer le dernier prompt » dans le menu « ⋯ » (variante A, consignes des 3 scénarios réécrites « ⋯ › Rejouer ») ; bande du schéma `clamp(160px, 24vh, 250px)` hors projection et espacement 8 px dans C1 ; menu « ⋯ » par-dessus la page, nom « Autres actions » (fr, en, de) · b716c6a0
- 2026-12-20 06:50 · C3 · décision · Anaël : un clic sur un volet du bandeau remplace le second volet en scène ; module hooks = Vue humain + Orchestration ; colonne des briques (260 px) gardée en projection · b716c6a0
- 2026-12-20 06:50 · B5b · décision · Anaël valide « Activité », « formateur » et les noms en/de du lexique ; DESIGN.md (bouton désactivé en `ink-soft`) corrigé dans la copie de travail d'Anaël · b716c6a0
- 2026-12-20 06:51 · C1 · dev · lancé (Sonnet, worktree hl2-c1, branche feat/c1-entete-vue-humain) · b716c6a0
- 2026-12-20 07:11 · A1 · décision · Anaël valide les 32 lignes « À faire » (todo_text) · b716c6a0
- 2026-12-20 07:20 · C1 · dev · fini : en-tête 334 → 85 px, conversation 0 → 169 px à 1280 × 720 (fr et de) ; E2E 423/424 (échec ui_language préexistant, C2) · a57391c9
- 2026-12-20 07:23 · C1 · second-avis · 2 medium (espacement aussi en projection ; refus de compaction jamais affiché, préexistant) et 3 low (docs sans « ⋯ », rôle ARIA du menu, E2E de hauteur trop large) · a57391c9
- 2026-12-20 07:32 · C1 · review · passe 1 : 5 constats réels corrigés (2 medium, 3 low), PR #230 ouverte ; passe 2 lancée · 8017cf09
- 2026-12-20 07:36 · C1 · review · passe 2 : 0 constat · f5888c4e
- 2026-12-20 07:50 · C1 · CI · rouge : test_content_language attendait le rejeu sans « ⋯ › » en en/de ; test réaligné par l'orchestrateur · be74e07d
- 2026-12-20 07:59 · C1 · CI · verte 8/8 · be74e07d
- 2026-12-20 07:59 · C1 · fusion · PR #230 MERGED · 59a35c9b
- 2026-12-20 07:59 · C2 · dev · lancé (Sonnet, worktree hl2-c2) · 59a35c9b
- 2026-12-20 08:05 · G1 · dev · lancé en avance (aucun fichier commun avec C2 ; seul mcp.js recoupe C3, zones disjointes) · 59a35c9b
- 2026-12-20 08:05 · F6 · dev · lancé en avance (rag.js et RAG Python, hors fichiers du lot C) · 59a35c9b
- 2026-12-20 08:06 · G3 · décision · relevé des prix fait d'avance (releve-prix-g3-2026-12-20.md) ; G3 attend une place libre et l'accord d'Anaël sur EcoLogits 0.12 · 59a35c9b
- 2026-12-20 08:08 · run · décision · Anaël : « tant que tu peux paralléliser à faible risque, fais le » ; plafond porté à 5 stories en développement, E2E toujours un à la fois · 59a35c9b
- 2026-12-20 08:08 · G3 · décision · Anaël : « OK pour faire une montée de version d'Ecologits » (0.12) · 59a35c9b
- 2026-12-20 08:08 · G3 · dev · lancé (harness-lab.toml, EcoLogits, alerte d'ancienneté) · 59a35c9b
- 2026-12-20 08:08 · G5 · dev · lancé en avance (engine.py et atelier LLM, hors llm.html) · 59a35c9b
- 2026-12-20 08:09 · run · décision · Anaël : « OK pour passer à 5 stories en parallèle sur ce PC en plafond tout en mesurant et en testant des optimisations » ; mesure RAM, processeur et file E2E toutes les 2 min (scratchpad mesure-charge.csv) · 59a35c9b
- 2026-12-20 08:16 · G5 · dev · fini : atelier LLM, réponse libre puis contrainte par grammaire, cloud grisé avec raison ; E2E llm_structured 30/30 · ff898563
- 2026-12-20 08:16 · G5 · second-avis · lancé · ff898563
- 2026-12-20 08:19 · G5 · second-avis · 1 medium (grammaire qui laisse passer du JSON invalide : 04, tabulation), 5 low · ff898563
- 2026-12-20 08:19 · G5 · review · lancé · ff898563
- 2026-12-20 08:23 · C2 · dev · première partie finie (barre sur une ligne à 1280 et 1440, deux lignes au plus à 1152 et 1024 ; ui_language corrigé ; E2E barre_du_bas 40/40) ; relancé pour les flèches ‹ › de A2 et .arch-zone-label en de, oubliés du brief · bd9380ba
- 2026-12-20 08:23 · G3 · dev · fini : Haiku 5.5 et palier > 100 000 tokens, Mistral sans promesse UE, EcoLogits 0.12 (llm_impacts déprécié, non migré), alerte d'ancienneté (4 prix de plus de 60 jours aujourd'hui) · e6be9057
- 2026-12-20 08:23 · G3 · second-avis · lancé · e6be9057
- 2026-12-20 08:23 · G1 · dev · fini : version lue dans la connexion (2025-11-25 sur le glossaire), encadré daté 6 + 3 lignes fr/en/de ; E2E mcp_lab 54/54 · f4f2031d
- 2026-12-20 08:23 · G1 · second-avis · lancé · f4f2031d
- 2026-12-20 08:24 · G5 · review · passe 1 : 1 medium corrigé (grammaire), 3 low corrigés, 2 rejetés ; PR #231 ouverte ; passe 2 lancée (Sonnet) · ec6a08f7
- 2026-12-20 08:24 · G1 · second-avis · 1 medium (version encore affichée après fermeture de la connexion), 2 low ; faits de l'encadré conformes au SPEC · f4f2031d
- 2026-12-20 08:24 · G1 · review · lancé · f4f2031d
- 2026-12-20 08:25 · G3 · second-avis · 2 medium (économie de compression sans palier ; préréglage Haiku 5.5 aux réglages de 4.5) et 3 low ; l'orchestrateur confirme dans la doc officielle que budget_tokens et temperature cassent un appel réel sur Haiku 5.5 (high) · e6be9057
- 2026-12-20 08:25 · G3 · review · lancé (Opus) · e6be9057
- 2026-12-20 08:29 · G1 · review · passe 1 : 1 medium corrigé (version affichée après fermeture), 2 low corrigés ; PR ouverte ; passe 2 lancée (Sonnet) · d1b45832
- 2026-12-20 08:32 · G1 · review · passe 2 : 0 constat · d1b45832
- 2026-12-20 08:35 · G5 · review · passe 2 : 0 constat · ec6a08f7
- 2026-12-20 08:35 · G5 · CI · verte 8/8 · ec6a08f7
- 2026-12-20 08:35 · G5 · fusion · PR #231 MERGED · 44cdd86a
- 2026-12-20 08:36 · F1 · dev · lancé en avance (place libérée par G5 ; textes de rag_lab.yaml, h1 et title de rag.html seulement) · 44cdd86a
- 2026-12-20 08:36 · C2 · dev · fini : flèches ‹ › recréées près du sélecteur (grisées avec raison D1), libellé de zone de entier à 1440 ; E2E barre_du_bas 44/44 ; échecs linked_view en projection étroite laissés à C3 · 84e31f25
- 2026-12-20 08:36 · C2 · second-avis · lancé · 84e31f25
- 2026-12-20 08:38 · G4 · décision · faits sourcés relevés d'avance (g4-faits-sources-2026-12-20.md : ~34 sourcés, 9 à confirmer, non écrits tels quels) ; G4 attend une place libre · 44cdd86a
- 2026-12-20 08:38 · C2 · second-avis · 0 medium ; 6 low dont 12 captures E2E commitées (relevé Important par l'orchestrateur) · 84e31f25
- 2026-12-20 08:38 · C2 · review · lancé (Opus) · 84e31f25
- 2026-12-20 08:40 · F6 · dev · fini : 3 fuites de chemins masquées côté serveur, « Chargement… » sur 9 vues, intro GraphRAG ; E2E 163 + 141 sans échec · 4a985216
- 2026-12-20 08:40 · F6 · second-avis · lancé · 4a985216
- 2026-12-20 08:40 · F1 · dev · fini : titre « Atelier RAG : chercher puis répondre », intro de 7 à 3 phrases fr/en/de ; E2E 163/163 · 3753adbb
- 2026-12-20 08:40 · F1 · second-avis · lancé · 3753adbb
- 2026-12-20 08:41 · G3 · review · passe 1 : 1 high corrigé (préréglage Haiku 5.5 aligné sur la doc), 1 medium corrigé (économie de compression), migration text_impacts d'EcoLogits reportée ; rebasé sur 44cdd86a, PR ouverte ; passe 2 lancée · bed0e759
- 2026-12-20 08:42 · G1 · CI · verte 8/8 · d1b45832
- 2026-12-20 08:42 · G1 · fusion · PR #232 MERGED · 94b9ad54
- 2026-12-20 08:42 · F6 · second-avis · 4 medium (chemins dans les messages d'indisponibilité, route mémoire et erreur de chargement ; aria-busy qui empêche l'annonce), 2 low · 4a985216
- 2026-12-20 08:42 · F6 · review · lancé · 4a985216
- 2026-12-20 08:42 · G4 · dev · lancé (place libérée par G1 ; faits sourcés seulement, pas de « à confirmer ») · 94b9ad54
- 2026-12-20 08:43 · F1 · second-avis · 1 medium (vocabulaire contraire au glossaire : base de recherche, morceaux, empreinte numérique ; de non standard), 5 low · 3753adbb
- 2026-12-20 08:43 · F1 · review · lancé (Sonnet) · 3753adbb
- 2026-12-20 08:47 · F1 · review · passe 1 : 1 medium corrigé (vocabulaire du glossaire), 3 low corrigés, 1 rejeté ; PR ouverte ; passe 2 lancée (Sonnet) · 644f9f3e
- 2026-12-20 08:48 · C2 · review · passe 1 : 2 Important corrigés (captures retirées ; raison de ‹ qui masquait « Carte du harnais »), texte 13 px en projection reporté à C3 ; PR ouverte ; passe 2 lancée · 076e7cb0
- 2026-12-20 08:49 · G4 · dev · fini : 7 fiches (27 faits sourcés), groupe « État de l'art » de l'onglet Fiches, faits à confirmer écartés ; E2E 97/97 · 9dd91f25
- 2026-12-20 08:49 · G4 · second-avis · lancé · 9dd91f25
- 2026-12-20 08:50 · F1 · review · passe 2 : 0 constat · 644f9f3e
- 2026-12-20 08:52 · G4 · second-avis · 2 medium (« déconseille » au lieu de « interdit » en fr ; fiche A2A/MCP muette sur la poignée rejouée par l'atelier), 3 low · 9dd91f25
- 2026-12-20 08:52 · G4 · review · lancé (Sonnet) · 9dd91f25
- 2026-12-20 08:53 · G3 · review · passe 2 : 0 Important, 2 low laissés (approximation du palier pour l'économie de compression) · bed0e759
- 2026-12-20 08:53 · G3 · CI · verte 8/8 · bed0e759
- 2026-12-20 08:53 · G3 · fusion · PR #233 MERGED · b0950e78
- 2026-12-20 08:53 · G8 · dev · lancé (Opus ; option A d'Anaël, place libérée par G3) · b0950e78
- 2026-12-20 08:55 · G4 · review · passe 1 : 2 medium corrigés (interdit explicitement ; renvoi à l'encadré MCP sans figer la révision), 2 low corrigés, 1 rejeté ; PR ouverte ; passe 2 lancée (Sonnet) · d2355d7b
- 2026-12-20 08:56 · F1 · CI · rouge : test_ui_texts (title de repli du lien RAG dans les six pages) ; aligné par l'orchestrateur, une ligne par page · 86da1161
- 2026-12-20 08:57 · G4 · review · passe 2 : 0 constat · d2355d7b
- 2026-12-20 09:03 · C2 · review · passe 2 : 0 Important, 2 low (décalage de 22 px aux bouts du programme ; marge de la raison en de) · a0627a7c
- 2026-12-20 09:03 · C2 · CI · verte 8/8 · a0627a7c
- 2026-12-20 09:03 · C2 · fusion · PR #235 MERGED · a314960b
- 2026-12-20 09:03 · C3 · dev · lancé (Opus, effort L ; décisions d'Anaël du 2026-12-20 : clic remplace le second volet, hooks = Vue humain + Orchestration, briques 260 px gardées) · a314960b
- 2026-12-20 09:04 · G4 · CI · rouge : test_content_no_dev_notes prenait « tools/ » des URL sources pour une note ; garde-fou ajusté par l'orchestrateur · b2ce63b8
- 2026-12-20 09:09 · F1 · CI · verte 8/8 · 86da1161
- 2026-12-20 09:09 · F1 · fusion · PR #234 MERGED · 0036eda1
- 2026-12-20 09:10 · G8 · dev · fini (Client mode auto/legacy de mcp 2.2.0, repli détecté par la version négociée ; 388 tests, E2E mcp_lab + mcp_lab_page 72/72) · 95e69394
- 2026-12-20 09:10 · G8 · second-avis · lancé (Haiku) · 95e69394
- 2026-12-20 09:13 · G8 · second-avis · 0 medium/high, 4 low · 95e69394
- 2026-12-20 09:13 · G8 · review · lancé (Opus) · 95e69394
- 2026-12-20 09:15 · G4 · CI · verte 8/8 · b2ce63b8
- 2026-12-20 09:15 · G4 · fusion · PR #236 MERGED · a6a5853e
- 2026-12-20 09:26 · F6 · review · passe 1 : 4 medium corrigés (chemins relatifs au dossier de données partout, erreur 500 sans chemin, causes de chargement nettoyées, aria-busy retiré), 2 low corrigés ; E2E 188/188 · 3d95e308
- 2026-12-20 09:26 · F6 · review · passe 2 lancée (Sonnet, rebase sur a6a5853e, garde-fous de CI ajoutés aux tests) · 3d95e308
- 2026-12-20 09:31 · run · décision · Anaël : mesure de vélocité (velocite_run.py) et garde-fous de CI lancés avant chaque PR ; bonnes pratiques mesurées en mémoire globale en fin de run · -
- 2026-12-20 09:32 · C3 · dev · fini (initProjection commun dans site-nav.js, stage.js, stage_pane par module ; conversation 259 px à 1280 × 720 en scène ; 328 tests, 13 E2E verts) · fc522ec0
- 2026-12-20 09:32 · C3 · second-avis · lancé (Haiku) · fc522ec0
- 2026-12-20 09:36 · C3 · second-avis · 1 medium (volet masqué mis en scène quand même), 3 low · fc522ec0
- 2026-12-20 09:36 · C3 · décision · orchestrateur : choix des volets remis à zéro seulement entre deux modules non nuls ; « 4 volets » non remis (état d'affichage) · fc522ec0
- 2026-12-20 09:36 · C3 · review · lancé (Opus) · fc522ec0
- 2026-12-20 09:38 · G8 · review · passe 1 : 1 Important low corrigé (texte « Pourquoi pas de poignée de main ? » après repli), 2 low du second avis corrigés, 1 reporté ; pas de passe 2 (aucun medium/high) ; E2E 72/72 · f1df98ff
- 2026-12-20 09:38 · G8 · CI · verte 8/8 · f1df98ff
- 2026-12-20 09:38 · G8 · fusion · PR #237 MERGED · 6b9aa9b8
- 2026-12-20 09:39 · F5 · dev · lancé (Sonnet ; G8 fusionnée ; hors zone initProjection de mcp.js, C3 en revue) · 6b9aa9b8
- 2026-12-20 09:39 · F6 · review · passe 2 : 0 constat Important, 2 low ; PR #238 ouverte · d85eea89
- 2026-12-20 09:39 · F6 · E2E · rag rag_rerank rag_lab 162/163 : échec « barres entières à 1600×1000 » (#model-picker-d1-why coupé, #reset-button hors barre), barre non touchée par F6 ; à rejouer sur main après C3 · d85eea89
- 2026-12-20 09:51 · F6 · CI · rouge (Ubuntu) : error_text gardait les dossiers d'un chemin Windows ; PureWindowsPath, corrigé par l'orchestrateur · 922a05b3
- 2026-12-20 09:57 · F5 · dev · fini (schéma et tableau sans coupure ni chevauchement, E2E mcp_sans_coupure 36/36, mcp_lab + mcp_lab_page + mcp_lazy 80/80) · 45dc006e
- 2026-12-20 09:57 · F5 · second-avis · lancé (Haiku) · 45dc006e
- 2026-12-20 09:59 · F6 · CI · rouge : ligne trop longue dans mon correctif (ruff E501, contrôle rapide non relu) ; corrigé · 3cb9bb7f
- 2026-12-20 10:01 · F5 · second-avis · 2 medium (E2E qui peut mesurer à vide ; zone réseau non mesurée), 6 low · 45dc006e
- 2026-12-20 10:01 · F5 · décision · orchestrateur : « Lazy loading » de la page principale aligné sur « Chargement à la demande (lazy loading) » (texte seulement) · 45dc006e
- 2026-12-20 10:01 · F5 · review · lancé (Sonnet) · 45dc006e
- 2026-12-20 10:08 · C3 · review · passe 1 : 1 medium corrigé (volet masqué mis en scène = démasqué et enregistré), 1 low corrigé (choix rattaché au module suivant), 2 nits corrigés, 1 rejeté ; défaut antérieur laissé (jauge tronquée en de après « Unterhaltung leeren ») ; PR #239, CI verte · 51bb3280
- 2026-12-20 10:08 · C3 · review · passe 2 lancée (Sonnet) · 51bb3280
- 2026-12-20 10:11 · F5 · review · passe 1 : 1 medium corrigé (E2E qui mord : 93 boîtes, 8 FAIL sur l'ancien CSS), 1 medium laissé en limite (zone réseau du schéma non mesurable sans réseau), 4 low corrigés, 2 rejetés ; PR #241 · a59d82c2
- 2026-12-20 10:11 · F5 · review · passe 2 lancée (Sonnet) · a59d82c2
- 2026-12-20 10:12 · F6 · CI · verte 8/8 · 3cb9bb7f
- 2026-12-20 10:12 · F6 · fusion · PR #238 MERGED · d97d6341
- 2026-12-20 10:15 · C3 · review · passe 2 : 0 constat · 063c095a
- 2026-12-20 10:20 · F5 · review · passe 2 : 0 Important, 1 nit corrigé (textes de brique citant l'ancien libellé) · 6a013df7
- 2026-12-20 10:26 · C3 · CI · verte 8/8 · 063c095a
- 2026-12-20 10:26 · C3 · fusion · PR #239 MERGED · 96f2b31b
- 2026-12-20 10:26 · C5 · dev · lancé (Sonnet) · 96f2b31b
- 2026-12-20 10:34 · F5 · E2E · rebasée sur C3 (96f2b31b) : mcp_sans_coupure 44/44, mcp_lab_page 0 échec · 5bb3fb51
- 2026-12-20 10:36 · run · E2E · main 96f2b31b (après C3 et F6) : rag rag_rerank rag_lab 163/163 ; l'échec « barres entières à 1600×1000 » vu sur F6 ne se reproduit pas (C3 a revu la barre commune, ou charge du poste) · 96f2b31b
- 2026-12-20 10:45 · C5 · dev · fini (gabarit bouton et .tabs communs, security.css et diagnostic.css, llm.css en jetons ; E2E finitions_communes nouveau ; CA9 relâché de 16 à 14 cartes, à revoir ; llm_screen « violet » préexistant) · 8dac9dbb
- 2026-12-20 10:45 · C5 · second-avis · lancé (Haiku) · 8dac9dbb
- 2026-12-20 10:48 · C5 · second-avis · 2 medium (survol ajouté qui touche aussi les boutons inertes ; CA9 relâché à 14 sans mesure), 5 low · 8dac9dbb
- 2026-12-20 10:48 · C5 · décision · orchestrateur : CA9 reste à 16 cartes (à soumettre à Anaël seulement si impossible) ; bouton inerte sans survol ; attente « violet » de llm_screen alignée sur la charte 2.0.0 · 8dac9dbb
- 2026-12-20 10:48 · C5 · review · lancé (Opus) · 8dac9dbb
- 2026-12-20 10:57 · F5 · CI · verte 8/8 · 5bb3fb51
- 2026-12-20 10:57 · F5 · fusion · PR #241 MERGED · 0498d748
- 2026-12-20 11:26 · C5 · review · passe 1 : 2 medium corrigés (CA9 à 16 cartes, 53 à 55 px, aucun nom coupé ; survol exclu des boutons inertes), 3 nits corrigés, 3 rejetés ; CA1 de cloud_catalog rouge sur main depuis Scaleway (I15, autre session) ; PR #244, CI verte · 420a1c86
- 2026-12-20 11:26 · C5 · review · passe 2 lancée (Sonnet, + correctif CA1 cloud_catalog) · 420a1c86
- 2026-12-20 11:32 · C5 · review · passe 2 : 0 constat ; CA1 de cloud_catalog réaligné sur Scaleway (commit à part) ; E2E 64/64 · 48947dc1
- 2026-12-20 11:33 · E3 · dev · lancé, étape 1 seulement : trois consignes témoins à relire par Anaël (point de contrôle), sans code · -
- 2026-12-20 11:34 · E3 · attente humaine · trois consignes témoins (bare_llm 87 mots, rag 77, hooks 98) et structure brief/trainer_notes à relire par Anaël · -
- 2026-12-20 11:39 · E3 · décision · Anaël « OK pour les recommandations » : ton et longueur des témoins validés ; phrase « L'agent tient en quelques lignes » au formateur ; « À retenir » visible tout de suite ; structure brief {see_text, do_text, remember_text} + trainer_notes_text + do_steps_text facultatif · -
- 2026-12-20 11:39 · E3 · dev · lancé (Sonnet ; avant C6 : app.js limité à la bulle scenario-info, styles dans app.css) · 2894b9c7
- 2026-12-20 11:43 · C5 · CI · verte 8/8 · 48947dc1
- 2026-12-20 11:43 · C5 · fusion · PR #244 MERGED · d196d3ea
- 2026-12-20 11:43 · C6 · dev · lancé (Sonnet) · d196d3ea
- 2026-12-20 11:43 · F3 · dev · lancé (Sonnet) · d196d3ea
- 2026-12-20 11:43 · F4 · dev · lancé (Sonnet) · d196d3ea
- 2026-12-20 11:56 · F4 · dev · fini (20 réponses courtes repliées, titres Entrée/Transformation/Sortie, mode essentiel mémorisé, accord des candidats ; llm_screen 76/76) · e2dc9daa
- 2026-12-20 11:56 · F4 · second-avis · lancé (Haiku) · e2dc9daa
- 2026-12-20 11:59 · F4 · second-avis · 1 high (onglets Essentiel/Complet sans clavier), 2 medium (réglages masqués toujours appliqués ; tablist sans panneau), 4 low · e2dc9daa
- 2026-12-20 11:59 · F4 · décision · orchestrateur : boutons-bascule aria-pressed ; en Essentiel, réglages masqués à leur valeur par défaut, valeurs de Complet réappliquées au retour, dit à l'écran · e2dc9daa
- 2026-12-20 11:59 · F4 · review · lancé (Opus) · e2dc9daa
- 2026-12-20 12:04 · F3 · dev · fini (trois cartes-questions avec badge d'origine, contrôles au gabarit commun, 61 codes H retirés, fiches dense/hybrid/long_context en tête ; E2E 250/250) · 0369b335
- 2026-12-20 12:04 · F3 · second-avis · lancé (Haiku) · 0369b335
- 2026-12-20 12:08 · F3 · second-avis · 4 medium (focus perdu après clic ; radiogroups sans flèches ; badges trop tranchés ; nuance d'origine seulement en infobulle), 5 low · 0369b335
- 2026-12-20 12:08 · F3 · décision · orchestrateur : ligne visible sous chaque badge (calculé ici / exemple préparé), modèle radio standard ou boutons-bascule, focus conservé · 0369b335
- 2026-12-20 12:08 · F3 · review · lancé (Opus) · 0369b335
- 2026-12-20 12:12 · E3 · dev · fini (32 scénarios migrés fr/en/de, 69 à 120 mots en fr, description_text supprimé, bulle en trois blocs + Pour le formateur ; rag_rerank lancé seul, hors règle) · 56813980
- 2026-12-20 12:12 · E3 · second-avis · lancé (Haiku) · 56813980
- 2026-12-20 12:15 · C6 · dev · fini (sprite de 47 pictogrammes au trait, aria-hidden, libellés écrits ; test_pictograms 199 ; E2E en échec disciplines, harness_map, security_page, attribution à vérifier sur main) · 51f2c03d
- 2026-12-20 12:15 · C6 · second-avis · lancé (Haiku) · 51f2c03d
- 2026-12-20 12:16 · E3 · second-avis · 3 medium (gestes utiles à l'apprenant passés aux notes : compression, eval_case, rag_rerank), 4 low · 56813980
- 2026-12-20 12:16 · E3 · décision · orchestrateur : tout geste nécessaire à l'apprenant dans do_text (ou do_steps_text) ; notes du formateur gardées dans la bulle, fermées, en attendant H4 · 56813980
- 2026-12-20 12:16 · E3 · review · lancé (Sonnet) · 56813980
- 2026-12-20 12:17 · R3 · dev · lancé (Sonnet) : 3 échecs E2E présents sur main d196d3ea (disciplines légende de jauge vide à 1366/1280 ; harness_map style des boutons ; security_page 8 flux au lieu de 9 depuis Scaleway) · d196d3ea
- 2026-12-20 12:18 · C6 · second-avis · 2 medium (pictogramme ↩ absent du sprite ; style du sprite par classe, risque au rendu via use externe), 4 low ; les 3 échecs E2E viennent de main (R3) · 51f2c03d
- 2026-12-20 12:18 · C6 · review · lancé (Opus) · 51f2c03d
- 2026-12-20 12:25 · F3 · review · passe 1 : 3 medium corrigés (focus conservé, boutons-bascule aria-pressed, ligne d'origine visible sous chaque badge), 4 low corrigés, 1 reporté ; E2E 228/228 ; PR #246 · 3eaa7dd7
- 2026-12-20 12:25 · F3 · review · passe 2 lancée (Sonnet) · 3eaa7dd7
- 2026-12-20 12:26 · R3 · dev · fini : trois attentes E2E périmées réalignées (légende cédée par C2 de 1280 à 1440 px ; bouton Fermer en --color-button depuis la charte 2.1 ; 9 flux avec Scaleway) ; E2E 213/213 ; second avis lancé (Haiku) · 6f77bbb7
- 2026-12-20 12:29 · R3 · second-avis · 1 medium : légende de jauge masquée par C2 de 1280 à 1440 px contre EXPERIENCE.md:129 (entière de 1280 à 1600 px) ; disciplines remis à l'attente d'origine, décision demandée à Anaël · d30813ab
- 2026-12-20 12:29 · R3 · attente humaine · légende de la jauge : garder C2 et amender l'UX, ou rétablir la légende ; PR #248 sans ce point · -
- 2026-12-20 12:29 · F3 · review · passe 2 : aucun constat · 3eaa7dd7
- 2026-12-20 12:31 · E3 · review · passe 1 : 3 medium du second avis + 3 trouvés (secours « Rejouer » et « Vider » hors du texte visible) corrigés sur 7 scénarios fr/en/de ; gardes sur visible_text ; E2E 161/161 ; PR #249 · d9bca650
- 2026-12-20 12:31 · E3 · review · passe 2 lancée (Sonnet) · d9bca650
- 2026-12-20 12:34 · E3 · review · passe 2 : aucun constat, 619 tests en un bloc · d9bca650
- 2026-12-20 12:36 · F4 · review · passe 1 : high + 2 medium corrigés (boutons-bascule aria-pressed sur le gabarit C5 ; Essentiel met top-k/top-p/min-p à leur valeur neutre, les valeurs par défaut écartant des candidats ; débordement de la Sortie à 1366 × 768 ramené à 768 px) ; CI verte ; E2E cloud A à 791 px, déjà en échec sur main (783) ; PR #245 · aaedf57e
- 2026-12-20 12:36 · F4 · décision · orchestrateur : valeurs neutres plutôt que valeurs par défaut en Essentiel · aaedf57e
- 2026-12-20 12:36 · F4 · review · passe 2 lancée (Sonnet) · aaedf57e
- 2026-12-20 12:38 · F3 · CI · rouge (groupe 4 : 2 tests attendaient encore les codes H6/H7 et refusaient tout « # » dans rag.css) ; gardes réalignées par l'orchestrateur · 7762400c
- 2026-12-20 12:41 · C6 · review · passe 1 : 2 medium corrigés (symbole i-return ; attributs de tracé sur chaque symbole), garde-fou de test rendu mordant + contrôle E2E des <use>, 2 nits corrigés, 2 low rejetés ; CI verte ; E2E 298/298 ; PR #247 · f68daf92
- 2026-12-20 12:41 · C6 · review · passe 2 lancée (Sonnet) · f68daf92
- 2026-12-20 12:42 · F4 · review · passe 2 : aucun constat · aaedf57e
- 2026-12-20 12:42 · F4 · fusion · PR #245 MERGED · 4736aaf9
- 2026-12-20 12:42 · F4 · report · E2E llm_loop « cloud A, exemple » à 1366 × 768 : 791 px (783 sur main avant F4) ; note Essentiel en de non mesurée à 768 px · 4736aaf9
- 2026-12-20 12:43 · E3 · fusion · PR #249 MERGED · 1f5a8533
- 2026-12-20 12:43 · E2 · dev · lancé (Sonnet) · 1f5a8533
- 2026-12-20 12:43 · F7 · dev · lancé (Sonnet) · 1f5a8533
- 2026-12-20 12:45 · C6 · review · passe 2 : aucun constat · d58ffb43
- 2026-12-20 12:45 · C6 · décision · rebase sur F4 et E3 fusionnées, émojis de F4 remplacés avant fusion (dev Sonnet) · d58ffb43
- 2026-12-20 12:51 · F7 · dev · fini (parcours de 5 étapes, 30 min, dans /llm#parcours, mode Essentiel forcé ; lien depuis la carte d'accueil ; total 465 min inchangé ; E2E accueil_harnais 43/43) · f2287614
- 2026-12-20 12:51 · F7 · second-avis · lancé (Haiku) · f2287614
- 2026-12-20 12:52 · F3 · fusion · PR #246 MERGED (CI verte après réalignement des gardes) · 07cd4f67
- 2026-12-20 12:54 · F7 · second-avis · 1 medium (le lien #parcours écrase durablement le choix Complet enregistré), 3 low · f2287614
- 2026-12-20 12:54 · F7 · décision · orchestrateur : étapes du préliminaire assumées plus courtes que les consignes E3 (30 à 80 mots), borne testée · f2287614
- 2026-12-20 12:54 · F7 · review · lancé (Sonnet) · f2287614
- 2026-12-20 13:02 · E2 · dev · fini (10 modules, 480 min contre 465 ; « La boucle de l'agent » en M2 ; raisonnement facultatif ; Conclusion = carte du harnais ; annexe cache_bilan hors durées ; E2E : échecs harness_map et native_tools déjà sur main) · 33b3aa32
- 2026-12-20 13:02 · E2 · second-avis · lancé (Haiku) · 33b3aa32
- 2026-12-20 13:04 · C6 · dev · rebase sur 07cd4f67 sans conflit ; émojis de F3 et F4 remplacés, listes d'attente vides ; icônes de tuiles de rag/lab.py gardées (décoratives) ; E2E verts hors échecs connus · f6b901ff
- 2026-12-20 13:05 · E2 · second-avis · 4 low (annexe hors contrôle de fenêtre, en-tête périmé, vue projection de l'annexe, mémoire à la reprise d'agent_loop) ; faisabilité d'agent_loop non vérifiée · 33b3aa32
- 2026-12-20 13:05 · E2 · review · lancé (Opus) · 33b3aa32
- 2026-12-20 13:07 · F7 · review · passe 1 : 1 medium (vue forcée non persistée) + 3 low corrigés ; E2E verts hors échec connu ; PR #250 · d2c32f8c
- 2026-12-20 13:07 · F7 · review · passe 2 lancée (Sonnet) · d2c32f8c
- 2026-12-20 13:07 · R3 · dev · relancé (Sonnet) : échec E2E native_tools (--color-produced-soft) présent sur main · -
- 2026-12-20 13:09 · F7 · review · passe 2 : aucun constat · d2c32f8c
- 2026-12-20 13:09 · R3 · dev · native_tools : attente périmée depuis la charte 2.1 (2d566e20, fond du produit égal à celui des sections) ; clause retirée, jeton gardé ; E2E 129/129 · 85ef9490
- 2026-12-20 13:09 · E6 · dev · lancé (Sonnet), avant la fusion de F7 (fichiers distincts sauf ui.yaml main) · 07cd4f67
- 2026-12-20 13:14 · C6 · fusion · PR #247 MERGED · 1bfb5cde
- 2026-12-20 13:14 · lot C · fini (C1 à C6) ; version 2.6.0 préparée · 1bfb5cde
- 2026-12-20 13:14 · E2 · review · passe 1 : 1 medium corrigé (faux moteur et E2E agent_loop pour deux outils enchaînés), 2 low corrigés, 2 rejetés ; faisabilité sur qwen3-4b non vérifiée (recette) ; PR #251 · 0f4eea4b
- 2026-12-20 13:14 · version · 2.6.0 lancée (Sonnet) · 1bfb5cde
- 2026-12-20 13:18 · E2 · review · passe 2 : aucun constat Important (1 nit reporté) · 04231421
- 2026-12-20 13:22 · E6 · dev · fini (vue « Lecture simple » par défaut au module 1 sans élément ajouté, texte exact à un clic, « Hors brique » écrit sous le total ; projection non vérifiée) · b871297c
- 2026-12-20 13:22 · E6 · second-avis · lancé (Haiku) · b871297c
- 2026-12-20 13:26 · E6 · second-avis · 1 medium (sortie du modèle dans le tour gardée en vue simple, raisonnement masqué), 5 low · b871297c
- 2026-12-20 13:26 · E6 · review · lancé (Opus) · b871297c
- 2026-12-20 13:30 · R3 · fusion · PR #248 MERGED (sans la légende de jauge, en attente d'Anaël) · 2a506c1a
- 2026-12-20 13:30 · version · PR #252 MERGED, tag v2.6.0 et release publiés · 90b992b6
- 2026-12-20 13:30 · F7 · fusion · PR #250 MERGED · acfaf450
- 2026-12-20 13:30 · E2 · CI · rouge (test_global_memory attendait la mémoire globale en fin de module 1) ; test réaligné par l'orchestrateur, rebase sur acfaf450 · 93916f93
- 2026-12-20 13:31 · G7 · dev · lancé (Sonnet), avant E4 (dépendance de texte seulement) · acfaf450
- 2026-12-20 13:39 · E2 · fusion · PR #251 MERGED · f55b5195
- 2026-12-20 13:39 · E1 · dev · lancé (Opus), étape 1 seulement : déroulé du module à valider par Anaël (point de contrôle), sans code · f55b5195
- 2026-12-20 13:40 · G7 · dev · fini (commutateur de la brique Skills, skill chargé dans l'historique, préfixe système stable testé ; sources prompt caching du 2026-12-20) · da22c95b
- 2026-12-20 13:40 · G7 · second-avis · lancé (Haiku) · da22c95b
- 2026-12-20 13:42 · E1 · dev · étape 1 finie : déroulé (module 6 Sécurité, 45 min, 3 scénarios, règle du trio létal, page Sécurité à remplir), sources du trio non relues (pas d'accès web) · 362f69bf
- 2026-12-20 13:42 · E1 · décision · orchestrateur : la carte « trio létal » est faite par E1, G2 la reprend · 362f69bf
- 2026-12-20 13:42 · E1 · attente humaine · 4 questions de produit (place, raccourcis du programme, ton, refus et trio complet) · 362f69bf
- 2026-12-20 13:43 · R3 · décision · Anaël : garder le choix de C2 (légende de la jauge masquée de 1280 à 1440 px) ; test et UX alignés par R4 · -
- 2026-12-20 13:43 · E1 · sources · Willison 2025-06-16 et Beurer-Kellner et al. 2025-06-10 relus : l'auteur recommande d'éviter la combinaison des trois ; six patrons de conception nommés · -
- 2026-12-20 13:43 · R4 · dev · lancé (Sonnet) · -
- 2026-12-20 13:43 · G7 · second-avis · 1 high (skill perdu après compaction en mode historique), 2 medium (décochage sans effet ; causalité non sourcée), 4 low · da22c95b
- 2026-12-20 13:43 · G7 · review · lancé (Opus) · da22c95b
- 2026-12-20 13:46 · R4 · dev · fini : légende cédée attendue à 1366 et 1280, title des segments contrôlé, EXPERIENCE et DESIGN alignés ; E2E 135/135 ; PR #254 · b0b71795
- 2026-12-20 13:46 · R4 · second-avis · lancé (Haiku) · b0b71795
- 2026-12-20 13:47 · R4 · second-avis · 4 low (projection non testée, bornes 1440/1441 non testées, formulation d'EXPERIENCE:141, ligne périmée du CHANGELOG 2.6.0) ; pas de revue supplémentaire (test et doc seulement) · b0b71795
- 2026-12-20 13:54 · R4 · fusion · PR #254 MERGED b1d1d1c7
- 2026-12-20 13:54 · E6 · review · passe 1 : 1 medium corrigé (sortie du modèle dans le tour → vue groupée par défaut), 5 low corrigés ; CI verte ; E2E 282/282 ; PR #253 · 47f803c9
- 2026-12-20 13:54 · E6 · review · passe 2 lancée (Sonnet), avec rebase sur E2 et R4 · 47f803c9
- 2026-12-20 13:59 · E6 · review · passe 2 : aucun constat ; rebasée sur b1d1d1c7 · d9a4bc47
- 2026-12-20 13:59 · R5 · dev · lancé (Sonnet) : local_server échoue sur main (cause du cache « gabarit » au lieu de « message système modifié ») · b1d1d1c7
- 2026-12-20 14:04 · R5 · dev · fini : défaut réel (_diverging_cause ignorait le texte système placé après l'en-tête des outils dans le gabarit local) ; test unitaire ; E2E 86/86 · 258b57ce
- 2026-12-20 14:04 · R5 · second-avis · lancé (Haiku) · 258b57ce
- 2026-12-20 14:05 · E6 · fusion · PR #253 MERGED 4589a8bb
- 2026-12-20 14:08 · R5 · second-avis · 3 low ; le cas « prompt système éteint sans outils » donne encore « gabarit » (pré-existant, geste du module 1) · 258b57ce
- 2026-12-20 14:08 · R5 · review · lancé (Sonnet) · 258b57ce
- 2026-12-20 14:10 · G7 · review · passe 1 : high et 2 medium corrigés (skill revenu au système quand son corps quitte l'historique ; décochage effectif ; phrase reformulée), 4 low corrigés ; CI verte ; E2E 63/63 ; PR #255 · c5802a0a
- 2026-12-20 14:10 · G7 · review · passe 2 lancée (Sonnet) · c5802a0a
- 2026-12-20 14:12 · R5 · review · passe 1 : medium corrigé (cause lue aussi sur le rendu précédent : prompt système éteint sans outils → système) ; 2 tests ; E2E 123/123 ; PR #256 · fe3c09c0
- 2026-12-20 14:12 · R5 · review · passe 2 lancée (Sonnet) · fe3c09c0
- 2026-12-20 14:13 · R5 · review · passe 2 : aucun constat · fe3c09c0
- 2026-12-20 14:13 · run · mesure · charge du poste 08:09-14:11 (180 relevés) : RAM libre médiane 7,0 Go, min 3,3 ; CPU médian 36 %, p90 93 %, max 100 % ; jusqu'à 4 E2E simultanés malgré la consigne « un seul » (attente des agents insuffisante), E2E actifs 43 % du temps · -
- 2026-12-20 14:16 · G7 · review · passe 2 : aucun constat Important ; rebasée · 870a7423
- 2026-12-20 14:16 · H1 · dev · lancé (Opus), étape 1 seulement : déroulé du parcours guidé au module 1, à valider par Anaël (point de contrôle) · 4589a8bb
- 2026-12-20 14:19 · H1 · attente humaine · étape 1 faite (spec-h1-parcours-guide.md) ; 5 questions de produit posées à Anaël · 2a63d06f
- 2026-12-20 14:21 · R5 · fusion · PR #256 MERGED 32b8a2a6
- 2026-12-20 14:24 · G7 · CI · verte sur 870a7423 ; rebasée sur R5 (32b8a2a6, même fichier app_session.py), 94 tests cache/skills/compaction OK, CI relancée · 7b141bc3
- 2026-12-20 14:37 · G7 · fusion · PR #255 MERGED 54b6d681
- 2026-12-20 16:28 · E1 · décision · Anaël valide 1 A ; 2 B ; 3 A ; 4 A et A · -
- 2026-12-20 16:28 · H1 · décision · Anaël valide toutes les recommandations (5 a à 9 a) · -
- 2026-12-20 16:28 · E1 · dev · étape 2 lancée (Opus) · 14e464b2
- 2026-12-20 16:28 · H1 · dev · étape 2 lancée (Opus), en parallèle d'E1 · 9e06a630
- 2026-12-20 17:07 · H1 · dev · fini : 5 commits, 61 tests, E2E parcours_guide 63/63 + module 1 126/126 ; ligne compacte au lieu d'une liste dépliée (place de la conversation à 1280×720) · a7b58542
- 2026-12-20 17:07 · H1 · second-avis · lancé (Haiku) · a7b58542
- 2026-12-20 17:09 · E1 · dev · fini : 7 commits, 23 tests ; E2E programme+security_page 72/72, security_module 38/38 (guardrails_on sauté, extra absent), rag+rag_lab_attack 71/71 ; programme 11 modules, 480 min · bc0e33ae
- 2026-12-20 17:09 · E1 · second-avis · lancé (Haiku) · bc0e33ae
- 2026-12-20 17:11 · H1 · second-avis · 2 medium (case décochée non resynchronisée ; « Effacer la conversation » ne remet pas le parcours au début), 3 low · a7b58542
- 2026-12-20 17:11 · H1 · décision · orchestrateur : effacer la conversation remet le parcours du scénario au début ; cocher une étape coche les précédentes (gardé) · -
- 2026-12-20 17:11 · H1 · review · lancé (Opus) · a7b58542
- 2026-12-20 17:12 · E1 · second-avis · 1 high (serveurs MCP réseau non retenus quand le document piégé est ouvert : requête réelle possible après « Autoriser »), 2 medium (textes « aucun envoi » ; formulation d'une source), 1 low · bc0e33ae
- 2026-12-20 17:12 · E1 · review · lancé (Opus) · bc0e33ae
- 2026-12-20 17:35 · H1 · review · passe 1 : 3 medium corrigés (cases resynchronisées ; effacer remet le parcours au début ; Annuler rend l'avancement), 2 low corrigés (garde en vol ; zones de clic 24 px) ; CI verte ; E2E parcours_guide 64/64 ; PR #257 · e99d2359
- 2026-12-20 17:35 · H1 · review · passe 2 lancée (Sonnet) · e99d2359
- 2026-12-20 17:37 · E1 · review · passe 1 : high MCP corrigé (retenue dans l'exécuteur d'outils, agent et sous-agent, test qui mord) ; 2 medium textes et source corrigés ; high hauteur à 1280×720 corrigé en partie (bande repliée, conversation 107 px < 138) ; PR #258 · 3334bf83
- 2026-12-20 17:37 · E1 · décision · orchestrateur : la ligne repliée du trio va dans la ligne « À faire » du scénario lethal_trio, pour tenir 138 px · -
- 2026-12-20 17:37 · E1 · review · passe 2 lancée (Opus) · 3334bf83
- 2026-12-20 17:38 · H1 · review · passe 2 : aucun constat Important · e2c2bbeb
- 2026-12-20 17:52 · H1 · fusion · PR #257 MERGED 28a392f6
- 2026-12-20 17:52 · E1 · décision · revue passe 2 prévenue : rebaser sur H1 (28a392f6) · -
- 2026-12-20 18:17 · H2 · dev · lancé (Sonnet), créneau libre signalé par le suivi · 28a392f6
- 2026-12-20 18:17 · H7 · dev · lancé (Opus), étape 1 seulement : périmètre indexé à valider par Anaël · 28a392f6
- 2026-12-20 18:23 · H7 · attente humaine · étape 1 faite (spec-h7-reponses-contenus.md) ; 5 questions de produit posées à Anaël · 71fb8ab5
- 2026-12-20 18:29 · H7 · décision · Anaël valide toutes les recommandations (1 a à 5 a) · -
- 2026-12-20 18:29 · H7 · dev · étape 2 lancée (Opus) · 0ae92dd4
- 2026-12-20 18:49 · H2 · dev · fini : parcours éclair (7 scénarios) et découverte (4), progression dans settings.json de la séance ; 15 tests ; E2E 76/76 · 3de3b687
- 2026-12-20 18:49 · H2 · second-avis · lancé (Haiku) · 3de3b687
- 2026-12-20 18:52 · H2 · second-avis · 2 high (progression écrite dans settings.json, partagé par toutes les séances ; doc qui dit le contraire), 2 medium, 2 low · 3de3b687
- 2026-12-20 18:52 · H2 · décision · orchestrateur : progression et parcours choisis gardés par le navigateur (localStorage) et en mémoire de séance, plus rien dans settings.json · -
- 2026-12-20 18:52 · H2 · review · lancé (Opus) · 3de3b687
- 2026-12-20 18:53 · E1 · review · passe 2 : 2 medium corrigés (ligne du trio dans « À faire », conversation 139,6 px à 1280×720 ; test réaligné sur l'annexe) ; rebasée sur H1 ; CI verte sur b93289cd · 0c9f9cae
- 2026-12-20 18:53 · E1 · review · passe 3 lancée (Sonnet), dernière ; E2E security_module à rejouer au calme (« aucun tour en 5 s » sous charge) · 0c9f9cae
- 2026-12-20 19:04 · E1 · review · passe 3 : aucun constat Important ; security_module passe avec 40 s d'attente, échoue à 5 s sous charge (charge, pas défaut) · 9288c6db
- 2026-12-20 19:04 · run · mesure · charge du poste : 55 processus python, dont des suites d'autres projets (banc-t23, slm-quality-bench, agent-cost-kit) hors de ce run · -
- 2026-12-20 19:04 · H7 · dev · fini : 4 commits, 37 tests ; E2E guide_question 40/40, parcours_guide+glossary 99/99 · 689ba0b9
- 2026-12-20 19:04 · H7 · second-avis · lancé (Haiku) · 689ba0b9
- 2026-12-20 19:04 · R6 · report · H1 : avant le premier tour, à 1280×720, la ligne du parcours (56 px) laisse 131 px de conversation (< 138, règle C1) ; correctif à lancer après E1 · 28a392f6
- 2026-12-20 19:08 · H7 · second-avis · 1 medium rejeté (marqueur « en français » traduit en en/de, voulu), 3 low (extrait non mot pour mot après un bloc de code ; double construction de l'index ; question dans l'URL) · 689ba0b9
- 2026-12-20 19:08 · H7 · review · lancé (Opus) · 689ba0b9
- 2026-12-20 19:18 · E1 · fusion · PR #258 MERGED bb8e60fc
- 2026-12-20 19:18 · E5 · dev · lancé (Sonnet) · bb8e60fc
- 2026-12-20 19:18 · G2 · dev · lancé (Sonnet) · bb8e60fc
- 2026-12-20 19:18 · R6 · dev · lancé (Sonnet) · bb8e60fc
- 2026-12-20 19:20 · H2 · review · passe 1 : 2 high et 1 medium corrigés (progression gardée par le navigateur, route progress, doc juste, test qui mord) ; CI verte ; E2E 77/77 ; PR #259 · ce15d517
- 2026-12-20 19:20 · H2 · review · passe 2 lancée (Sonnet), avec rebase sur E1 · ce15d517
- 2026-12-20 19:20 · G2 · décision · orchestrateur : OWASP relu à la source (genai.owasp.org, éditions 2026 LLM et Agentic, consulté le 2026-12-20) ; codes 2025 du dépôt à aligner sur 2026 · -
- 2026-12-20 19:29 · H2 · review · passe 2 : aucun constat ; rebasée sur E1 ; E2E 77/77 · 4a651bf5
- 2026-12-20 19:29 · R6 · dev · fini : « Masquer le parcours » déplacé dans la liste dépliée, conversation 138,95 px à 1280×720 · 1d1bb469
- 2026-12-20 19:29 · R6 · décision · orchestrateur : refusé (contredit la décision H1 5 a « Masquer visible ») ; reprise en boutons compacts à icône sur la ligne · -
- 2026-12-20 19:32 · G2 · dev · fini : encadré Repères (frise AI Act, OWASP 2026 dans 5 limites), carte trio d'E1 réutilisée ; E2E security_page 54/54 · 858ec225
- 2026-12-20 19:32 · G2 · second-avis · lancé (Haiku) · 858ec225
- 2026-12-20 19:32 · G2 · décision · orchestrateur : AI Act vérifié sur EUR-Lex (eli/reg/2026/1744/oj, JO du 24.7.2026, art. 111(4) : marquage 50(2) au 2 décembre 2026 ; art. 113(c) : annexe III 2.12.2027, annexe I 2.8.2028) ; la frise citera EUR-Lex au lieu des sites secondaires · -
- 2026-12-20 19:35 · H2 · fusion · PR #259 MERGED e6e480a8
- 2026-12-20 19:35 · H7 · review · passe 1 : medium (E2E dépendant de l'ordre) et 2 low corrigés, 2 rejetés ; CI verte ; PR #260 · 110a58a0
- 2026-12-20 19:35 · H7 · décision · orchestrateur : pas de passe 2 (le constat Important corrigé ne touchait qu'un E2E) ; rebasée sur E1 (conflit CHANGELOG résolu), 309 tests OK · b8f8c774
- 2026-12-20 19:35 · G2 · second-avis · 4 medium (aucun test ; correspondances OWASP oubliées ; tool_name_only ; colonne matrice rejetée), 4 low · 858ec225
- 2026-12-20 19:35 · G2 · review · lancé (Opus) · 858ec225
- 2026-12-20 19:38 · R6 · dev · fini (reprise) : « Masquer » et « Faire cette étape » en boutons à icône sur la ligne ; 138,6 px à 1280×720 avant le premier tour en fr et de ; largeur libre en de 66 px · 2f297c91
- 2026-12-20 19:38 · R6 · second-avis · lancé (Haiku) ; la revue rebasera sur H7 et compactera « Une question ? » · 2f297c91
- 2026-12-20 19:38 · E5 · dev · fini : scénario explain_simply au module 5, exemples familiers (bibliothécaire, club de lecture, crêpes) ; E2E 73/73 · fd047cd8
- 2026-12-20 19:38 · E5 · second-avis · lancé (Haiku) · fd047cd8
- 2026-12-20 19:39 · H4 · dev · lancé (Opus), étape 1 seulement : affichage des notes en projection, à valider par Anaël · e6e480a8
- 2026-12-20 19:40 · R6 · second-avis · 1 medium (marge de 138 px non mesurée sur l'état final), 4 low (pictogramme croix ambigu, mesures non vérifiées, doc à jour, aria-label de non testé) · 2f297c91
- 2026-12-20 19:40 · H4 · attente humaine · étape 1 faite (spec-h4-mode-formateur.md) ; 3 questions de produit posées à Anaël · 9cc53de2
- 2026-12-20 19:42 · H4 · décision · Anaël valide toutes les recommandations (1 A avec B ; 2 oui ; 3 chronomètre simple) · -
- 2026-12-20 19:42 · H4 · dev · étape 2 lancée (Sonnet) · 349044b6
- 2026-12-20 19:42 · E5 · second-avis · 1 medium (test faux-vert : « recette » trouvé dans un nom de fichier existant), 2 low · fd047cd8
- 2026-12-20 19:42 · E5 · review · lancé (Sonnet) · fd047cd8
- 2026-12-20 19:50 · H7 · fusion · PR #260 MERGED d3c5b260
- 2026-12-20 19:51 · R6 · review · lancé (Sonnet), rebase sur H7 et bouton « Une question ? » compacté · 2f297c91
- 2026-12-20 19:54 · E5 · review · passe 1 : medium (test et annonce) et un Important propre (restore_memory en trop dans la version allemande) corrigés, 2 low corrigés ; E2E 113/113 ; PR #262 · 0a16da11
- 2026-12-20 19:54 · E5 · décision · orchestrateur : pas de passe 2 (correctifs de contenu et de test, couverts par la CI) · -
- 2026-12-20 20:02 · R6 · review · passe 1 : medium marge corrigé (140,59 px en fr et de à 1280×720), 5 low corrigés, « Une question ? » en loupe ; rebasée sur H7 ; E2E 168/168 ; PR #263 · ef7ef16a
- 2026-12-20 20:02 · R6 · décision · orchestrateur : pas de passe 2 (correctifs mesurés en E2E) · -
- 2026-12-20 20:05 · E5 · CI · rouge : le banc v2s6 reprenait l'ancien prompt de global_memory ; réaligné par l'orchestrateur · 8069bb71
- 2026-12-20 20:08 · G2 · review · passe 1 (Opus) : 3 medium corrigés (tests de garde, correspondances OWASP, frise sourcée EUR-Lex), liens ELI dans les fiches RAG, 3 nits ; CI verte ; PR #261 · 3857e71c
- 2026-12-20 20:08 · G2 · review · passe 2 lancée (Sonnet, ciblée), rebase sur H7 et diagnostic de l'E2E rag_lab (embed_passages en erreur) · 3857e71c
- 2026-12-20 20:12 · H4 · dev · fini : fenêtre /formateur (notes, étape, parcours, chronomètre), notes retirées de la bulle en projection ; E2E trainer_mode 39/39 ; projection_pages 2 échecs préexistants (focus Tab bandeau, Entrée sur Orchestration) · 980add36
- 2026-12-20 20:12 · H4 · second-avis · lancé (Haiku) · 980add36
- 2026-12-20 20:15 · R6 · fusion · PR #263 MERGED 1ff624a5
- 2026-12-20 20:18 · H4 · second-avis · 4 low (lien « Ouvrir les notes » visible hors mode, init appelée deux fois, test de non-fuite côté serveur, test i18n sous charge) ; aucune fuite des notes trouvée · 980add36
- 2026-12-20 20:18 · H4 · review · lancé (Opus) · 980add36
- 2026-12-20 20:20 · E5 · fusion · PR #262 MERGED 8f1a0af2
- 2026-12-20 20:20 · E4 · dev · lancé (Sonnet) · 8f1a0af2
- 2026-12-20 20:21 · G2 · review · passe 2 (Sonnet) : aucun Important, 1 nit ; E2E 72/72 ; rag_lab en échec aussi sur main (embed_passages, modèle local incompatible probable) · 05413f3b
- 2026-12-20 20:36 · G2 · fusion · PR #261 MERGED a99b2755
- 2026-12-20 20:45 · E4 · dev · fini : 8 termes (70 au total), 42 liens dans les consignes des modules 1 à 8, 12 cartes de briques reliées ; E2E glossary et guide_question verts ; 2 échecs sur la page Sécurité dans finitions_communes, à vérifier après rebase sur G2 · ef4addf6
- 2026-12-20 20:45 · E4 · second-avis · lancé (Haiku) · ef4addf6
- 2026-12-20 20:52 · E4 · second-avis · 2 medium (« serveur MCP » lié au protocole ; E2E qui comparent le texte brut avec les crochets), 7 low (définition MRR, analogie BM25, repli si le glossaire ne charge pas…) · ef4addf6
- 2026-12-20 20:52 · E4 · review · lancé (Opus), rebase sur G2 ; crochets bruts possibles dans la fenêtre formateur de H4 à vérifier · ef4addf6
- 2026-12-20 20:58 · H4 · review · passe 1 (Opus) : 2 medium de tests corrigés (E2E du menu, page outil exemptée du sélecteur de thème), 3 low corrigés ; CI verte ; PR #265 · df48c03e
- 2026-12-20 20:58 · H4 · décision · orchestrateur : pas de passe 2 (correctifs de tests, CI verte) ; fuite restante dans le Journal (JSON brut de scenario_changed déplié en projection) et 2 échecs préexistants de projection_pages reportés à un correctif R7 · -
- 2026-12-20 20:58 · H4 · fusion · PR #265 MERGED 814994b5
- 2026-12-20 20:59 · H3 · dev · lancé (Sonnet), contenu dans content/quiz.yaml pour ne pas toucher scenarios.yaml (E4 en revue) · 814994b5
- 2026-12-20 20:59 · R7 · dev · lancé (Sonnet) : notes masquées dans le Journal en projection, 2 échecs préexistants de projection_pages · 814994b5
- 2026-12-20 21:19 · R7 · dev · fini : notes masquées dans le Journal en projection (lignes déjà dépliées comprises) ; projection_pages : bandeau atteint en 83 tabulations, limite du test passée à 140 ; E2E 167/167 · 35caf6cb
- 2026-12-20 21:19 · R7 · second-avis · lancé (Haiku) · 35caf6cb
- 2026-12-20 21:23 · R7 · second-avis · 2 medium (test qui ne vérifie que des sous-chaînes ; limite de tabulations trop large), 3 low · 35caf6cb
- 2026-12-20 21:23 · R7 · review · lancé (Sonnet) · 35caf6cb
- 2026-12-20 21:30 · R7 · review · passe 1 (Sonnet) : 2 medium et 2 low corrigés ; E2E 109/109 ; PR #269 · 772a6ed2
- 2026-12-20 21:30 · R7 · décision · orchestrateur : pas de passe 2 (correctifs de test et de re-rendu, prouvés en E2E) · -
- 2026-12-20 21:38 · E4 · review · passe 1 (Opus) : 2 medium corrigés (lien serveur MCP, E2E comparés au texte rendu), 5 low corrigés, 1 rejeté avec preuve ; crochets bruts dans la fenêtre formateur corrigés ; CI verte ; PR #268 · 6d3de626
- 2026-12-20 21:38 · E4 · décision · orchestrateur : pas de passe 2 (contenu et tests, prouvés en E2E) ; finitions_communes : bouton « Lancer ce scénario » du trio létal hors de sa carte à 1280 et 1440 px, préexistant, correctif R8 · -
- 2026-12-20 21:38 · E4 · fusion · PR #268 MERGED b44173ab
- 2026-12-20 21:39 · R8 · dev · lancé (Sonnet) : bouton du trio létal hors de sa carte (page Sécurité) · b44173ab
- 2026-12-20 21:41 · H3 · dev · fini : 25 questions sur 11 modules, 5 prédictions avant envoi (Passer, Échap), rien conservé hors de la page ; E2E 141/141 · 9a881d8c
- 2026-12-20 21:41 · H3 · second-avis · lancé (Haiku) · 9a881d8c
- 2026-12-20 21:42 · H5 · dev · lancé (Sonnet) en parallèle de la revue de H3 (faible risque : nouveau fichier memo.js, retouches minimes d'app.js) · b44173ab
- 2026-12-20 21:42 · R7 · fusion · PR #269 MERGED ec6fd7aa
- 2026-12-20 21:43 · R8 · dev · fini : fausse alerte du test, le bouton est dans le bloc « à remplir » que le contrôle ne comptait pas comme carte ; correctif du seul contrôle E2E ; finitions_communes 0 échec · 0dcbaebf
- 2026-12-20 21:43 · R8 · second-avis · lancé (Haiku) · 0dcbaebf
- 2026-12-20 21:45 · R8 · second-avis · diagnostic confirmé ; 2 low (entrée de CHANGELOG retirée, 390 px non couvert) · 0dcbaebf
- 2026-12-20 21:45 · R8 · review · orchestrateur (changement d'une ligne d'outillage E2E) ; PR ouverte · 9aeac9eb
- 2026-12-20 21:47 · H3 · second-avis · 1 medium (puce « Quiz du module » qui ajoute une rangée : conversation sous 138 px à 1280×720 ?), 4 low (prédictions sans garde d'état, explication m8 contradictoire, redimensionnement, attente E2E qui masque) · 9a881d8c
- 2026-12-20 21:47 · H3 · review · lancé (Opus) · 9a881d8c
- 2026-12-20 21:57 · H5 · dev · fini : mémo Markdown (parcours, scénarios faits, briques, termes, coût), entrée dans « ⋯ » et /formateur ; E2E memo 8/8, entete_vue_humain 59/59 · 9a06b372
- 2026-12-20 21:57 · H5 · décision · orchestrateur : pas de total de tokens dans le mémo (la story demande le coût ; le bilan existant n'a pas les tokens) · -
- 2026-12-20 21:57 · H5 · second-avis · lancé (Haiku) · 9a06b372
- 2026-12-20 22:01 · H5 · second-avis · 2 medium (compte d'appels sans coût faux ; coût global du processus intitulé « séance »), 4 low (tests faibles, Cache-Control) ; aucune fuite de conversation trouvée · 9a06b372
- 2026-12-20 22:01 · H5 · décision · orchestrateur : registre de dépense inchangé, section du mémo libellée comme la barre du bas, registre par séance reporté au lot serveur · -
- 2026-12-20 22:01 · H5 · review · lancé (Opus) · 9a06b372
- 2026-12-20 22:08 · R8 · fusion · PR #270 MERGED 00c2bcd7
- 2026-12-20 22:08 · run · ménage · sprint-status aligné sur le journal (lots A à G terminés, H3 et H5 en revue) · -
- 2026-12-20 22:18 · H3 · review · passe 1 (Opus) : medium C1 corrigé (puce du quiz en bouton pictogramme dans la ligne du champ, aucune rangée ajoutée), 4 low et 1 nit corrigés ; E2E 196/196 ; PR #273 · 9112c0e0
- 2026-12-20 22:18 · H3 · review · passe 2 lancée (Sonnet, ciblée) · 9112c0e0
- 2026-12-20 22:18 · R9 · décision · orchestrateur : défaut préexistant sur main, native_tools sous la règle C1 à 1280×720 (97 px fr, 81 px de : trois rangées de prompts suggérés et « À faire » sur 2-3 rangées) ; correctif R9 après la fusion de H3 · -
- 2026-12-20 22:19 · H5 · review · passe 1 (Opus) : 2 medium corrigés (libellés du bilan repris de la barre du bas, section « depuis le lancement »), 5 low corrigés, aucune fuite ; PR #272 · 97529ddc
- 2026-12-20 22:19 · H5 · décision · orchestrateur : pas de passe 2 (libellés et tests) · -
- 2026-12-20 22:22 · H3 · review · passe 2 (Sonnet) : aucun Important, 1 nit ; E2E 70/70 · a4b68dde
- 2026-12-20 22:32 · H5 · fusion · PR #272 MERGED 43eaa56e
- 2026-12-20 22:32 · H3 · dev · rebase sur H5 lancé (Sonnet) : conflits CHANGELOG, guide, E2E · a4b68dde
- 2026-12-20 22:40 · H3 · dev · rebase sur H5 fini, conflits résolus des deux côtés ; E2E 136/136 · 65d208e3
- 2026-12-20 22:53 · H3 · fusion · PR #273 MERGED d030032b
- 2026-12-20 22:54 · R9 · dev · lancé (Sonnet) : conversation ≥ 138 px sur tous les scénarios à 1280×720 · d030032b
- 2026-12-20 23:15 · run · décision · coordination avec le run J à Q : E2E passés par le verrou partagé hl3-tools/e2e_lock.py ; ce journal versé sur main sous run-autonome-audit-externe-2026-12-19.md à la clôture · -
- 2026-12-20 23:37 · run · décision · Anaël : « OK pour publier la v2.7.0 après R9 » · -
- 2026-12-20 23:40 · R9 · dev · fini : sous 900 px de haut, puces de prompts sur une rangée défilante, « À faire » et briques indisponibles bornés à 40 px ; avant 0 à 97 px sur plusieurs scénarios, après ≥ 142,5 px partout en fr et de ; E2E c1_tous_scenarios 114/114 + 138/138 · 70882188
- 2026-12-20 23:40 · R9 · second-avis · lancé (Haiku) · 70882188
- 2026-12-20 23:42 · run · décision · Anaël : prévenir la session des lots J à Q à la fin (R9 fusionné et v2.7.0 publiée) pour qu'elle reparte de la version finale · -
- 2026-12-20 23:43 · R9 · second-avis · 3 medium (contour de focus des puces rogné, contrôle « À faire » qui mesure la boîte bornée, écrans de 900 à 1000 px non couverts), 5 low · 70882188
- 2026-12-20 23:43 · R9 · review · lancé (Opus), E2E sous le verrou partagé · 70882188
- 2026-12-21 00:40 · R9 · review · passe 1 (Opus) : 3 medium corrigés (contour de focus, contrôle « À faire », seuil passé à 999 px : 126 et 129 px en allemand à 1366×900 et 1440×900 avant), 5 low corrigés ; c1_tous_scenarios 650/650 sur 7 tailles et en projection ; CI verte ; PR #287 · fb511ad9
- 2026-12-21 00:40 · R9 · review · passe 2 lancée (Sonnet, ciblée) · fb511ad9
- 2026-12-21 00:41 · R9 · review · passe 2 (Sonnet) : aucun Important, 1 nit ; rebasée · 92f00725
- 2026-12-21 00:56 · R9 · fusion · PR #287 MERGED b048c82c
- 2026-12-21 00:57 · run · PR · #293 ouverte (version 2.7.0) · 0d4bff08
- 2026-12-21 01:13 · run · fusion · PR #293 MERGED 633052e2 (version 2.7.0)
- 2026-12-21 01:13 · run · décision · tag v2.7.0 posé sur 633052e2 et release publiée · 633052e2
- 2026-12-21 01:13 · run · clôture · run A à H terminé : 48 stories et correctifs R2 à R9 fusionnés, v2.7.0 publiée · 633052e2
- 2026-12-21 01:20 · run · ménage · PR #294 fusionnée (journal versé sur main) ; worktrees hl2-* supprimés (les 7 derniers ne contenaient que des captures E2E) · da90cafb
