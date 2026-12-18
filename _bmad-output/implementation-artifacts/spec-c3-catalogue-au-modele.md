---
title: 'Fournisseurs cloud, story C3 : du catalogue au modèle'
type: 'feature'
created: '2026-12-18'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/implementation-artifacts/spec-fournisseurs-cloud-catalogue.md']
---

## Intent

T4, T5, T6, F4, F7, F8, F10, CA4, CA6 et décision 2 de la spec mère : un modèle de la liste d'un
fournisseur (C2) devient un `CloudModel` choisissable, testable et mémorisé, avec des réglages
prudents, un prix inconnu « non compté » et une empreinte estimée quand EcoLogits le connaît.
Sans interface HTML (C5).

## Livré

- `config.py` :
  - `catalog_model_id(provider_id, model_id) -> str` : `<provider>__<slug>`, injectif ; un id
    déjà de la forme `a_b1` (sans `__`) est gardé, tout autre est normalisé puis suffixé de
    `__` et de 10 chiffres hexadécimaux de son SHA-256.
  - `Config.cloud_model_for(provider_id, model_id) -> CloudModel` : un modèle déclaré de ce
    fournisseur et de ce nom (un recommandé) est rendu tel quel, même liste jamais lue. Sinon,
    il est construit depuis la dernière liste lue (`cached_catalog`, sans réseau). Sinon refus
    `CloudChoiceRefused(message)` : fournisseur inconnu ou désactivé, liste jamais lue
    (« seuls ses modèles recommandés »), modèle absent (« n'est plus proposé par le
    fournisseur »), description inutilisable.
  - `catalog_cloud_model(provider, row, fetched_at)` : hérite du fournisseur ; `context`
    vient de la liste, sinon 8 192 ; `tools` vient de la liste, sinon `False` ;
    `reasoning = None` ; `sampling = []` et `stream_usage = False` ne sont pas hérités ;
    `min_interval_s` est hérité. `max_tokens_field` vaut `max_output_tokens` pour l'API
    Responses. `pricing` vient de la liste si les deux prix sont connus, avec `checked` égal
    au jour de la liste. `impacts` vient de `greenops.ecologits_match`. `from_catalog = True`,
    `recommended = False`.
  - `Config.cloud_model(id)` retrouve aussi un modèle de catalogue par son id dérivé (liste
    gardée), donc « Tester », `set_api_key`, la reprise au lancement et le diagnostic passent.
  - `selected_model` : nouvelle forme `{kind: "cloud", provider, model}`, lue en `{kind, ref,
    provider, model}` (`ref` = `cloud_ref`) ; l'ancienne forme `{kind, ref}` reste lue.
    `selected_model_value(kind, ref, entry)` écrit la nouvelle forme pour un modèle de
    catalogue seulement. `cloud_last_models` (F4) garde le dernier modèle choisi par fournisseur.
- `models/cloud_catalog.py` : `cached_catalog(provider) -> CatalogState | None`, la liste
  gardée quel que soit son âge, sans appel.
- `session/effects.py` : `model_choice_writes(kind, ref, entry)` écrit `selected_model`, puis
  `cloud_last_models`. Les deux sessions l'utilisent. `diagnostic.py` compare le choix sauvé
  avec `selected_model_value`.
- `diagnostic.select_cloud(..., provider=, model=)`, intention `select_model{kind: cloud,
  provider, model}` et `test_cloud_model{provider, model}` (ou `id` dérivé) côté web. Au
  choix d'un modèle de catalogue, le message ajoute « Réglages par défaut… » et, sans prix,
  « Prix inconnu : le plafond de séance ne peut pas le compter… ». À la relance, un modèle
  sauvé qui a quitté sa liste est refusé avec la raison (CA4).
- T5 : `model_call_ended.price_unknown = true` pour un modèle de catalogue sans prix
  (`cost_in_usd` et `cost_out_usd` absents, `unpriced` comme avant). Le compteur
  `unknown_price_calls` est ajouté à `consumption_updated` et à « Cette conversation ».
  `session_cap_error` ignore déjà un modèle sans prix, donc le plafond ne s'applique
  qu'aux appels chiffrés. La barre (`bar.js`) affiche « non compté (N appels, prix
  inconnu) » et la phrase d'infobulle, jamais « offre gratuite » pour ces appels.
- CA6 : un modèle de catalogue sans outils déclarés rend les briques Outils indisponibles,
  avec une raison propre (`session.availability.cloud_catalog_no_tools`). Même chose pour le
  raisonnement (`cloud_catalog_no_reasoning`).
- T6 : `greenops.ecologits_match(ecologits_provider, model_id, aggregator=)` cherche le modèle
  dans le dépôt de modèles d'EcoLogits (préfixe `models/` retiré). Pour OpenRouter, l'auteur
  `openai/…` est mis en correspondance et le suffixe `:free` retiré. Sans correspondance,
  « Empreinte non estimée : EcoLogits ne connaît pas le modèle… »
  (`greenops.cloud.not_matched`).
- Textes fr, en, de (`messages.yaml`, `ui.yaml`), mêmes clés.

## Tests

`tests/test_cloud_providers.py` (slug injectif, recommandé reconnu, construction prudente,
OpenAI Responses, prix OpenRouter, refus CA4, fournisseur désactivé, `selected_model` sous
ses deux formes, `cloud_last_models`, aucun client réseau ouvert). `tests/test_model_switch.py` (choix web
d'un modèle de catalogue et reprise au lancement, textes du choix fr/en, recommandé par
fournisseur + modèle, liste actualisée sans le modèle, liste jamais lue, prix inconnu et
plafond, Gemma reste « offre gratuite », CA6 avec et sans outils, « Tester » par fournisseur +
modèle et refus d'un modèle disparu). `tests/test_greenops.py` (correspondance EcoLogits,
non estimée). Réaligné : la photo v2.2.0 des 7 recommandés exclut `from_catalog`.

## Reports

- C5 : menu, carte et avertissement de choix dans la page (le texte « prix inconnu » existe
  dans le message de choix et en clé `diagnostic.cloud.price_unknown`) ; saisie de la clé du
  fournisseur (`set_api_key` d'un modèle de catalogue écrit encore dans l'emplacement de son id).
- C5 : `cloud_last_models` à relire pour présélectionner le menu de chaque carte.
- Hors story : l'Atelier RAG, le juge RAG et le cache Claude ne listent que les modèles
  déclarés (`cloud_models[0]`) ; l'Atelier LLM ne recopie pas `price_unknown` (il recopie
  `unpriced`).
- Un modèle déclaré désactivé (`enabled = false`) mais présent dans la liste redevient
  choisissable comme modèle de catalogue, avec des réglages par défaut.
