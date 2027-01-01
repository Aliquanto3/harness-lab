---
title: 'V15 : couleur des mesures en tokens, token ajouté jamais coupé'
type: 'bugfix'
created: '2027-01-01'
status: 'review'
---

Retours R13, R23, R25 (icônes) et R18 (coupure), rouverts par le juge des preuves. Suite de V2 et V11 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`.

## Contenu

- Sixième couleur de mesure, `measure-tokens` : `#A8431F` en clair, `#EE9570` en sombre, 4,97:1 et 5,63:1 au pire des fonds de texte.
- `footprintTable` : une ligne qui apporte son `icon` est une mesure en tokens (lu, écrit, débits, réflexion, réponse) et prend cette couleur.
- « Le texte jusqu'ici » : chaque token ajouté est un bloc `inline-block` ; ses retours à la ligne sont entre les blocs.
- R20 (« 1.5 » à côté de « 0,2 ») : la saisie du script. Un champ numérique rempli par `fill("1.5")` garde le texte injecté ; écrit par la page ou tapé « 1,5 », il affiche « 1,5 » (Edge `fr-FR`). Aucun changement.

## Reports

- Les champs numériques suivent la langue du navigateur, pas celle de l'application : application en anglais dans un Edge français, la virgule reste.
- Tuiles de coûts de l'Atelier RAG : la ligne « Tokens » n'a pas de pictogramme.
