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

## Revue

### Passe 1 (2026-12-18, SHA revu ef658bf9, CI absente)

Base : `accd7519` (C1, PR #190), qui contient `origin/main` (bb81d2e1) ; branche non poussée
(consigne), donc pas de run de CI sur ce SHA : tests ciblés locaux à la place.

- Important · medium · second avis 1 · corrigé : Groq `active: false`, Mistral `archived: true`
  ou `deprecation` passée restaient proposés ; ils passent en `other` (comptés dans
  `other_count`). Une date de retrait future ou illisible garde le modèle.
- Important · medium · second avis 2 · corrigé en partie : le fournisseur OpenAI appelle l'API
  Responses (`api = "openai_responses"`) ; « non texte » = inutilisable par cet appel. Écartés :
  completions seules (`babbage-`, `davinci-`, `turbo-instruct`), chat completions seules
  (`search-preview`, `search-api`), outil intégré obligatoire (`computer-use`, `deep-research`).
  Gardés, car Responses seul : `o1-pro`, `o3-pro`, `codex-mini-latest`. Rejeté : `audio` écarte
  bien `gpt-4o-audio-preview` (chat completions seul, sortie audio). `-instruct` n'est pas
  écarté : les modèles chat de Groq et Mistral le portent (test).
- Important · medium · second avis 4 · corrigé : `httpx.InvalidURL` (hors `HTTPError`) et toute
  exception inattendue de la lecture remontaient ; `read_catalog` rend désormais un état
  « injoignable (<classe>) » avec la liste précédente. `RecursionError` d'un JSON trop profond :
  « illisible », et ignorée à la relecture du cache.
- Nit · low · second avis 6 · corrigé : fichier temporaire du cache nommé par écriture (pid +
  uuid), plus de collision entre l'ouverture et « Actualiser ».
- Nit · low · second avis 7 · corrigé : le cache relu revalide chaque champ (`kind == "text"`,
  `context` entier, `tools`/`reasoning` booléens, prix numériques, `label`/`upstream` chaînes)
  et `other_count >= 0`.
- Nit · low · second avis 3 · rejeté : 10 pages de 1 000 = 10 000 modèles, hors d'atteinte pour
  Anthropic ; la borne ne sert que contre un `has_more` sans fin (testé).
- Nit · low · second avis 5 · reporté : pas de borne de taille de réponse ; la plus grosse liste
  (OpenRouter) fait environ 1 Mo, hôte contrôlé par `allowed_hosts`. À reprendre si un
  fournisseur non vérifié est ajouté.
- Nit · low · revue · corrigé : écartés aussi par le nom `ocr`, `live` (API Live de Gemini) et
  `aqa` (Gemini), inutilisables en appel de texte.
- Complexité : 0 constat (déduplication par dictionnaire, tri unique, pas de parcours par
  événement).

Vérifié sans constat : clé absente du cache, des erreurs et du journal ; aucune redirection
suivie ; TTL et `force` ; événement émis seulement après une lecture ou un échec ; textes
fr/en/de. Tests : 6 tests de revue ajoutés (`tests/test_cloud_catalog.py`, 47 cas au total).
