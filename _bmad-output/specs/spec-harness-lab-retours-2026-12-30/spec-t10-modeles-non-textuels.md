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
| `gemini-robotics-*` | la documentation dit « sortie texte » ; écarté quand même, exprès, par la story : un modèle fait pour piloter des robots ne sert pas ici |

- Le nom ne sert que pour les listes au format `openai` et `gemini` ; OpenRouter dit ses modalités.
- Une liste déjà enregistrée est reclassée à la lecture ; les modèles retirés rejoignent `other_count`.
- Un choix mémorisé désormais écarté est refusé avec sa raison, le lancement continue.
- Il n'y a pas de champ de saisie d'un identifiant dans l'application : « à la main » est une entrée `[[cloud.models]]` ; elle reste choisissable, avec un avertissement.

## Quota nul

Un 429 dont le message porte « limit: 0 » ou « limit: 0.0 » (et non 0.5, 05 ou 1000), quel que soit le quota cité : message `models.openai_chat.zero_limit`, seul conseil le retour au modèle local, sans `quota_scope` ni délai. Les autres 429 sont inchangés.

- Le texte du fournisseur (« Please retry in 41s ») ne suit pas ce message : il conseillerait d'attendre. Il reste dans `cause` (journal).
- Plusieurs quotas cités (« limit: 15 » et « limit: 0 ») : le message est celui du quota nul. Le refus énumère les quotas que cet appel a rencontrés ; tous s'appliquent, un seul à zéro suffit à bloquer. Le nom de modèle cité n'est pas comparé à celui de l'appel : pour un alias (`gemini-flash-latest`), il en diffère sans être un autre modèle.

## Vérification

`tests/test_cloud_catalog.py`, `tests/test_cloud.py`, `tests/test_cloud_provider_cards.py`. Aucun appel à un fournisseur : le texte exact du refus de Google n'a pas été relevé sur un vrai appel.

## Revue

### Passe 1 (2026-12-30, SHA revu b6398321, CI verte)

La CI verte est celle de d05480f6 ; b6398321 y ajoute la fusion de `main` (T9), sans conflit. Vérifié à l'écran avec un faux fournisseur (Edge, clair, sombre, 390 px, clavier).

- Important, high, second avis : le nouveau message était suivi de « Please retry in 41s ». Corrigé : texte du fournisseur gardé dans `cause` seulement ; le test affirme le message entier.
- Important, medium, revue : l'avertissement « ce nom désigne d'habitude… » manquait dans la fenêtre du sélecteur de modèle de l'atelier (`openCloudWarning`, app.js), alors que l'API le donnait. Corrigé, avec un test.
- Rejeté (medium, second avis) : « limit: 0 » et « limit: 15 » cités ensemble. Comportement gardé, choix consigné dans « Quota nul ».
- Nit, low, second avis : « limit: 0.0 » lu comme non nul. Corrigé, avec un test.
- Nit, low, second avis : commentaire ambigu sur `gemini-robotics-*`. Clarifié, choix gardé.
- Rejeté (low, second avis) : `load_config()` dans `cached_summary`. Lu seulement quand le fichier de la liste a changé (mémo par date et taille).
- Rejeté (low, second avis) : note en double. À l'écran, zéro fois dans la fiche et une fois dans la fenêtre ; les autres cartes n'ont pas le champ.
- Pre-existing, low : à 390 px, les volets de l'atelier sont trop étroits pour lire la conversation, quel que soit le message.
- Reporté : comparer avec un vrai refus « limit: 0 » de Google (texte exact non relevé, clé nécessaire).
- Complexité : 0 constat.
