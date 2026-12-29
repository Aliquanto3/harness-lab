---
title: S26 - RAG, onglet « 0 Découvrir »
status: review
lot: S
story: S26
date: 2026-12-29
---

# S26 - RAG : onglet « 0 Découvrir »

Story : entrée `S26` de `stories.yaml`.

## Fait

- `static/rag-discover.js` (`registerTab("discover")`) ; panneau `#rag-panel-discover`, textes `discover.*` de `content/rag_lab.yaml`.
- `GET /api/rag_lab/corpus` (sans les textes) et `/{doc_id}` : l'identifiant est cherché dans la déclaration, jamais assemblé en chemin.
- `topic` obligatoire dans `content/rag.yaml` (six thèmes).
- `#build` est une adresse ; `/rag` sans ancre ouvre Découvrir ; une ancre K11 ouvre Construire.
- `intro_text` de l'atelier retiré ; ses contrôles de texte portent sur `discover.lead_text`.

## Écarts à la maquette

- Phrase ajoutée au chapeau : « La génération augmentée par la recherche (RAG) la lui apporte. » (le sigle reste présenté, F1).
- La liste montre `title_text` de la déclaration, sans le raccourcir.
- Pas d'encadré « À faire / À retenir » : la maquette n'en met pas sur cet onglet.

## Acceptation

| Critère | Vérification |
|---|---|
| Première visite : Découvrir ; `/rag#build` : Construire | E2E `rag_lab_discover` |
| Un des 27 fichiers : nom, titre, texte, sans défilement de page | E2E `rag_lab_discover` |
| Identifiant inconnu ou avec `..` : 404, aucun document lu | `tests/test_rag_lab.py` |
