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
- Barre du haut, dans `pages.css` donc sur les six pages : « Dépense » affichée ne pousse plus « Affichage ▾ ». Sous 1200 px, « Glossaire » et « Affichage » se réduisent à leur symbole ; en projection, « Glossaire » jusqu'à 1400 px et « Affichage » jusqu'à 1600 px, textes de taille normale sous 1280 px (1200 avant). En dernier recours, la pastille d'économie se coupe (entière au survol et dans le nom du bouton), et disparaît de 640 à 839 px.
- « Activité », vide sous 1100 px, montre une horloge.
- Pendant un tour, de 840 à 999 px, une seule phrase « Disponible hors d'un tour. » au-dessus de la barre : les deux autres poussaient « Réinitialiser » hors de la fenêtre.
- Sous 840 px et à partir de 1000 px, la barre du bas est inchangée.

## Tests

E2E `h5`, `linked_view`, `barre_du_bas`, `ui_language` étendus (120 px, « % », défilement, noms au survol, « Dépense » affichée), `raisons_grisees` (barre étroite pendant un tour).

## Reports

- Pendant un tour, à partir de 1000 px (barre inchangée par la story), les mêmes phrases font défiler la page, comme sur `main` : à 1280 px, 150 px en français et 229 px en allemand, 257 et 362 px en projection.
- /llm en projection à 911 px : 59 px de défilement (`span.dist-value`), sans lien avec la barre.
- 640 px : 10 à 12 px de défilement de l'écran principal, hors barre du haut.

## Revue

### Passe 1 (2026-12-31, SHA revu 131ca258, CI rouge à l'arrivée, corrigée)

CI du SHA revu : rouge sur `test_web_tokens` seulement ; corrigée dans cette passe, la CI du correctif est suivie par l'orchestrateur.

- Important, high, CI : `app.css` redéfinissait `.pane-chip`, réservé à `pages.css` (`test_only_pages_css_writes_the_shared_rules`). Corrigé : règle déplacée.
- Important, medium, revue : pendant un tour à 840 px, « Réinitialiser » sortait de la fenêtre de 79 px (177 en allemand et projection), aussi sur `main`. Corrigé de 840 à 999 px ; test dans `raisons_grisees`.
- Important, medium, second avis 2 et 3 : barre du haut débordante avec « Dépense ». Corrigé de 700 à 1920 px, trois langues, normal et projection ; test dans `ui_language`.
- Important, medium, revue : les règles de la barre commune étaient dans `app.css`, donc absentes des cinq autres pages. Corrigé : déplacées dans `pages.css`.
- Pre-existing, low : bouton « Activité » vide sous 1100 px. Corrigé (pictogramme, infobulle).
- Nit, low, second avis 4 : le test de la jauge contournait `writeGaugeFigures`. Corrigé : il appelle la fonction de la page.
- Rejeté, second avis 1 : `barre_du_bas` passe seul (71 sur 71) et après d'autres scénarios ; la jauge est alimentée dès le lancement d'un scénario.
- Rejeté, second avis 5 : l'infobulle dit le nom, pas la raison, qui reste écrite et liée par `aria-describedby` ; `raisons_grisees` passe.
- Rejeté, second avis 6 : moins de 840 px est hors de la story.
- Rejeté, second avis 7 : dans les trois langues, « tokens » est toujours suivi de « · {percent} % ».
- Complexité : 0 constat.
- Proposé pour REVIEW.md : « Barre du haut ou du bas modifiée : la vérifier aussi pendant un tour et avec « Dépense » affichée ; une règle de `.site-nav` va dans `pages.css`. »
