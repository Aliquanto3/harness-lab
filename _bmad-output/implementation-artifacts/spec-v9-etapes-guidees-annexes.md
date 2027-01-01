---
title: 'V9 : étapes guidées, cache, évaluation, conclusion, métiers, annexes'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Section V9 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`. Moteur : `spec-v7-etapes-guidees-moteur.md`.

## Contenu

Les seize scénarios ont `do_steps_text` (12 mots au plus) et `guide_steps` en fr, en, de.

## Moteur et page Évaluation

- Une action de plus, `open_eval_compare` (étape 3 de la page Évaluation) ; aucun terme renommé.
- `evaluation-guide.js` : la ligne d'étape de `/evaluation`, pour un scénario dont une étape vise `page:/evaluation`. Elle s'affiche aussi pour `eval_fail`, joué dans Harnais (« Continuer dans Harnais »). Elle lit `/api/state`, agit par les boutons de la page (« Tout lancer », étape 3), enregistre le prompt système, lance le scénario suivant.
- `guide_payload` : pendant une exécution de cas (sans scénario actif), le dernier état émis reste lisible.
- Défaut corrigé (`guide.missed`) : le tour dont l'appel d'outil valide une étape ne dit plus que l'outil de la suivante n'a pas été appelé (`soc`).
- Défaut corrigé (`app.js`, `revealInPane`) : le troisième prompt ou une carte de brique désignés sont amenés dans leur volet (Orchestration exclue).
- Essai arrêté : l'appel sans réponse n'est plus écrit « Le modèle ne répond rien » ; avec du raisonnement, l'étape s'intitule « Réflexion interrompue ».
- Cadre du parcours (`app.css`) : autour de la réponse et de la carte H5, collées aux bords de la conversation qui défile, il est dessiné dans leur marge intérieure ; aucun message ne bouge (E2E `parcours_guide`, 1600 et 390 px).

## Choix

- `cache_claude` : quatre étapes facultatives, la première dit qu'il faut une clé ; « Scénario suivant » est offert d'emblée.
- Les gestes sans condition observable (« En faire un cas », « Journal d'audit », lectures) sont des étapes `manual`.
- `eval_compare` change le prompt système (phrase du formateur ajoutée au prompt par défaut), pas le modèle.

## Reports

- Serveur MCP hors réseau : la ligne dit « Le modèle n'a pas appelé … », pas la raison du serveur (comportement V7).
- Modèle servi ou cloud sans vidage de cache : « Vider le cache » refuse, la raison est écrite, l'étape se passe.
- Sur la page Évaluation, pas de liste cochable ni de « Masquer le parcours » (réglage dans « ⋯ » de Harnais).
- Aucune condition ne voit un cas enregistré ni le journal d'audit ouvert.

## Revue

### Passe 1 (2027-01-01, SHA revu 01c4150d, CI rouge à l'arrivée, corrigée ici ; CI du sha poussé suivie par l'orchestrateur)

- Important, medium, revue : `eval_fail` est un scénario d'évaluation, mais sa ligne ne s'affichait pas sur la page Évaluation (seuls comptaient les scénarios dont une étape vise la page). Corrigé : tous ceux du même module ; E2E aller et retour, fr, en, de, 390 px, projection.
- Important, medium, CI : `test_scenarios.py` attendait `rag_rerank` sans étapes (réaligné) ; `test_web_tokens.py` refuse un bouton estompé (règle d'opacité de la ligne retirée, celle de la page suffit).
- Important, medium, hérité de V8 : sans l'extra `guardrails`, 123 px (fr) et 107 px (de) de conversation à 1280 x 720. Corrigé : à 750 px de haut au plus, une raison de plus de 120 caractères tient sur deux rangées et défile (arrêt de tabulation) ; un clic sur le compteur la montre entière. 139 px au moins à chaque étape ; E2E dans `parcours_securite`.
- Important, medium, revue : consignes qui ne disaient pas les mots de l'écran. Allemand : « Menschenansicht » (Nutzeransicht), « Orchestration » (Orchestrierung), « korrigiert » (behoben), « Kontrollwiederholung » (Zeugen-Wiederholung), « Teilsystem », « Schutzregel ». Anglais : « guardrail » pour le garde-fou H1 (guard). Trois langues : `eval_case` oubliait « Assertion », exigée par « Enregistrer ». Corrigé ; test qui lit les noms dans `ui.yaml`.
- Important, medium, revue : page Évaluation, scénario relancé ou étape 1 décochée sans recharger la page : « Faire cette étape » ne faisait rien. Corrigé ; E2E avec un second onglet.
- Important, medium, E2E `agent_eval` : avant la première exécution, le bouton de la ligne, plein lui aussi, concurrençait « Lancer 3 fois » (règle de V13 : un seul bouton en avant). Corrigé : bouton à contour, comme dans Harnais.
- Important, medium, revue : dans le parcours E2E complet, `parcours_v9_evaluation` passait avant `agent_eval`, qui part d'une séance sans exécution : deux scénarios rouges. Corrigé : placé après `evaluation_reponses`.
- Nit, low, revue, corrigé : refus de « Scénario suivant » à la fin du parcours, muet ; modèle de reranking absent, la raison disait « envoyez d'abord le prompt » (`needs: rag.reranker`) ; quatre captures d'écran commitées, remises à celles de `main` ; `DENSE` inutilisée, retirée.
- Second avis 1 : écarté. `soc` est le seul des 37 scénarios avec deux étapes d'outil de suite, chacune a son prompt ; un tour lancé après l'étape 1 et fini sans l'outil est bien signalé (test, et vu en anglais).
- Second avis 2 : confirmé, corrigé (la phrase exacte de l'étape, ou une raison seulement après un refus).
- Second avis 3 : confirmé, corrigé (une lecture demandée pendant une autre est refaite aussitôt).
- Second avis 4 : confirmé, corrigé (deux refus identiques de suite : vérifié par clics).
- Nit, low, non corrigé : un lancement arrêté compte comme lancé (`eval_run_ended`), le parcours avance ; pas d'impasse.
- Complexité : 0 constat.
