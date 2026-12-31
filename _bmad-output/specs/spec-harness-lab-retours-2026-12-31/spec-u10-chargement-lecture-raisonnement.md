---
title: U10 - Atelier LLM, Chargement, Lecture, Raisonnement
status: review
lot: U
story: U10
date: 2026-12-31
---

# U10 - Atelier LLM, Chargement, Lecture, Raisonnement

Story : section U10 de `SPEC.md`.

## Choix

- Chargement : les quatre étapes passent de la ligne à la colonne (titre à gauche, durée à droite), flèches comprises. L'accolade est un crochet dessiné et sa phrase (« Mesurées ensemble : {durée} »), placée avant la liste des trois étapes dans le document : lue une fois, avant elles. La note qui dit pourquoi (un seul appel du moteur) vient après les quatre blocs, à l'écran comme au lecteur d'écran. Le détail mesuré (étapes d'un serveur ou d'un modèle cloud) suit la même mise en ligne.
- Lecture : un tableau d'une colonne (débit de lecture, débit de sortie, puis les cinq lignes de `footprintRows`). Une réponse arrêtée ou en erreur garde ses chiffres connus (coût d'un appel cloud surtout), sous le titre « Réponse interrompue » ou « Réponse en erreur » ; le reste est « non mesuré ». Pas de tableau pour un appel refusé avant toute réponse : rien n'en est connu. La phrase « non communiqué par ce moteur » devient « non mesuré ».
- Raisonnement : un tableau sous les colonnes, affiché quand les deux générations ont pris fin, quel que soit leur état, retiré dès qu'on relance (il revient avec les textes si la demande est refusée). Une colonne « (interrompue) », « (en erreur) » ou « (n'a pas eu lieu) » le dit dans son titre et garde ses chiffres connus. Les lignes de tokens et d'empreinte sous chaque colonne disparaissent.
- `footprint-table.js` inchangé ; `footprintBlock` (`llm.js`) reçoit les lignes propres à l'écran.

## Reports

- Le cahier de recette du lot S (L-9) cite encore « durée commune » : document daté, non repris.

## Vérification

- E2E `llm_screen` (U10 : accolade, tableaux de lecture et de raisonnement, en, de, deux thèmes, projection, 390 px, 1366 × 768), `llm_live`, `llm_loop`, `llm_structured`.
