---
title: 'Fournisseurs cloud, story C5b : cartes fournisseurs (page Modèles)'
type: 'feature'
created: '2026-12-18'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/implementation-artifacts/spec-fournisseurs-cloud-catalogue.md', '_bmad-output/implementation-artifacts/spec-c5a-cartes-fournisseurs-back.md']
---

## Intent

Section 5 de la « Fiche C5 relue avant le code » de la spec mère : le front des cartes
fournisseurs, qui consomme tels quels les contrats JSON de C5a (`spec-c5a-cartes-fournisseurs-back.md`).
Aucun champ ajouté côté back.

## C5b livrée

### Page (`web/static/diagnostic.html`, `pages.css`)
- `#cloud-models` : un groupe « Fournisseurs » (en tête, pleine ligne de la grille compacte) avec une
  carte par `cloud.providers[]`, puis, comme avant, les cartes des `[[cloud.models]]` sans
  `provider_id` (pseudo-fournisseurs : une option, pas d'« Actualiser », clé via `set_api_key{id}`).
  Un modèle déclaré qui a un `provider_id` n'est plus une carte : c'est une option du menu de son
  fournisseur (`views()` l'écarte).
- Carte repliée : logo ou pastille d'initiales, nom, nombre de modèles (ou « liste non lue »),
  pastille d'état de la clé (`Clé manquante`, `Clé enregistrée`, `Clé par variable`, `Clé refusée`,
  `Clé à ressaisir`) ou `Actif` quand le modèle chargé est de ce fournisseur.
- Carte dépliée : « Où partent les données » (hébergement, entraînement, adresse, notes), clé
  (`type=password autocomplete=off`, vidée avant l'envoi, jamais en `localStorage`, envoyée une fois à
  `set_provider_key`), date de la liste et « Actualiser » (`force=true`), `<input type=search>` au-delà
  de 20 modèles, `<select>` (optgroups « Recommandés » / « Tous les modèles », option disparue
  `disabled` avec `gone_text`), capacités et prix de l'option (`?model=`), éditeur (OpenRouter),
  avertissement « Réglages par défaut / Prix inconnu » (`warning.catalog_text`), dernier test.
- Présélection : celle du back (`preselected`, règle 11), puis le choix de l'utilisateur.
- « Tester » et « Choisir ce modèle… » : désactivés sans clé ou sans détail ; la raison est un bouton
  qui donne le focus au champ de la clé. Test : `test_cloud_model{provider, model}` ; choix :
  avertissement (`warning`, `catalog_text` en plus) puis `select_model{kind, provider, model,
  acknowledged}`.
- Lecture des listes : `cloud_catalog_refresh` (`force=false`) pour chaque fournisseur, en parallèle,
  une fois par chargement (`readProviderLists`), jamais au repeint ; menu (`GET /api/cloud/catalog/{id}`)
  et détail (`?model=`) lus à l'ouverture de la carte et relus après une lecture, une clé, un test ou
  un choix (`invalidateProvider`, compteur d'époque contre les réponses tardives).
- Filtres : seul le filtre d'hébergement touche les fournisseurs ; un filtre autre fait afficher
  « Les filtres autres que l'hébergement ne s'appliquent pas aux fournisseurs. ».
- Échappement : tout texte venu d'un fournisseur passe par `textContent` ou l'attribut `label`.
- Textes : `diagnostic.providers.*` et `diagnostic.states.key_*` dans `content/ui.yaml`, `en`, `de`
  (mêmes clés ; `common.count.token` pour la fenêtre).

### E2E (`tools/e2e/`)
- `fake_openai.py` : `/catalog/v1/models` (24 modèles de texte, un embedding, clé exigée),
  `/router/v1/models` (format OpenRouter, publique, nom à balise), `…/chat/completions` sur les deux
  préfixes, routes `/_e2e/catalog_hits`, `catalog_drop`, `catalog_fail`.
- `stack.py` : deux fournisseurs factices (`e2e_catalog`, `e2e_router`) et un modèle recommandé.
- `run_e2e.py` : scénario `cloud_catalog` (CA1 à CA5, CA7, CA8 côté page, contrastes clair et sombre,
  captures `01e`, `01f`, `01g`) ; réalignés `diagnostic` (colonnes comptées sur les cartes),
  `model_catalog` (`_api_cards`, préréglages Gemini et Gemma lus sur la carte Google AI Studio via
  `_provider_option`, compte des cartes, en-têtes, filtre « zzz »). `README.md` à jour.
- Tests Python : `tests/test_e2e_fake_openai.py`, `tests/test_e2e_stack.py`,
  `tests/test_ui_texts.py` (états de pastille).

## Décisions et écarts

- Texte d'un modèle disparu : celui du back (`n'est plus proposé par {fournisseur}`), pas la formule
  « par le fournisseur » de la fiche.
- Pastille d'un fournisseur : l'état de sa clé, pas celui de la liste ; « Clé par variable » dépend
  donc des variables d'environnement du poste (aucune vérification E2E ne s'y appuie).
- Le groupe « Fournisseurs » est un seul groupe pleine ligne (comme la carte dépliée) : les cartes
  d'un groupe de plus de 2 cartes n'y prennent pas `--span`.

## Reports

- `bar_journal` échoue à 1272 px (« le badge d'offre gratuite ne fait pas déborder la page ») : le
  `p.models-count` du bandeau de filtres (« n modèles (m sources) au dernier diagnostic ») déborde
  (scrollWidth 1534 avant C5b, 1517 après). Défaut de C4, antérieur à cette story, non corrigé ici.
- `GET /api/cloud/catalog/{provider}` est relu à chaque dépliage et après chaque lecture
  (report de C5a : OpenRouter ~1 Mo) ; à mémoriser côté back si la page l'appelle plus souvent.
- Les captures d'autres scénarios (thèmes, langues…) montrent l'ancienne zone cloud : à régénérer
  par leur propre story.
