---
title: 'Fournisseurs cloud, story C2 : catalogue des modèles'
type: 'feature'
created: '2026-12-18'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/implementation-artifacts/spec-fournisseurs-cloud-catalogue.md']
---

## Intent

T3, F5, F6, CA3, CA7 (côté données), CA8 et décisions 1 (24 h + « Actualiser ») et 3 (texte
seulement) de la spec mère : lire la liste des modèles de chaque fournisseur, la garder, dire
pourquoi elle n'est pas à jour. Sans interface (C5), sans `cloud_model_for` (C3).

## Livré

- `src/harness_lab/models/cloud_catalog.py` : `CatalogModel`, `CatalogState`, `read_catalog`,
  `refresh_catalog` (signatures en tête du module). Lecteurs `openai`, `anthropic` (pagination
  bornée à 10 pages), `gemini`, `openrouter` (prix en dollars par million de tokens, `-1` =
  inconnu). Filtrage `kind` par capacités puis par nom ; les `other` ne sont pas rendus
  (`other_count` les compte).
- Client `net.factory.create_client` : garde `allowed_hosts` (AD-15), User-Agent, traces avec
  en-têtes masqués ; URL = `base_url + catalog_path` du fournisseur seulement.
- Clé : en-tête du fournisseur (`auth_header`, `anthropic-version` par défaut pour Anthropic) ;
  jamais envoyée à une liste publique (OpenRouter, `key_required_for_catalog = false`).
- Cache `data_dir()/cloud_catalog/<id>.json` = `{fetched_at, other_count, models}`, écriture
  atomique, fichier illisible ignoré, TTL `[cloud] catalog_ttl_hours` (24 ; `Config.cloud_catalog_ttl_hours`).
- Échecs : jamais d'exception ; 401/403 « clé refusée », 429, HTTP, réseau, illisible, hôte
  refusé, clé absente (aucun appel) : liste précédente gardée, `stale=True`, `error_text`
  masqué (`mask_key`), sans corps de réponse ni URL (nom de la classe d'exception seul).
- Événement `cloud_catalog_updated {provider_id, fetched_at, count, error_text}`
  (`trace/catalog.py`, libellé de journal fr/en/de), émis par `refresh_catalog` seulement quand une
  lecture a eu lieu (ou a échoué) ; textes `models.cloud_catalog.*` fr/en/de.

## Tests

`tests/test_cloud_catalog.py` (35) sur des fixtures écrites à la main
(`tests/fixtures/cloud_catalog/`), `httpx.MockTransport`, aucun réseau.

## Reports

- C5 : appeler `refresh_catalog` à l'ouverture de la page (et `force=True` sur « Actualiser ») ;
  la clé à passer vient du fournisseur (emplacement `provider:<id>`, puis `key_env`), pas d'un modèle.
- C3 : `CatalogModel.upstream` d'OpenRouter est le préfixe de l'identifiant (auteur), pas
  l'hébergeur réel, que l'API de liste ne donne pas.
- Les listes Mistral/Groq/Gemini ne disent ni prix ni raisonnement : `None`.
