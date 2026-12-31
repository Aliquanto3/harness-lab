---
title: "U1. Glossaire"
status: review
---

# U1. Glossaire

Demande : section U1 de `SPEC.md` et « Décisions de travail » (titres bilingues).

## Fait

- `content/glossary.yaml` et surcouches en, de : mêmes clés, sauf `demo` retirée et `top_p`, `min_p` ajoutées (71 entrées).
- Titres de la liste du SPEC. Règle appliquée aussi à `harness`, `reranking`, `guardrail`, `prompt_injection`, `replay` et `benchmark` ; « Fenêtre de contexte » inchangée.
- Anciens mots gardés pour la recherche : « démo » et « plongement » dans les définitions, les autres dans les titres.
- Citation `[[g:demo]]` retirée du scénario `eval_fail` (trois langues).
- `docs/modeles.md`, `tests/test_glossary.py` et E2E `glossary` et recherche du guide alignés.

## Reports

- Les libellés des cartes de la carte du harnais (`ui.yaml`, « guide », « capteur calculé ») restent en minuscules : ce ne sont pas des titres du glossaire (voir U13).
