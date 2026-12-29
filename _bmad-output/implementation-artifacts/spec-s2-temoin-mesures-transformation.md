---
title: 'S2 : fichier témoin et mesures de la Transformation'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Choisir, par la mesure, le fichier du modèle témoin de l'atelier LLM et enregistrer les valeurs que S9 et S10 afficheront.

## Réalisation

- `scripts/record_llm_transformation.py` : télécharge les trois fichiers (révision épinglée, sha256), mesure chacun dans son processus, applique la règle du SPEC (`judge`, `choose`), puis écrit les deux fichiers ou aucun.
- `content/llm_transformation.json` : mesures de Q8_0, le fichier retenu.
- `[llm_lab.witness]` dans `harness-lab.toml`, entre deux marques que le script remplace. `load_path` est à la racine du dossier des modèles, comme les modèles de l'installateur.
- `config.py` inchangé : une table inconnue ne gêne pas le chargement.

Chiffres et forme du JSON : `rapport-temoin-transformation.md`.

## Vérification

`tests/test_llm_transformation.py`, sans modèle : document livré, refus de `validate`, bornes de la règle, rien d'écrit en cas d'échec, déclaration.

## Reports

- S3 : lecture stricte de `[llm_lab.witness]`, à lire depuis `harness-lab.toml` seul (`settings.json` peut encore la surcharger). `LocalModelSpec` ne convient pas telle quelle : elle exige `backend` et `max_tokens`.
- S12 : la table de l'installateur propose Q4_K_M ; le témoin est Q8_0, un autre fichier.
- S9 : textes de la maquette à surveiller, listés dans le rapport.
- Lancement du script sous Linux ou macOS non essayé.
