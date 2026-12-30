---
title: T3 - Prompt système et mémoire globale dans le tiroir
status: review
lot: T
story: T3
date: 2026-12-30
---

# T3 - Prompt système et mémoire globale dans le tiroir

Story : entrée `T3` de `stories.yaml` ; décisions T3 de `SPEC.md` ; maquette `docs/retours-2026-12-30/maquettes.html`.

## Choix

- `static/brick-editors.js` : un élément par éditeur, gardé toute la vie de la page et mis à jour sur place. `detail-drawer.js` le reçoit par `editor` et ne le remplace pas au nouveau rendu : saisie, curseur, défilement et composition restent sans rien avoir à restaurer.
- Brouillon `{ text, base }` dans `store.promptDraft` et `store.memoryDrafts`, copié en `sessionStorage` (un changement de langue recharge la page). Il part par « Enregistrer », « Abandonner », « Supprimer », « Tout effacer » ou « Réinitialiser ».
- « Réinitialiser » : les brouillons antérieurs partent, du stockage de l'onglet aussi, y compris quand l'onglet était sur une autre page (comparaison de l'heure de l'événement rejoué) ; « Annuler » les rend.
- « Tout effacer » emporte aussi les brouillons d'entrées déjà disparues. Un brouillon dont l'entrée est supprimée ailleurs (autre onglet, modèle) reste lisible, et c'est dit.
- « Tout effacer » et sa confirmation au-dessus des entrées : à portée quel que soit leur nombre, comme le pied fixe de la 2.9.0, sans zone collante de plus dans le tiroir.
- Un refus s'écrit à côté de son entrée.

## Écarts à la maquette

- L'aide, le nombre d'entrées, le chemin du fichier et « Tout effacer », absents de la maquette, sont conservés de la 2.9.0.
- Bouton « Abandonner » : la maquette ne disait pas comment quitter un brouillon.

## Vérifications

- E2E `brick_editors` (un bloc par critère), et les scénarios réalignés : `system_prompt`, `global_memory`, `brick_panel`, `clavier_lecteur`, `parcours_guide`, `agent_eval`, thème sombre.
