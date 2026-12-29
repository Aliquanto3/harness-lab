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
