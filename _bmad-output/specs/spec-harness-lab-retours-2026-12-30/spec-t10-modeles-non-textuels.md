---
title: T10 - Écarter les modèles non textuels et expliquer un quota nul
status: review
lot: T
story: T10
date: 2026-12-30
---

# T10 - Modèles non textuels et quota nul

Story : entrée `T10` de `stories.yaml` ; constats 10 et 11 de `docs/retours-2026-12-30/retours.md`.

## Classement

Ni la liste compatible OpenAI (celle que HarnessLab lit) ni la liste native de Google (`https://ai.google.dev/api/models` : `supportedGenerationMethods`, limites de tokens) ne disent la modalité de sortie. Le classement reste donc fait par le nom (`_OTHER_NAME`, `models/cloud_catalog.py`), d'après `https://ai.google.dev/gemini-api/docs/models` et les fiches des modèles, lues le 2026-12-30.

| Motif | Documentation |
|---|---|
| `lyria*`, `*nano-banana*`, `genie-*` | musique, image, mondes |
| `gemini-omni-*` | sortie vidéo avec audio et texte : génération de vidéo |
| `gemini-decision-*` | Decisions API seulement, zéro token de sortie |
| `antigravity-*` | agent managé, Interactions API seulement |
| `gemini-robotics-*` | la documentation dit « sortie texte » ; écarté par décision de la story (robotique) |

- Le nom ne sert que pour les listes au format `openai` et `gemini` ; OpenRouter dit ses modalités.
- Une liste déjà enregistrée est reclassée à la lecture ; les modèles retirés rejoignent `other_count`.
- Un choix mémorisé désormais écarté est refusé avec sa raison, le lancement continue.
- Il n'y a pas de champ de saisie d'un identifiant dans l'application : « à la main » est une entrée `[[cloud.models]]` ; elle reste choisissable, avec un avertissement.

## Quota nul

Un 429 dont le message porte « limit: 0 » (et non 0.5, 05 ou 1000), quel que soit le quota cité : message `models.openai_chat.zero_limit`, seul conseil le retour au modèle local, sans `quota_scope` ni délai. Les autres 429 sont inchangés.

## Vérification

`tests/test_cloud_catalog.py`, `tests/test_cloud.py`, `tests/test_cloud_provider_cards.py`. Aucun appel à un fournisseur : le texte exact du refus de Google n'a pas été relevé sur un vrai appel.
