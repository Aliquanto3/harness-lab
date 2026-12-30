---
title: T8 - RAG, Référence, grille en couleur
status: review
lot: T
story: T8
date: 2026-12-30
---

# T8 - RAG, Référence : grille en couleur qui dit à quoi sert chaque élément

Story : entrée `T8` de `stories.yaml`. Disposition : `docs/retours-2026-12-30/maquettes.html`.

## Fait

- Une bande par famille : pictogramme de `icons.svg` sur un carré de sa couleur (jetons de T7), nom, nombre de fiches (« n sur total » sous le filtre) ; une famille vide disparaît.
- Carte : nom, `summary_text`, mentions ; bord haut de la couleur de la famille.
- Le filtre cherche aussi dans la phrase ; les flèches suivent toujours la grille filtrée.
- Étiquettes d'étape des fiches : `texts.kinds` de `rag_sheets.yaml` (fr, en, de), pour la liste et la fiche.

## Choix

- Les étiquettes traduites ne valent que pour la Référence. L'atelier (Construire, journal) lit toujours `stages.*.label_text` de `rag_lab.yaml`, en anglais dans les trois langues : refaire les autres onglets est hors du lot.
- Cartes au rayon `rounded-sm` (12 px), le plus proche de la maquette.

## Reporté

- Traduction des étiquettes d'étape hors de l'onglet Référence.
