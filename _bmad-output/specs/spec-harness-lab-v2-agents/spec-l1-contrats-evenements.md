---
title: L1 - Contrats partagés des lots L, M et P dans le catalogue d'événements
status: review
lot: L
story: L1
date: 2026-12-20
---

# L1 - Contrats partagés des lots L, M et P dans le catalogue d'événements

## Décisions
1. `trace/catalog.py` reçoit, sans émetteur, les noms du tableau « Événements » de `SPEC.md` à la lettre : `RouteDecidedPayload` (`route_decided`), `TeamStartedPayload` + `TeamAgent` (`team_started`), `TeamMessagePayload` (`team_message`), `TeamEndedPayload` + `TeamAgentTotals` (`team_ended`), `TodoUpdatedPayload` + `TodoItem` (`todo_updated`), `TargetChoice`, et l'alias `RouteTier = rule|classifier|decision_api|judge`.
2. Les nouveaux modèles sont stricts (`extra="forbid"`) : une story qui a besoin d'un champ l'ajoute au catalogue. Les champs typés `… | None` dans le SPEC valent `None` par défaut ; les autres sont obligatoires. `TeamAgentTotals.cost_in_usd` et `cost_out_usd` sont `float | None = None` (un modèle local n'a pas de coût, comme `SubagentEndedPayload`).
3. Champs facultatifs ajoutés aux kinds existants (anciens journaux valides) : `SubagentStartedPayload.model/role_id/role_text/team_id`, `HookDecidedPayload.rule_id/rule_text`, `ContextWindowPayload.clear_ratio`, `BrickState.target_choices/target_id` ; `clear_tool_results` ajouté au Literal `strategy` de `CompactionChoice` et `HistoryCompactedPayload`. `ActiveModel.mode` n'est pas touché (N2).
4. Le contrôle E031 de l'E2E exige un libellé `main.log.kinds.*` (fr, en, de) et un résumé `eventSummary` par kind du catalogue : ajoutés (`content/ui.yaml` et surcouches, `app.js`), sobres, à affiner par L5, M1 et P1.
5. AD-2 de la spine liste les nouveaux kinds et champs.

## Critères
- Anciens payloads et journal d'un vrai tour (faux moteur) valides ; payload complet de chaque nouveau kind valide ; champ inconnu ou valeur hors Literal refusés (`tests/test_catalog_v2_agents.py`).
- Le front ignore un kind sans cas dédié (`default` de `eventSummary`) ; E031 garde ses libellés et résumés.

## Reports
- Le contexte et l'étape de `team_*` (contexte `team{n}` ou `main`) sont laissés à M1 ; le catalogue ne les contraint pas.

## Revue

### Passe 1 (2026-12-20, SHA revu 4ffa0227, CI absente)
- Important · medium · second avis · corrigé : `team_ended` n'avait pas de raison (M1 : « cancelled ou error avec sa raison ») ; ajout de `TeamEndedPayload.reason_text`, repris dans le résumé du journal.
- Important · medium · revue · corrigé : champs exigés par les stories émettrices et absents du contrat (relecture de L3 à P9) ; ajoutés facultatifs : `TeamAgent.role_id` (M1, M2), `SubagentEndedPayload.report_retries`/`report_refused_text` (P3, P4), `CompactionChoice.saved_tokens` (gain du retrait, P6, P7), `BrickOption.note_text` (avertissement de P1), `BrickState.target_ids` (cibles léger/fort, cible par rôle : L5, L6, M1, M2), `route_tiers`/`route_tier` + `RouteTierChoice` (échelons grisés avec raison et « où vit la règle », L5, L6), `agent_roles` + `AgentRoleCard` (P3, P4, M2), `permission_rules` + `PermissionRuleRow` (P5 ; forme à confirmer au point de contrôle de P5). SPEC.md et AD-2 à jour.
- Nit · low · second avis · corrigé : le test du vrai tour figeait l'absence d'émetteurs (`not kinds & MODELS`, absence de `clear_ratio`) ; il valide désormais chaque enveloppe telle qu'émise et sans les champs de L1.
- Nit · low · second avis · corrigé : docstring du module (« actually emitted so far ») et commentaire de `PAYLOAD_MODELS` déplacé.
- Nit · low · second avis · corrigé en partie : `route_decided` résume par le modèle choisi et `rule_text` (plus le verdict brut) ; `team_message` garde les `agent_id` bruts, à formater par M2 (les libellés de rôle sont dans `team_started`).
- Nit · low · second avis · corrigé : allemand « Durchgang » remplacé par « Runde » (glossaire).
- Nit · low · second avis · reporté : libellés du journal à relire au premier émetteur (L5, M1, P1) ; E031 n'est joué que par l'E2E, pas par la CI de branche.
- Vérification reportée : E2E `native_tools` (E031, libellés et résumés du journal) non joué en revue, verrou E2E occupé par une autre story ; à jouer avant la fusion : `uv run python C:/Users/Utilisateur/Documents/GitHub/hl3-tools/e2e_lock.py L1 -- uv run --with playwright==1.56.0 python tools/e2e/run_e2e.py --channel msedge --only native_tools`.
