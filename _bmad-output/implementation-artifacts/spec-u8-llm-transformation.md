---
title: 'U8 : Atelier LLM, Transformation'
type: 'feature'
created: '2026-12-31'
status: 'review'
---

Source : section U8 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md`.

## Sort de chaque critère

| Critère | Sort |
|---|---|
| « vecteur » remplace « fiche » | fait en fr, en, de ; défini dans l'introduction de la page et au pas 1 ; « Invente la fiche d'un chat » inchangé |
| Titres | « 2. L'attention », « 4. Répétition (28 couches) » ; le nombre vient du modèle affiché (40 avec un modèle plus grand) |
| « Le test » | « Expérience : cacher un mot », sans numéro, bord tireté, à la même place ; le film devient le pas 5 |
| « Ralenti » | au-dessus des arcs, sur la ligne de la traduction ; flèche vers le texte, encadré ; sous 900 px, juste au-dessus du texte |
| Flèches | `i-arrow-left` et `i-arrow-right` ajoutés à `icons.svg` |

## Choix

- Le message ne s'affiche que pendant la lecture sur une couche clé : en pause ou geste par geste, le film n'est pas ralenti.
- Lecteur d'écran : le message visible est `aria-hidden` ; l'état le dit une fois par couche clé, avec le texte désigné. Le film reste muet ailleurs.
- « Pour aller plus loin » perd ses lignes « La fiche » et « Regarder » : ces noms sont maintenant ceux des pas.
- À 1366 × 768, les noms plus longs prennent une seconde ligne : les deux notes du haut se suivent en un paragraphe pour que le film tienne toujours dans l'écran.

## Reports

- `glossary.yaml` (U1) n'a d'entrée ni pour « vecteur » ni pour « attention ».
- Les cahiers de recette déjà datés (lot S) gardent « six pas », « 28 fois » et « Le test ».
