---
title: 'Lot S, story S17 : panneau des briques compact'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Une ligne par brique (interrupteur, nom), le résumé au survol ou au focus, et tout le reste de la carte dans le tiroir de S16, ouvert par le nom.

## Réalisation

- `app.js` : `renderBricks` pose la légende, les groupes et les lignes (`brickLine`) ; `brickDetail(brick)` rend le contenu du tiroir, avec les mêmes fonctions d'options, inchangées (`guardrailsParts`, `installDetails`, `permissionParts`, `variantParts`…). `openBrickDetail(id)` ouvre ; `renderBricks` appelle `refreshDetail`.
- Écrits dans la ligne : « Imposé par ce modèle » (cadenas), « Sort du poste », « À installer », « Au prochain message », « À vérifier » (écart d'un serveur MCP), et le début de la raison d'une brique que le modèle ne permet pas (deux lignes ; une seule au-delà de deux raisons), entière dans le tiroir et pour un lecteur d'écran.
- Dans le tiroir, la liste d'options et l'explication sont dépliées ; la liste se replie encore.
- Un seul tiroir : `openBrickDetail` ferme `edit-drawer` ou `memory-drawer` d'abord, et renonce si un texte n'est pas enregistré. À leur fermeture, le focus revient au nom de la brique. « Annuler » (`.d2-undo`) passe au-dessus du tiroir ouvert.
- Parcours guidé : le nom de la brique est désigné, puis « Modifier le prompt » dans le tiroir (`onDetailChange`, ajouté à `detail-drawer.js`). « Aller au réglage » du trio létal : le tiroir sur la première option si la brique est allumée, sinon son interrupteur.

## Vérification

E2E `brick_panel` (1600 × 900, trois langues, survol, interrupteur, nom, redessin, un seul tiroir, 390 px) et scénarios touchant une carte, par `open_brick`.

## Reports

- Le trio létal donne la brique du réglage, pas l'option (`_trifecta_state`) : le tiroir désigne la première option, pas H1 ou H5.
- La progression d'un téléchargement se lit dans le tiroir seulement ; la ligne garde « À installer » (S13).
- `docs/assets/atelier.jpg` montre encore l'ancien panneau.
