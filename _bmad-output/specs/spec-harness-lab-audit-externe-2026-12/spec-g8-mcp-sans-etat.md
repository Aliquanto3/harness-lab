---
title: G8 - MCP sans état sur le serveur local du glossaire
status: review
lot: G
story: G8
date: 2026-12-20
---

# G8 - MCP sans état sur le serveur local du glossaire (décision 7 b)

## Décision d'Anaël (2026-12-19, option A)
Un choix de révision dans l'Atelier MCP : « Sans état (2026-07-28) », par défaut, ou « Avec poignée de main (ancienne) ». La bibliothèque `mcp` reste en 2.2.0 ; `mcp/connection.py` (la brique) n'est pas touché. Essai préalable : `_bmad-output/implementation-artifacts/essai-g8-2026-12-19.md` de la branche d'état `chore/etat-run-2026-12-19` (le même serveur du glossaire parle les deux révisions ; repli de `auto` non vérifié à l'essai, vérifié ici par test).

## Comment
- `mcp.Client(mode="auto")` pour « sans état » (`server/discover`, puis `_meta` dans chaque requête), `mode="legacy"` pour la poignée de main (`LabConnection(revision=…)`, `mcp/lab.py`).
- Repli : en `auto`, la bibliothèque passe d'elle-même à `initialize` quand `server/discover` échoue (vérifié : erreur -32601 et -32603). L'atelier le détecte par la version négociée (hors `MODERN_PROTOCOL_VERSIONS`) et écrit la raison (réponse du serveur à `server/discover`) dans `mcp_lab_connect_ended.revision_fallback_text` : note dans la Séquence et ligne sous `#mcp-version`.
- La version affichée reste celle de la connexion (chemin G1 : `Handshake.protocol_version`).
- Serveurs publics : poignée de main gardée (choix grisé, raison écrite sous le choix).
- Choix mémorisé dans le navigateur (`harness_lab.mcp.revision`), comme la vue de l'architecture ; « Réinitialiser » ne le touche pas.
- Événements : `revision` dans `mcp_lab_exchange_started` (connexion) et `mcp_lab_connect_ended`, plus `revision_fallback_text`. Intention `mcp_lab_connect` : champ `revision` (`stateless` par défaut, autre valeur : 422).
- Textes : `methods."server/discover"` et bloc `g8_revision` de `content/mcp_lab.yaml`, fr/en/de. Phase de connexion sans état : « Pourquoi pas de poignée de main ? ».

## Critères
- Sans changer le choix : `server/discover`, ni `initialize` ni `notifications/initialized` ; `#mcp-version` = 2026-07-28.
- « Avec poignée de main » : `initialize` puis `notifications/initialized`, version ancienne.
- Serveur sans la révision 2026-07-28 : repli, connexion `ok`, raison écrite.

## Fichiers
`mcp/lab.py`, `session/app_session.py`, `trace/catalog.py`, `web/app.py`, `static/mcp.js`, `static/mcp.css`, `content/mcp_lab.yaml` et surcouches, `tests/test_mcp_lab.py`, E2E `mcp_lab` et `mcp_lab_page`.

## Reports
- Extension A+ : montrer l'absence de `Mcp-Session-Id` et l'en-tête `MCP-Protocol-Version` sur un serveur HTTP (serveur d'architecture local).
- Brique MCP (`connection.py`) et serveurs publics en `auto` : à décider après observation du repli en HTTP.
- Un serveur qui ne répondrait jamais à `server/discover` attendrait le délai de connexion (non testé).
- Champs `resultType`, `cacheScope`, `ttlMs` de la réponse à `server/discover` non expliqués.

## Revue

### Passe 1 (2026-12-20, SHA revu ec8ae212, CI verte)
Rebasée sur origin/main 0036eda1 (F1). Séquence sans état conforme aux faits MCP du SPEC (`server/discover`, `_meta` version et capacités, ni `initialize` ni `notifications/initialized`) ; textes fr/en/de justes ; repli testé sur un vrai serveur stdio ancien (même transport, pas de second serveur).
- Important · low · reviewer · corrigé : après un repli, la phase de connexion gardait « Pourquoi pas de poignée de main ? » au-dessus d'un `initialize` réel (texte figé à la création du nœud, avant la fin). Clé du « Pourquoi » recalculée à chaque rendu (`phaseWhyKey`, `mcp.js`).
- Nit · low · second avis 2 · corrigé : `_discover_cause` tolère un JSON non objet ou un `result` non objet.
- Nit · low · second avis 3 · corrigé : emplacement de l'essai précisé (branche d'état).
- Nit · low · second avis 1 · reporté : serveur muet à `server/discover` (déjà dans les Reports).
- Nit · low · second avis 4 · rejeté : E2E `mcp_lab mcp_lab_page` rejoués par le reviewer.
- Nit · low · reviewer · rejeté : le grisé de « Sans état » passe par `segmented` (`aria-disabled` + `title`) et non `reasons.js` ; la raison est déjà écrite en clair sous le choix (`#mcp-revision-help`, lié par `aria-describedby`).
- Complexité : 0 constat.
