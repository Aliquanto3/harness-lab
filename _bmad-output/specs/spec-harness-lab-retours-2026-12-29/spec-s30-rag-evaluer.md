---
title: S30 - RAG, Évaluer : juger soi-même, puis comparer
status: review
lot: S
story: S30
date: 2026-12-29
---

# S30 - RAG, Évaluer : juger soi-même, puis comparer

Story : entrée `S30` de `stories.yaml`.

## Fait

- Ordre de l'onglet : encadré « À faire / À retenir » (`task-box.js`), bandeau « Démonstration », exercice, barres et encart de provenance, puis deux replis (« Tout le détail », « Quatre pièges des juges »).
- `content/rag_evaluation.yaml` : bloc `exercise` (critère, architecture, questions), refusé si une question n'a pas de référence enregistrée.
- `rag/evaluation.py` : `exercise` (verdicts et accord de chaque juge) et `compare` (les trois mesures par architecture du jeu enregistré, mesure absente comprise).
- Avant la réponse, ni référence ni juges dans la page : encart vide, et dans le tableau la cellule « Exactitude » des trois lignes denses du jeu enregistré est remplacée par une phrase.
- Liens directs : `#evaluate/detail`, `panel`, `table`, `aggregates`, `sheet`, `traps` ouvrent leur repli.

## Choix

- Les barres portent sur le seul jeu livré : une exécution de la session ne s'y mêle pas à des données écrites à la main. Elle reste dans le tableau, les agrégats et le bandeau.
- L'encadré dit « une référence, qu'une personne doit relire » ; la maquette disait « relue par une personne », ce qui est faux aujourd'hui.
- « Question posée » et les trois termes (rappel@k, MRR, GBNF) passent dans le détail ; le titre « En un coup d'œil » disparaît.

## Acceptation

| Critère | Vérification |
|---|---|
| Badge, « Non » : Vous, Référence, juge local, juge cloud, le local s'est trompé | `tests/test_rag_evaluation.py`, E2E `rag_lab_evaluate` |
| 1366 × 768 sans rien déplier : deux écrans et demi au plus | E2E `rag_lab_evaluate` |
| Détails dépliés : tableau, panel, pièges, fiche, jugement en direct | E2E `rag_lab_evaluate` ; jugement en direct : tests de session, non joué avec un vrai juge |

## Reports

- `todo.evaluate_text` de `rag_lab.yaml` (et `TodoTexts` de `rag/lab.py`) n'est plus affiché ; non retiré, ces fichiers étant modifiés par S36.
- Les réponses de l'exercice sont perdues au rechargement de la page.
