# Proposition de changement : après l'audit externe du 2026-12-19

- **Date** : 2026-12-19
- **Demandeur** : Anaël
- **Déclencheur** : quatre audits de la version 2.3.1 (`7d9ed253`) par trois familles de modèles externes (Google, OpenAI, Mistral) et un contrôle interne (Anthropic), consolidés dans `docs/audit-externe/consolidation-2026-12-19.md`
- **Mode de revue** : batch. Les décisions ont été prises par Anaël avant ce correct-course (§ 8 de la consolidation, tableau « Réponses du 2026-12-19 », avec les paragraphes « Après les maquettes » et « Après les variantes ») ; cette proposition les applique aux documents.
- **Statut** : décisions approuvées par Anaël le 2026-12-19 (toutes les recommandations, sauf la 9, retenue en « b, reportée »). Documents mis à jour. **Stories proposées, à valider au sprint planning.**
- **Portée** : modérée. Huit nouveaux lots (A à H, 48 stories), sur un produit livré. Aucun retour arrière ; un usage principal s'ajoute (l'apprenant autonome) ; un lot I est prévu, reporté.

## 1. Résumé du problème

Les quatre rapports disent la même chose : **HarnessLab explique bien ce qu'il montre, mais il ne dit pas à l'apprenant quoi faire**. Le parcours repose sur le formateur. Sur 74 constats retenus, 73 se vérifient en tout ou en partie ; deux affirmations des rapports sont infirmées.

Relevé par les trois familles externes :

| N° | Constat | Preuve |
|---|---|---|
| H-01 | La consigne du scénario est cachée derrière le petit « i ». | `app.js:3225-3300` ; décision UX `EXPERIENCE.md` (ligne « Consigne du scénario ») |
| R-01 | Les cinq sous-onglets RAG sont au même niveau, sans chemin conseillé. | Vu en direct à 1366 × 768 |
| P-01 | L'atelier MCP enseigne la poignée de main sans dater la version ; la révision 2026-07-28 la retire. | `mcp/connection.py:119`, `mcp/lab.py:671` ; changelog officiel relu le 2026-12-19 |
| S-08 | Ni calendrier de l'AI Act après l'Omnibus, ni OWASP sur la page Sécurité. | Aucune occurrence d'« OWASP » dans `content/`, `docs/`, `src/` |
| E-01 | A2A absent. | Vérifié absent |
| D-01 | Documentation périmée. | `guide.md:383`, `modeles.md:468-469`, `guide-testeur.md:19` |
| K-15 | Captures de référence périmées. | `tools/e2e/screenshots/` |

Type de changement : nouveau besoin issu de parties prenantes (des audits), plus un élargissement du public (décision 1). Ce n'est ni un échec technique ni un malentendu.

## 2. Analyse d'impact

### Checklist

| Point | État | Note |
|---|---|---|
| 1.1 Déclencheur | [x] | Audit externe, pas une story. |
| 1.2 Problème | [x] | Nouveau besoin et élargissement du public. |
| 1.3 Preuves | [x] | Consolidation, § 3 (constats vérifiés, lignes citées). |
| 2.1 Epic en cours | [N/A] | Aucun epic ouvert : epics 12 à 17 et run du 2026-12-18 terminés. |
| 2.2 Epics à changer | [x] | Huit nouveaux epics (lots A à H). |
| 2.3 Epics futurs | [x] | Lot I (serveur partagé) inscrit comme version ultérieure. |
| 2.4 Epics rendus caducs | [N/A] | Aucun. |
| 2.5 Ordre | [x] | A et B, puis D et C, puis E, F, G, puis H. |
| 3.1 PRD | [!] → [x] | Mis à jour (§ 4 ci-dessous). |
| 3.2 Architecture | [N/A] | Pas de nouvelle décision d'architecture maintenant ; points à trancher dans les stories H2, H5, H7, G6, G8 (voir plus bas). |
| 3.3 UX | [!] → [x] | `EXPERIENCE.md` et `DESIGN.md` mis à jour. |
| 3.4 Autres artefacts | [!] | Documentation, captures, tests E2E et du programme : dans les stories (B6, E2, C3…). `deferred-work.md` mis à jour (lot I). |
| 4.1 Ajustement direct | Viable | Nouveaux lots dans la structure existante (dossier de spec + stories). Effort élevé en volume, risque faible à moyen. |
| 4.2 Retour arrière | Non viable | Rien à défaire : les constats corrigent ou complètent l'existant. |
| 4.3 Revue du MVP | Non nécessaire | La V1 est livrée ; ces lots l'améliorent. |

### Lots et stories

