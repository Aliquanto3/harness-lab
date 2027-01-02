---
id: SPEC-harness-lab-idees-reserve-2026-12
status: 'réalignée le 2027-01-02, K1, K3, K4, K5, K7, K11 et K12 livrées ; décisions 1 à 10 retenues le 2026-12-20, décision 11 (option a) le 2027-01-02'
companions:
  - stories.yaml
sources:
  - docs/audit-externe/consolidation-2026-12-19.md
  - _bmad-output/specs/spec-harness-lab-audit-externe-2026-12/SPEC.md
  - _bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml
  - docs/audit-externe/rapports/
---

> **Contrat canonique.** Ce SPEC et `stories.yaml` disent quoi construire, tester et valider pour le **lot K** : les idées de l'audit externe rangées « en réserve » par la spec des lots A à H. La consolidation (`docs/audit-externe/consolidation-2026-12-19.md`, § 5) donne l'origine de chaque idée (I-nn) ; les rapports (`docs/audit-externe/rapports/`) donnent sa forme première (antigravity-idea-nn, claude-code-nn, MN-nn). Les fichier:ligne cités sont relus sur `origin/main` b716c6a0 (v2.5.0 + D3), le 2026-12-20 : **le run A à H les déplacera**, chaque story relit ses points de départ avant de coder.

# Lot K : les idées de l'audit gardées en réserve

## Réalignement du 2027-01-02

Les fiches ont été relues contre `main` de1f3e4e (v2.11.0, plus le lot V), en supposant la PR #443 fusionnée. Chaque fiche touchée porte un champ `realignment`, qui l'emporte sur son texte d'origine et se transmet avec elle à l'agent. Les numéros de ligne de ce SPEC sont périmés : chercher le symbole nommé. L'ordre de reprise est dans `_bmad-output/implementation-artifacts/run-autonome-j-q-2026-12-20.md`, « Réalignement du 2027-01-02 ».

**Livrées :** K1, K3, K4, K5, K7, K11, K12. **Restent :** K2, K6, K8, K9, K10, K13, K14.

- **Panneau des briques** : une ligne par brique et un tiroir (S17), plus de carte dépliée. La ligne porte l'état et ce qui bloque ; les choix, explications et coûts sont dans le tiroir (`app.js`, `brickLine` et `brickDetail`). Partout où ce SPEC dit « la carte » d'une brique, lire « le tiroir ».
- **Parcours guidé** (lot V) : tout scénario porte `do_steps_text` et `guide_steps`, aux mots de `session/guide.py`. Un test l'exige.
- **Volet « Journal »** : il s'appelle « Activité ». L'interface compte sept pages, avec Évaluation (U7).
- **K10** : la page Sécurité a déjà une liste guidée « Les scénarios à jouer » (`#sec-missions`). K10 devient « Défis sans guide », sous d'autres noms (`#sec-challenges`) (gardée, décision 11).
- **K8** : un volet que l'étape guidée désigne n'est jamais masqué.
- **K4 et K11**, livrées, ont été dépassées depuis : la comparaison de l'atelier LLM se fait toujours sur le modèle témoin local, et « Attaquer » a quitté l'atelier RAG pour la page Sécurité.

Ordre restant (`app.js`, une à la fois) : K6, K2 et K10 en parallèle → K9 → K8 → K13 → K14.

## Why

