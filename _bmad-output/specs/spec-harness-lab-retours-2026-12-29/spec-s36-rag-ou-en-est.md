---
title: S36 - RAG, Construire : dire où en est la chaîne
status: review
lot: S
story: S36
date: 2026-12-29
---

# S36 - RAG : dire où en est la chaîne

Story : entrée `S36` de `stories.yaml`.

## Fait

- `static/rag-progress.js` : la ligne au-dessus des vues (`#rag-progress`), un segment par étape de `sequence()`, la phrase de l'étape, le compte de chaque phase, une annonce par étape.
- `steps.*.now_text` et `progress.*` dans `content/rag_lab.yaml`, en et de.
- Nouvel événement `rag_lab_model_loading`, émis juste avant un chargement (`Loans.on_load`) : l'attente n'est expliquée que par lui.
- Reste de la revue de S26 : `#sec-chain`, `#rag-costs` et `#rag-question` ouvrent Construire ; `projection_pages` vérifie que Construire est affiché ; « Réessayer » quand la liste des fichiers n'a pas pu être lue.

## Choix

- Étape sautée : « Terminé : 9 étapes sur 10 », les étapes sans exécution sont nommées.
- Échec non bloquant (reranker) : la ligne dit l'échec, puis que la chaîne a continué ; jamais « Terminé ».
- Recherche refaite par Corrective RAG : le compte reste sur l'étape en cours, et la ligne le dit. Retour à une ligne précédente : dit aussi.
- La phrase de la maquette sur le premier lancement du reranker n'est montrée que sur l'événement de chargement.

## Acceptation

| Critère | Vérification |
|---|---|
| 8 sur 10 en cours ; « Terminé » à la fin seulement | `tests/test_rag_progress.py`, E2E `rag_lab_views` |
| Échec ou arrêt : étape et raison | `tests/test_rag_progress.py`, E2E `rag_lab_views` (échec) |
| Chaîne de sept étapes : total 7 | `tests/test_rag_progress.py` |
| Une phrase par étape dans les trois langues | `tests/test_rag_progress.py` |

## Reports

- Le rechargement d'un modèle pendant la nouvelle recherche de Corrective RAG se dit sur la ligne du repli ; la reconstruction des contextes et la mise à jour d'un document gardent leur propre affichage, hors de cette ligne.
