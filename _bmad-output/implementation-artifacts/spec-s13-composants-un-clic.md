---
title: 'S13 : « Installer » dans l''application, sans ligne de commande'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Un composant facultatif absent s'installe par « Installer (n Mo) » là où il manque. Plus aucune commande `uv sync` à l'écran.

## Réalisation

- `extras.py` : liste fermée et tailles (`EXTRAS_MB`), `run_install(extra)` (liste d'arguments, `uv sync --extra X --inexact --locked --no-install-project`, 600 s), `safe_output` (mots de passe et jetons masqués, puis fin de sortie seulement).
- `AppSession.install_extra` : nom hors liste refusé sans rien lancer, une installation à la fois (état `download`, `download_target = extra:<nom>`, sans « Arrêter »). `POST /api/intentions/install_extra`, même contrôle d'origine que les autres intentions.
- Un message de composant absent porte son extra (`missing_extra`) ; la charge utile porte l'offre (`install` : libellé, fin de la dernière tentative) pour la brique, la variante Headroom, l'option de l'Atelier RAG, l'export OTLP, et `greenops_install` pour l'empreinte d'un appel local (`impact_install`).
- `install-hint.js` rend le bouton, la progression et l'échec. La ligne d'une brique dit aussi un téléchargement ou une installation en cours ou en échec, tiroir fermé.
- README et `docs/installation.md` : le téléchargement manuel de Qwen est vérifié (révision et SHA-256 d'`install.ps1`). `docs/guide.md` dit que ses commandes ne visent que `.venv`.

## Vérification

- `tests/test_guardrails_install.py`, `tests/test_b5b_install_command.py`.
- E2E : `compression --no-headroom` et `rag_lab --no-rag-alt` cliquent sur « Installer » avec un `uv` de remplacement (`harness_lab_e2e.py`), aucune installation réelle.

## Reports

- Page Modèles, onglet « Autres modèles » : la raison n'a plus de commande, mais pas de bouton (S20 touche `other-models.js`).
- Empreintes de l'Atelier LLM et de l'Atelier RAG : la raison seule, le bouton est sur l'écran Harnais.
- Un import cassé (Headroom, CodeCarbon, FAISS) garde « demandez à votre formateur » : `uv sync` ne le répare pas.