La spec des lots A à H a rangé douze idées de l'audit sans story (« Idées en réserve »). Anaël veut les cadrer toutes, pour un run autonome qui partira **après la fin des lots A à H**. La plupart prolongent une story de A à H : elles ne refont rien, elles s'appuient sur ce que A à H livre (aide-mémoire de D3, glossaire de E4, parcours guidé de H1, progression de H2, module Sécurité de E1, restructuration de l'atelier RAG par A5 et F3).

Le contre-indicateur SM-C2 du PRD (`prd.md:640`, « ajouter des briques pour paraître complet dilue la progression ») vaut ici plus qu'ailleurs : ces idées viennent pour la plupart d'**une seule famille** d'audit. Une idée déjà couverte n'a pas de story ; une idée dont le gain ne paie pas la place qu'elle prend est proposée à l'abandon (« Décisions à trancher »).

## Décisions appliquées

| Source | Décision | Effet sur le lot K |
|---|---|---|
| Consolidation § 8, décision 5 | Pas de dictée vocale (I-08). | Hors lot K. |
| Décision 1 B | Apprenant autonome en plus du formateur. | Défis (K9, K10), exemples enregistrés (K13, K14), mode découverte (K8). |
| Décision 4 a puis b | Parcours guidé scripté, sans modèle ; il ne clique jamais à la place de l'apprenant. | K8 se greffe sur H1 ; aucune story K n'appelle un modèle pour guider. |
| Décision 9 b | Serveur partagé (lot I) après A à H ; nouveaux états dans la séance. | Contrainte « pas d'état global » ci-dessous. |
| **Décision d'Anaël du 2026-12-20** | **Une fonction peut marcher seulement avec un modèle cloud** (déploiement prévu sur un serveur partagé ; en partage d'écran, Anaël utilise déjà surtout le cloud pour économiser la mémoire). Le local reste valorisé ; « rien ne sort du poste sans le dire » tient toujours (coût et avertissement affichés). L'exigence « CPU seulement, 16 Go » ne bloque plus une fonction qui n'a de sens qu'en cloud. | Chaque story dit **local**, **cloud seulement** ou **les deux**. Une fonction cloud seulement dit en local, écrit à l'écran, pourquoi elle est grisée (modèle de D1). Contrat « scénario qui demande un modèle cloud » (K5). |

## Idées et stories

| Idée | Origine | Story | Modèles | Effort | Prolonge |
|---|---|---|---|---|---|
| I-29 fin de tour annoncée, « Ce qui se clique », Journal vide | claude-code-104, -102, MN-09 | **K1** | les deux | S | D3 (aide-mémoire), D4 |
| I-23 « Qu'est-ce que c'est ? » | MN-07 | **K2** | les deux | M | E4 (glossaire) |
| I-22 repère léger / moyen / lourd | antigravity-idea-13 | **K3** | local seulement (rien à dire en cloud) | S | A3, budget mémoire (story 24) |
| I-28 deux fois à température 0 | claude-code-107 | **K4** | les deux | S | B4 (texte de la température), F4, G5 |
| I-26 « La facture » | claude-code-91 | **K5** (contrat) puis **K6** | cloud seulement | S + S | E2 (ordre), G3 (prix) |
| I-21 carte qui se remplit | claude-code-92 | **K7** | les deux | S | E2 (carte en conclusion), H2 (progression) |
| I-10 mode découverte | MN-10, antigravity-idea-20 | **K8** | les deux | M | H1 (parcours guidé), C3 (projection) |
| I-15 « Brique mystère » | claude-code-90 | **K9** | les deux | M | E3 (consignes), Contexte LLM |
| I-15 « Trouve la faille » | antigravity-idea-11 | **K10** | les deux | M | E1 (module Sécurité), G2, D4 |
| I-24 ancres RAG | antigravity-idea-19 | **K11** | les deux | S | A5, F1, F3 |
| I-25 Comparer étape par étape | MN-22 | **K12** | les deux | M | A5, F2 |
| I-19 exemple enregistré | antigravity-idea-06 | **K13** puis **K14** | les deux (enregistrement conseillé en cloud) | S + M | H4 (mode formateur), E3 |
| I-30 animation du trajet | claude-code-99 | **aucune** : déjà couverte | — | — | voir ci-dessous |
| I-30 carte de chaleur | claude-code-100 | **aucune** : abandon recommandé (décision 3) | — | — | C4, C6 |

Total : 14 stories, 8 S et 6 M.

**Déjà couvert, sans story.** L'animation du trajet d'un message (I-30, première partie) existe : le schéma du Harnais trace le chemin du tour, plein sur le poste puis en pointillé animé après la frontière (`app.js:7370-7425`, `.diagram-path-core.is-flow` à `pages.css:1513-1516`), arrêté avant la frontière quand H5 attend ou sur la bande quand un hook bloque (`app.js:6944`), et le pas à pas du schéma (« Étape n / total », « Suivre le direct », `diagram.js`) rejoue chaque étape. Le mouvement réduit est respecté (`pages.css:1655-1660`). Une seconde animation ne montrerait rien de plus.

