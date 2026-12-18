---
title: 'Fournisseurs cloud, story C1 : configuration fournisseurs'
type: 'feature'
created: '2026-12-18'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/implementation-artifacts/spec-fournisseurs-cloud-catalogue.md']
---

## Intent

T1, T2 et la « Fiche C1 relue avant le code » (qui prime) de la spec mère : un fournisseur
cloud se déclare une fois (`[[cloud.providers]]`), ses modèles en héritent, sa clé sert à
tous ses modèles. Sans interface (C5), sans lecture de liste (C2), sans `cloud_model_for` (C3).

## Livré

- `CloudProvider(_Strict)` (`config.py`) : `id`, `provider`, `base_url` (même validateur que
  `CloudModel`), `api`, `catalog` (`openai | anthropic | gemini | openrouter`),
  `catalog_path` (commence par `/`, sans `?`, `#`, `\`, `//`), `key_env`,
  `key_required_for_catalog`, `auth_header`, `extra_headers`, `hosting_text`, `training`,
  `notes_text`, `defaults` (`stream_usage`, `min_interval_s`, `sampling`),
  `ecologits_provider`, `enabled`. `Config.cloud_providers`, `Config.cloud_provider(id)`.
- `CloudModel.provider_id`, `CloudModel.recommended` (défaut `false`) ; `training` accepte
  `unknown` (textes fr, en, de dans `cloud.yaml`).
- Héritage avant validation (`_with_provider`), règles 2 et 3 de la fiche ; un `provider_id`
  inconnu ou invalide : erreur listée (`config.cloud.unknown_provider`), fournisseur invalide :
  `config.cloud.provider_rejected` ; fournisseur `enabled = false` : ses modèles écartés sans
  erreur.
- `[[cloud.providers]]` fusionnés par `id` depuis `settings.json`.
- `harness-lab.toml` : 6 fournisseurs (groq, mistral, google, anthropic, openai, openrouter),
  7 modèles `recommended = true` allégés des champs hérités ; champs effectifs figés par
  `tests/fixtures/cloud_models_effective_v2_2_0.json`.
- Clés : emplacement `provider:<id>` lu d'abord, puis `entry.id`, puis `key_env` ;
  `cloud_key_source` rend `provider | file | env` ; `api_key_host_changed` regarde les deux
  emplacements ; `write_api_key(slot, …)` et `delete_api_key(slot)` sous verrou.
- `allowed_hosts` : hôte de chaque fournisseur activé, sans doublon ; garde OTLP étendue aux
  `key_env` des fournisseurs.

## Tests

`tests/test_cloud_providers.py` (nouveau). Réalignés : `tests/test_cloud.py` (désactiver
Mistral = fournisseur `enabled = false`), `tests/test_cloud_api.py` (entrées lues après
héritage), `tests/test_model_catalog.py` et `tests/test_model_cards.py` (entrée autonome sans
`provider_id` dans une `Config` construite à la main).

## Reports

- C3 : `max_tokens_field` n'est pas hérité (fiche, règle 2) ; un modèle de catalogue OpenAI
  (`api = "openai_responses"`) devra recevoir `max_output_tokens` à sa construction.
- C5 : `cloud_key_source` peut rendre `provider` ; l'interface actuelle le traite comme une
  clé enregistrée (seul `env` est distingué). L'interface saisit encore la clé par modèle.
- Doc : les commentaires du toml sur la clé « propre à chaque ligne » (Gemma) et l'exemple
  OpenRouter commenté en `[[cloud.models]]` complet restent à réécrire avec C5.

## Revue

### Passe 1 (2026-12-18, SHA revu 5d89c64b, CI absente : non poussée, tests ciblés locaux)

Rebase sur `origin/main` (B1, bb81d2e1) sans conflit. Sécurité relue (AD-15, AD-20) : clé
d'emplacement `provider:<id>` liée à l'hôte (un modèle qui change de `base_url` ne la reçoit
pas), aucun champ de clé dans `CloudProvider`, hôte d'un fournisseur désactivé absent de
`allowed_hosts`, garde OTLP étendue, ids de modèle sans `:` (pas de collision avec
`provider:`). Aucun constat Important.

- Nit · low · second avis 1 · corrigé : un `api_keys.json` illisible ou qui n'est pas un objet
  était lu comme `{}` puis réécrit, ce qui effaçait les autres clés. `write_api_key` et
  `delete_api_key` partent de `_api_keys_to_update` : `{}` seulement si le fichier est absent,
  sinon OSError (message « clé non enregistrée » au diagnostic), fichier laissé intact.
- Nit · low · second avis 2 · reporté (C5) : aucun écrivain de `provider:<id>` avant la carte
  fournisseur.
- Nit · low · second avis 3 · rejeté : le texte de Gemma (« à saisir aussi sur cette ligne »)
  reste vrai en C1, la clé se saisit encore par modèle ; à réécrire avec C5 (déjà en report).
- Nit · low · second avis 4 · reporté (C5) : `key_source = "provider"` affiché comme une clé
  enregistrée, attendu jusqu'à la carte fournisseur.
- Nit · low · second avis 5 · corrigé : `catalog_path` refuse aussi `%` et les segments `.`
  et `..`.
- Complexité : 0 constat (listes de fournisseurs et de modèles bornées par la configuration).

Tests : `tests/test_cloud_providers.py` (+ fichier de clés illisible, chemins `..`, `%`),
cibles de la story et tests qui écrivent `api_keys.json` : verts ; contrôle rapide vert.
