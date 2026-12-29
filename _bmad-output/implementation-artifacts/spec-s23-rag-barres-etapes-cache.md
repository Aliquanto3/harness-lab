---
title: 'S23 : RAG, barres vides, total des étapes, cache de Claude'
type: 'fix'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Trois défauts constatés le 2026-12-29 (`stories.yaml`, S23) : barres d'Évaluer de largeur nulle, « Étape 8 / 8 » sur une chaîne de dix étapes, réglage du cache de Claude montré avec un autre modèle.

## Réalisation

- `rag.css` : `.rag-eval-bar-fill` en `display: block` (un span en ligne ignore sa largeur).
- `diagram.js` : `createStepper` accepte `total()`, le nombre d'étapes prévu, lisible par `stepper.total` ; ▶ reste borné aux étapes atteintes, avec la raison `common.d3_ui.step_unreached` (fr, en, de). Sans `total`, rien ne change pour les autres pages. `rag.js` passe `sequence().length`.
- `context_window_state.claude_model_active` : vrai pour une entrée active `api == "anthropic_messages"`. `window-picker.js` cache le réglage et sa note sinon (`pages.css` : `.window-choices[hidden]`) ; la valeur enregistrée reste.

## Vérification

- Tests : `test_context_window_setting.py`, `test_rag_lab_views.py`.
- E2E : `context_window` et `claude_cache` (réglage caché puis reparu), `rag_lab_views` (« Étape n / 10 » en cours et après erreur, pas-à-pas arrêté à la huitième), `rag_lab_evaluate` (largeur des barres mesurée).

## Reports

Aucun.
