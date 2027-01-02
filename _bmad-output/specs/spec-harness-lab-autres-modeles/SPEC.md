---
id: SPEC-harness-lab-autres-modeles
status: 'réalignée le 2027-01-02, J1 à J7, J12 à J14 et J16 livrées ; décisions D1 à D9 tranchées le 2026-12-19, décision « cloud seulement » du 2026-12-20 intégrée ; quatre décisions nouvelles retenues le 2026-12-20 (recommandations)'
created: '2026-12-20'
companions:
  - stories.yaml
  - cadrage-autres-modeles.md
sources:
  - cadrage-autres-modeles.md (copie du cadrage de la branche claude/hopeful-clarke-20c5c5, commit e72655f8, `_bmad-output/planning-artifacts/spec-autres-modeles.md`)
  - décision d'Anaël du 2026-12-20 (une fonction peut marcher seulement avec des modèles cloud)
  - _bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml (A3, C3, C5, C6, D1, G3, G4)
  - chore/etat-run-2026-12-19:_bmad-output/implementation-artifacts/run-autonome.md (table des fichiers, règles des fichiers partagés)
  - code relu sur origin/main b716c6a0 (2026-12-20)
context:
  - _bmad-output/planning-artifacts/architecture/architecture-agentic-harness-training-demo-2026-09-23/ARCHITECTURE-SPINE.md (AD-8, AD-15, AD-20, AD-21, AD-22)
  - _bmad-output/implementation-artifacts/deferred-work.md (lot I, serveur partagé)
---

> **Contrat canonique.** Ce SPEC et `stories.yaml` disent quoi construire, tester et valider pour le lot J. Le cadrage (`cadrage-autres-modeles.md`) donne l'inventaire des modèles, les règles du « modèle actif », les tableaux des fournisseurs et des variantes de compression, et les décisions D1 à D9 : chaque story le cite par paragraphe (§ 1 à § 7). Ses identifiants AM-1 à AM-12d deviennent J1 à J16 (table ci-dessous). Les décisions tranchées ne se rouvrent pas ici ; ce qui les touche est en « Décisions à trancher ».

# Lot J : page Modèles en deux onglets, « LLM » et « Autres modèles »

## Réalignement du 2027-01-02

Les fiches ont été relues contre `main` de1f3e4e (v2.11.0, plus le lot V), en supposant la PR #443 fusionnée. Chaque fiche touchée porte un champ `realignment`, qui l'emporte sur son texte d'origine et se transmet avec elle à l'agent. Les numéros de ligne de ce SPEC sont périmés : chercher le symbole nommé. L'ordre de reprise est dans `_bmad-output/implementation-artifacts/run-autonome-j-q-2026-12-20.md`, « Réalignement du 2027-01-02 ».

**Livrées :** J1 à J7, J12 à J14, J16. **Restent :** J8 à J11 et J15.

- **Panneau des briques** : une ligne par brique et un tiroir (S17), plus de carte dépliée. La ligne porte l'état et ce qui bloque ; les choix, explications et coûts sont dans le tiroir (`app.js`, `brickLine` et `brickDetail`). Partout où ce SPEC dit « la carte » d'une brique, lire « le tiroir ».
- **Page Modèles** : lignes et tiroirs aussi (S19, S20) ; `#cloud-warning` s'ouvre depuis un tiroir.
- **Modèle actif** : S15 a ajouté la catégorie `guardrail` (contrat 3 corrigé ci-dessous).
- **J11 ne dépend plus de J15**, dont elle ne partageait que des fichiers.
- **J15** : LLMLingua-2 écarté par le banc J13. Ne reste que le petit modèle de mesure, qui attend une mesure d'Anaël.
- **Décision 4 et Q8** : pas de contradiction. J9 sert la brique ; Q8 ouvre l'atelier après la recette de J9 et J10, ce que la recommandation de la décision 4 prévoyait.

Ordre restant : J8 validée → J9 → J10 → J11 ; J15 à part, si la mesure la retient.

## Why

