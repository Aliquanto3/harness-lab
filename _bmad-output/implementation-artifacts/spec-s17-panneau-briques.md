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

## Revue

### Passe 1 (2026-12-29, SHA revu 170a4bd0, CI verte)

Branche à jour de `origin/main` (0 commit d'écart), pas de rebase. Complexité : 0 constat.

- **Important**, medium, second avis 1, corrigé : brique « À installer », l'interrupteur bloqué ne renvoyait plus à sa raison (l'ancienne carte le faisait). La raison entière est dans la ligne pour un lecteur d'écran, reliée par `aria-describedby`. À l'écran, « À installer » reste seul, mot fixé par la story, et la raison est dans le tiroir. Le survol, lui, ne montrait que le résumé de la brique, pas la raison.
- **Nit**, low, second avis 2, corrigé : `onDetailChange` recentrait « Modifier le prompt » et relançait le halo à chaque redessin. Seulement à l'ouverture et au changement de brique désormais ; contrôle ajouté à `parcours_guide`.
- **Nit**, low, second avis 3, rejeté : les deux étapes `brick:*` du contenu (raisonnement, mémoire courte) demandent d'éteindre la brique, l'interrupteur est donc la bonne cible. La seule étape qui passe par le tiroir (`system_prompt_edit`) désigne le nom, puis le bouton.
- E047 réécrit, confirmé voulu : « Réinitialiser » rend l'état du lancement, qui est désormais déplié. Le contrôle replie d'abord la liste, il n'est donc pas gagné d'avance.
- **Nit**, low, revue, corrigé : le refus d'ouvrir le détail sur un texte non enregistré n'était pas testé. Il tient, pour le prompt et pour la mémoire (`brick_panel`, par « Aller au réglage », seul chemin restant : les lignes sont inertes).
- **Nit**, low, revue, reporté (S13) : si un téléchargement échoue tiroir fermé, son message ne se lit qu'en rouvrant le tiroir ; l'ancienne carte l'affichait.
- Options, raisons et sorties réseau de l'ancienne carte : toutes retrouvées dans `brickDetail`, au clic, sans survol. Contrôles E2E réécrits : aucun affaibli. Sombre, projection et 390 px vus sur captures, sans débordement ; en projection, le panneau défile.
- **Pre-existing**, low, revue : `reload_and_reset`, « le message de réinitialisation ne déforme pas la barre » échoue à l'identique sur `origin/main` 8a4ce22f (jauge de 155 à 230 px). Non traité ici.
- E2E joués : `brick_panel`, `detail_drawer`, `parcours_guide`, `hooks`, `compression`, `reload_and_reset` ; aucun autre échec. Le contrôle du redessin échoue bien avec l'ancien comportement (défilement 113 px, un halo).
