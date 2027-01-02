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
- Briques estompées à 0,65 au lieu de 0,28, avec une bordure pâle : à 0,28, leur texte tombait entre 1,5 et 2,4:1.

## Revue

### Passe 1 (2026-12-31, SHA revu 28311bd9, CI verte)

- Important, medium (second avis 4) : briques estompées illisibles (1,5 à 2,4:1 selon le thème), alors qu'elles restent cliquables. Corrigé : opacité 0,65, la plus basse qui garde 4,5:1 en clair et en sombre, texte à l'encre même pour une brique éteinte, bordure pâle pour que le filtre se voie toujours. L'E2E mesure les trois filtres en clair, sombre, projection et 390 px.
- Important, medium (second avis 1) : la carte ouverte ne suivait pas la session. Le cas arrive : carte ouverte pendant un tour qui termine un module, fin d'un téléchargement, second onglet. Corrigé : `refreshHarnessMap`, appelé par `render()`, ne redessine que si la session a envoyé de nouvelles briques ou de nouveaux scénarios ; le focus et le volet restent. E2E ajouté.
- Important, low (revue) : avec un modèle qui raisonne toujours, la carte écrivait « Éteinte » sur Raisonnement, pourtant active et verrouillée. Le calcul est antérieur à U13, le mot à l'écran vient de U13. Corrigé (`always_text`, comme `brickIsOff`) ; E2E dans `reasoning_locked`.
- Nit, low (second avis 2) : pas d'état « estompée » pour le lecteur d'écran. Rejeté : le filtre dit son état (`aria-pressed`) et chaque brique dit son rôle dans son nom.
- Nit, low (second avis 3) : index -1 et ouvreur nul dans `openBrickDetail`. Rejeté : l'identifiant vient de la liste même que `openBrickDetail` relit, et le tiroir accepte un ouvreur nul.
- Nit, low (second avis 5) : règles retirées d'`app.css`. Rejeté : elles sont toutes dans `harness-map.css`, chargé par la seule page qui les emploie ; les styles des boutons sont restés dans `app.css`.
- Nit, low (second avis 6, reporté de U1) : « capacité » en minuscule. Déjà corrigé par U13 (« Capacité »).
- Nit, low (second avis 7) : à 390 px, « Fermer » sous la barre du haut. Rejeté : la carte est un dialogue modal, au-dessus de la page ; contrôle ajouté à l'E2E.
- Complexité : 0 constat. `render()` tourne à chaque `model_delta` : le nouvel appel s'arrête à deux comparaisons de références.
- Proposé pour REVIEW.md : « Élément estompé mais cliquable : son texte garde 4,5:1, opacité comprise ; `_contrast_sweep` saute ce qui est à `opacity < 1`, le mesurer à part. »
