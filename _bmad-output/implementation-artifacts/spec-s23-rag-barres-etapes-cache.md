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

## Revue

### Passe 1 (2026-12-29, SHA revu fd53cbb1, CI en cours, suivie par l'orchestrateur)

- Important, medium, second avis (low n° 2) : corrigé. Self-RAG, réponse ancrée : les parties `regenerate` et `recheck` n'ont aucun événement ; le run fini disait « Étape N-2 / N » avec ▶ grisé « pas encore atteinte ». À la fin d'un run, ces lignes (affichées « sautée ») sont des images, et l'arrivée reste la dernière étape jouée. Vérifié en exécutant `playFrames` et `landing` sous node sur les quatre cas (en cours, ancré, régénéré, erreur).
- Nit, low, second avis (low n° 1) : rejeté. Le pas-à-pas ne lit le run que si `chainRun()` retrouve la même chaîne (étapes, options, réglages) ; sinon il déroule la visite guidée de la chaîne éditée. `sequence()` est donc toujours celle de ce qui est affiché.
- Pre-existing : les E2E `rag_rerank` J5 échouent aussi sur `main` (traités ailleurs, Z1).

Le contrôle ajouté à `rag_lab_self_rag` ne tourne qu'avec un classifieur local, absent de ce poste : non joué.

E2E joués après correctif (`rag`, `rag_rerank`, `rag_lab`, `rag_lab_views`, `rag_lab_evaluate`) : les contrôles S23 du pas-à-pas (scénario `rag_lab`) et des barres passent ; restent les échecs préexistants (`rag_rerank` J5, `rag_lab` « Composer », `rag_lab_views` Comparer).
