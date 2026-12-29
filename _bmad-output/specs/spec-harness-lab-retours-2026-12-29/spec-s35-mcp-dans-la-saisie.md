---
title: S35 - Harnais, le bouton « + MCP »
status: review
lot: S
story: S35
date: 2026-12-29
---

# S35 - Harnais : le bouton « + MCP »

Story : entrée `S35` de `stories.yaml`. Contrat du serveur : S34, inchangé. Maquette : vue MCP, bas de page.

## Fait

- `static/mcp-attach.js` : bouton, panneau (popover), étiquettes, formulaire d'un prompt. `static/composer-field.js` : saisie qui grandit, touche Entrée, accord avant de remplacer un texte. `app.js` ne fait que les appeler.
- Saisie : `textarea`, hauteur bornée à `min(9em, 30vh)`. Entrée envoie, Maj+Entrée va à la ligne, une Entrée de composition (IME) n'envoie rien.
- Un texte saisi à la main n'est remplacé qu'après « Garder », « Ajouter à la suite » ou « Remplacer ». La règle vaut aussi pour les prompts suggérés et le parcours guidé ; un prompt suggéré du programme, qu'un clic ramène, se remplace sans question.
- Pièces jointes : 3 au plus, retirées de la saisie une fois l'envoi accepté, gardées sinon. Un serveur éteint ou une ressource disparue est dit sous l'étiquette ; le refus reste celui du serveur.
- Orchestration : la lecture d'une ressource jointe est une étape (laissée par S34), et ses requêtes comptent dans le bilan des sorties, qui aurait sinon dit que rien n'avait quitté le poste.
- Ce qui sort est dit avec `mcp.servers.sends` et `mcp.servers.nothing_leaves`, les mots de la page MCP.

- Correctif dans `mcp/connection.py` (S34), sans toucher au contrat : `start_soon` était appelé depuis un rappel de la boucle. Avec `sniffio` installé (dépendance d'`openai`, donc d'une installation complète), anyio ne reconnaît sa boucle que dans une tâche ; les listes restaient « en cours » et le bouton grisé. La CI, qui n'a que l'extra `otel`, ne pouvait pas le voir. Test : `test_the_lists_come_when_an_extra_installed_sniffio`.
- Règle C1 (138 px de conversation) : la raison du bouton grisé tient sur deux lignes au plus sous 1000 px de haut, sans la cause d'une connexion échouée (le panneau, la brique et Orchestration la donnent).

## Acceptation

| Critère | Vérification |
|---|---|
| Ressource jointe : étiquette, et contexte du modèle | E2E `mcp_attach` (3) |
| Prompt : saisie remplie, rien d'envoyé | E2E `mcp_attach` (4) |
| Microsoft Learn seul : grisé, avec sa raison | E2E `mcp_attach` (7), état servi à la page |

## Écarts assumés

- Fermer le panneau pendant qu'un prompt se remplit l'arrête : le texte n'est plus attendu.
- « Rejouer » et le renvoi ne relisent pas la ressource (S34) ; Orchestration le dit.
- Sous 640 px, la saisie passe sur sa propre ligne quand le bouton est là.

- À 390 px, les cinq volets côte à côte ne laissent pas de place à la saisie, et la barre du bas dépasse : c'était déjà le cas. Le contrôle E2E se fait donc avec la « Vue humain » en mode focus.

## Report

- « En faire un cas » (évaluation de l'agent) ne reprend pas les pièces jointes du tour : non vérifié ici, hors périmètre.
