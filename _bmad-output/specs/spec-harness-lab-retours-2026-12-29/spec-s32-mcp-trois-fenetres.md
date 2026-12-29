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
- `#mcp-authorize`, `#mcp-command-status` et `#mcp-commands` passent dans la troisième fenêtre, au-dessus de « Ce que le modèle voit » (`#mcp-model-body`). Un refus de connexion s'écrit sous le bouton (`#mcp-connect-status`).
- Tailles et volets masqués : nouvelle clé `harness_lab.mcp.windows`, l'ancienne n'est plus lue.
- Sous 860 px, les fenêtres se suivent de haut en bas.

## Acceptation

| Critère | Vérification |
|---|---|
| 1366 × 768 avant connexion : quatre serveurs et bouton sans défilement | E2E `mcp_lab_page` (1a) |
| « Les échanges » sans texte de version ; révision repliée | E2E `mcp_lab` (2a), `test_the_page_has_three_windows_and_keeps_every_block_of_the_former_panes` |
| « Avec présentation » : l'échange `initialize` montré | E2E `mcp_lab` (2) |

## Écart assumé

- Dans « Les échanges », ce qu'on déplie soi-même parle encore de la révision : la réponse à « Pourquoi pas de poignée de main ? », l'aide de `server/discover` et le JSON d'un message.

## Hors périmètre (S33)

- La troisième fenêtre garde les onglets et formulaires de la 2.8.0 : le résultat d'un appel s'affiche sous le formulaire, souvent hors de vue sans défiler.
