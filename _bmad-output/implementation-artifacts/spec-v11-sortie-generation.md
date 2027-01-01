---
title: 'V11 : Atelier LLM, cadre du token tiré et réglages A et B alignés'
type: 'fix'
created: '2027-01-01'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, V11. Branche empilée sur `feat/v2-icones-couleur`.

## Ce qui change

| Point | Choix |
|---|---|
| Cadre du token tiré | `.llm-sofar-token.is-last` en `inline-block`, `max-width: 100%`, `line-height: 1.4` |
| Réglages A et B | la phrase `compare.shared_text` sort de la colonne A, au-dessus de `#compare-lanes` ; texte inchangé |

## Écart à la spec

- La spec dit `white-space: pre`. Le cadre garde `pre-wrap` (hérité) : avec `pre`, un token plus long que la ligne déborderait de la boîte. Un `inline-block` passe déjà entier à la ligne avec `pre-wrap`.

## Choix à connaître

- Un token « retour à la ligne » se dessine « ↵ » dans un cadre d'une ligne : tant qu'il est le dernier, « dernier » reste à côté ; le saut de ligne apparaît quand un token le suit.
- La mention « dernier » n'est pas dans le cadre : elle peut passer seule à la ligne.

## Vérifications

- E2E `llm_screen` : `_lab_sofar_frame` (bout de ligne, token plus long que la ligne, retour à la ligne, espace seule, 390 px, projection) et `_lab_lanes_aligned` (fr, en, de ; 1280, 1440, 1920 px ; vues essentielle et complète ; empilement à 390 px). Les deux défauts reproduits avant correctif : cadre coupé en deux lignes, écart de 29 px entre les colonnes.
- Faux témoin (`tools/e2e/launch_app.py`) : le fichier `e2e-witness-token` donne le token entier du prochain tirage.
