---
title: T7 - RAG, Référence, fiche à bandeau, flèches et hiérarchie
status: review
lot: T
story: T7
date: 2026-12-30
---

# T7 - RAG, Référence : fiche à bandeau, flèches et hiérarchie

Story : entrée `T7` de `stories.yaml`. Disposition : `docs/retours-2026-12-30/maquettes.html`.

## Fait

- Contenu (`rag_lab.yaml`, `rag_sheets.yaml`, trois langues) : `when_text` devient `use_text`, `avoid_text` et `when_note_text` ; `cost_text` devient `cost_build_text`, `cost_update_text`, `cost_query_text` et `cost_note_text`. Les notes, facultatives, gardent les faits qui ne relèvent d'aucune case. `summary_text` (90 caractères au plus, validé au chargement) pour les 58 fiches, aussi servi par `GET /api/rag_lab/sheets` pour T8.
- `SheetText` (`rag/lab.py`) porte ces champs ; `ArchitectureSheet` en hérite.
- Page : bandeau à la couleur de la famille (`data-family`, jetons existants), ◀ ▶, position, fermeture ; accroche ; usages côte à côte ; coût en trois cases ; « Pas encore mesuré » en une ligne ; conformité repliée, points élevés comptés dans le titre, avertissement juridique dedans (il quitte la grille).
- Flèches : ordre de la grille au moment de l'ouverture, filtre compris. `history.replaceState` pour toute fiche affichée. À la fermeture, focus sur le bouton de la fiche affichée ; le défilement n'est rendu que si aucune flèche n'a servi.
- La fenêtre est fixée en haut : ◀ ▶ ne bougent pas quand la hauteur change.

## Choix

- Coût d'une option de la chaîne dont l'ancien texte ne disait rien de la mise à jour : la case dit ce que fait l'atelier (`UpdateRun` : chunks modifiés redécoupés et revectorisés, index réécrits en entier ; découpages autres que par paragraphes non mesurés), ou « Rien. » quand l'option n'agit qu'à la requête.
- Une fiche ouverte par une adresse que le filtre cache : les flèches parcourent toute la grille.
- `prepare` prend le jeton `accent` et non `discipline-network` : 3,8 pour 1 en texte sur blanc, sous le seuil.

## Reporté

- T8 : la couleur de famille dans la grille (`--family` y est déjà défini par `[data-family]`), `summary_text` dans les cartes et le filtre, étiquettes d'étape encore en anglais (visibles aussi dans le bandeau).