## Constraints

- Textes en français ; surcouches `content/i18n/{en,de}/` mêmes clés, dans la même story (`config.content_file`). Un fichier de contenu sans texte (liste de clés) reste hors des surcouches.
- **Aucune fenêtre par-dessus la zone de démonstration** : défis, exemples enregistrés, mode découverte restent dans la page. Les fenêtres qui existent déjà (carte du harnais, aide-mémoire de D3) ne sont pas multipliées.
- **Aucune information au seul survol** : raison, consigne, aide, verdict sont écrits ; l'infobulle ne fait que répéter.
- **Pas d'état global supposé unique** (décision 9, lot I) : tout nouvel état d'apprenant (tirage de la brique mystère, missions réussies, progression lue par la carte) vit dans `AppSession` ; un état d'affichage vit dans le navigateur (`localStorage`, comme la disposition des volets). Aucune variable de module Python ne garde un état d'apprenant. Un fichier écrit dans `data_dir()` est partagé par toutes les séances : K13 le dit et le lot I devra en restreindre l'écriture.
- **Cloud** : une fonction cloud seulement reste visible en local, grisée avec sa raison écrite (`reasons.js`, `setUnavailable`) ou listée dans l'encadré des indisponibilités du scénario (`app.js:3616-3634`). Avant un appel payant, l'écran dit qu'il est payant ; le coût s'affiche après l'appel (`llm.js:2030-2053`, bilan « Dépense ») et le plafond de séance s'applique (`harness-lab.toml:356-362`, `max_session_usd`).
- **Jamais une réponse inventée présentée comme produite** : un exemple enregistré (K13, K14) est marqué comme tel, avec son modèle et sa date ; il n'entre ni dans la conversation, ni dans Contexte LLM, ni dans le cache, ni dans les compteurs. Aucun modèle « factice » dans le produit (décision 4 de ce SPEC).
- Couleurs par jetons de `tokens.css` seulement (C4) ; pictogrammes du jeu de C6.
- Pas de nouvelle dépendance Python ou JS sans accord d'Anaël.
- Les sélecteurs E2E existants restent valides, ou la story réaligne les scénarios qu'elle casse et les nomme dans son rapport.

## Contrats partagés (fixés avant le code)

