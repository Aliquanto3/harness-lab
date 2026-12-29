---
title: S31 - RAG, Référence, grille et fiche superposée
status: review
lot: S
story: S31
date: 2026-12-29
---

# S31 - RAG, Référence : grille et fiche superposée

Story : entrée `S31` de `stories.yaml`.

## Fait

- `rag/sheets.py` : sept familles (`FAMILIES`), celle d'un composant déduite de son étape (`FAMILY_OF_KIND`) ; `families` et `family` dans la liste servie.
- `rag-sheets.js` : grille, filtre (compte en `role="status"`), `dialog` hors des panneaux, `openSheet` exporté pour les autres onglets, adresse `#sheets/<type>/<id>`.
- `rag.js` : l'ancre `#sheets/…` ouvre Référence et reste dans l'adresse.
- « À lire en premier » : mention sur les trois boutons, avec la raison en tête de leur fiche.

## Écarts à la maquette

- L'étape est écrite sous les seuls composants de même nom (classifieur local, API de décision) ; les noms sont ceux du contenu, non ceux, raccourcis, de la maquette.
- L'ancien titre « État de l'art » et son chapeau sont repris en tête des sept fiches concernées.

## Acceptation

| Critère | Vérification |
|---|---|
| Toutes les fiches, chacune une fois, chacune avec sa famille | `tests/test_rag_sheets.py`, E2E `rag_lab_sheets` |
| Échap, clic hors de la fiche, Fermer : focus et défilement rendus | E2E `rag_lab_sheets` |
| « memoire » trouve la fiche accentuée ; sans résultat, c'est dit | E2E `rag_lab_sheets` |

## Reports

- Le lien « démonstration » des fiches et les numéros d'onglets : S28.
