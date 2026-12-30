---
title: T9 - MCP, colonnes remplies à l'étape qui les fournit
status: review
lot: T
story: T9
date: 2026-12-30
---

# T9 - MCP : colonnes remplies à l'étape qui les fournit

Story : entrée `T9` de `stories.yaml`. Constat 9 de `docs/retours-2026-12-30/retours.md`. Maquette : vue MCP.

## Fait

- `columnState` (`mcp.js`) déduit l'état d'une colonne des flèches montrées à l'étape : `idle`, `asked`, `listed`, `none`, `failed`. Une fois les listes remises à l'hôte, la fin de la connexion fait foi : les colonnes restent remplies pendant les appels qui suivent.
- `buildColumns` construit les colonnes une fois par connexion ; `updateColumns` montre et cache. Saisie, défilement et place du clavier sont gardés.
- Capacité non annoncée : « Aucun » et la raison écrite dès la réponse à `initialize` ou `server/discover`. Un `server/discover` suivi d'`initialize` (repli) ne décide de rien.
- Demande sans réponse : « ? » à la demande, l'échec et sa raison dès l'étape suivante.
- `mcp_lab_message` gagne `announced` et `listed`, champs typés et facultatifs : la page ne lit pas le JSON des messages (AD-27), et la connexion en direct se remplit sans attendre sa fin.
- Le « ? » est `aria-hidden` ; l'état est écrit dessous.

## Acceptation

| Critère | Vérification |
|---|---|
| ◀ avant `tools/list` : colonnes vides ; « ? » ; liste | E2E `mcp_lab` (avec et sans état) |
| Serveur sans prompt : « Aucun » et pourquoi, pas avant | E2E `mcp_lab_page` (4a) |
| Formulaire à demi rempli gardé | E2E `mcp_lab` |
| En direct, colonnes complètes sans clic | E2E `mcp_lab` (S33, texte des trois colonnes après connexion) |
| Champs `announced` et `listed` | `test_an_answer_says_what_the_server_offers`, `test_local_handshake_lists_the_three_primitives_and_leaves_the_brick` |

## Écarts assumés

- Une connexion qui échoue ou qu'on arrête n'a pas de colonne, comme avant : la phrase dit l'échec.
- Le formulaire ouvert reste visible quand on recule avant la liste (S33 : le texte à envoyer reste affiché).
- En direct, entre la réponse et la fin de la connexion, la liste montre les noms seuls : les éléments deviennent cliquables à la fin.
- La raison d'un « Aucun » est écrite et non plus au seul survol : une colonne vide est un peu plus large qu'en S33 (contrôle E2E ramené de 3 à 2 fois moins large que les outils).