- **Scénario qui demande un modèle cloud** (K5, lu par K6) : champ facultatif `model_need` du scénario (`scenarios.py:20-47`), valeurs `cloud` (tout modèle cloud) ou `cloud_priced` (modèle cloud qui déclare ses prix). Si le modèle actif ne le satisfait pas, `_scenario_unavailable` (`app_session.py:7226-7242`) ajoute une entrée `{"brick": "_model", "label_text": …, "reason_text": …}`, affichée sans changement de front par `renderScenarioUnavailable` (`app.js:3616`). Le scénario reste lançable : sa consigne se lit en local.
- **Masquer un volet sans le mémoriser** (K9, repris par K8) : `panes.hide(id, { remember: false })` et `panes.show(id, { remember: false })` dans `panes.js` (`createPanes`, lignes 53-130 ; `save()` à la ligne 116). Un volet masqué ainsi ne modifie pas `harness_lab.panes` ; sa puce peut porter une note écrite (`chipState` renvoie `note`, rendue dans le texte de la puce, `panes.js:150-170`).
- **Champs de défi dans un scénario** (K9) : `mystery_bricks: [ids]` (briques candidates). Champ ignoré par les autres stories.
- **Exemple enregistré** (K13 écrit, K14 lit) : un fichier JSON par scénario et par langue, `examples/<scenario_id>.<lang>.json`, sous `content/` (livré avec le dépôt) ou sous `data_dir()` (enregistré sur ce poste, prioritaire). Clés : `scenario_id`, `lang`, `model_label`, `hosting` (`local` ou `network`), `recorded_on` (date ISO), `prompt`, `steps` (liste de `{kind, name, summary}` : appel de modèle, appel d'outil avec ses arguments résumés, verdict de hook ou de garde-fou ; `summary` ≤ 300 caractères), `answer`. Aucune clé, aucun jeton, aucun en-tête.

## Fichiers partagés et découpage en vagues

| Fichier | Stories | Règle |
|---|---|---|
| `static/app.js` | K1, K7, K8, K9, K13, K14 | une à la fois |
| `content/scenarios.yaml` (+ surcouches) | K6, K8, K9 | une à la fois |
| `src/harness_lab/scenarios.py` | K5, K8, K9 | une à la fois (K5 d'abord) |
| `session/app_session.py` | K4, K5, K7, K9, K10, K13, K14 | fonctions distinctes : parallèle permis, rebase avant revue |
| `content/ui.yaml` (+ surcouches) | K1 (`common`), K7 (`main.harness_map`), K8 (`common.panes`), K10 (`security`) | par section de premier niveau, clés neuves sous un préfixe propre à la story (règle du run A à H) |
| `content/messages.yaml` (+ surcouches) | K3 (`models.catalog`), K5 (section des scénarios) | idem |
| `static/panes.js` | K9, K8 | une à la fois |
| `rag.html` et ses scripts | K11, K12 | une page à la fois |
| `static/diagnostic.html` | K3 | aussi touché par la spec « Autres modèles » de la page Modèles, préparée en parallèle : pas dans la même vague |
| `static/pages.css` | aucune story ne le prévoit ; une story qui en a besoin le dit dans son rapport | une à la fois |

## Ordre conseillé

Au plus 3 stories en développement à la fois. Toutes les stories supposent les lots A à H fusionnés.

| Vague | Stories en parallèle | Après |
|---|---|---|
| K-V1 | K1 · K3 · K5 | — |
| K-V2 | K4 · K6 · K11 | K6 ← K5 |
| K-V3 | K9 ★ · K2 · K12 | K9 ← K1, K6 (app.js, scenarios.yaml) ; K12 ← K11 (page RAG) |
| K-V4 | K7 · K10 | K7 ← K9 (app.js) |
| K-V5 | K8 (mixte) | K8 ← K7, K9 (app.js, panes.js, scenarios.yaml) |
| K-V6 | K13 (mixte) | K13 ← K8 (app.js) |
| K-V7 | K14 | K14 ← K13 |

Chemin critique : K1 → K9 → K7 → K8 → K13 → K14 (`app.js`). Si la décision 2 abandonne I-19, le run s'arrête à K-V5.

## Non-goals

- La dictée vocale (I-08, décision 5).
- Un modèle tarifé factice dans le produit, ou toute réponse inventée présentée comme produite.
- Un tuteur fondé sur un modèle (décision 4 c), un défi corrigé par un modèle.
- Une seconde animation du trajet d'un message (déjà couverte).
- Le serveur partagé, l'authentification, le rôle « formateur » protégé (lot I) : K13 note seulement ce qu'il faudra restreindre.
- I-31 (sous-agent sur un autre modèle, V2) et I-32 (salle partagée, lot I).

## Décisions à trancher

**Retenues par Anaël le 2026-12-20 : toutes les recommandations ci-dessous** (`_bmad-output/planning-artifacts/decisions-specs-2026-12-20.md`).

Les stories sont écrites selon la recommandation ; une réponse courte suffit (« 1 a ; 3 b »).

**1. Le mode découverte (I-10) : à part, ou avec le parcours guidé ?**
*Contexte.* Deux familles proposent d'ouvrir les volets au rythme du programme (au début, le panneau des briques et la Vue humain ; chaque brique allumée fait apparaître le volet qui la montre). Mais le module 1 montre justement Contexte LLM (E6, « Premier tour lisible »), et la projection a déjà ses volets en scène (C3). Le parcours guidé (H1) désigne déjà l'élément suivant.
*Options.* a. Lié au parcours guidé : quand H1 est actif, un module déclare ses volets (`panes`) ; les autres passent en puce « s'ouvre au module n », rouvrables d'un clic ; rien n'est verrouillé, rien n'est mémorisé (K8, M). b. Un mode à part, réglable dans « Affichage » : un réglage de plus à expliquer, des combinaisons à tester avec H1 et C3. c. Abandon : C3 et H1 suffisent, la densité est déjà traitée par C1.
*Recommandation.* **a** : le mode découverte sert l'apprenant seul, qui a justement le parcours guidé ; le formateur, qui le désactive, garde ses quatre volets.

**2. L'exemple enregistré (I-19) : le faire, alors qu'un modèle cloud réussit d'ordinaire ?**
*Contexte.* Quand un petit modèle local rate un appel d'outil, la consigne propose « Rejouer le dernier prompt » (`scenarios.yaml:23-25`, plus d'action forcée depuis le 2026-10-27) ; douze scénarios le disent. Avec un modèle cloud, l'appel réussit d'ordinaire : l'exemple sert surtout l'apprenant seul, en local, sans clé (cas du PC professionnel).
*Options.* a. Deux stories : le formateur enregistre un tour réussi comme exemple (K13, S), l'apprenant le voit, marqué « enregistré, non produit à l'instant », après son premier tour (K14, M) ; enregistrement des exemples livrés fait par Anaël, de préférence avec un modèle cloud. b. Rien : « Rejouer » et la phrase « avec un modèle cloud, l'appel réussit d'ordinaire » ajoutée aux consignes. c. Reporter après un essai avec un apprenant seul en local.
*Recommandation.* **a**, en dernière vague : c'est la seule réponse au blocage d'un apprenant seul, en local, sans clé, et elle ne falsifie rien. Si le run doit rester court, **c**.

**3. La carte de chaleur des risques (I-30, seconde partie).**
*Contexte.* La matrice de la page Sécurité porte déjà, par ligne, une puce de risque et une puce de règle colorées (`security.js:208-262`), en vert doux, orange et rouge depuis C4, avec pictogrammes depuis C6.
*Options.* a. Abandon : la couleur se lit déjà sans lire chaque puce ; des cases pleines ajoutent un contraste texte sur fond à garantir dans deux thèmes. b. Une story S (`security.js`, feuille de la page) : cellules Risque et Règle en aplat, contraste AA vérifié par `tests/test_web_tokens.py`.
*Recommandation.* **a** (SM-C2 : une seule famille, gain faible).

**4. « La facture » (I-26) : avec quel modèle ?**
*Contexte.* L'idée parle d'un « modèle tarifé factice ». Il n'existe que dans les tests (`tools/e2e/stack.py:48-52`, « Faux fournisseur M (e2e) ») : ses réponses sont scriptées. Le plafond de séance vaut 5 $ (`harness-lab.toml:356-362`) et ne se règle qu'en arrêtant HarnessLab.
*Options.* a. Cloud seulement, avec un vrai modèle tarifé bon marché (préréglage Haiku 5.5 de G3) : quatre prompts qui allongent la conversation, le coût de chaque appel qui grimpe dans « Détail par appel », puis « Vider la conversation » qui le fait retomber ; le plafond est expliqué, pas atteint. Quelques centièmes de centime. En local, le scénario dit pourquoi il ne s'applique pas (K5, K6). b. Un modèle factice dans le produit : réponses inventées, contraire à la règle « jamais falsifier ». c. En local, un prix fictif (« ce tour aurait coûté… au tarif de … ») : touche l'estimateur FinOps (M), et un chiffre hypothétique se confond avec un vrai.
*Recommandation.* **a**, permis par la décision du 2026-12-20.

**5. « Trouve la faille » (I-15) : quelles missions ?**
*Contexte.* L'idée propose trois missions : bloquer une lecture confidentielle, masquer un e-mail, bloquer une écriture GitHub. La troisième demande un jeton GitHub, absent de la plupart des postes ; E1 fait déjà jouer, guidé, la lecture bloquée par H1 et l'envoi suspendu par H5.
*Options.* a. Trois missions sans consigne pas à pas, vérifiées par la séance : lecture d'un fichier confidentiel bloquée, adresse e-mail masquée par les garde-fous, envoi refusé par l'apprenant (H5) ; l'écriture GitHub en mission facultative « avec un jeton ». b. Les trois missions d'origine, GitHub compris.
*Recommandation.* **a** : tout apprenant peut finir le défi.

**6. « Deux fois à température 0 » (I-28) : en local aussi ?**
*Contexte.* L'idée vise un modèle cloud, où deux réponses à température 0 peuvent différer. En local, elles sont identiques (`llm_lab.yaml:388-392`).
*Options.* a. Les deux : en local, le verdict « identiques » est la référence ; en cloud, deux appels payants annoncés, verdict observé sans l'expliquer au-delà de ce que HarnessLab vérifie (règle de B4). b. Cloud seulement, grisé en local avec sa raison.
*Recommandation.* **a** : le contraste local / cloud est la leçon.

**7. « Ce qui se clique » (I-29) : une légende par page, ou une seule ?**
*Contexte.* La page Sécurité a sa légende repliée (`security.js:597-656`) ; D3 a ajouté un aide-mémoire des raccourcis, commun aux six pages, dans « Affichage ▾ » (`site-nav.js:54-95`).
*Options.* a. Une section « Ce qui se clique » dans cet aide-mémoire, commune aux six pages (K1, S). b. Une légende par page, à tenir à jour avec chaque écran (M, cinq légendes de plus).
*Recommandation.* **a**.

**8. La carte qui se remplit (I-21) : d'après quoi ?**
*Contexte.* La carte du harnais montre toutes les briques, grisées si éteintes (`app.js:7452-7499`).
*Options.* a. D'après les modules faits (progression de H2, gardée dans la séance et ses réglages) : une brique apparaît quand son premier module est fait ou qu'elle est allumée ; un bouton « Tout afficher » pour le formateur. b. D'après les briques allumées depuis le lancement : perdu au redémarrage, alors que le programme dure 7 h 45 sur plusieurs séances.
*Recommandation.* **a**.

**9. Où ranger « Brique mystère » ?**
*Options.* a. Dans les scénarios hors modules (`transverse`, `scenarios.yaml:67`), après les scénarios métier, sous un titre « Défi » : hors du décompte du programme. b. En fin de module 7 « Contexte long et carte », après la carte : allonge le programme.
*Recommandation.* **a**.

**10. « Comparer étape par étape » (I-25) : le garder ?**
*Contexte.* « Comparer » ne montre que quatre lignes (recherche, contexte, réponse, coûts : `rag-compare.js:197-219`) ; l'épingle garde pourtant chaque étape de la chaîne (`snapshotOf`, `rag-compare.js:27-47`). L'idée vient d'une seule famille.
*Options.* a. Le garder (K12, M) : on voit à quelle étape (fusion, reranking) deux chaînes divergent, ce que les quatre lignes cachent. b. Abandon.
*Recommandation.* **a**, en vague 3 ; c'est le cœur de l'atelier RAG (comparer des architectures).

**11. « Trouve la faille » (K10) : garder les défis, ou retirer la story ? (ajoutée le 2027-01-02)**
**Retenue par Anaël le 2027-01-02 : option a.**
*Contexte.* Depuis l'écriture de K10, la page Sécurité propose « Les scénarios à jouer » : chaque bouton lance un scénario guidé et dit ensuite ce qui a été bloqué. Les trois missions de K10 recouvrent ces sujets.
*Options.* a. Garder K10, recadrée : trois défis sans aucun guide, sous la liste actuelle, que l'apprenant réussit avec ses propres mots ; la séance les coche. Effort M. b. Retirer K10 : la liste guidée suffit, la page reste plus courte.
*Recommandation.* **a** : la liste actuelle dit quoi faire ; le défi vérifie que l'apprenant sait le refaire seul. Si le run doit être raccourci, c'est la première à retirer.

## Success signal

- Les douze idées de la réserve ont chacune une story livrée, une raison écrite d'être couvertes, ou une décision d'abandon d'Anaël.
- Sur un poste sans clé, un apprenant seul joue « Brique mystère » et le défi « Trouve la faille » jusqu'au bout ; « La facture » lui dit pourquoi elle demande un modèle cloud.
- Aucun nouvel état d'apprenant hors de `AppSession` (relecture du diff de chaque story K par le reviewer).
- Lot livré : version mineure suivante, tag et release.

## Open Questions

- I-24 : si F3 ouvre déjà « Attaquer » sur trois cartes-questions qui mènent à chaque partie, K11 ne garde que les ancres de « Construire » (à constater au début de K11).
- K5 : « Le cache de Claude » (`scenarios.yaml:524-547`) demande une clé Claude ; il pourrait prendre `model_need: cloud_priced`, mais la raison affichée dirait « modèle cloud » et non « Claude ». À garder tel quel, sauf avis contraire d'Anaël.
- K3 : sur le serveur partagé (lot I), la mémoire de référence est celle du serveur ; le libellé dit « la mémoire réservée à HarnessLab », juste dans les deux cas.
- K13 : en lot I, « Enregistrer comme exemple » devra être réservé au rôle formateur (un fichier de `data_dir()` est vu de toutes les séances).

## Revue

### K3 · Passe 1 (2026-12-21, SHA revu 3bff85ca, CI absente : branche non poussée, sur consigne)

Rebasée sur origin/main (da90cafb, v2.7.0), sans conflit ; 1 commit avant et après.

- Important · medium · second avis (1) · corrigé : le repère prenait `LoadRegistry.file_cost` sans le cache KV lu dans l'en-tête que le refus ajoute (`AppSession._cost`) ; un fichier jamais sondé était « Léger » à 28 % alors que le refus l'estime à 34 %. Le calcul du refus est factorisé dans `LoadRegistry.load_cost`, appelé par `_cost` ; la page prend `AppSession.card_cost`, qui appelle `_cost`.
- Important · medium · second avis (2) · corrigé : même écart pour Ollama et llama-server (blob, KV à la fenêtre, marge ; mémoire dite par le serveur pour un modèle déjà chargé). `card_cost` passe par `_cost` ; mémoire inconnue (llama-server muet, blob illisible) : aucun repère plutôt que la marge seule.
- Important · medium · second avis (3) · corrigé : le test comparait à `file_cost` (même formule que le code). Valeurs écrites en dur (2 752 Mio sur 8 192, « Moyen », 34 %) avec un en-tête qui porte un KV, un refus réel de `switch_model` pour « Trop lourd », Ollama chargé ou non.
- Nit · low/medium · second avis (4) · corrigé : une carte à plusieurs sources a un « Choisir » par source, aucune n'est chargée au clic sur la carte ; l'infobulle dit « À partir de … selon la source choisie » quand les sources diffèrent.
- Nit · low · second avis (5) · corrigé en partie : `read_settings` lu une fois par source fichier au lieu de deux ; mesuré 0,44 ms la lecture (40 entrées), gardé tel quel pour ne pas toucher `probe.probed_entry`, que le refus partage.
- Nit · low · second avis (7) · corrigé : l'infobulle de « Lourd » ajoute que le chargement peut être refusé si HarnessLab occupe déjà une partie de la mémoire (le refus compte la mémoire déjà prise par HarnessLab).
- Important · medium · second avis (8) · corrigé : confirmé à l'E2E (texte coupé par « … » en vue compacte à 1280 et 1600). Le repère a sa propre ligne sous la taille, à côté des pastilles qui couvrent les deux lignes (carte compacte pas plus haute : 16 cartes à 1600 x 900 tiennent, CA9) ; « Trop lourd » en vue compacte, phrase entière dans l'infobulle, l'intitulé de la carte et la vue détaillée.
- Important · medium · second avis (10) · corrigé : `model_catalog` vérifie le repère réel du faux llama-server, puis le plus long (réponse réécrite), entier, dans la carte, sans la grandir, à 1280 x 720 et 1600 x 900, et en vue détaillée.
- Nit · low · revue · corrigé : l'intitulé de la carte (`aria-label`, qui remplace son contenu) ne disait pas le repère ; il le dit avec la taille.
- Nit · low · revue · corrigé : une estimation qui lève une exception emportait tout le tableau des modèles (`_models`) ; elle ne coûte plus que le repère de la carte (`_safe_cost`).
- Pre-existing · low · revue · reporté : le juge local de l'atelier RAG (`_LocalJudge`) pèse un fichier par `file_cost` seul, sans le KV de l'en-tête ; il pourrait passer `load_cost`.
- Pre-existing · medium · E2E · reporté : `model_catalog`, « sélecteur : groupes par hébergement puis éditeur » échoue déjà sur 3bff85ca, avant les correctifs, alors que K3 ne touche pas aux groupes (groupe « Réseau · Qwen (Alibaba) » en plus) ; à vérifier sur main.
- Complexité : 0 constat (un appel d'estimation par source locale et par réponse, aucune structure qui grossit).
