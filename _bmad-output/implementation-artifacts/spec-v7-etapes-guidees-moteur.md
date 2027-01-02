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

## Revue

### Passe 1 (2027-01-01, SHA revu 76f625c7, CI rouge corrigée dans la passe)

- Important, high, CI : `test_content_language.py` chargeait les scénarios avec un registre partiel (7 échecs). Corrigé : `fake_engine.scenario_ids()` rend les registres de la session, comme au démarrage, pour les quatre fichiers qui appellent `load_scenarios` ; un nom faux dans une étape échoue désormais en test (constat 4 du second avis).
- Important, medium, revue : premier prompt passé ou coché sans envoi, puis le second envoyé une fois : `turn_completed:2` n'était jamais coché avant un second envoi (`mcp_lazy`, `global_memory`). Corrigé : les étapes de tour ou d'outil passées à la main comptent (`guide._credit`).
- Important, medium, revue : à 390 px, le volet Orchestration s'ouvrait seul mais l'étape dépliée était hors de vue. Corrigé, E2E `parcours_etroit` (4 échecs sans le correctif).
- Important, low, second avis 1 : scénario changé pendant qu'une étape se fait, le numéro d'étape valait pour le nouveau. Corrigé : `guide_mark` et `guide_do` reçoivent `scenario` (facultatif), 404 s'il n'est plus actif ; test et E2E.
- Nit, low, revue : sous 750 px de haut, les prompts cachés faisaient désigner le menu des volets. Corrigé : le compteur, qui les ramène, est désigné.
- Nit, low, revue : un refus restait « Passer cette étape » après un changement d'état de la séance (modèle chargé). Corrigé : il tient jusqu'au prochain tour ou changement d'état.
- Nit, low, revue : « Rejouer le prompt » d'une étape sans action cochait l'étape (aucun scénario livré). Corrigé.
- Nit, low, second avis 2 : un signal de page reçu entre l'effacement et « Annuler » est perdu. Rejeté : l'annulation rend l'état d'avant, comme demandé.
- Second avis 3 : voulu par la fiche. Second avis 5 : écarté, `brick_on` est joué avec `rag` avant le scénario. Second avis 6 : écarté, rien de perdu.
- Complexité : 0 constat (les faits repartent à zéro à chaque lancement, un fait « briques » identique n'est pas ajouté).
