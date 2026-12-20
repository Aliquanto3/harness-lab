# Relevé pour G3 (2026-12-20)

Relevé par un agent de lecture web le 2026-12-20, à reprendre tel quel par G3 (`checked = 2026-12-20`). Aucune des pages lues ne porte de date.

## Anthropic — https://platform.claude.com/docs/en/about-claude/pricing
- Claude Haiku 5.5, prompt ≤ 100 000 tokens (USD / Mtok) : entrée 0,10 ; écriture cache 5 min 0,125 ; écriture cache 1 h 0,20 ; lecture cache 0,01 ; sortie 0,50.
- Prompt > 100 000 tokens (cache compris, par requête) : entrée 0,50 ; écriture 5 min 0,625 ; écriture 1 h 1 ; lecture 0,05 ; sortie 2,50.
- Claude Haiku 4.5 toujours listé : entrée 1 ; écriture 5 min 1,25 ; écriture 1 h 2 ; lecture 0,10 ; sortie 5.
- Identifiant d'API de Haiku 5.5 : la page ne le donne pas (`claude-haiku-5-5` attendu, à confirmer par un appel au catalogue `/v1/models`).

## Groq
- https://groq.com/pricing : aucun prix par modèle lisible. Prix de openai/gpt-oss-120b non trouvés : garder le prix actuel avec son ancien `checked`, ou relire https://console.groq.com/docs/models.
- https://console.groq.com/docs/rate-limits : openai/gpt-oss-120b à 10 RPM, 100 RPD, 8K TPM et 200K TPD. La page les donne comme limites de base du plan Developer ; les limites du palier gratuit ne sont pas confirmées.

## Mistral
- https://docs.mistral.ai/inference/pricing : Mistral Small 4 (`mistral-small-4-0-26-03`) à 0,15 en entrée et 0,6 en sortie.
- https://mistral.ai/cloud/inference/ : Mistral Medium 3.5 (`mistral-medium-3-5-26-04`) à 1,5 en entrée et 7,5 en sortie. Les points d'accès régionaux UE et US (api.eu.mistral.ai, api.us.mistral.ai) coûtent 10 % de plus.
- api.mistral.ai est le point d'accès mondial : « Without a regional endpoint, requests use the global endpoint. »

## EcoLogits — https://pypi.org/project/ecologits/
- Contrainte actuelle `>=0.11.2,<0.12`. Versions publiées depuis : 0.11.3 (2026-10-14) et 0.12.0 (2026-11-26).
- Monter EcoLogits est un changement de dépendance : il faut l'accord d'Anaël.

## Haiku 5.5 : réglages (documentation Claude, lue le 2026-12-20)
Sources : https://platform.claude.com/docs/en/models/haiku-5-5/overview et https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide.
- Identifiant d'API confirmé : `claude-haiku-5-5`, sans date et sans alias. Le modèle est sorti le 2026-10-07.
- Fenêtre de contexte : 1 million de tokens. Sortie maximale : 128 000 tokens. Prompt mis en cache : 512 tokens au moins.
- Le palier de prix au-delà de 100 000 tokens de prompt est confirmé, cache compris.
- Réflexion :
  - `thinking: {"type": "enabled", "budget_tokens": N}` renvoie une erreur 400.
  - Utiliser `{"type": "adaptive"}`, ou ne pas envoyer `thinking`, avec `output_config.effort` (`medium` par défaut).
  - La réflexion adaptive est active par défaut. Pour l'éteindre : `{"type": "disabled"}`.
  - Le texte de la réflexion est vide par défaut. `"display": "summarized"` le fait renvoyer.
  - Les blocs de réflexion des tours précédents restent dans le contexte.
  - Un `tool_choice` forcé saute la réflexion.
- `temperature`, `top_p` et `top_k` sont à omettre.
- Un dernier tour assistant (préremplissage) est refusé avec une erreur 400, même sans réflexion.
- Le même texte compte environ 30 % de tokens de plus que sur Haiku 4.5.
- Un `stop_reason: "refusal"` est possible et doit être géré.
