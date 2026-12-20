---
id: SPEC-J4-onglet-autres-modeles
status: draft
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
- Rendu au premier affichage de l'onglet (événement `models-tab`), pas au chargement de la page : aucune requête vers `/api/other_models` tant que l'onglet n'est pas ouvert.
- Filtres en `segmented` avec `aria-pressed`, comme l'onglet LLM : catégories avec leur nombre (Toutes, Embedding, Reranking, Décision, Garde-fous, Compression ; nombres lus de `categories[].count`), Local / Cloud, Téléchargés / À télécharger. Les trois se combinent (ET) ; un résultat vide écrit une phrase.
- Groupes par rôle : un titre de catégorie puis ses cartes, dans l'ordre de `categories`. Un groupe sans carte filtrée est masqué.
- Carte : nom et éditeur, catégorie, rôle (`role_text`), qui s'en sert (`used_by`), taille (`files_mb`), RAM (`ram_mb` + « PC cible » / « PC de dév. » selon `ram_source`), licence, hébergement (« Local » ou `provider_text`), état, actions.
- Section repliée (`details`) « Trouvés sur le disque, non déclarés (N) » : rôle et taille de `undeclared`, plus une aide pour les déclarer dans `harness-lab.toml`. Masquée si N = 0.
- Téléchargement : « Télécharger » → `POST /api/intentions/download_model {target: download_target}` (place disque contrôlée côté serveur). Un seul à la fois (règle de la séance). « Arrêter » → `POST /api/intentions/stop`. Progression : `reason_text` de `session_state` (flux d'état existant, `/api/state` relu) pendant que `GET /api/other_models` donne `state = downloading` pour la carte ciblée ; à la fin, la liste est relue. Pas de nouveau flux. À vérifier au code : la page Modèles ne suit pas encore `session_state` ; sinon relecture de `/api/state` toutes les 2 s pendant un téléchargement seulement.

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
