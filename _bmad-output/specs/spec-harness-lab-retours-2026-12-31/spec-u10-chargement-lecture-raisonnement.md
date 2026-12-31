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

- Chargement : les quatre étapes passent de la ligne à la colonne (titre à gauche, durée à droite), flèches comprises. L'accolade est un crochet dessiné et sa phrase, placée avant la liste des trois étapes dans le document : lue une fois, avant elles. Le détail mesuré (étapes d'un serveur ou d'un modèle cloud) suit la même mise en ligne.
- Lecture : un tableau d'une colonne (débit de lecture, débit de sortie, puis les cinq lignes de `footprintRows`). Comme en U9, aucun tableau pour une réponse arrêtée ou en erreur ; la phrase « non communiqué par ce moteur » devient « non mesuré ».
- Raisonnement : un tableau sous les colonnes, affiché quand les deux générations sont `completed` ou `limit`, retiré dès qu'on relance. Les lignes de tokens et d'empreinte sous chaque colonne disparaissent.
- `footprint-table.js` inchangé ; `footprintBlock` (`llm.js`) reçoit les lignes propres à l'écran.

## Reports

- Le cahier de recette du lot S (L-9) cite encore « durée commune » : document daté, non repris.
- En allemand, à 390 px en projection, le tableau du raisonnement coupe des mots (« Nachdenk/en ») : la règle étroite est celle de U9 (`.llm-footprint`), à reprendre pour tous les tableaux à la fois.

## Vérification

- E2E `llm_screen` (U10 : accolade, tableaux de lecture et de raisonnement, en, de, deux thèmes, projection, 390 px, 1366 × 768), `llm_live`, `llm_loop`, `llm_structured`.
