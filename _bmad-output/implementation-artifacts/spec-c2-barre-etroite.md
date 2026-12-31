---
title: 'C2 : barre du bas lisible de 840 à 911 px (variante A)'
type: 'bugfix'
created: '2026-12-31'
status: 'review'
---

## Intention

1280 et 1366 px zoomés à 150 % donnent 840 à 911 px CSS : le scénario (48 px, 32 en projection) et l'indicateur du modèle (32 et 24 px) étaient illisibles.

## Réalisé

- CSS seul pour la mise en page, sous `(width >= 840px) and (width < 1000px)` : scénario et modèle au moins 120 px, jauge de 118 px avec les chiffres dessous (deux lignes au plus), sans « tokens » (toujours lu), jauge du cache et légende masquées, « Changer… » à 104 px, « Réinitialiser » en « ⟲ », pastille réseau réduite à son globe (bord pointillé gardé).
- Puces de volet masqué : elles cèdent leur place, le point « ● » reste, le texte entier au survol.
- Noms entiers au survol : liste des scénarios, nom du modèle, « ⟲ », « Volets ».
- Barre du haut : resserrée de 840 à 999 px (« Affichage ▾ » poussait la page de 11 px en français, plus en allemand) et, en projection en allemand, de 1401 à 1480 px.
- Sous 840 px et à partir de 1000 px, la barre du bas est inchangée.

## Tests

E2E `h5`, `linked_view`, `barre_du_bas`, `ui_language` étendus (120 px, « % », défilement, noms au survol).

## Reports

- Défilement horizontal avec « Dépense » affichée, présent sur `main` : français en projection à 1440 px (31 px), allemand à 1152 px (41 px) et en projection à 1280 px (82 px).
- Allemand à 768 px : défilement de 90 px sans « Dépense », plus avec.
- `ui_language` : la barre commune en allemand et en projection déborde à 1280 et 1600 px une fois « Dépense » remplie par les scénarios précédents (échec identique sur `main`).
