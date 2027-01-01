---
title: 'V10 : Atelier LLM, Transformation'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Source : section V10 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`.

## Sort de chaque critère

| Critère | Sort |
|---|---|
| « Mon texte » sur fond vert clair, choisi ou non, contour bleu s'il est choisi | fait ; bordure verte comme la maquette ; grisé (témoin absent), il reste vert, bord tireté |
| « Ralenti » et texte désigné sur fond jaune clair | fait ; leurs contours passent du bleu à `--color-accent`, comme la maquette |
| 9 s par geste clé en « Normal » | fait (`HOLD_MS.key`) ; film mesuré à 62,4 s ; « Lent » 2,2 et « Rapide » 0,4 inchangés |
| Une, deux et trois flèches | fait, `icon("play")`, `aria-hidden` |
