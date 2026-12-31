---
title: "U13. Carte du harnais"
status: review
---

# U13. Carte du harnais

Demande : section U13 de `SPEC.md` ; maquette `maquette-u13-carte-du-harnais.html`. Placement inchangé (`carte-du-harnais.md`).

## Fait

- La carte sort de `app.js` et `app.css` vers `static/harness-map.js` et `harness-map.css`. `app.js` ne lui donne que les briques, les scénarios et l'ouverture d'un tiroir.
- Rôle, discipline, résumé, module et titre du module viennent de `bricks_changed` et `scenario_changed`.
- Filtre : quatre boutons `aria-pressed` ; les autres briques sont estompées, jamais retirées. Une brique à découvrir n'est pas estompée (son rôle n'est pas encore dit).
- Volet : il prend le focus ; Échap ou la croix le rend à la brique, un second Échap ferme la carte. Sans choix, il invite à cliquer.
- État éteint : fond neutre, texte gris lisible et le mot « Éteinte », au lieu de la seule opacité.
- Libellés des rôles dans la casse du glossaire. Les trois termes cités du glossaire passent sous la carte (une citation ne peut pas être dans un bouton).

## Écarts à la maquette

- Aucune brique choisie à l'ouverture (la maquette montre « Prompt système ») : Échap ferme alors la carte du premier coup.
- « À découvrir · module n » garde son texte actuel, sur une ligne.
