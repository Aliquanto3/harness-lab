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

## Revue

### Passe 1 (2026-12-30, SHA revu 7b44643f, CI verte)

Aucun constat Important. Branche à jour de `main` au moment de la revue (T4 non intégrée).

- Nit, medium au second avis, corrigé : `tests/test_security_page.py`, la page Sécurité affiche aussi `common.*` et `mcp.policy.*`, non couverts. L'interdiction de « brouillon » porte de nouveau sur tout `ui.yaml`, sauf la seule clé `main.bricks.row.draft`.
- Nit, low, second avis, corrigé en partie : `forgetDrafts` comparait l'horloge du navigateur à celle du serveur. En direct, « Réinitialiser » emporte maintenant tous les brouillons sans comparer. Reporté : au rechargement seulement, un navigateur en retard de N secondes perd un brouillon tapé moins de N secondes après une réinitialisation. Impossible sur un poste seul (`TrustedHostMiddleware` n'accepte que `localhost`) ; à reprendre avec le déploiement cloud, en comparant deux heures du serveur.
- Nit, low, second avis, corrigé : `savePrompt` affiche le motif d'un refus HTTP, comme la mémoire ; « ne répond pas » reste pour l'absence de réponse.
- Low, second avis, rejeté : prompt enregistré pendant un tour. `build_turn_state` fige `system_prompt` dans `TurnState` au départ du tour ; aucun fichier Python de `src/` ne change dans la story, comportement de la 2.9.0.
- Low, second avis, rejeté : documents historiques citant `edit-drawer`, laissés tels quels.
- Low, second avis, rejeté : le tiroir ne se fermait que pour l'identifiant « drawer », émis par les seules fenêtres retirées. Les autres panneaux ne l'ont jamais fermé. Menu des modèles : son Échap, en capture avec `stopPropagation`, le ferme seul et rend le focus à son bouton (lu, non joué).
- Vérifié : les 32 clés littérales de `brick-editors.js` existent en fr, en et de ; `composer-field.js` n'a aucun effet au chargement, `diagnostic.html` compris.
- Pre-existing, low : un prompt enregistré pendant « Évaluer l'agent » est remplacé par celui d'avant à la fin de l'évaluation (`restore_case_config`), sans le dire.
- Complexité : 0 constat.
