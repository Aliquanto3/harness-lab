---
title: 'Clés d’API : remplacement de fichier refusé sous Windows'
type: 'bugfix'
created: '2027-01-02'
status: 'review'
---

## Défaut

`os.replace` échoue avec « Accès refusé » quand `api_keys.json` est ouvert par un lecteur (même processus, antivirus, éditeur).

## Correctif

Dans `config.py`, `_replace_file` (fichier temporaire, remplacement, nettoyage) et `_retry_locked` (essais répétés sur `PermissionError`, 1,05 s au total) servent `api_keys.json`, `hf_token.json` et `settings.json`. Les lectures des clés et du jeton réessaient aussi, pour qu'un refus passager ne donne pas « aucune clé ».

## Reports

Même forme, non corrigés : `memory.write_memory`, `agent_eval/store.write_session_cases`, `mcp/github_auth._save` (erreur avalée, jeton dans un `.tmp` qui peut rester), `rag/contexts.py`, `rag/lab.py`, `rag/set_aside.py`, `rag/workcopy.py`, `models/cloud_catalog.py`, `compat.py`. `rag/index.py` traduit déjà le refus en `IndexInUse`. Les lectures de `settings.json` ne réessaient pas.
