---
title: "U3. Passer au scénario suivant depuis la fin d'un scénario"
status: review
---

# U3. Passer au scénario suivant depuis la fin d'un scénario

Demande : section U3 de `SPEC.md`. Empilée sur U2 (PR 408).

## Fait

- `app.js` : le bouton « Faire cette étape » (`#guide-do`) devient, parcours fini, « Scénario suivant : {titre} » ; il appelle `stepScenario(1)`, et sa cible vient de `scenarioTarget(1)`, la même que la flèche (parcours choisi compris).
- Avertissement « La conversation sera vidée. » écrit à côté (`aria-describedby`). Pendant un tour, blocage et raison de la flèche.
- Dernier scénario du parcours : « Parcours terminé. C'était le dernier scénario du parcours. », sans bouton.
- Le halo de la flèche est retiré. La phrase « Parcours terminé. Passez au scénario suivant. » reste pour le lecteur d'écran (et dans le bandeau de projection) mais n'est plus affichée à côté du bouton : à 1280 × 720, la conversation passait à 121 px (règle C1 : 138).
- Focus : le bouton n'est plus jamais `disabled` (`aria-busy`) ; après le lancement, il reste sur le bouton, sinon sur le compteur d'étapes (première étape sans action) ou le champ (scénario sans parcours).
- Double clic et touche maintenue ignorés.
- Trois langues, `docs/guide.md`, E2E `scenario_suivant` (nouveau) et `parcours_guide` (réaligné).

## Limites

- Seuls les quatre scénarios du module 1 ont un parcours guidé : ailleurs, pas de bouton. Aucun des parcours livrés ne finit sur l'un d'eux : le message de fin est joué en E2E avec un parcours « Découverte » modifié à l'entrée de la page.