La page Modèles ne montre que les LLM. Les autres modèles que charge HarnessLab (embedding, reranking, classifieur de décision, classifieurs des garde-fous) sont déclarés à trois endroits et se téléchargent depuis quatre écrans. L'apprenant ne voit nulle part ce qui tourne sur son poste, ni ce que coûterait un autre choix. Pédagogie visée : **un harnais, ce n'est pas un modèle, c'est une dizaine de modèles, chacun à son rôle.** L'onglet les montre par catégorie, avec le rôle, la brique qui s'en sert, la mémoire prise et le coût d'un changement. Le lot ajoute le choix du modèle actif par catégorie, l'embedding cloud (pour économiser la RAM en partage d'écran et préparer le serveur partagé), et des variantes de compression à comparer.

## Décisions appliquées

| N° | Décision (cadrage § 7, 2026-12-19) | Effet sur le lot |
|---|---|---|
| D1 | **A** : le modèle actif ne vaut que pour la brique ; l'atelier RAG garde son choix par expérience. | J5, J6 ; l'atelier n'est pas touché. |
| D2 | **A** : pas de catégorie « Retrieval » ; la carte d'un embedding dit « sert à la recherche (retrieval) ». | J1, J4. |
| D3 | **A** : catégorie « Compression » montrée, avec une carte « Compression par règles, sans modèle ». | J1, J4 ; complétée par D9. |
| D4 | **A** : les boutons de téléchargement restent où le besoin apparaît, branchés sur le même état, avec un lien vers l'onglet. | J7. |
| D5 | **A** : garde-fous montrés et téléchargeables depuis l'onglet, sans choix d'un autre classifieur. | J2. |
| D6 | **A** : pas de reranking cloud dans ce lot. | **Rouverte** par la décision du 2026-12-20 : voir Décision à trancher 1. J11 est écrite selon la recommandation, derrière un point de contrôle. |
| D7 | **B** : l'embedding cloud indexe tout, sauf les documents à audience restreinte (`audience` autre que `all`). | J9, J10. |
| D8 | **A** : lot local d'abord (J1 à J7, J12), puis cloud (J8 à J11). | Gardée ; voir Décision à trancher 2 (amendement d'architecture avancé). |
| D9 | **A** : lot compression complet, après le lot local, banc en premier. | J13 à J16 ; J13 en vague V0. |
| 2026-12-20 | **Une fonction peut marcher seulement avec des modèles cloud** (serveur partagé du lot I à venir ; Anaël utilise surtout le cloud en partage d'écran). Le local reste valorisé ; rien ne sort du poste sans le dire. | Champ `hosting` de chaque story ; règles « Cloud seulement » ci-dessous ; Décisions à trancher 1 et 3. |

## Correspondance des identifiants

| Cadrage | Lot J | Hébergement | | Cadrage | Lot J | Hébergement |
|---|---|---|---|---|---|---|
| AM-1 | J1 | local | | AM-9 | J10 | cloud seulement |
| AM-2 | J2 | local | | AM-10 | J11 | cloud seulement |
| AM-3 | J3 | les deux (interface) | | AM-11 | J12 | les deux (doc) |
| AM-4 | J4 | les deux | | AM-12a | J13 | local (banc) |
| AM-5 | J5 | local | | AM-12b | J14 | les deux (surprise : local ; abstractive : les deux) |
| AM-6 | J6 | local | | AM-12c | J15 | local |
| AM-8 (amendement) | J8 | cloud (doc) | | AM-12d | J16 | les deux |
| AM-8 (code) | J9 | cloud seulement | | | | |
| AM-7 | J7 | local | | | | |

Le lot J de ce SPEC n'a pas de lien avec le « lot J » de septembre 2026 cité dans quelques commentaires du code (`harness-lab.toml:305`, `config.py:224`) ; voir Open Questions.

## Epics

Un epic par lot de livraison, chacun livrable seul.

### Lot J-local : l'onglet et le modèle actif, tout en local (J1 à J7, J12)

- **intent :** L'apprenant ouvre Modèles > Autres modèles et voit, par catégorie, chaque modèle non LLM : rôle, qui s'en sert, taille, RAM, licence, état. Il télécharge depuis la carte ou depuis la brique, avec le même état partout, et change le reranker, le classifieur de décision ou l'embedding de la brique en voyant d'abord la conséquence.
- **success :** Poste neuf : l'onglet liste les modèles de l'inventaire (cadrage § 1 : n° 1 à 3 et 5 à 10, fastembed seulement s'il est réglé) en 5 catégories, l'API de décision d'OpenRouter comme entrée cloud, et une carte « Compression par règles, sans modèle ». Le classifieur de toxicité ne se télécharge plus en silence. Changer d'embedding rend la brique RAG indisponible jusqu'à la reconstruction de l'index, proposée dans la même carte avec sa durée estimée. Lien `/diagnostic#autres-modeles` ouvert depuis la carte RAG.
- **stories :** J1 à J7, J12.

### Lot J-cloud : embedding et reranking hors du poste (J8 à J11)

- **intent :** Avec une clé de fournisseur déjà déclaré, la brique RAG peut chercher par un embedding cloud, sans charger de modèle local, après un avertissement chiffré de ce qui part (tout le corpus, puis chaque question).
- **success :** Mistral, Google ou OpenAI choisi comme embedding de la brique : l'index se reconstruit après confirmation (« N extraits, X Mo de texte, vers <fournisseur> »), les documents à audience restreinte n'y entrent pas et la carte le dit, chaque requête laisse un `outbound_request` dans la trace et son coût dans la dépense de la séance. Sans clé : brique indisponible avec la raison, jamais de retour silencieux au local.
- **stories :** J8 à J11.

### Lot J-compression : quatre façons de compresser, comparées (J13 à J16)

- **intent :** La brique Compression propose, en plus des règles de Headroom, une compression par surprise (un LLM qui mesure au lieu de générer), une compression par classifieur (si le banc la retient) et un résumé par le LLM actif ; une vue « Comparer » passe le même texte par chaque variante.
- **success :** Sur un résultat d'outil français, « Comparer » montre côte à côte le texte obtenu, les tokens avant et après, le taux, la durée et la RAM ajoutée de chaque variante disponible ; une variante indisponible dit pourquoi (« demande un modèle local chargé dans HarnessLab », « demande un modèle cloud actif »…).
- **stories :** J13 à J16.

## Contrats partagés (fixés avant le code)

1. **Registre (J1)** : `GET /api/other_models` rend
   `{"categories": [{"id", "label_text", "count"}], "models": [OtherModel], "undeclared": [{"path", "role", "size_mb"}]}`.
   `OtherModel` : `key` (`<catégorie>:<id>`, unique), `category` (`embedding` | `reranking` | `decision` | `guardrail` | `compression`), `name_text`, `publisher_text`, `role_text`, `used_by` (liste de `{"where": "brick" | "rag_lab", "label_text"}`), `files_mb`, `ram_mb`, `ram_source` (`target` | `dev` | `null`), `license`, `hosting` (`local` | `cloud`), `provider_text` (cloud), `state` (`active` | `available` | `to_download` | `downloading` | `unavailable`), `reason_text`, `download_target` (ou `null`), `activable` (booléen, `false` jusqu'à J5), `declared` (booléen). Ajoutés depuis : `consequence_text` et `rebuild_index` (J6), `key_env` (Z4), `price_text` et `warning` (J9), `consented` (J10, booléen : avertissement déjà confirmé dans la séance). Les textes viennent de `content/` (clés `other_models.*`), jamais du front. Chaque story qui ajoute une sorte de modèle passe par ce registre.
2. **Cibles de téléchargement** : existantes `rag_embedding`, `rag_reranker`, `rag_lab_embedding:<id>`, `rag_lab_reranker:<id>`, `rag_lab_decision:<id>` (`app_session.py:7578-7626`) ; nouvelles `guardrail:<id>` (J2) et `compression:<id>` (J15). Une seule route : `POST /api/intentions/download_model` (`web/app.py:1837`).
3. **Modèle actif** : `settings.json` → `active_models.{embedding|reranking|decision|compression}`, écrit par `SettingWrite(key="active_models", value={...}, merge=True)` (`session/effects.py:45-55`, `apply_setting`). Sans valeur, la déclaration de `harness-lab.toml` vaut. `guardrail_injection` est écrit depuis S15 (catégorie `guardrail` de `select_other_model`, `session/active_models.py`) ; `guardrail_toxicity` reste réservé (D5). Intention : `POST /api/intentions/select_other_model` `{category, id}`, classe (b) : acceptée en `idle` seulement, budget mémoire contrôlé avant de libérer l'ancien modèle (AD-8, `LoadRegistry.check_component`).
4. **Onglet** : ancre `#autres-modeles` (l'onglet LLM n'a pas d'ancre ou `#llm`) ; composant d'onglets commun livré par **C5** ; projection de **C3** respectée ; pictogrammes de **C6** ; raison des options grisées par `reasons.js` (`setUnavailable`, livré par **D1**).
5. **Textes** : clés neuves sous `diagnostic.other_models.*` (onglet, cartes, filtres) et `other_models.*` dans `messages.yaml` (raisons, conséquences) ; surcouches `content/i18n/{en,de}/` dans la même story. Une story qui ajoute des textes neufs les range sous un sous-préfixe qui lui est propre (`diagnostic.other_models.j4_…` n'est pas exigé : un sous-préfixe par story suffit, par exemple `other_models.active.*` pour J5).
6. **Cloud** (J9 à J11) : une entrée `[[cloud.embeddings]]` ou `[[cloud.rerankers]]` hérite d'un `provider_id` de `[[cloud.providers]]` comme `[[cloud.models]]`, et déclare `id`, `model`, `dims` (embedding), `max_tokens`, `pricing` (`input_usd_per_mtok`, `checked`). La clé `provider:<id>` d'`api_keys.json` sert et ne part que vers son fournisseur (AD-20). Tout appel passe par `net` (AD-15).

## Cloud seulement et serveur partagé (décision du 2026-12-20)

- **Chaque story dit son hébergement** (champ `hosting` de `stories.yaml`) : `local`, `cloud seulement` ou `les deux`.
- **Une option cloud seulement, sur un poste où elle ne peut pas servir** (pas de clé, fournisseur désactivé, LLM actif local quand la variante demande un LLM cloud) reste visible, grisée par `aria-disabled`, avec sa raison **écrite à côté** (`reasons.js`, règle D1 et « aucune information au seul survol ») : par exemple « Demande une clé Mistral AI : à saisir dans l'onglet LLM, carte du fournisseur. » L'inverse vaut aussi : une option local seulement (compression par surprise) dit pourquoi elle est grisée quand le LLM actif est cloud.
- **Rien ne sort du poste sans le dire** : avertissement chiffré avant le premier envoi (J10), coût estimé affiché avant une indexation cloud, `outbound_request` dans la trace, dépense comptée dans la séance.
- **L'exigence « CPU seulement, PC 16 Go » ne bloque plus une fonction qui n'a de sens qu'en cloud**, mais toute fonction locale existante reste locale et le reste par défaut : sans clé, l'application se comporte comme avant le lot.
- **Préparer le lot I sans le faire** : clés côté serveur seulement (`api_keys.json`, jamais renvoyées au navigateur, jamais dans `settings.json`) ; toute dépense cloud passe par le compteur FinOps unique de la séance et son plafond (`[finops] max_session_usd`), pour qu'un budget global du serveur le remplace sans toucher aux stories ; `active_models` vit à côté de `selected_model` dans `settings.json` et suivra son sort (réglage de l'opérateur ou par personne, à décider au lot I).

## Constraints

- Textes d'interface en français ; surcouches `content/i18n/{en,de}/`, mêmes clés, dans la même story (`config.content_file`).
- Aucune fenêtre modale sur la zone de démonstration ; la confirmation d'un modèle cloud reprend le dialogue d'avertissement existant (`#cloud-warning`, `diagnostic.html:316-323`), focus sur « Annuler » (D2 de l'audit).
- Couleurs par jetons de `tokens.css` seulement (`ok-soft` de C4 pour « Actif »).
- Le PC cible a 16 Go et pas de GPU : chaque modèle local nouveau déclare sa RAM mesurée et passe par le budget (AD-8) ; un refus est chiffré et garde l'ancien modèle.
- Pas de nouvelle dépendance Python ou JS sans accord d'Anaël. Le banc J13 peut utiliser `uv run --with …` hors du projet ; J15 n'utilise que `onnxruntime` et `tokenizers` (déjà requis par les extras `guardrails` et `decision`).
- Fait externe (offre d'un fournisseur, prix, licence, taille d'un modèle) : relu à la source le jour de la story, date dans `checked` ou dans un commentaire ; sinon, ne pas l'écrire.
- Le script de la page Modèles est en ligne dans `diagnostic.html` (≈ 1 900 lignes, `diagnostic.html:325-2239`) : **le code du nouvel onglet va dans un module à part** (`static/other-models.js`), la page ne gagne que l'inclusion et les conteneurs.
- `app_session.py` fait 15 649 lignes : la logique du registre et du modèle actif va dans des modules à part (`models/other_models.py`, `session/active_models.py` si J5 en a besoin), `app_session.py` ne gagne que l'appel.
- Les sélecteurs E2E existants restent valides, ou la story réaligne les scénarios qu'elle casse et les nomme dans son rapport.

## Fichiers partagés avec les lots A à H (risque de conflit)

Le run du lot J part **après** la fin des lots A à H : pas de conflit de branche, mais des numéros de ligne qui bougent et des contrats à reprendre. Lignes de ce SPEC relevées sur `origin/main` b716c6a0 (2026-12-20) : chaque story les relit au départ.

| Fichier | Stories A à H qui le changent | Ce que le lot J en attend | Risque |
|---|---|---|---|
| `web/static/diagnostic.html` | A3 (accueil, fusionnée), B5, C4 (fusionnées), D1 (fusionnée), C3 (projection), C5 (styles en ligne sortis, onglets communs), C6 (pictogrammes « 🛠️ », « 💻 », « ☁️ »), G3 (alerte d'ancienneté des prix) | J3 pose les onglets sur la page après C5 et C3 ; J4 n'ajoute qu'une inclusion | **Élevé** : J3 relit la page entière ; si C5 n'a livré qu'un style d'onglets (pas de script), J3 écrit le changement d'onglet dans `other-models.js` sur le modèle de `rag.js:2181-2226`, sans toucher `rag.js`. |
| `web/static/pages.css` | C3, C5, C6, D3 | J3, J4 : rien dans `pages.css`, styles neufs dans `other-models.css` | Faible. |
| `web/static/app.js` | A1, A2, A4, C1, C2, C3, C6, D1 à D3, E3, H1 | J7, J16 seulement | Moyen : carte RAG (`app.js:1502`, `1559`) et carte Garde-fous (`app.js:1687`) déplacées par C6 et H1. |
| `web/static/rag.js` | A5, D1, F2, F3 | J7 (`rag.js:431`) | Faible. |
| `content/ui.yaml` (`diagnostic`, `models`) et surcouches | A3, B2, B5, C6, G3 | Clés neuves sous `diagnostic.other_models.*` | Faible (règle par section et préfixe propre). |
| `harness-lab.toml` | A3 (`[models] starter`), G3 (prix, `checked`) | J2, J9, J11, J15 | Moyen : G3 change les prix des `[[cloud.models]]` ; J9 reprend son format `checked`. |
| `config.py` | A3, B3 | J2, J5, J9, J15 | Moyen. |
| `session/app_session.py` | D2 (annulation côté séance), H2, H4, H5 (état de séance) | J2, J5, J6, J10, J14 | Moyen : J5 range `active_models` comme `selected_model`, pas dans l'état de séance de H2 à H5. |
| `tests/test_web_app.py:120` | C3 (projection sur six pages) | J3 ajoute le test de l'onglet | Faible. |
| `tools/e2e/run_e2e.py` | presque toutes | J3, J4, J6, J7, J16 | Moyen : scénarios à réaligner nommés par story. |
| G4 (fiches d'état de l'art) | « choix du modèle et effort » | J12 peut renvoyer à cette fiche | Aucun. |

## Ordre conseillé (vagues par fichiers touchés)

Au plus 3 stories en développement à la fois. Deux stories d'une même vague ne touchent aucun fichier source commun.

| Vague | Stories en parallèle | Après |
|---|---|---|
| V0 | J1 · J3 · J13 (mixte) | J3 ← C3, C5, C6 (lots A à H fusionnés) |
| V0b | J8 (mixte, doc) | sur une place libre ; validation d'Anaël pendant le lot local |
| V1 | J4 · J2 | J4 ← J1, J3 ; J2 ← J1 |
| V2 | J5 · J7 | J5 ← J4, J2 (`other_models.py`) ; J7 ← J4, J2 |
| V3 | J6 ★ | J6 ← J5 |
| V4 | J9 ★ · J14 | J9 ← J6, J8 validé ; J14 ← J6, J13 |
| V5 | J10 · J12 | J10 ← J9, J14 (`app_session.py`) ; J12 ← J7 |
| V6 | J15 · J16 | J15 ← J14, J13, J9 (`config.py`, toml) ; J16 ← J14, J7 (`app.js`) |
| V7 | J11 (mixte) | J11 ← J10 (J15 retirée le 2027-01-02) |

Versions : lot J-local livré → version mineure suivante ; puis une mineure par lot (cloud, compression), tag annoté et release GitHub. Chemin critique : J1 → J4 → J5 → J6 → J9 → J10 → J11 (7 stories).

## Non-goals

- Choisir un autre classifieur pour un garde-fou (D5 B, faute de banc de calibration).
- Des équivalents cloud des garde-fous (API de modération de Mistral ou d'OpenAI) : à cadrer plus tard ; aucune story ici.
- Une catégorie « Moteurs de recherche » (D2 B).
- Activer Kompress de Headroom, qui demande torch (D3 C).
- Proposer l'embedding cloud dans l'atelier RAG : c'est Q8 (spec `v2-modeles-donnees`), après la recette de J9 et J10 (Décision 4).
- Le serveur partagé : authentification, séances séparées, clés par personne, budget global (lot I).

## Success signal

- Un apprenant répond à « combien de modèles tournent dans ce harnais, et à quoi sert chacun ? » en lisant l'onglet, sans aide.
- Anaël, en partage d'écran avec un LLM cloud, fait tourner la brique RAG sans aucun modèle local chargé (embedding cloud ; reranking cloud selon la Décision 1), et la dépense de la séance montre ce que l'indexation a coûté.
- Chaque lot livré a son numéro de version, son tag et sa release.

## Décisions à trancher

**Retenues par Anaël le 2026-12-20 : toutes les recommandations ci-dessous** (`_bmad-output/planning-artifacts/decisions-specs-2026-12-20.md`).

**1. Reranking cloud : la décision D6 est-elle à revoir ?**
*Contexte.* Le 2026-12-19, D6 A a reporté le reranking cloud : aucun fournisseur déclaré n'en propose, et le besoin venait du serveur partagé, pas encore décidé. Le 2026-12-20, vous avez accepté les fonctions cloud seulement, en prévoyant ce serveur et parce que vous utilisez surtout le cloud en partage d'écran. Or le reranker local prend 740 Mo de RAM (`[rag.reranker] measured_rss_mb`) : avec un LLM et un embedding cloud, c'est le seul modèle local qui resterait chargé pour la brique RAG.
*Question.* Faut-il un reranking cloud dans ce lot, et par quel moyen ?
- A. Garder D6 A : pas de reranking cloud. *Conséquence* : en partage d'écran, le reranking reste local (740 Mo) ou désactivé.
- B. Déclarer un fournisseur de reranking (Cohere, Voyage AI ou Jina AI, conditions à relire). *Conséquence* : un nouvel hôte autorisé, une nouvelle clé à créer, une nouvelle politique de données à relire, et une recette qui demande cette clé.
- C. Reranking par le LLM cloud actif : il note les 8 extraits candidats dans un seul appel, sans nouvel hôte ni nouvelle clé. *Conséquence* : environ 1 500 tokens d'entrée de plus par tour (8 extraits de 700 caractères au plus), payés au prix du modèle actif ; plus lent qu'un vrai reranker ; option grisée avec sa raison quand le LLM actif est local. Pédagogie : « un LLM peut aussi trier ».
- **Recommandation : C dans ce lot, B au lot I.** C se recette avec les clés que vous avez déjà, ne touche ni la liste des hôtes ni les conditions d'un nouveau fournisseur, et retire les 740 Mo en partage d'écran. J11 est écrite pour C, avec un point de contrôle avant le code ; si vous gardez A, J11 sort du run sans rien casser.

**2. L'ordre des lots (D8) avec la règle « cloud seulement ».**
*Contexte.* D8 A met le lot cloud après le lot local, parce qu'il faut d'abord un amendement d'architecture et des clés réelles pour la recette. Votre décision du 2026-12-20 rend le cloud plus prioritaire, mais l'embedding cloud (J9) dépend de toute façon du registre (J1), du modèle actif (J5) et de la reconstruction d'index (J6).
*Question.* Faut-il avancer le lot cloud ?
- A. Garder D8 A tel quel.
- B. Garder D8 A, mais écrire l'amendement d'architecture (J8, texte seulement) dès la première vague, pour que vous le validiez pendant le lot local et que J9 parte sans attente.
- C. Le cloud d'abord. *Conséquence* : impossible sans refaire J1, J5 et J6 dans un ordre bancal ; aucun gain réel.
- **Recommandation : B.** Même ordre de code, mais votre validation n'est plus sur le chemin critique. Les vagues ci-dessus suivent B (J8 en V0b).

**3. La compression « par surprise » quand le LLM actif est cloud.**
*Contexte.* Cette variante (D9) demande les probabilités de chaque token du texte : seul un modèle chargé dans HarnessLab (GGUF en processus) les donne. À notre connaissance, les API cloud, Ollama et llama-server ne les rendent pas pour le texte d'entrée (J13 le vérifie). Or vous utilisez surtout un LLM cloud : la variante la plus démonstrative serait grisée dans votre usage courant.
*Question.* Que faire quand le LLM actif n'est pas un GGUF chargé dans HarnessLab ?
- A. Griser la variante, avec sa raison (« demande un modèle local chargé dans HarnessLab »).
- B. A, plus un petit modèle de mesure déclaré dans la catégorie Compression (un GGUF de 0,5 à 0,6 milliard de paramètres, environ 600 Mo à télécharger et 700 Mo de RAM, à confirmer par le banc), chargé pour la seule mesure quel que soit le LLM actif. *Conséquence* : la variante marche aussi avec un LLM cloud, au prix d'un téléchargement et de RAM ; l'onglet gagne une carte Compression téléchargeable. C'est d'ailleurs ce que fait la méthode d'origine (un petit modèle mesure pour un grand).
- **Recommandation : B, si le banc J13 la juge utilisable** (durée de mesure d'un texte de 2 000 caractères sous 10 s sur le PC cible, qualité correcte en français). J14 fait A ; J15 ajoute le modèle de mesure si le banc et vous le retenez, à côté de LLMLingua-2.

**4. L'embedding cloud dans l'atelier RAG.**
*Contexte.* D1 A garde l'atelier RAG séparé du modèle actif : il choisit son embedding par expérience parmi les modèles de la catégorie. Avec J9, la catégorie Embedding gagne des modèles cloud. L'atelier indexe aussi les documents importés par l'apprenant.
*Question.* L'atelier peut-il choisir un embedding cloud ?
- A. Pas dans ce lot : les modèles cloud servent la brique seulement ; l'atelier les montre grisés avec la raison « réservé à la brique RAG dans cette version ».
- B. Oui, avec le même avertissement chiffré par expérience. *Conséquence* : comparer local et cloud dans l'atelier (très parlant), mais deux stories de plus (`rag/lab.py`, `rag.js`, avertissement par expérience) et des documents importés qui partent hors du poste.
- **Recommandation : A pour ce run, B à reprendre après la recette de J9 et J10.** Le cadrage ne prévoyait pas l'atelier dans AM-8 ; B double le périmètre de l'avertissement.
- *Précision du 2027-01-02.* B est la story Q8 de la spec `v2-modeles-donnees`. Elle part après cette recette et passe par l'autorisation de Q3 pour les textes de l'apprenant.

## Open Questions

- Nom du lot : « lot J » est déjà cité dans des commentaires du code pour un lot de septembre 2026 (`harness-lab.toml:305`, `config.py:224`, `tests/test_program.py:69`). Sans effet sur le suivi (`sprint-status.yaml` n'a aucune clé `j…`) ; si la confusion gêne, renommer en « lot K » avant le sprint planning.
- J13 mesure sur le poste du run ; les chiffres « PC cible » restent à mesurer par Anaël sur le PC de 16 Go (même règle que `measured_rss_mb` du cadrage § 1).
- Offres d'embedding des fournisseurs (cadrage § 4, tableau « connaissances au 2026-12 ») : à relire sur la documentation de chacun au début de J9, OpenRouter compris ; un fournisseur non confirmé n'est pas déclaré.
- Licence et format des modèles LLMLingua-2 (poids PyTorch, conversion ONNX existante ou non) : à établir par J13 ; sans ONNX sous licence compatible, J15 ne garde que le modèle de mesure (Décision 3) ou sort du run.
- Index par langue (`rag_index.{lang}.sqlite`, `app_session.py:3322` `_rag_index_path`) : avec un embedding cloud, chaque langue indexée est un envoi de corpus ; J10 chiffre la langue en cours seulement et redemande pour une autre langue.

## Revue

### J3 · Passe 1 (2026-12-21, SHA revu e8653890, CI absente)
Branche rebasée sur `origin/main` 447fdf19 (N0) ; non poussée (consigne de l'orchestrateur) : tests ciblés et E2E en local.
Après les correctifs, rebasée de nouveau sur `origin/main` 26cc6897 (J1 #281, P0, L1) : seul conflit, deux tests ajoutés
au même endroit de `tests/test_web_app.py` (les deux gardés) ; tests ciblés et textes rejoués après ce rebase.
- Important · medium · second avis 1 · corrigé : seuil CA9 abaissé de 16 à 15 cartes. Les onglets passent sur la ligne
  des contrôles (`.models-head-row`, à droite, alignés sur le bas du panneau, repli sous les contrôles en écran étroit) :
  plus de ligne perdue, seuil remis à 16 ; E2E `diagnostic` : 17 cartes visibles sur 17 à 1600 × 900.
- Important · medium · revue · corrigé : le lien d'évitement (`#main-content`) déclenchait `hashchange` et refermait
  l'onglet « Autres modèles » ; une ancre qui n'est pas un onglet est ignorée. Vérifié dans l'E2E `other_models`.
- Nit · low · second avis 2 · corrigé : commentaire « seize cartes » de `other-models.css` (de nouveau exact).
- Nit · low · second avis 3 · corrigé : sélecteurs `.specialized-*` morts retirés de `pages.css`.
- Nit · low · second avis 4 · corrigé : commentaires et docstrings qui citaient « Modèles spécialisés ».
- Nit · low · second avis 5 · rejeté : `test_web_app` ne vérifie que la structure servie ; le comportement est couvert
  par l'E2E `other_models`, rejoué (8 vérifications) avec `model_catalog` (ligne de renvoi, clic).
- Nit · low · second avis 6 · rejeté : la ligne de renvoi compte ce que montrera l'autre onglet, où les filtres des LLM
  ne s'appliquent pas.
- Nit · low · second avis 7 · rejeté : « embedding » et « reranking » sont les noms des catégories du lot (SPEC
  contrat 1) et deux entrées du glossaire.
- Nit · low · second avis 8 · corrigé : fragment `changes/J3.md` sans « (à remplir) ».
- Pre-existing · low · revue · noté : même défaut d'ancre étrangère dans `rag.js` (`tabFromHash` renvoie « build » sur
  `#main-content`) ; hors story.
- Pre-existing · low · revue · noté : E2E `model_catalog`, « sélecteur : groupes par hébergement puis éditeur » échoue
  (groupe « Réseau · Qwen (Alibaba) » en plus, sélecteur de l'atelier, non touché par J3).
- Complexité : 0 constat.

### Passe 2 (2026-12-21, SHA revu 5d46a46f, CI absente)

- Correctifs de la passe 1 : tenus (onglets dans `.models-head-row`, seuil CA9 à 16, ancres hors onglets ignorées, `.specialized-pointer` encore utilisé et conservé, aucun autre `.specialized-*` en usage).
- Pre-existing, medium, E2E `model_catalog` : « sélecteur : groupes par hébergement puis éditeur » (groupe « Réseau · Qwen (Alibaba) » en trop) échoue à l'identique sur origin/main 26cc6897 (82 réussies, 1 en échec) : non corrigé dans J3.