- **Epics 12 à 17 et run du 2026-12-18** : livrés, non remis en cause. Plusieurs stories touchent leur code (barre commune, page Modèles, page Sécurité, atelier MCP).
- **Nouveaux epics** : lots A à H, 48 stories, dans `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/` (SPEC.md, stories.yaml).
- **Lot I** : prévu, hors de ce correct-course.

### Artefacts

| Artefact | Impact | Action |
|---|---|---|
| PRD | Un usage principal s'ajoute ; le programme change d'ordre ; projection et langue précisées ; non-objectif « serveur partagé » à reformuler ; § 7.2 à compléter. | Fait (§ 4.2). |
| `EXPERIENCE.md` | La consigne derrière le « i » est une décision UX que la décision 2 révise ; « Réinitialiser » sans annulation ; validation humaine qui met « Autoriser » en avant ; projection sur l'atelier seulement. | Fait (§ 4.3). |
| `DESIGN.md` | L'or pour « OK » vient de la charte (`diagnostic-row.ok-background`, `state-pill.ok-background`) ; contrastes du texte secondaire et des bordures ; opacité des boutons désactivés. | Section rédigée (§ 4.3). Le frontmatter ne change qu'avec `tokens.css`, dans la story C4 (test AD-18). |
| Architecture | Rien à changer maintenant. À trancher dans les stories : où persister la progression (H2) et le mémo (H5), toujours dans la séance ; index de recherche de H7, sans modèle et hors du journal du tour ; traces de la boucle principale (G6) ; mode sans état de la bibliothèque `mcp` (G8, après un essai). | Dans les points de contrôle des stories. |
| `content/` et `content/i18n/{en,de}/` | Consignes, glossaire, limites de sécurité, ateliers : la majeure partie des lots B, E, F et G. | Dans les stories ; surcouches dans la même story. |
| Programme | Module Sécurité, ordre retouché, préliminaire facultatif : durées et total de `docs/guide.md` (7 h 45 aujourd'hui), reprise par module, tests du programme, README. | Stories E1, E2, F7. |
| Tests | Nouveau test contre les notes internes (B1) ; `tests/test_web_app.py:120` fige la projection à deux pages (C3) ; `tests/test_web_tokens.py` (C4) ; E2E à réaligner (A5, C1, C3…). | Dans les stories. |
| CI, installation | Aucune nouvelle dépendance prévue ; une mise à jour d'EcoLogits (G3) demande l'accord d'Anaël. | Dans G3. |
| `sprint-status.yaml` | Les lignes `b1-…`, `c1-…`, `d1-…` du run du 2026-12-18 se confondraient avec B1, C1 et D1. | À archiver en commentaire au sprint planning. |

## 3. Approche recommandée

**Ajustement direct : un dossier de spec et huit lots**, dans l'ordre de la consolidation :

| Vague | Lots | Pourquoi |
|---|---|---|
| V1 | A (savoir quoi faire) et B (textes justes) | Le plus de valeur pour l'apprenant ; B est fait de corrections rapides et peu risquées. Stories réparties par fichiers touchés (A et B partagent `content/*.yaml` et `app.js`). |
| V2 | D (gestes sûrs), puis C (lisible en salle) | C1 et C2 libèrent la place qu'une consigne plus visible demandera. |
| V3 | E (programme), F (ateliers), G (état de l'art) | E3 après B1 ; F7 après F4 ; G8 après G1 et un essai d'une heure. |
| V4 | H (guide et formateur) | H1 après E3 et C1 ; H7 après H1 ; H5 après H2. |

- **Effort** : élevé en volume, 48 stories (dont 3 en L : C3, E1, et G8 selon l'essai), mais surtout S et M, et un tiers de contenu.
- **Risques** :
  - **Fichiers partagés** : `scenarios.yaml`, `ui.yaml`, `messages.yaml`, `app.js`, `pages.css`, `tokens.css`. Parade : vagues par fichiers, rebase avant revue, fichiers d'état du run hors des PR de story.
  - **Faits externes qui vieillissent** (MCP, AI Act, prix) : chaque fait est relu à sa source au moment de la story et daté. Les faits MCP sont relus dès maintenant (SPEC, « Faits MCP vérifiés pour G1 »).
  - **Consignes plus visibles qui mangent la conversation à 1280 × 720** (H-04) : A1 reste à une ligne, mesurée en E2E ; les étapes « 1 sur 3 » attendent C1.
  - **Programme plus long** : un module de plus ; durées à recalculer dans `docs/guide.md`.
- **Pourquoi pas tout en une spec story par story ?** Les lots partagent des contrats : le format des consignes (E3, lu par A1, H1, H4), le lexique (B2, repris par E3 et E4), l'état de séance (H2, H4, H5). Les décider dans un seul SPEC évite que des stories parallèles divergent.

Options écartées par les décisions : palier « Français simple » complet (1 C) ; tuteur sur modèle (4 c) ; dictée vocale maintenant (5) ; refonte en 11 modules (6 b) ; démonstrations A2A et routeur (11 b, V2) ; changer la charte générique (3 b) ; « demander » pour les outils MCP non nommés (10 b) ; quatre volets en projection par défaut (13 a, gardés en second mode).

## 4. Propositions détaillées

### 4.1 Nouveaux epics et stories

Nouveau dossier `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/` :

- `SPEC.md` : pourquoi, décisions appliquées, un epic par lot (intent, success, stories), faits MCP vérifiés, contraintes, non-objectifs, ordre, idées en réserve, questions ouvertes.
- `stories.yaml` : 48 stories, `A1` à `H7`, chacune avec ses constats, son effort, ses fichiers de départ et son modèle conseillé.

Écarts au découpage du § 7 de la consolidation, tous dus aux décisions :

| Story | Écart | Décision |
|---|---|---|
| A1 | Ligne « À faire » fixe ; en projection, bandeau en tête. Les étapes « 1 sur 3 » passent dans H1. | 2 b, puis c |
| B3 | Ajoute l'écriture du réglage des outils MCP non nommés dans `docs/securite.md` et la matrice. | 10 a |
| C3 | Deux volets en scène, bouton « 4 volets » ; effort L. | 13 b |
| C4, C6 | Vert doux propre à HarnessLab, orange pour « à confirmer », personne pour « Demander ». | 3 a |
| E2 | Retouches de l'ordre (option a de la décision 6). | 6 c |
| **F7** (nouvelle) | Préliminaire facultatif « Qu'est-ce qu'un LLM ? », 30 min, atelier LLM, hors décompte. | 6 c |
| G1 | Encadré écrit d'après les faits relus le 2026-12-19 (voir plus bas). | 7 a |
| G3 | Préréglage Claude sur Haiku 5.5 après lecture de la page de prix. | 12 a |
| **G8** (nouvelle) | MCP sans état sur le serveur local du glossaire, après un essai d'une heure. | 7 b |
| H1 | Inclut la consigne en étapes à cocher. | 2 c, 4 a |
| H6 | Non ouverte : la dictée vocale reste en réserve. | 5 a |
| **H7** (nouvelle) | Réponses tirées des contenus du dépôt, sans modèle. | 4 b |

Les ajustements « Après les maquettes » (A1, A3, C2, C3, E1, E3, E5, G2) sont repris dans les stories concernées.

**Faits MCP relus pour G1** (pages officielles, 2026-12-19) : la consolidation les marquait « à vérifier ». Les trois datations sont confirmées : demande à l'utilisateur et sortie structurée en 2025-06-18 ; tâches longues, expérimentales, en 2025-11-25 ; mode sans état et `server/discover` en 2026-07-28, qui est la version courante. Deux précisions changent l'encadré :
- Roots, Sampling et Logging sont **dépréciés, pas retirés**. Seules les méthodes `ping`, `logging/setLevel` et `notifications/roots/list_changed` sont retirées.
- En 2026-07-28, les tâches longues **quittent le cœur du protocole** pour une extension officielle. Les requêtes à plusieurs allers-retours (MRTR) remplacent les requêtes lancées par le serveur. La version et les capacités du client passent dans `_meta` de chaque requête.

Tableau complet, avec les adresses, dans le SPEC.

### 4.2 PRD (`prds/prd-agentic-harness-training-demo-2026-09-22/prd.md`)

| Section | Avant | Après |
|---|---|---|
| Frontmatter | `updated: 2026-09-24` | `updated: 2026-12-19` |
| § 2.1 | Formateur et participant consultant. | Ajout de l'**apprenant autonome** (salarié non spécialiste, seul sur son poste ; un enfant accompagné passe par « Expliquer simplement » ; pas de palier à part). |
| § 2.2 | « Les clients en autonomie : cible V2. » | Précise que l'apprenant autonome est un salarié en formation, pas un client. |
| § 2.3 | Déroulé par défaut seulement. | Second usage cité ; nouveau parcours **UJ-8** (Nadia, module 1 seule). |
| FR-38 | Ordre d'origine. | Retouches de la décision 6 c (module Sécurité, préliminaire facultatif…), consigne visible sans clic en trois blocs, ponts vers les ateliers. |
| § 4.14 (nouveau) | — | **FR-44** premier pas et raisons visibles ; **FR-45** parcours guidé scripté (puis extraits cités, sans modèle) ; **FR-46** mode formateur, progression et mémo, rangés dans la séance. |
| NFR-7 | Français ; code en anglais. | Surcouches en et de ; français simple ; aucune note interne, vérifié par un test. |
| NFR-9 | Taille agrandie disponible. | Projection sur six pages, deux volets en scène, bouton « 4 volets », pas de troncature à 1280 × 720, état jamais à la seule couleur. |
| § 6 (ancienne ligne 524) | « ne propose pas de gestion d'utilisateurs, de comptes ni de mode serveur partagé : une instance par poste. » | « ne propose pas, **dans cette version**, … Un serveur partagé est prévu ensuite, après les lots de l'audit externe (§ 7.2, lot I). » |
| § 7.2 | Multi-agent et routage en V2 ; pas de relecture de séance. | Fiches A2A et routage d'ici la V2 ; le mémo n'est pas une relecture ; **lot I, serveur partagé, version ultérieure** ; tuteur sur modèle, dictée vocale et palier « Français simple » non prévus, avec leur raison. |
| § 7.4 (nouveau) | — | Tableau des lots A à I et des exigences qu'ils servent. |
| § 9 | — | Deux risques : l'apprenant seul qui abandonne ; les contenus d'état de l'art qui vieillissent. |

### 4.3 UX

**`EXPERIENCE.md`**

- Foundation : l'apprenant autonome devient un second usage principal.
- Voice and Tone : écrire pour l'apprenant, pas pour le concepteur (aucune note interne, un nom par objet, emplacements justes, voix du formateur à part).
- Ligne « Consigne du scénario » : **révisée** (décision 2) : la ligne « À faire » fixe s'ajoute au-dessus des prompts suggérés, et devient un bandeau en projection ; le « i » garde le détail ; étapes à cocher avec H1.
- « Réinitialiser » : bandeau « Annuler » de 10 s, aussi pour « Vider » et « Rétablir ».
- Validation humaine (H5) : « Refuser » mis en avant, « Autoriser et ne plus demander » séparé.
- État « Aucun tour » : carte d'accueil et texte vide propre à la Vue humain.
- Mode projection : six pages, deux volets en scène, bouton « 4 volets ».
- Nouvelle section **« Après l'audit externe (2026-12-19) »** : règles transverses (rien au seul survol, un panneau flottant, focus gardé, lien d'évitement, mouvement réduit, pictogrammes, trois états, effacements annulables, un nom par journal) ; premier pas (accueils, ponts, chemin RAG) ; consignes, glossaire, premier tour, page Sécurité « à remplir » ; parcours guidé, réponses tirées des contenus, mode formateur, progression et mémo ; **Flow 6** (UJ-8).

**`DESIGN.md`**

- Nouvelle section **« Après l'audit externe (2026-12-19) »** : jeton `ok-soft` (`#E2F1E6` clair, `#14301E` sombre) à la place de l'or pour « OK », orange pour « à confirmer », pictogrammes ✓ ⚠ ✕ et personne ; texte secondaire en `ink-soft` ; bordures de volets en `line-strong` ; boutons désactivés sans opacité ; jeu de pictogrammes au trait ; projection en scène. Contrastes calculés le 2026-12-19.
- **Frontmatter inchangé** (sauf la date) : `tests/test_web_tokens.py` exige que `tokens.css` le reprenne à l'identique. La story C4 pose les jetons dans les deux fichiers ensemble. Test passé après la modification (28 réussis).
- Écart à la charte générique v2.1 noté, à signaler pour sa prochaine version.

### 4.4 `deferred-work.md`

L'entrée du 2026-12-18 « déployer HarnessLab sur un serveur web » reçoit un champ `planned:` : lot I, retenu le 2026-12-19 (décision 9 b, reportée), après les lots A à H, inscrit au PRD § 7.2, avec la consigne de ranger les nouveaux états dans la séance.

## 5. Transmission

- **Classement** : modéré. Réorganisation du backlog (huit nouveaux epics), sans replanification du produit.
- **Destinataires** :
  - **Sprint planning** (`bmad-sprint-planning`) : valider les 48 stories, archiver les lignes `b1-…`, `c1-…`, `d1-…` du run précédent dans `sprint-status.yaml`, ajouter les epics A à H, préparer `run-autonome.md` (vagues par fichiers, au plus N stories à la fois).
  - **Développement** : chaîne agent-cost-kit par story (`dev-story` → `second-avis` → `reviewer`), modèle conseillé dans `stories.yaml` (Opus pour C3, E1, G8, H1, H7).
  - **Anaël** : les points de contrôle marqués `spec_checkpoint` (A1, C1, C3, E1, E3, G8, H1, H4, H7) ; l'accord pour la mise à jour d'EcoLogits (G3) ; signaler l'écart `ok-soft` à la charte générique.
- **Critères de réussite** :
  - un apprenant qui ne connaît pas HarnessLab fait le module 1 seul, parcours guidé activé ;
  - le même prompt d'audit, rejoué sur la version livrée, ne relève plus les constats à trois familles (H-01, R-01, P-01, S-08, E-01, D-01, K-15) ;
  - chaque lot livré a son numéro de version, son tag et sa release.
