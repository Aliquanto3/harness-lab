---
title: U9 - Atelier LLM, Sortie et Génération
status: review
lot: U
story: U9
date: 2026-12-31
---

# U9 - Atelier LLM, Sortie et Génération

Story : section U9 de `SPEC.md`.

## Choix

- Sortie : « Le texte jusqu'ici » à côté de « Tirer » (au-dessus sous 900 px), 5 rem au plus puis défilement, qui suit la fin. Le dernier token a un cadre, la graisse et le mot « dernier ».
- « Deux fois à température 0 » règle d'abord les curseurs (A à 0, B = A), puis envoie ce qu'ils montrent ; refusé, les réglages d'avant reviennent.
- Valeurs de départ : une seule fonction, `startValues` (`llm.js`), lue au premier passage et par « Réinitialiser les réglages ». Le bouton est dans la Sortie et dans la Génération, et remet A et B.
- Tableau : `footprint-table.js`, inchangé, posé par `footprintBlock`. Une génération arrêtée ou en erreur n'y a pas de colonne ; l'exemple enregistré n'a pas de tableau.
- Le tableau du tirage disparaît avec son token (réglage déplacé, tirage suivant, texte changé, « Retirer le dernier ») ; il reste après « Ajouter à la suite ».
- Ajout du run : « Imposer le format » affiche le même tableau. La session mesure chaque réponse avec le compteur des appels locaux et la compte dans « Dépense ».

## Reports

- « Lecture du prompt » et « Raisonnement » gardent leurs lignes d'empreinte : U10.

## Revue

### Passe 1 (2026-12-31, SHA revu 1a4af114, CI verte)

- Rejeté, medium, second avis : « Générer » (`#compare-button`, étape 4) affiche déjà le tableau de U5, vu à l'écran et contrôlé par `llm_screen`. Les lignes de `drawImpact` citées sont celles d'« Envoyer ce prompt » (partie B, Lecture) et de la partie C (Raisonnement) : U10.
- Nit, low, second avis : « Deux fois à température 0 » refusé laissait les curseurs à 0. Corrigé : les réglages d'avant reviennent.
- Nit, low, relecteur : le même refus retirait le tableau des textes encore affichés. Corrigé.
- Nit, low, relecteur : « Deux fois » demandait les barres de la Sortie 80 ms après le clic, pendant la requête ; la séance vide ses candidats en l'acceptant, d'où un 404 possible (déduit du code, non observé). Corrigé : la demande attend la fin de la comparaison.
- Nit, low, second avis : hauteur du « texte jusqu'ici ». La fiche est alignée sur le code (5 rem), choisi pour que l'étape tienne à l'écran.
- Nit, low, second avis : libellé périmé dans l'E2E. Corrigé.
- Rejeté, low, second avis : « Réinitialiser les réglages » actif pendant une génération. Les curseurs le sont aussi, et chaque colonne écrit les réglages envoyés.
- Vérifiés sans défaut : réglages envoyés égaux aux réglages affichés (Essentiel : valeurs neutres, dites à l'écran) ; « Imposer le format » compté une fois par réponse ; tableaux retirés à l'arrêt, à l'erreur et au nouvel essai ; dans l'arbre d'accessibilité du navigateur, le tableau du tirage reste un tableau, lignes nommées (contrôle ajouté). L'arrivée d'un tableau n'est pas annoncée, la fin de la génération l'est.
- Complexité : 0 constat.
- Non vérifié : empreinte mesurée par le vrai CodeCarbon (absent du poste d'essai, « non mesuré » à l'écran).

Le refus est contrôlé par `llm_screen`, en échec sans le correctif.
