---
title: S1 - Une seule clé OpenRouter, saisie une fois
status: review
lot: S
story: S1
date: 2026-12-29
---

# S1 - Une seule clé OpenRouter, saisie une fois

Story : entrée `S1` de `stories.yaml`.

## Fait

- `rag.decision.read_key` : clé enregistrée pour le fournisseur `openrouter` déclaré, sinon variable `OPENROUTER_API_KEY`, sinon registre utilisateur Windows.
- La clé enregistrée est lue par `config.provider_saved_key` (le lecteur existant d'`api_keys.json`, sans la variable), et seulement si l'hôte du fournisseur fait partie de `rag.decision.ALLOWED_HOSTS`.
- La séance et le registre « Autres modèles » passent leur configuration à `read_key`.
- Textes fr, en, de : les raisons de grisage disent où saisir la clé.

## Acceptation

| Critère | Test (`tests/test_rag_lab_decision.py`) |
|---|---|
| Clé de l'onglet LLM, sans variable : carte disponible, appel envoyé avec elle à openrouter.ai | `test_the_key_saved_on_the_llm_tab_feeds_the_card_and_the_decision_call` |
| Clé d'un autre hôte : non employée | `test_a_key_saved_for_another_host_is_not_used`, `test_a_provider_moved_to_another_host_gives_its_saved_key_to_no_decision` |
| Variable seule : comme avant | `test_the_variable_alone_still_reaches_the_decision_api` |

## Hors périmètre

- Champ de saisie de la clé sur la carte Décision : S20.

## Revue

### Passe 1 (2026-12-29, SHA revu 22bf26b8, CI en cours à la lecture)

Base : `origin/main` 979233c2, sans écart. Aucun constat Important. Complexité : 0 constat.

- Nit, low (développeur) : des tests pouvaient lire la clé du registre Windows du poste. Corrigé : `tests/conftest.py` neutralise `read_registry_key` pour tous les tests ; la fixture locale `no_registry_key` est retirée.
- Nit, low (revue) : en anglais, « then restart HarnessLab » semblait valoir aussi pour la clé enregistrée, lue sans redémarrage. Corrigé.
- Nit, low (second avis 1) : nom de variable en dur dans `read_key` au lieu de `provider.key_env`. Rejeté : le critère demande la variable « comme avant », et les messages nomment `OPENROUTER_API_KEY` ; suivre un `key_env` surchargé changerait le contrat.
- Nit, low (second avis 2) : `read_key()` sans `cfg` recharge la configuration et peut lever. Rejeté : les deux appels de l'application (`app_session.py`, `other_models.py`) passent `cfg` ; seuls des tests l'omettent.
- Pre-existing, low (second avis 3) : `_api_keys` rend `{}` si le fichier est illisible pendant un `os.replace` sous Windows, la clé paraît absente une fois. Reporté : lecteur commun à toutes les clés cloud, hors de la story.
- Nit, low (second avis 4) : les anciens emplacements par modèle alimentent aussi l'API de décision. Rejeté : c'est l'ordre des modèles cloud que la story demande, limité aux modèles du fournisseur `openrouter` et aux clés enregistrées pour `openrouter.ai`.

Vérifié : l'onglet « Autres modèles » relit `/api/other_models` à chaque ouverture, donc la clé saisie compte sans recharger la page ; E2E `other_models` : 54 vérifications réussies, 0 en échec.
