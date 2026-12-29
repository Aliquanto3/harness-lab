---
title: Z1 - Quatre échecs E2E présents sur main (v2.8.0)
status: review
story: Z1
date: 2026-12-29
---

# Z1 - Quatre échecs E2E présents sur main

L'application ne change pas : pas de fragment `changes/Z1.md`.

| Échec | Cause | Qui avait tort | Correction |
|---|---|---|---|
| `rag_rerank`, deux « J5 » | J6 (`rag`, joué avant) écrit `active_models.embedding` dans le même `settings.json` | vérification | égalité exacte avec l'état lu avant le clic, plus la clé `reranking` |
| `rag_lab`, « trois architectures toutes faites » | Q7 ajoute Self-RAG à la famille « Recherche », indisponible sans classifieurs : bouton « Self-RAG (indisponible) » | vérification | libellé et marque « indisponible » exigés selon `available`, pour chaque préréglage de la famille |
| `rag_lab_views`, Comparer | Q7 ajoute la ligne « Décisions, étape par étape » | vérification | cinq lignes, rôles et ordre exacts ; même compte réaligné dans `rag_lab_agentic` |
| `llm_loop`, « cloud A, exemple » à 1366 × 768 | Sortie à 791 px : deux raisons « non réglable » sur deux lignes chacune (réglages à 210 px contre 119 en local) | application | aucune (voir Reports) |

## Reports

- `llm_loop`, Sortie de l'exemple cloud à 791 px pour 768 : déjà reporté par F4 (783 px avant F4, 791 après). S4, S5 et S6 refondent la page LLM : à traiter avec S5 (Sortie). Vérification et borne inchangées.
- `rag`, « J6 : Reconstruire l'index » : un échec sur deux passages (index encore en `.tmp`). La vérification attend la disparition du bouton, pas l'écriture du fichier.
