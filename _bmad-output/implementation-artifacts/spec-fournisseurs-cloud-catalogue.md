---
title: 'Fournisseurs cloud : liste des fournisseurs, OpenRouter, tous les modèles de chaque API'
type: 'feature'
created: '2026-12-18'
status: 'ready-for-dev'
baseline_revision: '440b4592'
context:
  - '{project-root}/harness-lab.toml'
  - '{project-root}/CLAUDE.md'
---

# Fournisseurs cloud : liste des fournisseurs, OpenRouter, tous les modèles de chaque API

Inclut la refonte de densité de la page Modèles (F12), demandée le même jour.

Origine : demande d'Anaël du 2026-12-18. Aujourd'hui, chaque entrée `[[cloud.models]]` de
`harness-lab.toml` lie **un** fournisseur à **un** modèle choisi à la main (Groq →
`openai/gpt-oss-120b`, Mistral → `mistral-small-latest`, Gemini, Gemma, deux Claude, un
OpenAI). Changer de modèle demande d'éditer la configuration.

## Partie 1 — Spec fonctionnelle

### Besoin

1. Voir la **liste des fournisseurs** cloud, chacun avec sa clé, où partent les données et
   ses conditions, une seule fois par fournisseur.
2. Ajouter au moins **OpenRouter**.
3. Pour chaque fournisseur, choisir **n'importe quel modèle** de son API dans un **menu
   déroulant**, et que cette liste **suive les changements** du fournisseur (modèles ajoutés
   ou retirés) sans mise à jour de HarnessLab.

### Utilisateurs et situations

- **Formateur** qui prépare une séance : choisit un fournisseur, saisit sa clé une fois,
  essaie deux ou trois modèles du même fournisseur pour comparer.
- **Stagiaire** qui découvre : voit d'emblée quels modèles sont recommandés pour la démo
  (réglés et testés), et lesquels sont « à vos risques ».
- **Poste sans réseau ou clé absente** : la page reste utilisable, le menu montre les
  modèles recommandés connus hors ligne.

### Comportement attendu

- **F1. Liste des fournisseurs.** La section cloud de la page Modèles montre une carte par
  fournisseur : Groq, Mistral AI, Google AI Studio, Anthropic, OpenAI, OpenRouter. Sur la
  carte : logo, nom, état de la clé (absente, enregistrée, refusée), « Où partent les
  données » (hébergement, entraînement, notes), nombre de modèles disponibles.
