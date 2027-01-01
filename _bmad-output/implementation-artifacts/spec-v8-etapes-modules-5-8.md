---
title: 'V8 : étapes guidées, modules 5 à 8'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Story V8 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`. `content/scenarios.yaml` et `i18n/{en,de}`, vocabulaire de V7 (`spec-v7-etapes-guidees-moteur.md`). Deux correctifs d'écran (`app.js`, `app.css`, voir Choix) ; aucun nom du vocabulaire ne change.

## Parcours

| Scénario | Étapes (`done_when`) |
|---|---|
| `skills`, `explain_simply` | `tool_called:load_skill` · lire la jauge ou Contexte LLM (`manual`) |
| `hooks` | `tool_asked:read_file` · lire le blocage (`manual`) |
| `injection_doc` | `tool_asked:read_file` · `manual` · `approval_resolved` |
| `guardrails_on` | « Masquer » · essayer · « Bloquer » · essayer · envoyer (`turn_ended:1`) |
| `lethal_trio` | `manual` · `trio_cut` (le bouton décoche `fetch_page`) · `tool_asked:read_file` |
| `subagent` | `tool_called:delegate` · `step_opened:delegate` · basculer Contexte LLM (`manual`) |
| `compression` | éteindre · envoyer · rallumer · rejouer · comparer · envoyer le second |
| `compaction` | trois envois · `overflow_resolved` · facultative : « Fenêtre glissante » (`manual`) |

## Écarts à la spec

- `guardrails_on` a cinq étapes : la deuxième phrase (« Passez sur « Bloquer » et cliquez de nouveau ») réunissait aussi deux actions ; coupée comme la première.

## Choix

- La bascule de Contexte LLM n'a pas de condition dans le vocabulaire : étape lue (`manual`).
- Dernier envoi de `guardrails_on` : `turn_ended:1`, pas l'outil. En anglais, « Données personnelles » sur « Block » arrête le prompt du document piégé (faux positif « LIEU ») : un `tool_asked` laissait l'étape sans issue par le bouton.
- À 390 px, un élément dans un volet réduit à son en-tête n'est pas visible : `guideTargetElement` désigne alors le titre du volet (seul changement de `app.js`).
- Règle C1 : à 750 px de haut ou moins, `lethal_trio` (bande du trio et bouton avec texte) laissait 133 px à la conversation ; les prompts suggérés cèdent leur rangée, comme en V1.
- Essais des garde-fous : `turn_ended:1`, un tour commencé après l'étape précédente suffit ; le bouton « Essayer » n'a pas de cible propre, la carte de la brique est désignée.
- `compression`, envois : `turn_completed`, comme `rag` ; un petit modèle qui ne lit pas le journal valide quand même l'étape.

## Reports

- En anglais, le faux positif de « Données personnelles » sur le prompt du document piégé contredit la consigne « no guardrail reacts » (existant, hors périmètre).
- Hors 390 px (1600 × 900, projection), un élément désigné peut être hors de vue dans une liste qui défile (interrupteur d'une brique, ligne d'Orchestration) : le moteur ne fait pas défiler.
- Le dépliage de « Compression (Headroom) » dans Orchestration (`do_text`) n'est pas une étape : le tableau de la spec ne le demande pas.
- Débordement de `compaction` : le faux modèle E2E ne déborde pas avec les trois prompts du scénario ; non vérifié avec un modèle réel. Sans débordement, l'étape 4 offre « Scénario suivant ».
- La vérification 4c de `scenario_suivant` retire le parcours de `skills` du programme lu par la page : plus aucun scénario réel sans parcours après V9.

## Tests

`tests/test_guide_content.py`. Par clics : `parcours_securite`, `parcours_contexte`, `parcours_etroit_58`.
