---
title: 'V1 : « Scénario suivant » toujours atteignable'
type: 'bugfix'
created: '2027-01-01'
status: 'review'
---

## Règle du bouton du parcours

Fondée sur la place et le type de l'étape, jamais sur le scénario (`renderGuideButton`).

| Étape courante | Bouton |
|---|---|
| avec `action` | « Faire cette étape » |
| à lire (`done_when: manual`, sans `action`), pas la dernière | « C'est lu, étape suivante » : la coche |
| à lire, la dernière, ou parcours fini | « Scénario suivant : {titre} » et son avertissement : coche, puis la flèche |
| observée par la séance, sans `action` | aucun : `learner_decides: true` obligatoire (test sur `scenarios.yaml`, trois langues) |

Au dernier scénario du parcours choisi, la dernière étape à lire garde « C'est lu, étape suivante ».

## Choix

- `learner_decides` n'est pas envoyé à la page : elle n'en a pas besoin (aucune étape ne l'emploie avant V8).
- Sous 800 px de haut, sur la dernière étape à lire, les prompts suggérés laissent leur rangée à la conversation (138 px à 1280 x 720).
- La ligne du parcours dépasse alors deux rangées : seuil de `entete_vue_humain` réaligné pour cet état.
- Faux serveur : le prompt du scénario Raisonnement rend une réflexion, pour le parcourir par clics.

## Reports

- Avec un modèle qui ne raisonne pas, « Dépliez le raisonnement » refuse ; l'étape se coche dans la liste du compteur (V7 : « la raison est écrite et l'étape reste cochable »).
