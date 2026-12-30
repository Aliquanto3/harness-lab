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

## Revue

### Passe 1 (2026-12-30, SHA revu 9fb4392b, CI rouge à l'arrivée, corrigée dans la passe)

- **Important** · medium · CI · corrigé : « ✕ » dans `rag.html`, seul échec des quarts 3 (Ubuntu et Windows) ; pictogramme `i-cross` de `icons.svg`. Test : `test_pictograms.py`.
- **Important** · low · revue · corrigé : titre de la conformité, « 3 high points » (en) et « 3 hohe Punkte » (de) ne disent pas un niveau d'exposition (« high point » est un temps fort) ; « 3 axes rated high », « 3 Achsen mit Stufe „hoch“ ». Test ajouté.
- **Important** · low · revue · corrigé : `chunking.paragraphs`, mise à jour : l'atelier redécoupe tout le corpus (`UpdateRun._update_chunking`, `workcopy.chunks`), pas le seul document modifié ; la case le dit. Test ajouté, qui vérifie aussi que les trois autres découpages se disent non mesurés.
- **Nit** · low · revue · corrigé : accroche allemande de `dense` sans verbe pour « puis les donne au modèle ».
- **Nit** · low · second avis · rejeté : `replaceState` à l'ouverture d'une fiche. Sur `main`, l'ouverture au bouton n'ajoutait pas non plus d'entrée : Précédent mène au même endroit. Seul le rechargement change (il rouvre la fiche), ce que la story demande.
- **Nit** · low · second avis · rejeté : « Pas encore mesuré » sous « Ce que dit la littérature » : c'est la place de la maquette, et la phrase nomme notre banc.
- **Nit** · low · second avis · rejeté : garde des flèches limitée à `.rag-sh-block` : c'est le seul élément de la fiche qui défile de côté (`overflow-x: auto`) ; les champs sont écartés à part.
- **Nit** · low · second avis · rejeté : avertissement juridique invisible tant que la conformité est repliée : critère d'acceptation.
- **Nit** · low · second avis · rejeté : flèches et focus couverts par l'E2E seulement : comportement du navigateur, le dépôt n'a pas d'autre banc pour le JS des pages.

Cases de coût ajoutées, relues contre le code : embedding (chunks nouveaux seuls), quatre vector stores et BM25 (réécrits en entier), corpus entier et boucle d'agent (aucune partie), préfixe (rechargé), sont exactes ; « Rien. » ne porte que sur des options qui n'agissent qu'à la requête. 58 accroches relues dans les trois langues. Complexité : 0 constat (58 fiches, parcours à chaque ouverture sans effet).
