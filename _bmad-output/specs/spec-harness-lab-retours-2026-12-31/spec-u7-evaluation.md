---
title: U7 - Onglet Évaluation
status: review
lot: U
story: U7
date: 2026-12-31
---

# U7 - Onglet Évaluation

Story : section `U7` de `SPEC.md`, maquette `maquette-u7-evaluation.html`.

## Fait

- Page `/evaluation` (`evaluation.html`, `evaluation.css`, `evaluation.js` : état, requêtes, liste ; `evaluation-case.js` : fiche et essais ; `evaluation-compare.js` ; `evaluation-ui.js`). `agent-eval.js` et `agent-eval.css` supprimés ; `agent-eval-badge.js` garde au Harnais le badge « Cas : titre » et le chemin de « En faire un cas » (`/evaluation?case=<id>`).
- `GET /api/agent_eval/cases` donne en plus `prompt`, `history_count`, `bricks` (12), `tools`, `rules` ; `/state` donne `window`, `busy_text` et le prompt système entier. Aucun champ retiré.
- `GET /api/agent_eval/runs/{id}/side_by_side?case_id=` : étapes alignées, écarts, verdict par règle et par essai, mesures au format de `footprint-table.js` (`agent_eval/side_by_side.py`).
- `Change` : `absent` devient `not_run` (« non lancé »), pour un cas non joué d'un côté ou de l'autre.
- `/?open=model` et `/?open=<brique>` ouvrent le menu du modèle ou le tiroir : ce sont les liens « Changer » de la page.
- `footprint-table.js` et `dialog.js` non modifiés. Calcul de l'arrêt, des plafonds, de pass@k et de pass^k non modifié.

## Écarts avec la maquette

- « Vous changez de modèle ou de prompt », sans « ou de brique » : chaque cas rejoue ses propres briques, en changer une au Harnais n'a pas d'effet sur lui. La page le dit à l'étape 3.
- La phrase sur la conversation vidée est en haut de la page, au-dessus des trois lancements, et non sous le dernier.
- Le texte des réponses, des tâches et des résultats est montré mais pas comparé : il change à chaque essai, tout serait marqué « Écart ». Une légende le dit.
- « Tout lancer » joue aussi « Mes cas » (comportement de l'ancienne suite).

## Acceptation

| Critère | Vérification |
|---|---|
| Septième onglet avant « Modèles », bouton du Harnais retiré, « En faire un cas » mène à l'onglet | `test_web_app.py`, `test_agent_eval_ui.py`, E2E `agent_eval` |
| But, puis trois étapes | `test_agent_eval_ui.py` |
| Demande, 12 briques, outils, règles, attendu, défaut avant le lancement | `test_agent_eval_api.py`, E2E `agent_eval` |
| Trois essais côte à côte, écarts dits par un mot | `test_agent_eval_side_by_side.py`, E2E `agent_eval` |
| Verdict par règle et par essai, avec la raison | `test_agent_eval_side_by_side.py`, E2E `agent_eval` |
| Prompt système en entier, « règles fixes sur le journal, sans LLM » | E2E `agent_eval` |
| Durée, coût, électricité, carbone ; « non mesuré » | `test_agent_eval_side_by_side.py`, E2E `agent_eval` |
| Corrigé, régressé, inchangé, non lancé | `test_agent_eval_runs.py`, E2E `agent_eval` |
| Séance unique, conversation vidée dite avant, configuration rétablie | `test_agent_eval_runner.py`, E2E `agent_eval` |
| Sept onglets en trois langues dès 840 px, 390 px, projection, clair, sombre, clavier | E2E `evaluation_page` |

## Reports

- Les plafonds d'appels des cas fournis restent à mesurer (report antérieur, inchangé).
- `projection_pages`, « /rag#build : « Construire » affiché » : échec en français, le même sur `origin/main` ; non traité ici.

## Vérifications

- E2E, 261 vérifications, 0 échec : `agent_eval evaluation_page themes mcp_lab ponts_ateliers bar_footprint model_menu clavier_lecteur`. Avant la fusion de U2 et U3, sans échec : `h5 linked_view agent_case barre_du_bas`.
- « Écart » à l'écran : le faux modèle joue trois fois la même chose, la réponse du serveur est donc modifiée par le test ; l'alignement est vérifié par `test_agent_eval_side_by_side.py`.
- Aucun essai avec un vrai modèle.

## Revue

### Passe 1 (2026-12-31, SHA revu 12d66174, CI verte)

- **Important**, medium, second avis 1 : l'eau d'un essai ou du total, connue pour une partie des appels seulement, s'affichait comme complète. Corrigé : `measure` donne `calls` et `water_measured`, le tableau écrit « (partiel) ». Test : `test_a_water_known_for_some_calls_only_is_counted_as_partial`.
- **Important**, medium, second avis 4 : un cas interrompu (1 essai sur 3) ou joué 1 fois contre 3 se comparait sans que l'écran le dise. Corrigé : `CompareRow` donne `a_tries`, `b_tries`, `uneven` ; la page écrit les essais lancés et réussis de chaque côté, « à confirmer » sur la ligne et un avertissement sous le résultat. Classement, pass@k et pass^k inchangés. Tests : `test_compare_runs_says_when_the_tries_are_uneven`, E2E `agent_eval`.
- **Important**, low, relecteur : `GET /state` en échec à l'ouverture, les lancements restaient actifs sans l'avertissement sur la conversation vidée ; `GET /cases` en échec, la page restait sur « Chargement des cas… » et perdait le cas de l'adresse. Corrigé. Test : E2E `evaluation_page` (« serveur muet à l'ouverture »).
- **Nit**, low, second avis 2 : pas d'anneau sur la zone de détail ni sur la comparaison quand elles reçoivent le focus. Corrigé (`:focus-visible`), sans test dédié.
- **Nit**, low, second avis 3 : zone `role=status` recréée à chaque essai. Corrigé : l'avancement passe par `#ev-live`, permanent. Test : E2E `agent_eval`.
- **Nit**, low, relecteur : DESIGN.md et EXPERIENCE.md disaient encore « cinq » ou « six pages » et l'ancienne liste d'onglets ; quatre tests qui parcourent les pages oubliaient `evaluation`. Corrigé.
- Vérifié sans défaut : `absent` n'a plus de lecteur et les exécutions ne vivent qu'en mémoire (aucune sur le disque) ; restauration après arrêt et erreur côté serveur, indépendante de la page ; second lancement refusé (409) ; barre de 360 à 1700 px en trois langues ; aucun texte écrit comme HTML.
- Complexité : 0 constat (20 exécutions gardées au plus, alignement borné par le plafond d'appels).
- Proposé pour REVIEW.md : « Une somme ou une comparaison affichée dit ce qui lui manque : appels sans mesure (« partiel »), essais non lancés ou en nombre différent. »
