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
- Les textes nomment un onglet par `{tab:<id>}` : Comparer, et l'état vide « Juger une exécution » d'Évaluer.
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

- Autres textes qui nomment un onglet sans pastille : boutons « Voir la carte … de l'onglet Attaquer » des fiches (S28 retire « Attaquer »), coût de l'architecture agentique (« onglet Comparer les exécutions »), aide de Diagnostic par rang (« onglet Évaluer »).
- L'encadré « À faire / À retenir » ne remplace la ligne « À faire ici » que dans Comparer.
