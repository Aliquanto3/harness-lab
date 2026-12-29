---
title: 'Z5 : une connexion MCP fermée avant son premier pas ne retient plus le tour'
type: 'bugfix'
created: '2026-12-29'
status: 'review'
---

## Intent

**Problem:** des tests de `test_mcp_primitives.py` durent par moments 10,2 s, la valeur de `connect_timeout_s` dans ces tests (ni `LIST_TIMEOUT_S`, ni le HTTP). Ils allument la brique, ce qui lance la connexion du serveur local, puis l'éteignent aussitôt. Quand la boucle asyncio reçoit le démarrage et la fermeture avant d'avoir tourné, `aclose` annule la tâche avant son premier pas : `_run` n'est jamais exécuté, son `finally` ne résout pas `_ready`, et `start()` attend tout son délai. Le tour suivant l'attend (`_wait_mcp_connections`). Défaut présent dans la 2.8.0.

**Approach:** `McpConnection.start` résout `_ready` à la fin de la tâche, qu'elle ait tourné ou non. Aucun délai changé.

## Verification

`tests/test_mcp.py` : `test_a_connection_closed_before_its_task_ran_ends_at_once` et `test_a_server_switched_off_at_once_does_not_delay_the_turn`. La boucle est retenue le temps de mettre les deux demandes en file : l'ordre fautif est certain, les deux échouent sans le correctif.

## Reports

- `aclose` appelée avant le premier pas de `start` ne fait rien : la connexion s'ouvre ensuite sans propriétaire. Il faut deux intentions concurrentes, entre l'inscription dans `_mcp_conns` et l'envoi de `start` à la boucle. Lu dans le code, non reproduit.
- `test_a_silent_list_ends_in_error_after_its_own_delay` règle `LIST_TIMEOUT_S` à 0,2 s avant d'ouvrir la première session : sur un poste chargé, la première liste peut expirer et `until` attend 30 s. Cause probable, non prouvée.
- Fermeture d'une connexion déjà en cours : une fois, sous charge, `start()` a pris 5,04 s (`CLOSE_TIMEOUT_S`) au lieu de 2 s au plus. Non reproduit en 40 essais, cause inconnue, borné à 5 s.
