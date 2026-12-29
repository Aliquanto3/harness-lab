---
title: S32 - MCP, trois fenêtres, moins de texte
status: review
lot: S
story: S32
date: 2026-12-29
---

# S32 - MCP : trois fenêtres, moins de texte

Story : entrée `S32` de `stories.yaml`. Maquette : vue MCP.

## Fait

- Trois fenêtres (`servers`, `seq`, `model`) : « Se connecter », « Les échanges », « Ce que le harnais voit ». Les identifiants des volets ne changent pas ; `arch` disparaît.
- « Révision du protocole » (`#mcp-revision-fold`), repliée : texte court, choix, portée ; « Tout ce qui a changé » (`#mcp-revisions-fold`) un cran plus bas, avec l'aide du choix et la liste datée.
- « À quoi ça sert ? » (`#mcp-purpose`), replié : phrase de la maquette, ancienne introduction, schémas « Avant / Avec MCP » tels quels. Le schéma défile dans son cadre ; « Agrandir le schéma » met la fenêtre en mode focus.
- La version négociée et le repli éventuel (`#mcp-version`, `#mcp-revision-fallback`) s'écrivent sur la carte du serveur connecté. La note de repli quitte « Les échanges ».
- `#mcp-command-status` et `#mcp-commands` passent dans la troisième fenêtre, au-dessus de « Ce que le modèle voit » (`#mcp-model-body`). Un refus de connexion s'écrit sous le bouton (`#mcp-connect-status`).
- `#mcp-authorize` est hors des fenêtres, collé au bas de l'écran (revue, passe 1).
- Tailles et volets masqués : nouvelle clé `harness_lab.mcp.windows`, l'ancienne n'est plus lue.
- Sous 860 px, les fenêtres se suivent de haut en bas.

## Acceptation

| Critère | Vérification |
|---|---|
| 1366 × 768 avant connexion : quatre serveurs et bouton sans défilement | E2E `mcp_lab_page` (1a) |
| « Les échanges » sans texte de version ; révision repliée | E2E `mcp_lab` (2a), `test_the_page_has_three_windows_and_keeps_every_block_of_the_former_panes` |
| « Avec présentation » : l'échange `initialize` montré | E2E `mcp_lab` (2) |

## Écart assumé

- Dans « Les échanges », seuls parlent encore de version le message capturé (JSON) et l'aide de `initialize`, qui décrit ce qu'il contient.

## Hors périmètre (S33)

- La troisième fenêtre garde les onglets et formulaires de la 2.8.0 : le résultat d'un appel s'affiche sous le formulaire, souvent hors de vue sans défiler.

## Revue

### Passe 1 (2026-12-29, SHA revu e4780aa3, CI en cours)

CI lue sur be727fd8, avant la fusion de `origin/main` ; sept tâches de test sur huit vertes, windows-latest 4 encore en cours ; suivie par l'orchestrateur.

- Important, medium, second avis 1 : « Pourquoi pas de poignée de main ? » et l'aide de `server/discover` parlaient de la révision dans « Les échanges ». Corrigé : la réponse passe dans « Tout ce qui a changé », l'aide ne cite plus de version (fr, en, de) ; l'E2E lit aussi le texte replié, hors JSON capturé.
- Important, medium, second avis 2 (relevé de low) : la demande d'autorisation était hors de vue sous 860 px, mais aussi fenêtre 3 masquée, défilée, ou autre fenêtre en mode focus. Corrigé : bandeau au bas de l'écran, hors des fenêtres ; contrôle E2E dans sept situations.
- Nit, low, second avis 3 : effet de la révision choisie replié deux fois. Rejeté : la maquette ne met au premier niveau que le texte court, le choix et sa portée.
- Nit, low, second avis 4 : contrôle de visibilité affaibli. Corrigé : le volet est ouvert, puis la version lue comme visible.
- Nit, low, revue : à 1366 × 768 en projection, « glossary.yaml » coupé dans l'extension. Corrigé : retour à la ligne avant « .yaml ».
- Nit, low, revue : à cette taille, le résultat d'un appel est hors de vue dans la fenêtre 3 ; il se lit dans « Les échanges ». Reporté à S33, qui refait la fenêtre.
- Complexité : 0 constat.
