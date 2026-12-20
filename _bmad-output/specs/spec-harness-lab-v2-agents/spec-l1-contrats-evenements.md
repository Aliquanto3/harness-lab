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
