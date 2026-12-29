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
- Saisie : `textarea`, hauteur bornée à `min(9em, 30vh)` et à la place que laissent les 138 px de la conversation (règle C1) ; le reste du texte défile dans la saisie. Entrée envoie, Maj+Entrée va à la ligne, une Entrée de composition (IME) n'envoie rien.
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

- « En faire un cas » (évaluation de l'agent) ne reprend pas les pièces jointes du tour, et le formulaire le dit (`mcp_attachments`, S34, `test_mcp_primitives.py`).

## Revue

### Passe 1 (2026-12-29, SHA revu 59a00452, CI annulée avant la fin, sans échec de test)

- Important, high (second avis 2, aggravé par la mesure) : à 1280 × 720, avec un texte long, la conversation passait de 189 à 98 px ; avec trois ressources ou la question, à 0 px, et la saisie sortait du volet (jusqu'à 158 px en français, 198 en allemand). Corrigé : la saisie grandit dans la place qui reste, l'étiquette et la raison grisée se resserrent d'abord, la question se pose au-dessus de la conversation. Mesuré après : 138 px au moins à 1280 × 720 et 1440 × 900, en français et en allemand, `mcp_full` et `native_tools`. E2E : `mcp_attach`, `quiz_prediction` (138 px exigés, texte saisi).
- Important, medium (second avis 1) : une ressource trop longue est coupée sans que rien ne le dise avant l'envoi. Corrigé : le panneau le dit au-dessus des ressources, sans le nombre (la borne est `[tools] result_max_tokens`, le compte exact reste dans Orchestration).
- Nit, low (second avis 3) : Entrée d'une composition dans le formulaire d'un prompt. Corrigé, Échap compris ; E2E.
- Nit, low (second avis 4) : texte tapé pendant l'envoi effacé. Déjà le cas avant S35 (`input.value = ""`). Corrigé ; E2E.
- Rejeté (second avis 5) : connexion fermée « en cours de liste ». Toute fermeture retire la connexion de `_mcp_conns`, et la carte ne lit que celles qui y sont ; le groupe de tâches est mis à `None` avant son annulation, sur la même boucle.
- Rejeté (second avis 6) : le test `sniffio` échoue sans le correctif (`NoEventLoopError`, rejoué sur `origin/main`) ; si anyio renomme l'attribut, `monkeypatch` échoue au lieu de passer.
- Nit, low (second avis 7) : la branche `keyCode 229` n'était pas prouvée. Corrigé : l'E2E lit `keyCode` et `defaultPrevented` pour chaque branche.
- Nit, low (revue) : la question restée ouverte pendant un changement de scénario cochait une étape du parcours du nouveau scénario. Corrigé.
- Pre-existing : à 390 px, la saisie fait 26 px de large sur `origin/main` aussi. En projection à quatre volets (1280 × 720), la conversation n'a que 76 px sur `origin/main` ; S35 n'y ajoute que la raison grisée (une ligne) ou l'étiquette d'une ressource jointe.
- Complexité : 0 constat.

### Passe 2 (2026-12-29, SHA revu 1cd05a98, contrôle ciblé demandé par l'orchestrateur)

- Important, medium : la question « Garder / Ajouter / Remplacer » restait ouverte après un changement de scénario, et « Remplacer » posait le prompt de l'ancien. Corrigé : retirée au changement de scénario, à la réinitialisation et à la lecture de l'état ; le texte saisi reste. E2E (scénario, réinitialisation).
- Important, medium : à 1280 × 720, carte « Trio létal » ouverte, une ressource jointe poussait « Envoyer » plus loin hors du volet. `origin/main` débordait déjà sans elle. Corrigé pour les deux : la carte cède et défile (177 px, 125 px avec un message, au lieu de 249), plus aucun débordement. La conversation y est à 0 px, comme sur `origin/main`. E2E.
- Important, low : ressource jointe et message sous la conversation, 105 px contre 137 sur `origin/main`. Corrigé : « À faire » et le message se resserrent jusqu'à une ligne et défilent ; 139 px. E2E.
- Nit, low : Échap retire aussi la question depuis la saisie, sauf pendant une composition. E2E.
- Mesures à 1280 × 720, français et allemand : 137 px au moins carte repliée, texte long, message et ressource compris (`origin/main` : 137). Projection avec le bouton grisé : 51 px à quatre volets (76 sur `origin/main`), 273 px en scène, l'affichage par défaut (298). L'écart de 25 px est la raison écrite, sur une ligne.
- Complexité : 0 constat.
