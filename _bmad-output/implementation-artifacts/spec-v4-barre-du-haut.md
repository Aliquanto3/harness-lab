---
title: 'V4 : barre du haut groupée, montants distincts, menu « Affichage »'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, V4, et `fiche-v4.md`. Part de V3.

## Ce qui change

- Le HTML des sept pages : deux filets décoratifs, « Modèles » sans clé à molette, un pictogramme d'`icons.svg` par bouton (parchemin, livre, thème choisi), la langue en pastille.
- « Dépense » : mot en texte doux, coût et carbone en gras encre foncée, chacun après `measureIcon`.
- La pastille quitte la barre. L'économie, le surcoût, le temps évité, l'offre gratuite et le « non compté » restent dans le nom du bouton et en tête de son infobulle ; le bilan de V3 les écrit.
- « Affichage » : la raison du blocage est un bloc sous la ligne « Langue », large comme les réglages, qu'elle n'élargit jamais.
- « Activité » : police de texte, gras réservé au titre.

## Place : mesurée, plus devinée

Douze seuils de largeur (`@media`) se contredisaient selon la langue, la projection et le nombre de refus. `nav-fit.js` mesure la barre et retire des éléments un par un, jusqu'à ce qu'elle tienne ; `pages.css` garde le dessin de chaque étape (`data-fit`). Ordre : marges, « (partiel) », le mot des refus, les mots d'Affichage, de Glossaire, d'Activité, « Dépense », le carbone sous le coût, la taille des onglets, les derniers pixels (filets compris, seulement en allemand à 840 px avec les montants les plus longs) ; un mot retiré revient si une étape suivante lui a rendu la place. En projection dès 1280 px, les onglets passent avant l'empilement (deux lignes y seraient plus hautes que la barre). Sous 840 px, étapes fixes, comme avant.

## Choix à connaître

- Sans la pastille, une séance aux seuls prix inconnus aurait dit « 0 $ » : le bouton écrit « prix inconnu ». Un montant qui laisse de côté un appel au prix inconnu porte « * », comme le tableau du bilan.
- La maquette écrit « Dépense » et les autres boutons en police de texte, les montants en Sora : la fiche demande la police de texte partout. La fiche l'emporte.
- Les chiffres du tableau de la barre ne sont plus séparés par « · » : l'icône suffit.

## Report

- Page Modèles en projection, à 360 px (et 390 px en allemand) : le bouton « Chercher d'autres modèles sur ce PC » (`#search-more`, U4) dépasse la fenêtre de 11 à 41 px. Vu aussi sur `main` : hors de la barre, non corrigé ici.

## Vérifications

- `tests/test_web_app.py`, `test_pictograms.py`, `test_footprint_table.py` : groupes, pictogrammes, barre identique.
- E2E `top_bar` (vrais tours tarifés, vrais refus, sept pages, trois langues, projection, pendant un tour, menu, clavier, couleurs) ; `spend_bilan` lit le bouton dans ses huit états.
