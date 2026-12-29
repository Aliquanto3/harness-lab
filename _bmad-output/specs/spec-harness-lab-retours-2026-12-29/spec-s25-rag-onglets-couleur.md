---
title: S25 - RAG, onglets de couleur et Comparer plus clair
status: review
lot: S
story: S25
date: 2026-12-29
---

# S25 - RAG : onglets de couleur et Comparer plus clair

Story : entrée `S25` de `stories.yaml`.

## Fait

- `static/tab-chip.js` (`labelTabs`, `tabChip`, `withTabLinks`, `tabButton`) : numéro pris du rang dans la barre (`data-first-number`, défaut 1 ; `data-chip="?"` sur Référence, qui ne compte pas), nom pris de la barre, couleur par `data-chip-tone`. API en tête de fichier.
- `static/task-box.js` (`fillTaskBox`) : encadré « À faire / À retenir », titres dans `common.task_box`.
- Les textes nomment un onglet par `{tab:<id>}` : Comparer, l'état vide « Juger une exécution » d'Évaluer, les fiches (coût, « ce que l'atelier montre ») et l'aide du diagnostic par rang.
- L'épingle garde `run_key` (identifiant de l'exécution et heure de départ) ; une épingle sans `run_key` ne déclenche pas l'avertissement.

## Acceptation

| Critère | Vérification |
|---|---|
| Même exécution : avertissement qui mène à 1 Construire | E2E `rag_lab_views` |
| Seconde exécution identique : pas d'avertissement | E2E `rag_lab_views` |
| Nom cliqué : onglet ouvert, focus ; nom et numéro de la barre, trois langues | E2E `rag_lab_views`, `rag_lab_compare_steps` ; `tests/test_rag_lab.py` |

## Suite

- S26 : poser `data-first-number="0"` sur `#rag-tabs` avec l'onglet Découvrir (`data-chip-tone="accent"`).

## Reports

- Textes qui nomment encore un onglet sans pastille, pour S28 (qui retire « Attaquer » et renumérote Évaluer) : liens « Voir la carte … de l'onglet Attaquer » des fiches (ils ouvrent déjà la carte), limites de la carte « Droits d'accès » (`rag_access.yaml`), « 3 Attaquer » de `messages.yaml` et `docs/securite.md`. Le glossaire (« l'onglet Évaluer ») s'affiche sur toutes les pages, sans barre du RAG.
- L'encadré « À faire / À retenir » ne remplace la ligne « À faire ici » que dans Comparer.

## Revue

### Passe 1 (2026-12-29, SHA revu 0ca8a879, CI verte sur e9a7c0e7, avant la fusion de main)

- Important, medium, second avis : la fiche `context.agent_loop` et l'aide du diagnostic par rang nommaient un onglet sans y mener ; corrigé (`{tab:…}` en fr, en, de), ainsi que la fiche d'état de l'art qui cite Attaquer. Le reste est reporté à S28 (voir Reports).
- Important, medium, revue : un onglet `hidden` prenait un numéro, alors que S27 cache l'onglet 2 « sans trou dans la numérotation » ; corrigé dans `tab-chip.js`, vérifié sur une barre fabriquée.
- Nit, low, second avis : refus 409 d'une question libre avec `{tab:build}` brut ; corrigé (`rag_lab.name_tabs`), test ajouté.
- Nit, low, second avis : avertissement « même exécution » non annoncé ; corrigé, région `role="status"` permanente, écrite seulement quand l'état change. Non écouté avec un lecteur d'écran réel.
- Nit, low, second avis : identifiant inconnu affiché brut ; un test refuse tout `{tab:…}` absent de la barre. `tabButton` ne prend qu'un onglet : rejeté, un bouton n'a qu'une cible ; dit dans l'API.
- Vu dans Edge en clair, sombre, projection et 390 px : Comparer sans débordement. Dans une phrase, la pastille fait 32 px (cible minimale du projet ; maquette : 30) pour une ligne de 21 px : la ligne s'écarte sans chevauchement ; gardé.
- Nit, low, revue : à 390 px, Construire après une exécution défile en largeur (625 px). Les éléments de S25 y tiennent ; origine non vérifiée sur `main`, reporté.
- Complexité : 0 constat.