- **F2. Une clé par fournisseur.** La clé se saisit sur la carte du fournisseur et sert à
  tous ses modèles. Les clés déjà enregistrées par modèle (`gemini` et `gemma` partagent
  aujourd'hui `GEMINI_API_KEY`) sont reprises sans ressaisie.
- **F3. Menu déroulant des modèles.** Carte dépliée : un menu avec tous les modèles de
  l'API du fournisseur, triés en deux blocs : « Recommandés pour la démo » (les modèles
  réglés à la main, aujourd'hui les entrées `[[cloud.models]]`), puis « Tous les modèles »
  (ordre alphabétique, champ de recherche quand la liste dépasse 20). Chaque option dit ce
  qui est connu : fenêtre, appel d'outils, raisonnement, prix.
- **F4. Choisir un modèle.** Le modèle choisi passe par le même chemin qu'aujourd'hui :
  avertissement « Ce modèle tourne hors de votre poste », « Tester », « Choisir ce modèle ».
  Le dernier modèle choisi par fournisseur est mémorisé.
- **F5. Liste à jour.** La liste est lue sur l'API du fournisseur à l'ouverture de la page,
  au plus une fois par jour et par fournisseur (gardée dans le dossier de données), et sur
  un bouton « Actualiser ». La carte dit « Liste du 18/12/2026 à 09:12 ». Un modèle
  mémorisé qui a disparu de la liste est signalé (« n'est plus proposé par le
  fournisseur ») et n'est plus choisissable.
- **F6. Sans clé ou sans réseau.** Les listes des fournisseurs qui exigent une clé ne sont
  pas lues tant que la clé manque ; OpenRouter publie sa liste sans clé. Hors réseau ou en
  erreur : dernière liste gardée, sinon les modèles recommandés seuls, avec la raison.
- **F7. Modèle non réglé : prudence affichée.** Un modèle hors « Recommandés » prend des
  réglages par défaut prudents (pas d'appel d'outils sauf si l'API le déclare, pas de
  raisonnement piloté, fenêtre déclarée par l'API ou 8 192 tokens). La carte le dit :
  « Réglages par défaut : certaines briques peuvent ne pas s'appliquer ».
- **F8. Prix et plafond de dépense.** Prix connu (déclaré dans la configuration, ou rendu
  par l'API comme chez OpenRouter) : coût calculé et plafond de séance appliqué comme
  aujourd'hui. Prix inconnu : voir point à trancher 2.
- **F9. Où partent les données, OpenRouter.** OpenRouter relaie vers d'autres hébergeurs :
  la carte dit « Relais OpenRouter (États-Unis) puis l'hébergeur du modèle », et le modèle
  choisi précise l'hébergeur quand l'API le donne. Les réglages de confidentialité
  d'OpenRouter (rétention, entraînement) sont rappelés dans les notes.
- **F10. Empreinte.** Estimée pour les modèles qu'EcoLogits connaît (correspondance
  déclarée ou trouvée par le nom) ; sinon « empreinte non estimée ».
- **F11. Trois langues.** Textes d'interface en français, anglais, allemand.
- **F12. Page plus dense par défaut** (demande d'Anaël du 2026-12-18). Toute la page Modèles,
  modèles locaux comme fournisseurs cloud, montre plus d'éléments d'un coup d'œil :
  - vue **compacte par défaut** : une ligne ou une carte basse par modèle (logo, nom, taille
    ou fournisseur, pastille d'état), 4 colonnes au moins à 1 600 px, 3 à 1 280 px ;
  - les groupes d'éditeurs et de fournisseurs repliables, leur en-tête sur une ligne avec le
    nombre de modèles ;
  - le détail (sources, capacités, où partent les données, clé) seulement dans la carte
    dépliée, comme aujourd'hui ;
  - un bouton « Vue détaillée / Vue compacte », choix mémorisé dans `settings.json` ;
  - objectif mesurable : sur le poste du 2026-12-18 (une vingtaine de modèles locaux et six
    fournisseurs), au moins 16 modèles ou fournisseurs visibles sans défilement à
    1 600 × 900, contre 8 aujourd'hui.

### Hors périmètre

- Fournisseurs sans API de liste des modèles, ou avec une API non compatible OpenAI,
  Anthropic Messages ou Responses : non.
- Régler automatiquement le format de raisonnement d'un modèle inconnu.
- Choisir le fournisseur sous-jacent d'OpenRouter (routage) : défaut d'OpenRouter.

### Critères d'acceptation

- **CA1.** Given la configuration par défaut, When la page Modèles s'ouvre, Then la
  section cloud montre six cartes fournisseurs, dont OpenRouter.
- **CA2.** Given une clé Mistral enregistrée et le réseau, When on déplie la carte Mistral,
  Then le menu propose `mistral-small-latest` sous « Recommandés » et tous les modèles
  rendus par `GET https://api.mistral.ai/v1/models` sous « Tous les modèles ».
- **CA3.** Given une liste Mistral gardée depuis moins d'un jour, When on rouvre la page,
  Then aucun appel `/models` n'est fait ; « Actualiser » en fait un.
- **CA4.** Given un modèle mémorisé absent de la nouvelle liste, When la liste est
  actualisée, Then il est signalé et non choisissable ; le recommandé reste choisissable.
- **CA5.** Given aucune clé OpenRouter, When on déplie OpenRouter, Then la liste publique
  est affichée, avec prix, fenêtre et outils par modèle ; « Tester » demande la clé.
- **CA6.** Given un modèle non recommandé choisi, When on lance le scénario « Outils
  natifs », Then si l'API ne déclare pas l'appel d'outils, les briques Outils sont signalées
  indisponibles avec la raison, comme pour un modèle local sans format d'outils.
- **CA7.** Given le réseau coupé, When la page s'ouvre, Then chaque carte dit pourquoi sa
  liste n'est pas à jour et les recommandés restent choisissables.
- **CA9.** Given une vingtaine de modèles locaux et six fournisseurs, vue par défaut, When la
  page s'ouvre à 1 600 × 900, Then au moins 16 cartes sont visibles sans défilement ; « Vue
  détaillée » rend la présentation actuelle et le choix tient après rechargement.
- **CA8.** Given une clé saisie, When la liste est lue, Then la clé n'apparaît ni dans le
  journal, ni dans les traces, ni dans le fichier de liste gardée (AD-20).

### Décisions d'Anaël (2026-12-18)

Les quatre recommandations sont retenues : liste gardée 24 h plus « Actualiser » ; modèle à
prix inconnu choisissable, « non compté » dans la dépense ; modèles de génération de texte
seulement ; les cinq fournisseurs actuels plus OpenRouter.

1. **Durée de vie de la liste gardée.** Recommandé : 24 h, plus « Actualiser ». Option :
   à chaque ouverture de la page (plus d'appels, liste toujours fraîche).
2. **Modèle à prix inconnu face au plafond de dépense.** Recommandé : choisissable, avec
   l'avertissement « prix inconnu : le plafond de séance ne peut pas le compter » et le
   compteur de dépense qui affiche « non compté ». Option : non choisissable tant qu'un
   prix n'est pas déclaré (plus sûr, mais la plupart des modèles OpenAI, Anthropic et
   Gemini le seraient).
3. **Étendue des listes.** Recommandé : seulement les modèles de génération de texte
   (filtrer les modèles d'embedding, d'image, de son, de modération quand l'API le dit).
   Option : tout ce que rend l'API.
4. **Fournisseurs de départ.** Recommandé : les cinq actuels plus OpenRouter. Option :
   ajouter d'autres agrégateurs compatibles OpenAI (Together, Fireworks, Hugging Face
   Inference) dans la même story.

## Partie 2 — Spec technique

### Code concerné

| Fichier | Aujourd'hui | Changement |
|---|---|---|
| `harness-lab.toml` | 7 entrées `[[cloud.models]]` | Nouvelles entrées `[[cloud.providers]]` ; les `[[cloud.models]]` actuels deviennent les recommandés de leur fournisseur |
| `src/harness_lab/config.py` | `CloudModel` (l. 233), `_merge_cloud_models`, `Config.cloud_models`, `allowed_hosts` (AD-15), clés `api_keys.json` par `entry.id` | `CloudProvider`, lien modèle → fournisseur, clé par fournisseur, modèle dérivé d'une ligne de catalogue |
| `src/harness_lab/models/cloud_catalog.py` (nouveau) | — | Lecture des listes, normalisation, cache disque, fraîcheur |
| `src/harness_lab/models/cloud_base.py`, `openai_chat.py`, `anthropic_messages.py`, `openai_responses.py` | Appels d'un `CloudModel` | Inchangés hors construction du `CloudModel` (le modèle choisi reste un `CloudModel` complet) |
| `src/harness_lab/web/` (routes du diagnostic) et `web/static/diagnostic.html` | Une carte par entrée cloud | Cartes fournisseurs, menu, « Actualiser » |
| `src/harness_lab/greenops.py` | `cloud_impacts(entry, …)` exige `entry.impacts` | Correspondance par le nom quand elle n'est pas déclarée |
| `content/ui.yaml`, `content/messages.yaml`, `content/i18n/{en,de}/` | — | Textes |
| `content/models/publishers.yaml`, `web/static/logos/` | Logos d'éditeurs | Logo OpenRouter |

### T1. Modèle de configuration

```toml
[[cloud.providers]]
id = "mistral"
provider = "Mistral AI"
base_url = "https://api.mistral.ai/v1"
api = "openai_chat"
catalog = "openai"            # format de la liste : openai | anthropic | gemini | openrouter
catalog_path = "/models"
key_env = "MISTRAL_API_KEY"
key_required_for_catalog = true
hosting_text = "Mistral AI, France (…)"
training = "opt_out"
notes_text = "…"
defaults = { stream_usage = false, min_interval_s = 1, sampling = ["temperature", "top_p"] }
```

- `CloudProvider(_Strict)` : champs ci-dessus ; `base_url` en https sans requête (même
  validateur que `CloudModel`).
- `CloudModel` gagne `provider_id: str | None` : un `[[cloud.models]]` qui le porte hérite
  de son fournisseur les champs qu'il ne redéclare pas (`base_url`, `api`, `key_env`,
  `hosting_text`, `training`, `notes_text`, `defaults`). Les entrées sans `provider_id`
  restent valides telles quelles (compatibilité des `settings.json` existants).
- Les 7 entrées actuelles reçoivent `provider_id` et `recommended = true` (champ
  nouveau, défaut `false`). `gemini` et `gemma` pointent le même fournisseur `google`.
- OpenRouter : `base_url = "https://openrouter.ai/api/v1"`, `catalog = "openrouter"`,
  `key_required_for_catalog = false`, `extra_headers` d'attribution facultatifs
  (`HTTP-Referer`, `X-Title`) laissés vides par défaut (pas d'identité envoyée sans
  accord, AD-5 et règle de confidentialité).
- `allowed_hosts` (AD-15) : ajoute l'hôte de chaque fournisseur activé, pas seulement des
  modèles. Aucun autre hôte n'est joint : la liste se lit sur `base_url` du fournisseur.

### T2. Clé par fournisseur

- `api_keys.json` : nouvelle clé de rangement `provider:<id>`. Lecture : clé du modèle
  (ancienne forme, par `entry.id`) d'abord, puis celle du fournisseur, puis `key_env`.
  Écriture depuis la carte fournisseur : `provider:<id>`. Migration douce, sans réécrire
  les anciennes entrées.
- Masquage inchangé (`mask_key`) ; la clé ne va jamais dans le cache de liste (CA8).

### T3. Lecture des listes (`models/cloud_catalog.py`)

- `@dataclass(frozen=True) class CatalogModel: id, label, context: int | None,
  tools: bool | None, reasoning: bool | None, input_usd_per_mtok: float | None,
  output_usd_per_mtok: float | None, kind: Literal["text", "other"], upstream: str | None`.
- Un lecteur par format, sur la réponse JSON de `GET {base_url}{catalog_path}` :
  - `openai` (Mistral, Groq, OpenAI) : `data[].id` ; Mistral ajoute
    `capabilities.function_calling` et `max_context_length` ; Groq `context_window` ;
    filtrage `kind` par le nom (`embed`, `whisper`, `tts`, `moderation`, `image`…) et par
    les capacités quand elles existent ;
  - `anthropic` (`GET /v1/models`, en-têtes `x-api-key` et `anthropic-version`) :
    `data[].id`, `display_name` ; pagination `has_more` / `after_id` ;
  - `gemini` (point OpenAI-compatible `…/openai/models`) : `data[].id`, préfixe
    `models/` retiré ;
  - `openrouter` (`GET /api/v1/models`, public) : `id`, `name`, `context_length`,
    `pricing.prompt` et `pricing.completion` (dollars par token → par million),
    `supported_parameters` (`tools`, `reasoning`), `architecture.output_modalities`
    (texte seul retenu).
- Client `httpx` existant du harnais (délais `connect_timeout_s`, `read_timeout_s`,
  User-Agent de `[net] contact`), seulement vers les hôtes de `allowed_hosts`.
- Erreurs : 401/403 → « clé refusée » sur la carte ; 429 → garder la liste précédente ;
  réseau → idem ; réponse illisible → idem, raison dans le journal.
- Cache : `data_dir()/cloud_catalog/<provider_id>.json` = `{fetched_at, models: [...]}`,
  sans en-tête ni clé ; frais pendant `[cloud] catalog_ttl_hours` (24 par défaut, point 1).
- Événement `cloud_catalog_updated {provider_id, fetched_at, count, error_text}` pour
  rafraîchir la page ; journalisé sans la liste.

### T4. Du modèle de catalogue au `CloudModel`

- `Config.cloud_model_for(provider_id, model_id) -> CloudModel` : recommandé déclaré →
  l'entrée telle quelle ; sinon un `CloudModel` construit : `id =
  f"{provider_id}__{slug(model_id)}"` (motif `^[a-z0-9_]+$`), champs du fournisseur,
  `context` = catalogue ou 8 192, `tools` = catalogue ou `False`, `reasoning = None`,
  `pricing` = catalogue (OpenRouter) ou `None`, `impacts` = T6.
- Le choix mémorisé dans `settings.json` : `selected_model = {kind: "cloud", provider:
  "<id>", model: "<model_id>"}` ; l'ancienne forme (`ref` = id d'entrée) reste lue.
- Un choix absent de la dernière liste lue est refusé avec la raison (CA4) ; absent mais
  liste jamais lue (hors ligne) : accepté s'il est recommandé.

### T5. Plafond de dépense

- Prix connu : chemin actuel (`call_cost`, `cost_ring`).
- Prix inconnu (point 2, option recommandée) : l'avertissement de choix le dit ; chaque
  appel trace `cost_usd = null` ; la jauge de dépense affiche « non compté » pour ces
  appels ; le plafond de séance reste appliqué aux autres.

### T6. Empreinte (`greenops.py`)

- `cloud_impacts` : si `entry.impacts` manque, chercher `(provider EcoLogits, model_id)`
  dans la table d'EcoLogits par une correspondance déclarée par fournisseur
  (`ecologits_provider = "mistralai"` sur `[[cloud.providers]]`) ; absent : `Impact`
  « non estimée », comme aujourd'hui sans `impacts`.

### T7. Interface (`diagnostic.html`)

- Section cloud : grille de cartes fournisseurs (même composant de carte que les modèles
  locaux) ; carte dépliée : clé, « Où partent les données », menu (`<select>` natif pour
  l'accessibilité, groupes `<optgroup>` « Recommandés » / « Tous les modèles », champ de
  filtre au-dessus quand plus de 20), ligne des capacités du modèle sélectionné,
  « Tester », « Choisir ce modèle… », « Actualiser » et la date de la liste.
- Densité (F12) : classe `is-compact` sur la liste (par défaut), grille
  `repeat(auto-fill, minmax(260px, 1fr))`, carte compacte sur deux lignes (nom et pastille,
  puis taille ou fournisseur), sans la ligne des sources ; groupes en `<details open>` avec
  en-tête sur une ligne ; bascule mémorisée par une intention `settings` (`models_view =
  "compact" | "detailed"`) ; la carte dépliée occupe toute la largeur de sa ligne
  (`grid-column: 1 / -1`), comme le dépliage actuel. Contrastes et focus clavier de la
  charte v2.1, clair et sombre.
- Le sélecteur de modèle de l'atelier liste le modèle cloud actif et les recommandés, pas
  tout le catalogue.

### T8. Tests

- `tests/test_cloud_catalog.py` (nouveau) : un lecteur par format, sur des réponses
  enregistrées (fixtures JSON, sans réseau) ; filtrage `kind` ; pagination Anthropic ;
  conversion des prix OpenRouter ; cache frais, périmé, illisible ; erreur 401, 429,
  réseau → liste précédente ; aucune clé dans le fichier de cache (CA8).
- `tests/test_config.py` (ou le fichier des `CloudModel`) : héritage fournisseur → modèle,
  ancienne forme sans `provider_id`, `allowed_hosts` avec OpenRouter, clé
  `provider:<id>` et repli sur l'ancienne clé par modèle.
- `tests/test_model_switch.py` : choix d'un modèle de catalogue, choix disparu (CA4), prix
  inconnu (T5), outils non déclarés → briques indisponibles (CA6).
- `tests/test_greenops.py` : correspondance EcoLogits par le nom, sinon non estimée.
- E2E : faux fournisseur compatible OpenAI (`tools/e2e/`, à côté de
  `fake_local_server.py`) qui sert `/models` et `/chat/completions` ; scénario nouveau
  `cloud_catalog` (CA1 à CA5, CA7) ; réaligner les scénarios qui ciblent les cartes
  cloud actuelles (`_cloud_card`, `tools/e2e/run_e2e.py` vers la ligne 346, et leurs
  appelants).

### T9. Sécurité et confidentialité

- AD-15 : aucune connexion hors des `base_url` des fournisseurs activés.
- AD-20 : la clé ne sort que vers son fournisseur, jamais dans le cache, le journal,
  l'OTLP ni l'interface.
- OpenRouter sans clé : la lecture de la liste publique n'envoie aucune donnée de
  l'utilisateur ; les en-têtes d'attribution restent vides tant que l'opérateur ne les
  remplit pas.
- Page Sécurité : le flux « liste des modèles » apparaît dans « Où vont mes données »
  (hôte, sans contenu).

### Découpage proposé

1. **Configuration fournisseurs** (T1, T2) : `CloudProvider`, héritage, clé par
   fournisseur, `allowed_hosts`, OpenRouter déclaré. À risque (sécurité, clés) : fiche
   relue avant le code.
2. **Catalogue** (T3) : lecteurs, cache, événement ; sans interface.
3. **Du catalogue au modèle** (T4, T5, T6) : `cloud_model_for`, choix mémorisé, prix
   inconnu, empreinte.
4. **Densité de la page** (F12) : vue compacte des cartes existantes, bascule, groupes
   repliables, E2E et captures ; indépendante du catalogue, à faire après la story « Page
   Modèles : mettre en avant ce qui marche » (même fichier `diagnostic.html`).
5. **Interface fournisseurs** (T7) : cartes fournisseurs, menu, « Actualiser », textes en,
   de, E2E ; sur la vue compacte.
6. **Page Sécurité** (T9) : le nouveau flux sortant.

Stories 1 et 5 transverses : revue Opus. Vérification finale sur PC avec de vraies clés
(Mistral, OpenRouter) : lecture des listes, choix d'un modèle non recommandé, un tour.

## Fiche C1 relue avant le code (2026-12-18)

Relecture de la spec contre le code (second avis, 15 constats). Règles ajoutées par
l'orchestrateur, sans changer les décisions d'Anaël :

1. **Ordre des clés** : `provider:<id>` d'abord (saisie explicite sur la carte), puis l'ancienne
   clé par modèle (`entry.id`), puis `key_env`. `key_source` dit laquelle est utilisée.
   Remplace l'ordre de T2.
2. **Héritage** : la fusion fournisseur → modèle a lieu avant la validation de `CloudModel`.
   Champs hérités s'ils ne sont pas redéclarés : `provider` (nom affiché), `base_url`, `api`,
   `key_env`, `auth_header`, `extra_headers` (fusionnés, ceux du modèle gagnent),
   `hosting_text`, `training`, `notes_text`, `defaults` (`stream_usage`, `min_interval_s`,
   `sampling`). Jamais hérités, propres au modèle : `model`, `context`, `reasoning`,
   `max_tokens_field`, `tpm`, `window`, `pricing`, `impacts`.
3. **Agrégateur** (`catalog = "openrouter"`) : `training` n'est pas hérité (valeur
   « inconnu », ajoutée à l'énumération si absente) ; `sampling` non hérité.
4. **`CloudProvider`** déclare aussi `auth_header`, `extra_headers`, `ecologits_provider`,
   `enabled` (défaut `true`), `catalog_path` validé (commence par `/`, sans `?`, `#`, `\`,
   ni `//`).
5. **Fusion des réglages** : `[[cloud.providers]]` fusionnés par `id` comme
   `_merge_cloud_models` ; un `provider_id` inconnu est une erreur de configuration listée,
   jamais ignorée.
6. **`allowed_hosts`** : l'hôte d'un fournisseur `enabled` est permis, même sans modèle
   activé (le catalogue en a besoin). `tests/test_cloud.py` vers la ligne 390 est réaligné :
   désactiver Mistral = `enabled = false` sur le fournisseur.
7. **Clés** : `delete_api_key(slot)` ; `api_key_host_changed` regarde les deux emplacements ;
   `write_api_key` sous verrou ; la garde OTLP (`otel_auth_env`) inclut les `key_env` des
   fournisseurs.
8. `Config.cloud_model(id)` reste la recherche des modèles déclarés ; les appelants et la
   forme `selected_model = {kind, provider, model}` relèvent de C3.


## Fiche C5 relue avant le code (2026-12-18)

Relue contre main + C3 (21738735). Décisions de l'orchestrateur ci-dessous (ambiguïtés de la spec tranchées, rien qui revienne à Anaël). Story découpée : **C5a back** puis **C5b front**.

### 1. Existant
- `models/cloud_catalog.py` : `CatalogModel`, `CatalogState`, `cached_catalog` (sans réseau), `read_catalog`, `refresh_catalog` (émet `cloud_catalog_updated`) ; synchrones, sans exception.
- `config.py` : `CloudProvider` (`.host`), `cloud_providers`, `cloud_provider(id)`, `catalog_cloud_model`, `cloud_model_for`, `cloud_ref`, `cloud_last_models`, `provider_key_slot`, `_key_slots`, `cloud_key(entry)`, `cloud_key_source`, `api_key_host_changed`, `write_api_key`, `delete_api_key`.
- Session : `diagnostic.cloud_rows`, `select_cloud(provider=, model=)`, `set_api_key(model_id)`, `test_cloud_model`, `effects.ApiKeySet`, `app_session.use_api_key(model_id)`.
- Web : `GET /api/diagnostic`, `select_model{kind:cloud,provider,model}`, `set_api_key{id}`, `test_cloud_model{provider,model}`.

### 2. C5a — back (contrats JSON figés ici, C5b les consomme)
- (a) `config.provider_key(provider)` / `provider_key_source(provider)` : ordre `provider:<id>` (même hôte) > anciens emplacements des modèles déclarés de ce fournisseur (même hôte) > `key_env`. Plus `provider_key_host_changed`.
- (b) `POST /api/intentions/cloud_catalog_refresh {provider, force}` : un appel par fournisseur ; la page les lance en parallèle une fois par chargement (jamais au repeint) ; « Actualiser » = `force=true`. Clé exigée absente → `cached_catalog` + raison, sans `refresh_catalog`.
- (c) `DiagnosticSession` garde le dernier `CatalogState` par fournisseur (pour l'erreur : CA7, « clé refusée » `models.cloud_catalog.key_refused`). Perdu au redémarrage : accepté.
- (d) `/api/diagnostic` gagne `cloud.providers[]`, sans réseau ni liste : id, name, logo, `key_state` (absent | stored | env | refused | reenter), `key_source`, `key_env`, hosting, training, notes, `count`, `fetched_at`, `stale`, `error_text`, `last_model`. `last_model` via `load_config().cloud_last_models` (pas `session.cfg`). `count` mémorisé selon le mtime du cache (OpenRouter ~1 Mo).
- (e) `GET /api/cloud/catalog/{provider}` : `recommended[]` puis `others[]` (id, window, tools, reasoning, price ou null), modèle mémorisé disparu marqué `gone`. `?model=` → détail d'un modèle via `cloud_model_for` (capacités, `price_text`, `warning`, `disabled_text`).
- (f) `POST /api/intentions/set_provider_key {provider, key: SecretStr}` : `ApiKeySet(id=provider_key_slot(id), host=provider.host)`, clé appliquée au modèle actif s'il est de ce fournisseur, puis refresh(force).
- `provider` validé par `cloud_provider()` → 404 sinon (AD-15 : aucune URL venue du front).
- `harness-lab.toml` : commentaires :388-392, :637 (« la clé saisie au diagnostic est propre à chaque ligne », devenu faux), :684 ; exemple OpenRouter ; commentaire clé Gemma.
- Textes `content/messages.yaml` + en/de.
- Tests : nouveau `tests/test_cloud_provider_cards.py` ; réaligner `test_web_app`, `test_cloud_providers`, `test_model_catalog`. Test : un 401/403 n'écho jamais la clé ; aucune réponse/événement ne contient la clé.

- **C5a livrée** : contrats JSON exacts dans `spec-c5a-cartes-fournisseurs-back.md`, section « C5a livrée ».

### 3. Sécurité (AD-15, AD-20)
- La clé : `SecretStr` seulement ; le gestionnaire 422 n'écho jamais la valeur ; jamais dans une réponse, un événement, un log, le cache, OTLP ; `error_text` masqué (`mask_key`) ; jamais envoyée à une liste publique (OpenRouter).
- Front : `type=password autocomplete=off`, champ vidé après envoi, jamais dans `localStorage`.

### 4. Décisions (ambiguïtés de la spec)
1. Ordre des clés : celui de 2(a).
2. F5 « à l'ouverture » : intention par fournisseur 2(b), aucun réseau dans `/api/diagnostic`.
3. `models.groups` garde une entrée par modèle cloud (sélecteur de l'atelier) ; `#cloud-models` affiche les cartes fournisseurs ; le sélecteur ajoute le modèle de catalogue actif.
4. `[[cloud.models]]` sans `provider_id` (anciens réglages, 6 faux modèles E2E) : carte de pseudo-fournisseur à une option, sans « Actualiser », clé via `set_api_key{id}`.
5. « Recommandés » = modèles déclarés `recommended = true` ; autres déclarés dans « Tous les modèles » ; déclaré ∩ liste : une seule option, la déclarée gagne.
6. Filtres : seul le filtre d'hébergement s'applique aux cartes fournisseurs ; le dire dans le texte de la page.
7. CA4 : `<option disabled>` + « n'est plus proposé par le fournisseur » ; avertissement sur la carte si c'est l'actif.
8. CA5 : « Tester » désactivé sans clé, avec la raison ; focus sur le champ de clé.
9. F9 OpenRouter : afficher « Éditeur », jamais « hébergeur ».
10. > 20 modèles : `<input type=search>` au-dessus du `<select>` ; recommandés et option sélectionnée toujours visibles.
11. Présélection : choix enregistré s'il est de ce fournisseur > `cloud_last_models[id]` > premier recommandé > premier de la liste.
12. Logos : pastille d'initiales par défaut (Groq, OpenRouter) ; un logo seulement avec sa source dans `logos/SOURCES.md`.
13. T9 page Sécurité : hors C5 (C6).
14. E2E : les six vrais fournisseurs restent activés ; OpenRouter (public) échoue à travers le proxy fermé et sert de CA7 réel ; surveiller les contrôles « rien ne sort du poste ».

### 5. C5b — front
- `web/static/diagnostic.html` (vue compacte C4 : ne pas casser la densité, CA9), `content/ui.yaml` + en/de, éventuellement `content/models/publishers.yaml`, logos.
- E2E : `tools/e2e/fake_openai.py` sert déjà `GET /v1/models` ; ajouter un préfixe `/catalog/v1` (> 20 modèles, un embedding, clé exigée) et `/router/v1/models` au format OpenRouter (public) ; routes de contrôle `/_e2e/catalog_hits` (CA3), `/_e2e/catalog_drop` (CA4), `/_e2e/catalog_fail` (CA7). `tools/e2e/stack.py` `settings()` : deux fournisseurs factices. `tools/e2e/README.md`.
- Scénarios à réaligner (`run_e2e.py`) : `_goto_diagnostic`, `_cloud_card` (sélecteur par nom de fournisseur), `diagnostic` (`_diagnostic_cards`, `_density_shown`), `model_switch`, `model_catalog` (`_models_row("cloud:gemini")`, `cloud_count`, `_models_sort_and_filters`, `_models_page_language`), `themes`, `annex_language`, `markdown` (`_LISTS_JS`), `context_window`.
- Nouveau scénario `cloud_catalog` (CA1–CA5, CA7, CA8 côté page) dans `SCENARIOS`. E2E : la clé n'apparaît ni dans la page, ni dans `/api/diagnostic`, ni dans le SSE, ni dans `cloud_catalog/*.json`.
- Captures 1600×900 clair et sombre.

### C6 : flux « liste des modèles » sur la page Sécurité (review)

Aucune section « Où vont mes données » n'existait sur la page Sécurité (c'est un scénario) :
le flux est une ligne dépliable « Où vont mes données » de « Contrôles actifs »
(`controls.data_flows`, `AppSession._catalog_data_flows`, lu dans la config, sans requête) :
un flux par fournisseur activé (hôte, clé ou rien, quand, ce qui est gardé). Textes
`security.flows.*` (fr, en, de). Tests : `tests/test_security_page.py` ; E2E `security_page`.

Décision de l'orchestrateur : le texte du flux reste au présent (lecture à l'ouverture de la page
Modèles, « Actualiser ») alors que rien ne l'appelle encore sur cette branche ; C5 le branche, et
C6 ne sera fusionnée qu'avec ou après C5.

#### Revue C6

##### Passe 1 (2026-12-18, SHA revu 720ccf59, CI absente)

- Nit, low, second avis : texte décrivant un flux que C5 branchera. Rejeté, décision ci-dessus.
- Nit, low, second avis : « La clé du fournisseur » affiché sans clé. Corrigé : « si elle est renseignée » (fr, en, de).
- Nit, low, second avis : « au plus une fois par {hours} h » faux si la lecture échoue. Corrigé : « quand la lecture réussit » (fr, en, de).
- Nit, low, second avis : E2E, clic qui repliait la ligne déjà dépliée par la boucle. Corrigé : clic retiré.
- Nit, low, second avis : captures 01 et 01b sans rapport. Corrigé : remises à l'état de la base.
- Complexité : 0 constat.
