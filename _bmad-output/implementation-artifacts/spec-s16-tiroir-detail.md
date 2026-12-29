---
title: 'Lot S, story S16 : tiroir de détail commun et résumé de chaque brique'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Contrat « Tiroir de détail » du SPEC, employé ensuite par S17, S19 et S20, et une phrase de résumé par brique. Aucun écran ne l'emploie encore.

## Réalisation

- `web/static/detail-drawer.js` (API décrite en tête du fichier), styles dans `pages.css`, textes `common.detail_drawer` en fr, en et de.
- `summary_text` (90 caractères au plus) dans les douze `content/bricks/*.yaml` et leurs surcouches, champ de `BrickContent` et de la charge utile des briques.
- `floating.js` passe à `close` l'identifiant du panneau ouvert ; le panneau du glossaire passe au-dessus du tiroir.

## Vérification

`tests/test_bricks.py` (trois langues, borne à 90, charge utile) ; E2E `detail_drawer` sur une page de test.

## Reports

- S17 : ouvrir le tiroir de détail ne ferme pas `edit-drawer` ni `memory-drawer` déjà ouverts (seul le sens inverse est au contrat) ; à régler dans `app.js` quand le panneau des briques emploiera le module.
