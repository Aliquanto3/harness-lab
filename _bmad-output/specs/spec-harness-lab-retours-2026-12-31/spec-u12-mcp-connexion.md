---
title: U12 - MCP, « Se connecter »
status: review
lot: U
story: U12
date: 2026-12-31
---

# U12 - MCP : « Se connecter »

Story : section `U12` de `SPEC.md`.

## Fait

- `static/dialog.js` : `openDialog({ title, body, opener })`, `<dialog>` natif ; `body` est un nœud ou une fonction appelée une fois la fenêtre ouverte. Un nœud pris dans la page y retourne à la fermeture. Croix, Échap, Tab gardé dedans, focus rendu à `opener`. Styles `.hl-dialog` dans `pages.css`.
- « Ce qui a changé dans le protocole » et « À quoi ça sert ? » : deux boutons au pictogramme `help` (`icons.svg`), une fenêtre chacun. `/mcp#mcp-purpose` ouvre la seconde.
- Le choix de révision reste dans la fenêtre 1. Changé, il est annoncé pour la prochaine connexion ; connecté au glossaire, « Se reconnecter » réemploie l'intention `mcp_lab_connect`.
- « Agrandir le schéma » retiré : la fenêtre est large (80 rem au plus).

## Acceptation

| Critère | Vérification |
|---|---|
| Deux boutons « ? », une fenêtre chacun | E2E `mcp_fenetres` |
| Choix de révision dans le volet ; message et « Se reconnecter » | E2E `mcp_fenetres` |
| Serveur public : raison écrite | E2E `mcp_fenetres`, `mcp_lab` |
| Schémas redessinés à l'ouverture | E2E `mcp_lab` |

## Reports

- Les fenêtres des autres pages ne sont pas migrées vers `dialog.js`.
