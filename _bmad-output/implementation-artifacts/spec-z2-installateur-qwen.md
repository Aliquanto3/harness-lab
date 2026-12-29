---
title: 'Z2 : modèle Qwen épinglé et vérifié, installation de uv sous sortie redirigée'
type: 'bugfix'
created: '2026-12-29'
status: 'review'
---

## Intent

**Problem:** les installateurs prennent Qwen sur `main`, sans empreinte : sous Windows PowerShell 5.1, un téléchargement coupé est gardé comme bon. L'installation de `uv` reste hors `Invoke-Native` : sortie redirigée, un message sur stderr arrête le script.

**Approach:** révision `f6d5376be1edb4d416d56da11e5397a961aca8ae` et SHA-256 `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223` (1 280 835 840 octets), lus par l'API publique du Hub, contrôlés par `Test-ModelHash` / `verify_sha256` sur le `.part`. Un fichier déjà présent n'est ni relu, ni supprimé, ni retéléchargé. README et guide d'installation pointent la même révision. `uv` passe par `Invoke-Native`.

## Verification

`uv run pytest -q tests/test_installers.py`, serveur HTTP sur 127.0.0.1 et faux `uv`. Aucune installation réelle.
