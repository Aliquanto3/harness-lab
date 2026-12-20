# Essai I15 : préréglage Scaleway Generative APIs

Écrit le 2026-12-20, sans clé : rien n'a été appelé chez Scaleway.

## Vérifié (sans clé)
- Les quatre entrées chargent (`CloudModel`), l'hôte `api.scaleway.ai` passe la garde réseau.
- Sans `SCW_SECRET_KEY`, les modèles sont grisés : « Désactivé : saisissez d'abord la clé API de Scaleway. »
- Prix : euros du 2026-12-20 convertis à 0,86 (voir commentaires de `harness-lab.toml`).

## Non vérifié, à essayer avec la clé
- Flux avec `usage` (`stream_usage = true` posé d'après l'API OpenAI, pas mesuré).
- Appel d'outils : déclaré `tools = true` pour Mistral Small 3.2 et gpt-oss-120b seulement ; `false` pour Gemma 4 et Qwen 3.6 par prudence.
- Raisonnement : gpt-oss en `always` (format `field`, rien d'envoyé en plus) ; Qwen sans déclaration. Champ réel du raisonnement à relever (le test l'affiche).
- Fenêtre de contexte : 131 072 partout, valeur prudente à relever.
- Liste des modèles (`GET /models`, format `openai`).
- Identifiants exacts des modèles : repris de la consigne, la recherche ne donne que des noms courts.

## Commande
```
$env:SCW_SECRET_KEY = "<clé Scaleway>"; uv run pytest -m cloud -s -q tests/test_cloud_scaleway_live.py
```
Chaque modèle imprime une ligne `SCALEWAY I15 {...}` (flux, usage, champs de raisonnement, outil appelé).

## Décision selon le résultat
Un modèle qui échoue à l'appel d'outils sort du préréglage (ou garde `tools = false`) ; ce rapport le consigne ici.
