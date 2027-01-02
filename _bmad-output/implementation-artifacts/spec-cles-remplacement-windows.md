---
title: 'Clés d’API : remplacement de fichier refusé sous Windows'
type: 'bugfix'
created: '2027-01-02'
status: 'review'
---

## Défaut

`os.replace` échoue avec « Accès refusé » quand `api_keys.json` est ouvert par un lecteur (même processus, antivirus, éditeur).

## Correctif

Dans `config.py`, `_replace_file` (fichier temporaire, remplacement, nettoyage) et `_retry_locked` (essais répétés sur `PermissionError`) servent `api_keys.json`, `hf_token.json` et `settings.json`. Le remplacement réessaie pendant 1,05 s, sauf si le fichier est en lecture seule (refus immédiat) ; `_SETTINGS_LOCK` n'est pris que pendant chaque essai, `_SETTINGS_WRITE_LOCK` garde les écritures dans l'ordre. Les lectures des clés et du jeton réessaient aussi, 18 ms au total, pour qu'un refus passager ne donne pas « aucune clé ».

## Reports

Même forme, non corrigés : `memory.write_memory`, `agent_eval/store.write_session_cases`, `mcp/github_auth._save` (erreur avalée, jeton dans un `.tmp` qui peut rester), `rag/contexts.py`, `rag/lab.py`, `rag/set_aside.py`, `rag/workcopy.py`, `models/cloud_catalog.py`, `compat.py`. `rag/index.py` traduit déjà le refus en `IndexInUse`. Les lectures de `settings.json` ne réessaient pas.

## Revue

### Passe 1 (2027-01-02, SHA revu 88b2eadf, CI verte)

- Important, medium, second avis : un fichier interdit coûtait 1,05 s à chaque lecture. Corrigé : 18 ms au total (un remplacement gêne un lecteur 0,6 ms en médiane, 6,4 ms au plus, mesuré sous Windows). Test ajouté.
- Important, medium, second avis : `_SETTINGS_LOCK` gardé pendant les attentes bloquait `read_settings`. Corrigé : verrou pris à chaque essai seulement, `_SETTINGS_WRITE_LOCK` pour l'ordre des écritures. Test ajouté. Les routes qui écrivent ou lisent sont synchrones (fil à part) : la boucle web n'était pas bloquée.
- Nit, low, second avis : suppression du `.tmp` réessayée 1,05 s, et fragment inexact. Corrigé : 18 ms, hors de `_SETTINGS_LOCK`, et fragment réécrit. Test ajouté.
- Nit, low, second avis : erreur définitive réessayée. Corrigé pour la lecture seule (refus immédiat, test ajouté). Un refus par droits (ACL) porte le même code Windows qu'un fichier ouvert : il attend encore 1,05 s avant de remonter.
- Nit, low, second avis : test qui passe sans le correctif hors Windows. Accepté, dit en tête du fichier de tests.
- Complexité : 0 constat.
