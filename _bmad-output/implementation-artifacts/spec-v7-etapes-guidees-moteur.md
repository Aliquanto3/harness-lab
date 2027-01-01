---
title: 'V7 : étapes guidées, moteur et modules 2 à 4'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Fiche : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/fiche-v7.md`. Vocabulaire : `session/guide.py`, copié dans `app.js` (un test lit les deux). V8 et V9 n'ajoutent que des données.

## Une étape (`scenarios.yaml`)

`{target, done_when, action?, needs?, optional?, learner_decides?}`, une phrase par étape dans `do_steps_text` (12 mots au plus, test).

| Champ | Rôle |
|---|---|
| `needs` | brique (`rag`) ou composant (`mcp.datagouv`, `tools.public_holidays`) : s'il est indisponible, sa raison est écrite dans la ligne, l'étape reste à faire |
| `optional` | étapes finales seulement ; la phrase porte « facultatif » ; « Scénario suivant » est offert tout de suite |
| `learner_decides` | obligatoire avec `approval_resolved` et `overflow_resolved` : aucune action |

## Conditions

| Genre | Termes | Règle |
|---|---|---|
| Moment | `turn_completed:n`, `turn_ended:n`, `tool_called:x`, `tool_asked:x`, `approval_resolved`, `overflow_resolved`, `conversation_cleared`, `cache_cleared`, `eval_run_ended:n` | après la fin de l'étape précédente ; un tour doit aussi avoir commencé après elle |
| État | `brick_on:x`, `brick_off:x`, `option_on:x`, `option_off:x`, `trio_cut`, `prompt_changed` | vrai tant qu'il tient |
| Page | `prompt_filled:i`, `compare_opened` ; `step_opened:type`, `drawer_opened:x`, `map_opened`, `spend_opened` | les deux premiers comptent même tôt, les autres après l'étape précédente ; jamais bloquants |
| Main | `manual` | « C'est lu, étape suivante » |

`tool_called` : l'outil a tourné, même en erreur. `tool_asked` : aussi quand un hook bloque l'appel ou que l'apprenant le refuse (`hooks`, `injection_doc`).

## Rôle du bouton (`guideNow`)

1. Étape refusée par la page, ou brique de l'action ou de l'outil indisponible : la raison, « Passer cette étape ».
2. Tour fini sans l'outil (`missed`) : « Le modèle n'a pas appelé {outil}. », « Rejouer le prompt », et « Passer cette étape » à côté.
3. Sinon : action, lecture ou décision, comme V1.
4. Dernière étape (ou seulement des facultatives ensuite) à lire, à passer ou facultative : « Scénario suivant ».

Pendant un tour, une action que la séance refuserait est grisée.

## Ajouts au vocabulaire de la spec

Comblés ici pour que les tableaux V8 et V9 s'expriment : `tool_asked`, `turn_ended`, `option_on/off` (cocher un outil, un hook, un serveur, régler un garde-fou), `trio_cut`, `cache_cleared` ; actions `try_guardrail`, `clear_cache` ; cibles `orchestration`, `context`, `schema`, `gauge`, `cache_gauge`, `overflow`, `trifecta`, `option`.

## Choix

- `rag_agentic` a six étapes, une action chacune, là où le tableau réunit l'extinction des deux briques.
- « Télécharger » (RAG) n'est pas une étape : la raison de la carte est écrite dès la première étape (`needs: rag`).
- Une décision dont la carte n'est jamais venue (tour fini sans demande d'accord ni débordement) offre « Passer cette étape ».
- À l'étroit (1024 px et moins), Vue humain seule : le volet qu'une étape ouvre s'affiche seul, et ⛶ ou Échap ramène à la Vue humain. Sans cela, les cinq volets côte à côte étaient illisibles à 390 px.

## Tests

Moteur et contenu : `tests/test_guide*.py`. Par clics : `parcours_outils`, `parcours_rag_mcp` (modèle d'embedding absent, ou prêt après `rag`), `parcours_sans_outil`, `parcours_etroit`. `/_e2e/plain` prépare le faux modèle sans outil ni réflexion.

## Reports

- V8 : `s_scenario_suivant` (4c) se sert de `skills`, encore sans parcours ; à déplacer quand V8 l'équipe.
- V8 et V9 : `open_map`, `open_spend`, `open_page`, `try_guardrail`, `eval_run_ended`, `approval_resolved` et `overflow_resolved` n'ont pas encore de scénario livré, donc pas d'E2E par clics ; le moteur est couvert par les tests Python.
- À 390 px, hors parcours, cinq volets ouverts côte à côte restent illisibles (existant).
