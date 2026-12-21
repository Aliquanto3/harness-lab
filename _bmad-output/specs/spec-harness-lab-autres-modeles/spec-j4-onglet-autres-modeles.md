---
id: SPEC-J4-onglet-autres-modeles
status: review
story: J4 (lot J, cadrage AM-4, § 3) ; dépend de J1 (registre), J3 (onglets)
---

# J4 : contenu de l'onglet « Autres modèles »

## Objectif
L'onglet lit `GET /api/other_models` et montre une carte par modèle, groupée par rôle (catégorie), avec filtres et
téléchargement centralisé. Il remplace la phrase d'attente `diagnostic.other_models.tabs.pending`. Hébergement : les deux.

## Ce qui ne bouge pas
- Onglet LLM et ses filtres ; densité CA9 (16 cartes visibles à 1600 × 900, seuil du E2E `diagnostic`).
- Ancres, clavier et projection de J3 (`other-models.js` garde la bascule d'onglets ; J4 ajoute le contenu, sans en changer le comportement).
- `tokens.css` seul pour les couleurs ; gabarit de bouton commun de C5 ; pictogrammes de C6 ; raisons grisées par `reasons.js` (`setUnavailable`).
- Route, registre (contrat 1 du SPEC) et cibles `download_model` : aucun changement côté Python. `activable` est `false` : pas de « Rendre actif » (J5).
- `diagnostic.html` : inclusion et conteneurs seulement ; `.specialized-pointer` (ligne de renvoi de J3) reste.

## Structure
- `static/other-models.js` : export `initOtherModels` (déjà appelé) étendu ; le rendu va dans des fonctions du même module, `static/other-models.css` pour les styles. Pas de test JS par node.
- Rendu lancé par `initOtherModels` lui-même : appel direct si l'onglet actif à l'initialisation est « Autres modèles » (arrivée par `#autres-modeles`), puis à chaque passage sur l'onglet ; aucune requête vers `/api/other_models` tant qu'il n'a pas été ouvert.
- Filtres en `segmented` avec `aria-pressed`, comme l'onglet LLM : catégories avec leur nombre (Toutes, Embedding, Reranking, Décision, Garde-fous, Compression ; nombres lus de `categories[].count`), Local / Cloud, Téléchargés / À télécharger. Les trois se combinent (ET) ; un résultat vide écrit une phrase.
- Groupes par rôle : un titre de catégorie puis ses cartes, dans l'ordre de `categories`. Un groupe sans carte filtrée est masqué.
- Carte : nom et éditeur, catégorie, rôle (`role_text`), qui s'en sert (`used_by`), taille (`files_mb`), RAM (`ram_mb` + « PC cible » / « PC de dév. » selon `ram_source`), licence, hébergement (« Local » ou `provider_text`), état, actions.
- Section repliée (`details`) « Trouvés sur le disque, non déclarés (N) » : rôle et taille de `undeclared`, plus une aide pour les déclarer dans `harness-lab.toml`. Masquée si N = 0.
- Téléchargement : « Télécharger » → `POST /api/intentions/download_model {target: download_target}` (place disque contrôlée côté serveur). Un seul à la fois (règle de la séance). « Arrêter » → `POST /api/intentions/stop`. Progression : `session_state` (état `download`, `reason_text`, `stoppable`) lu sur l'EventSource que la page ouvre déjà (`/api/diagnostic/stream`) et relayé à `other-models.js` par un `CustomEvent` `models-stream` (avec `harness_error` et `effect_applied`). Pas de sondage.

## États d'une carte
| `state` | Affichage | Action |
|---|---|---|
| `active` / `available` | « Actif » / « Disponible » | aucune (J5 ajoutera « Rendre actif ») |
| `to_download` | « À télécharger », taille et RAM écrites | « Télécharger » |
| `downloading` | « Téléchargement en cours », progression | « Arrêter » |
| `unavailable` | « Indisponible » + `reason_text` écrit dans la carte | aucune, ou « Télécharger » grisé si `download_target` |
- Pendant un téléchargement, le « Télécharger » des autres cartes est grisé par `setUnavailable` avec « Un téléchargement est en cours » (écrit à côté, jamais au seul survol).
- Entrée cloud sans clé, ou extra manquant : visible, grisée (`aria-disabled`), raison du registre écrite (règle « Cloud seulement » du SPEC). Le filtre Cloud la garde visible.
- Refus du serveur (place disque, état non idle) : son message est dit dans la carte (`aria-live="polite"`), la liste est relue.

## Textes
Préfixe `diagnostic.other_models.cards.*` (étiquettes, états, boutons, « PC cible »/« PC de dév. », aide), `diagnostic.other_models.filters.*` (groupes, puces, résultat vide), `diagnostic.other_models.undeclared.*` ; `tabs.pending` supprimé (et son réalignement dans `test_ui_texts.py`). Surcouches `en` et `de` réelles, mêmes clés. Les textes des modèles viennent du registre (`other_models.*`), jamais du front.

## Critères (Given / When / Then)
1. Given un poste neuf, When on ouvre l'onglet puis la puce « Reranking », Then 2 cartes (BGE Reranker v2 M3, Qwen3-Reranker 0.6B), chacune avec « Télécharger », taille et RAM écrites ; la puce porte son nombre.
2. Given un téléchargement lancé depuis une carte, When on regarde les autres, Then leur « Télécharger » est grisé avec « Un téléchargement est en cours », et la carte en cours montre la progression et « Arrêter ».
3. Given l'entrée cloud de décision sans clé OpenRouter, When on filtre « Cloud », Then sa carte est visible, grisée, raison écrite.
4. Given des GGUF sur le disque non déclarés, When on ouvre la section repliée, Then rôle, taille et aide s'affichent ; sans, la section n'existe pas.
5. Given l'onglet LLM ouvert, When la page se charge, Then aucune requête vers `/api/other_models` n'est partie.
6. Given 1280 × 720, fr et de, When on parcourt l'onglet au clavier, Then chaque puce et chaque bouton est atteignable, `aria-pressed` suit la puce choisie, et le contenu tient sans défilement horizontal.

## Tests
- E2E `other_models` (existant, J3) : réaligner le contrôle `#other-models-pending` (plus de phrase d'attente) ; ajouter filtres, carte grisée, téléchargement par le faux serveur de fichiers de `s_rag` (un seul à la fois, « Arrêter »), à 1280 × 720, fr et de. Relancer aussi `diagnostic` (CA9 : 16 cartes) et `diagnostic_accueil`.
- `tests/test_web_app.py` : le test des fichiers statiques (`other-models.js/.css`, ~l. 751) vérifie les conteneurs et l'inclusion ; `test_other_models.py` : inchangé (route intacte), ajouter au besoin un cas de forme pour `undeclared`.
- `tests/test_ui_texts.py` (~l. 470, clés `tabs`) : retirer `pending`, ajouter les parités `cards`/`filters`/`undeclared` en/de.
- Gardes de textes : `test_i18n`, `test_content_language`, `test_content_no_dev_notes`, `test_ui_texts`, `test_glossary`.
- E2E sous `env -u OPENROUTER_API_KEY`, aucun téléchargement réel.

## Hors périmètre
« Rendre actif » (J5), boutons de téléchargement des briques (J7), cartes de garde-fous téléchargeables au-delà de ce que la route renvoie (J2 en revue : on lit la route, rien de plus).

## Décisions de relecture (2026-12-21)
1. Rendu déclenché depuis `initOtherModels` (voir Structure) ; pas d'écouteur `models-tab` du module de la page.
2. Flux d'état : l'EventSource de la page relaie `session_state`, `harness_error`, `effect_applied` (CustomEvent `models-stream`, avec le drapeau `live` : l'historique rejoué ne produit pas de message).
3. Liste relue à chaque ouverture de l'onglet et quand `session_state` entre dans `download` ou en sort (téléchargement lancé ou fini ailleurs, par exemple dans l'atelier RAG).
4. « Télécharger » seulement si `download_target` n'est pas nul et l'état `to_download` ; sinon la raison du registre est écrite sur la carte (marche avec ou sans la cible `guardrail:<id>` de J2).
5. Échec (`harness_error`) et arrêt (`model_download_stopped`) : message sur la carte du téléchargement en cours. « Arrêter » seulement si `session_state.stoppable`. Dès que `session_state.state == "download"` (ou qu'un envoi est parti), tous les « Télécharger » sont grisés : « Un téléchargement est déjà en cours. »
6. Densité mesurée : 3 cartes entières visibles à 1280 × 720 (une ligne de 3 colonnes sous l'en-tête de page) ; seuil du E2E à 3. En projection : pas de défilement horizontal. CA9 de l'onglet LLM reste à 16 (17 mesurées).
7. Table état → filtre : « Téléchargés » = local et `active`/`available` ; « À télécharger » = `to_download` et `downloading` ; `unavailable` et les entrées cloud ne sont visibles que sous « Tous ». « Réseau » (même mot que l'onglet LLM, `models.filters.network`) = `hosting == "cloud"`.
8. Une carte n'est redessinée que si son contenu change (signature) ; la progression est écrite en place ; annoncée en `aria-live="polite"` au plus toutes les 10 s ; le focus passe sur « Arrêter » quand la carte qui l'avait change d'état.
9. Références : filtres LLM `diagnostic.html` ~140-185 ; règle « un seul téléchargement » dans `download_model` (`app_session.py` ~8008-8020). Pas de `REVIEW.md` à la racine : mention retirée.
10. Textes sans nom de fichier ni « PC de dév. » : mémoire « mesurée sur le PC cible » ou « mesure indicative » ; licence expliquée en une demi-phrase (« ce que son éditeur autorise »). L'aide des fichiers non déclarés renvoie à « la configuration des modèles » (formateur).

## Revue

### Passe 1 (2026-12-21, SHA revu 8832b199, CI absente)
Branche rebasée sur origin/main (91056d0d, avec J2 et sa cible `guardrail:<id>`), puis sur 633052e2 (v2.7.0) après les correctifs ; branche non poussée, pas de run de CI de branche. Complexité : 0 constat (une quinzaine de cartes, rendu par signature).
- Important · medium · second avis 1 · corrigé : une `harness_error` quelconque reçue onglet fermé après un téléchargement allait sur la carte de ce téléchargement (`activeKey` remis à zéro dans `apply()` seulement). `activeKey` est purgé quand `session_state` sort de `download`, et une ligne ne va sur une carte que pendant le téléchargement (`busy()`).
- Important · medium · second avis 2 · corrigé en partie : `session.download.by_hand` (dossier, noms de fichiers) n'était pas relayé (seuls `message_text` et `cause` l'étaient), mais `cause` peut citer une adresse ou un chemin (`http_error`, `write_failed`). La carte écrit `message_text` puis « Le détail est dans le journal des événements » (`cards.failed_detail`) ; contrôle E2E ajouté.
- Nit · low · second avis 3 · corrigé : focus perdu entre le clic sur « Télécharger » et l'arrivée de `stoppable` ; la carte garde le focus (`tabindex=-1`) jusqu'à « Arrêter », vérifié en E2E (`to_be_focused`).
- Nit · low · second avis 4 · corrigé : carte `unavailable` avec `download_target` (extra ou jeton manquant, garde-fous de J2) : « Télécharger » grisé par `setUnavailable` avec la raison du registre, comme le tableau des états ; contrôle E2E ajouté.
- Nit · low · second avis 5 · corrigé : refus HTTP sans `detail` : « Le serveur a refusé la demande » (`cards.request_refused`) ; « le serveur ne répond pas » réservé à l'échec réseau.
- Nit · low · second avis 6 · corrigé : `r.check(True, …)` après « Arrêter » remplacé par une vérification (pas d'erreur, ligne « arrêté », état `to_download`).
- Nit · low · relecture · rejeté : la section des fichiers non déclarés montre le chemin du fichier (décision 10) ; gardé, c'est ce qui distingue deux fichiers de même rôle et taille pour le formateur.
- Important · medium · relecture (trouvé par le contrôle de focus ajouté en E2E) · corrigé : `apply()` re-rangeait chaque carte et chaque groupe (`append`) à chaque lecture de la liste ; déplacer un nœud lui retire le focus, qui retombait sur la page à chaque relecture (ouverture, début et fin d'un téléchargement). Une carte n'est plus déplacée que si elle n'est pas dans sa grille.
- Tests : `test_ui_texts`, `test_web_app`, `test_other_models`, `test_i18n` et gardes de textes verts ; E2E `diagnostic_accueil`, `diagnostic` (CA9 17/17 à 1600 × 900) et `other_models` (densité 3 à 1280 × 720) : 57 vérifications, 0 échec.
