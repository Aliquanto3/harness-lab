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

- Sortie : « Le texte jusqu'ici » à côté de « Tirer » (au-dessus sous 900 px), 8 rem au plus puis défilement, qui suit la fin. Le dernier token a un cadre, la graisse et le mot « dernier ».
- « Deux fois à température 0 » règle d'abord les curseurs (A à 0, B = A), puis envoie ce qu'ils montrent.
- Valeurs de départ : une seule fonction, `startValues` (`llm.js`), lue au premier passage et par « Réinitialiser les réglages ». Le bouton est dans la Sortie et dans la Génération, et remet A et B.
- Tableau : `footprint-table.js`, inchangé, posé par `footprintBlock`. Une génération arrêtée ou en erreur n'y a pas de colonne ; l'exemple enregistré n'a pas de tableau.
- Le tableau du tirage disparaît avec son token (réglage déplacé, tirage suivant, texte changé, « Retirer le dernier ») ; il reste après « Ajouter à la suite ».
- Ajout du run : « Imposer le format » affiche le même tableau. La session mesure chaque réponse avec le compteur des appels locaux et la compte dans « Dépense ».

## Reports

- « Lecture du prompt » et « Raisonnement » gardent leurs lignes d'empreinte : U10.
