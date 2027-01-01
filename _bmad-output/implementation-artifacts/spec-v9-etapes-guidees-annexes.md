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
- `evaluation-guide.js` : la ligne d'étape de `/evaluation`, pour un scénario dont une étape vise `page:/evaluation`. Elle lit `/api/state`, agit par les boutons de la page (« Tout lancer », étape 3), enregistre le prompt système, lance le scénario suivant.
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
- `c1_tous_scenarios` sans l'extra `guardrails` : `guardrails_on` (parcours V8) laisse 123 px (fr) et 107 px (de) à la conversation à 1280 x 720, mêmes mesures sur V8 seule (`fe5f9fa1`).
