---
title: T11 - Cahier de recette et documentation du lot T
status: review
lot: T
story: T11
date: 2026-12-30
---

# T11 - Cahier de recette et documentation (première partie)

Story : entrée `T11` de `stories.yaml`. Hors de cette partie : version, release, tag, captures.

## Fait

- `docs/recette/cahier-recette-lot-t-2026-12-30.html`, sur le modèle du lot S : 23 cas, les 11 retours couverts.
- `docs/guide.md` : couleurs des briques, bandeau du tiroir, « Activer », menu des modèles.
- `docs/modeles.md` : actions au bas du menu, modèle déclaré à la main sous un nom écarté.
- `changes/T2.md` complété, `changes/T11.md`.

## Seconde partie (après T3 et T4)

- Cas H-4 à H-8 rejoués à l'écran (Edge, faux llama-server, dossier de données temporaire) et corrigés : brouillons, « Réinitialiser » et « Annuler », refus avec motif, « Tout effacer » au-dessus des entrées.
- `docs/assets/atelier.jpg` (1600 × 900 réduit à 1280 × 720, comme la démonstration) et `docs/media/charte-v2/` atelier et MCP, clair et sombre (1280 × 900, fenêtre 8 192 pour que la barre tienne), pris avec le faux llama-server sous le nom `modele-demo`.
- Le GIF et la vidéo (`docs/assets/harness-lab-demo.gif` et `.mp4`) ne sont pas refaits.

## Reporté

- GIF et vidéo de démonstration, qui montrent l'interface d'avant le lot (`tools/demo/README.md`, avec un vrai modèle).
- À 1280 px de large, avec la mention « Premier palier atteint (60 %) », la barre du bas pousse le bouton « Réinitialiser » hors de l'écran (vu pendant les captures ; non comparé à la 2.9.0).
- Numéro de version et release, après accord d'Anaël.
