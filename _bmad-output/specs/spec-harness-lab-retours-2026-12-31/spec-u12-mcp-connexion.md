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
- Le choix de révision reste dans la fenêtre 1. Changé, il est annoncé pour la prochaine connexion ; connecté au glossaire, « Reconnecter » (le bouton existant) est mis en avant et l'applique (décision de l'orchestrateur : un seul bouton).
- « Agrandir le schéma » retiré : la fenêtre est large (80 rem au plus).

## Acceptation

| Critère | Vérification |
|---|---|
| Deux boutons « ? », une fenêtre chacun | E2E `mcp_fenetres` |
| Choix de révision dans le volet ; message et « Reconnecter » | E2E `mcp_fenetres` |
| Serveur public : raison écrite | E2E `mcp_fenetres`, `mcp_lab` |
| Schémas redessinés à l'ouverture | E2E `mcp_lab` |

## Reports

- Les fenêtres des autres pages ne sont pas migrées vers `dialog.js`.

## Revue

### Passe 1 (2026-12-31, SHA revu 55ea77db, CI rouge à l'arrivée, corrigée dans la passe)

- Important, medium, CI : `rgb(` en dur dans `pages.css` (voile de `.hl-dialog`). Corrigé : jetons de `tokens.css`, clair et sombre, comme les autres fenêtres.
- Important, medium, orchestrateur : « Reconnecter » et « Se reconnecter » côte à côte pour le même geste. Corrigé : le bouton existant seul, mis en avant, le message dessous.
- Important, medium, revue : `dialog.js` perdait le focus quand l'ouvreur avait été redessiné ou retiré, ou se trouvait dans une fenêtre que la nouvelle remplace. Corrigé, E2E `mcp_fenetres`.
- Nit, low, revue : `dialog.js`, Échap fermait la fenêtre au lieu de la bulle d'explication ouverte dedans ; un contenu en erreur laissait une fenêtre vide sur la page. Corrigé, E2E.
- Nit, low, second avis : le message restait après A, B, A. Corrigé : le choix se compare à la révision demandée par la dernière connexion, y compris après un rechargement.
- Nit, low, second avis : un choix changé pendant l'envoi était oublié à la réponse. Corrigé, E2E avec envoi ralenti.
- Nit, low, revue : « Avec présentation (avant) » rogné dans son bouton à 1440 px. Corrigé (marges).
- Nit, low, revue : le contrôle S32 de `mcp_lab_page` (1366 × 768) échouait après `mcp_lab`, qui laisse le glossaire connecté. Corrigé : réinitialisation avant la mesure ; serveur public et message de reconnexion mesurés à part.
- Nit, low, second avis : « Agrandir le schéma » retiré. Accepté, à signaler en recette.
- `test_the_real_local_server_answers_in_english_after_the_change`, en échec chez le second avis : rejoué, réussi (test_i18n.py entier) ; non reproduit.
- Complexité : 0 constat.
- Proposé pour REVIEW.md : « Fenêtre commune (`dialog.js`) : l'E2E couvre l'ouvreur redessiné ou disparu et une bulle ouverte dedans ; un état "changé" se compare à la valeur en vigueur, jamais à un drapeau. »
