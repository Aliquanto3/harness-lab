---
title: S20 - Autres modèles, tiroir, « Tout télécharger » et clé
status: review
lot: S
story: S20
date: 2026-12-29
---

# S20 - Autres modèles : tiroir, « Tout télécharger » et clé

Story : entrée `S20` de `stories.yaml`.

## Fait

- Carte compacte (nom, taille, hébergement, état, actions, clé) ; le nom ouvre le tiroir commun (rôle, usages, mémoire, licence, mêmes actions). `?cible=` ouvre le détail de la carte visée.
- `download_all` : un thread, un seul jeton d'arrêt, l'état `download` pendant toute la file ; chaque modèle passe par `_fetch`, le même que `download_model`. Place vérifiée pour le total avant de partir.
- Non compris, listés avec leur raison : Prompt Guard (licence), extra manquant, classifieur de décision local quand une clé OpenRouter est enregistrée (lecture retenue de « rôle remplacé par un choix cloud »).
- Clé : `set_provider_key` (fournisseur `openrouter`) ; le champ est vidé avant l'envoi et survit aux redessins ; l'onglet LLM se relit.

## Acceptation

| Critère | Vérification |
|---|---|
| Total annoncé, « 2 sur 4 », échec nommé sans bloquer | `tests/test_download_all.py` |
| « Arrêter » : fichier en cours arrêté, suivants non partis, finis gardés | `tests/test_download_all.py` |
| Clé saisie sur la carte Décision, valable dans l'onglet LLM, jamais réaffichée | `tests/test_download_all.py`, E2E `other_models` |

## Reports

- Le modèle témoin (`llm_witness`, S3) ne figure pas dans « Autres modèles » et n'est pas pris par la file.
- E2E : la file réelle n'est pas jouée (le catalogue livré pointe de vraies adresses) ; `download_all` y est simulé.
