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

## Revue

### Passe 1 (2026-12-30, SHA revu 342106d1, CI verte)

- Important, medium, revue, corrigé : le filtre ne trouvait plus une étape par son nom des autres onglets. « chunking », « vector store » ou « query understanding » ne gardaient aucune des fiches de l'étape en français et en allemand, alors que Construire affiche ces mots. `workshop_label_text`, servi et cherché, jamais affiché ; vérifié par `test_rag_sheets.py` et par l'E2E.
- Nit, low, revue, corrigé : en allemand, « Einbettung » et « Neusortierung » au lieu des termes du glossaire et des fiches ; « Embedding » et « Reranking ». En français, « Vectorisation » et « Reclassement » restent (critère 2 : aucune étiquette en anglais).
- Nit, low, second avis, corrigé : nom accessible de la carte trop long ; le nom et les mentions, la phrase en description (`aria-describedby`).
- Nit, low, second avis, corrigé : `icon()` de `icons.js` réemployé.
- Nit, low, revue, corrigé : la grille n'était vérifiée à 390 px et en projection qu'en français ; l'allemand aussi.
- Nit, low, second avis, rejeté : le bord sur `surface-raised` est déjà mesuré, à 4,5 (couple `--family` sur `surface-raised`, T7) ; T8 ajoute la page (`surface`, 3).
- Nit, low, second avis, rejeté : collision d'identifiants dans `_sheet_grid` ; 58 identifiants distincts, et une collision ferait échouer la comparaison des nombres.
- T7 : rien de perdu dans la fusion. Complexité : 0 constat (58 cartes, un parcours par frappe).
