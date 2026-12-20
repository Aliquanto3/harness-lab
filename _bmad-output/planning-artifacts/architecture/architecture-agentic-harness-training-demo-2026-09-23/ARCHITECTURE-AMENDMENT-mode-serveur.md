---
name: 'HarnessLab — amendement « mode serveur » (lot I)'
type: architecture-spine-amendment
amends: ARCHITECTURE-SPINE.md
altitude: feature
status: merged
merged_into: ARCHITECTURE-SPINE.md
merged: '2026-12-20'
applies_from: 'lot I, après les lots A à H et les quatre specs du 2026-12-20'
created: '2026-12-20'
updated: '2026-12-20'
sources:
  - ../../research/deploiement-cloud-2026-12/research.md
  - ../../research/deploiement-cloud-2026-12/code-inventaire.md
  - ../../research/deploiement-cloud-2026-12/decisions-a-trancher.md
  - ../../prds/prd-agentic-harness-training-demo-2026-09-22/prd.md
companions: [../../../specs/spec-harness-lab-deploiement-cloud/SPEC.md]
---

# Amendement « mode serveur » (lot I)

> **Fusionné dans `ARCHITECTURE-SPINE.md` le 2026-12-20.** La spine fait foi : AD-29 à AD-39, paragraphes « Mode serveur (lot I) » d'AD-3, AD-8, AD-15, AD-18 et AD-20, section « Mode serveur » du paradigme, Deferred. Ce fichier reste comme trace de la proposition ; ne plus le modifier.

**Statut et portée.**
- *Proposé.* Cet amendement est fusionné dans `ARCHITECTURE-SPINE.md` à la première story du lot I. D'ici là, les ADs 1 à 28 restent seules en vigueur : le run autonome en cours ne doit rien lire ici.
- Les IDs AD-29 à AD-39 sont réservés. Les ADs existantes amendées sont listées en fin de document, avec leur ID inchangé.
- Les décisions qui fondent ce texte ont été prises par Anaël le 2026-12-20 (`decisions-a-trancher.md`, réponses 1 à 12). Le journal de raisonnement est dans `.memlog.md`.

## Paradigme (inchangé, étendu)

Le moteur de tour à journal d'événements et ses ports restent tels quels. Le mode serveur ajoute **une frontière d'identité** devant l'API. Il range **une séance par apprenant** dans le même processus, et met derrière des ports ce qui doit survivre à un redémarrage (dépense, jetons, mémoire, documents). Le mode local est le cas particulier « un seul apprenant, `owner_id = "local"`, aucune authentification, stockage en fichiers ». Il garde exactement le comportement d'aujourd'hui.

```mermaid
flowchart LR
  subgraph Navigateur
    UI[Pages statiques\nprojection du journal]
  end
  subgraph Instance["Conteneur unique (Scaleway, max_scale = 1)"]
    MW[Garde : hôte, origine,\nidentité, débit]
    REG[SessionRegistry\nowner_id → AppSession]
    S1[AppSession apprenant A\njournal A · worker A]
    S2[AppSession apprenant B\njournal B · worker B]
    POL[ServerPolicy\ncapacités fermées]
  end
  subgraph Données
    PG[(PostgreSQL serverless\njetons · dépense · mémoire)]
    BLOB[(Table de documents\nPostgreSQL par défaut)]
  end
  subgraph Fournisseurs
    LLM[API de modèles\nclés de l'opérateur]
  end
  UI -- cookie de séance --> MW --> REG --> S1 & S2
  S1 & S2 --> POL
  S1 & S2 -- run_call + SpendLedger --> LLM
  S1 & S2 --> PG
  S1 & S2 --> BLOB
```

## Invariants et règles

### AD-29 — Deux modes, un seul code

- **Binds :** `config`, `cli`, `web`, `session`, toute fonction qui diffère selon le mode.
- **Prevents :** des tests `if server` dispersés ; une fonction ouverte sur le serveur par oubli ; deux versions du code.
- **Rule :**
  - **Le mode se lit une fois.** `HARNESS_LAB_MODE` vaut `local` (défaut) ou `server`, lu une seule fois par `config.run_mode()`.
  - **Une table pour les écarts.** En mode serveur, toute différence de comportement passe par **un seul objet `ServerPolicy`**, construit au lancement. C'est une table `capacité → ouverte | fermée(raison) | rôle minimal`. Aucun autre module ne teste le mode.
  - **Configuration du serveur.** Elle se fait **par variables d'environnement seulement** : `HARNESS_LAB_PUBLIC_ORIGIN`, `HARNESS_LAB_DATABASE_URL`, `HARNESS_LAB_S3_*` (seulement si l'adaptateur S3 sert), `HARNESS_LAB_SECRET`, `HARNESS_LAB_AUDIENCE = public | internal`, les clés `key_env` et les plafonds. `harness-lab.toml` garde les valeurs par défaut. `settings.json` n'est pas écrit en mode serveur.
  - **Le mode local reste intact.** Mêmes routes, même boucle locale `127.0.0.1`, pas de connexion. Les tests existants passent sans changement.

### AD-30 — Identité : un `Principal` opaque, jamais de mot de passe

- **Binds :** `web` (garde et connexion), `session`, `store`, journaux.
- **Prevents :** une donnée nominative stockée ; deux schémas d'identité ; un mot de passe géré par HarnessLab ; un apprenant qui atteint la séance d'un autre.
- **Rule :**
  - **Le `Principal`.** `Principal{owner_id, role, auth_kind, expires_at}`.
    - `role` vaut `learner`, `trainer` ou `operator`.
    - `auth_kind` vaut `local`, `token` ou `oidc`.
    - `owner_id` est opaque : `"local"` en local ; `"t_<id du jeton>"` pour un jeton ; `"o_" + HMAC-SHA256(HARNESS_LAB_SECRET, iss|tid|sub)` tronqué pour OIDC.
    - On ne garde ni e-mail, ni nom, ni `preferred_username`.
  - **Jetons.**
    - Forme : `hl_<id>_<secret>`. On ne stocke que `sha256(secret)`, avec l'`id`, le rôle, une étiquette libre de l'opérateur, `expires_at`, `revoked_at` et un plafond propre facultatif.
    - Le jeton n'est montré qu'une fois, à sa création par l'opérateur.
    - Il est saisi une fois sur `/login`, qui pose un **cookie de séance** `HttpOnly; Secure; SameSite=Lax` signé et opaque, puis l'oublie.
  - **OIDC.**
    - Code d'autorisation avec PKCE, portée `openid` seule, par une bibliothèque maintenue (Authlib, version épinglée à la story).
    - L'émetteur et le client sont configurés par l'environnement. Les locataires (`tid`) et domaines (`hd`) admis sont listés, et la validation de `iss` est obligatoire.
    - Aucune authentification de plateforme (Easy Auth, IAP) n'est requise.
  - **Rôles.**
    - Le rôle vient du jeton. En OIDC, il vient de `HARNESS_LAB_OPERATORS` et de `HARNESS_LAB_TRAINERS`, des listes d'`owner_id` ; sans rien : `learner`.
    - Chaque intention et chaque route déclare son **rôle minimal** dans la `ServerPolicy`. Un refus renvoie 403 avec une raison écrite.
  - **La garde.** C'est la seule porte d'entrée, un middleware qui résout le `Principal` avant toute route. En mode serveur, toute route sans `Principal` valide renvoie 401, sauf `/login`, les routes OIDC, `/healthz` et les fichiers statiques de connexion.

### AD-31 — Une séance par apprenant, et un « périmètre » courant pour tout ce qui émet ou dépense

- **Binds :** `web/app.py`, `session/app_session.py`, `trace/journal.py`, `models/cloud_base.py`, `net/factory.py`, et tout module qui appelle `get_journal()` (15 fichiers au 2026-12-20).
- **Prevents :** un événement ou une dépense d'un apprenant chez un autre ; un flux SSE qui diffuse tout à tous ; un nouvel état global.
- **Rule :**
  - **Le registre.** Un `SessionRegistry` est le seul créateur d'`AppSession` : `get_or_create(principal) → AppSession`.
    - Création paresseuse ; éviction après `session_idle_min` d'inactivité (120 par défaut).
    - Au-delà de `max_sessions`, une nouvelle séance est refusée avec sa raison. La valeur est fixée d'après l'essai I0.
    - En local : une seule entrée `"local"`.
  - **Les routes.** Chaque route obtient sa séance par une dépendance FastAPI `current_session(request)`. La fermeture de `create_app` sur une séance unique disparaît (`web/app.py:484`, `:496`).
  - **Le périmètre courant.** Un `ContextVar` `current_scope = Scope{owner_id, journal, ledger, language}` est posé par la séance :
    - à l'entrée de chaque intention ;
    - autour de chaque travail de son thread, soumis avec `contextvars.copy_context().run`.

    `get_journal()` (`trace/journal.py:100`) et l'enregistrement de la dépense lisent ce périmètre. Hors de tout périmètre, ils retombent sur le périmètre du processus, et cela n'arrive qu'en mode local. Ainsi `net/factory.py`, `tools/executor.py` et les autres émetteurs gardent leur appel sans connaître l'apprenant.
  - **Le journal.** Il appartient à la séance. `/api/stream` sert le journal de la séance de l'appelant seulement, avec la même reprise par `Last-Event-ID`.
  - **Pas d'autre état global.** Un état de processus n'est admis que s'il est en lecture seule après le lancement, ou indexé par `owner_id` ou par langue. Les caches de contenu `@cache` deviennent indexés par langue, et la langue devient propre à la séance (`Scope.language`). Leur vidage global au changement de langue (`config.py:2038`) disparaît.
  - **La règle de séance tient toujours.** La règle des lots A à H (« tout nouvel état d'apprenant vit dans `AppSession` ») devient un invariant vérifié : un test parcourt les variables de module mutables connues.

### AD-32 — Dépense : un registre par apprenant, contrôlé avant l'envoi

- **Binds :** `models/cloud_base.py` (`record_spend` :662, `session_spend` :706, `session_cap_error` :743, `run_call` :1189), `rag/decision.py` (`CappedApi`), `session` (FinOps), `store`.
- **Prevents :** un compteur remis à zéro par un redémarrage ; un apprenant qui épuise le budget des autres ; une bascule de modèle silencieuse.
- **Rule :**
  - **Le port.** `SpendLedger` a deux adaptateurs :
    - `MemoryLedger` en local, mêmes chiffres et mêmes libellés qu'aujourd'hui (« cette conversation », « depuis le lancement ») ;
    - `PostgresLedger` en serveur.

    Les variables de module `_spend` et `_spend_conv` (`cloud_base.py:535`, `:538`) deviennent l'état du `MemoryLedger` du périmètre.
  - **Une ligne par appel tarifé.** `{owner_id, call_id, at, provider, model, tokens_in, tokens_out, usd, eur, source}`, où `source` vaut `turn`, `subagent`, `test`, `llm_lab`, `rag_lab` ou `decision`.
  - **Quatre plafonds.** `run_call` contrôle avant l'envoi : apprenant par jour, apprenant par séance, application par jour, application par mois. Défauts en serveur : 1 €, 1 €, 30 € et 150 €. Jour et mois en heure de Paris. En local, seul `max_session_usd` s'applique, comme aujourd'hui.
  - **Au plafond.** Refus avec une raison qui nomme le plafond atteint, plus la proposition d'un modèle moins cher du catalogue s'il en existe un sous le plafond restant. **Jamais** de bascule automatique.
  - **Appels en cours.** Ils ne sont pas interrompus, comme aujourd'hui. Le dépassement possible est borné par le coût d'un appel.
  - **Coût réel.** Le coût du catalogue reste la base. Un coût renvoyé par le fournisseur (`usage.cost` d'OpenRouter) est enregistré à côté, sans remplacer l'estimation affichée.
  - **Filet du fournisseur.** Les plafonds se règlent aussi chez le fournisseur : espace de travail Anthropic, projet OpenAI, clé Mistral, organisation Groq, clé OpenRouter. C'est une procédure d'exploitation documentée, pas du code. Scaleway Generative APIs n'a pas de plafond dur : alerte de facturation seulement.

### AD-33 — Clés : de l'opérateur, par l'environnement ; jamais dans le navigateur

- **Binds :** `config.cloud_key` (:2163), `rag/decision.read_key` (:360), `session` (intentions de clés), catalogue cloud.
- **Prevents :** une clé écrite sur un disque partagé ; une clé lue par un chemin de côté ; un fournisseur ouvert au public sans plafond.
- **Rule :**
  - **Une seule source en serveur.** Les clés ne viennent que de la variable nommée par `key_env`, via `config.cloud_key`. `api_keys.json`, `hf_token.json` et `github_token.json` ne sont ni lus ni écrits.
  - **Les intentions fermées.** `set_api_key`, la saisie du jeton Hugging Face et la connexion GitHub sont fermées, avec leur raison.
  - **Pas de chemin de côté.** `rag/decision.read_key` passe par `config.cloud_key`. La lecture du registre Windows (`HKCU\Environment`) reste un repli du mode local seulement.
  - **Fournisseurs selon l'audience.** `HARNESS_LAB_AUDIENCE = public` n'ouvre que les fournisseurs de `[server] public_providers`, par défaut `openrouter`, `mistral` et `scaleway`. `internal` ouvre tout fournisseur dont la clé est présente. Les autres sont grisés avec leur raison.
  - **BYOK (vague ultérieure, public).**
    - La clé obtenue par le flux OAuth PKCE d'OpenRouter vit **dans l'`AppSession` seulement**, avec `KeySource.user_session` et sa limite propre.
    - Elle n'est jamais persistée, jamais journalisée, et elle est oubliée à l'éviction.
    - Sa dépense est comptée au registre (affichage), mais elle échappe aux plafonds de l'application : l'apprenant paie.
  - **Ce que voit le front.** Il ne reçoit jamais qu'un `key_set: bool` et une source, comme aujourd'hui (AD-20).

### AD-34 — Persistance : derrière des ports, le minimum, avec une durée

- **Binds :** `config` (chemins), `memory`, `rag/user_docs` (contrat `owner` du lot Q), `agent_eval/store`, `hooks` (`audit.log`), `store` (nouveau).
- **Prevents :** une donnée d'apprenant sur le disque éphémère d'un conteneur ; une donnée gardée sans durée ; deux formats d'un même objet.
- **Rule :**
  - **Deux ports.** `Store` (enregistrements) et `BlobStore` (fichiers).
    - En local, ce sont les fichiers de `data_dir()`, avec un sous-dossier par `owner` là où le lot Q l'a posé.
    - En serveur, `Store` est PostgreSQL : jetons, registre de dépense, mémoire de l'apprenant, cas d'évaluation, horodatage de dernière visite. `BlobStore` garde les documents de l'apprenant **dans une table PostgreSQL par défaut** : les bornes `[user_docs]` du lot Q gardent le volume faible, et une seule dépendance suit d'un hébergeur à l'autre. Un adaptateur S3, limité à `PutObject`, `GetObject`, `DeleteObject` et `ListObjectsV2`, ne s'ajoute que si le volume l'exige.
  - **Ce qui ne persiste pas.** Conversation, journal et état des ateliers restent en mémoire de la séance. Ils sont perdus à l'éviction ou au redémarrage, et la page le dit.
  - **Durées.**
    - Purge des `owner_id` sans visite depuis `retention_days` (30), au lancement puis chaque jour, par une tâche du processus.
    - L'intention `erase_me` efface tout ce qui appartient à l'appelant et rend un rapport.
    - Un jeton révoqué ou expiré est effacé après la même durée.
  - **Données communes.** Le corpus de démonstration, ses index et les vecteurs de `rag_lab/` restent des données communes en lecture seule, construites dans l'image ou au premier lancement par l'opérateur.

### AD-35 — Capacités fermées par défaut en mode serveur

- **Binds :** `ServerPolicy`, `session` (classes d'intentions, AD-3), `web/static/reasons.js` (D1).
- **Prevents :** un processus fils lancé par un apprenant ; un fichier écrit hors de son espace ; une raison de grisé calculée par le front.
- **Rule :**
  - **Le tableau de la politique, en mode serveur :**

| Capacité | Mode serveur |
|---|---|
| Modèles locaux (chargement, téléchargement, sonde, budget AD-8) | fermés : cloud seulement |
| Atelier MCP et brique MCP en stdio (serveur local, `mcp/local_server.py`) | fermés ; serveurs MCP publics en lecture seule ouverts |
| GitHub OAuth, bac à sable `mcp_sandbox/` | fermés |
| Outils réseau | ouverts, sous la liste d'hôtes AD-15 de l'opérateur |
| Diagnostic, changement de réglages globaux | `operator` |
| K13 « Enregistrer comme exemple », mode formateur, vue de la salle | `trainer` |
| Export OTLP | `operator`, sans contenu (`capture_content` forcé à faux) |

  - **Raisons.** Une capacité fermée reste visible et grisée. Sa raison est écrite par le serveur, par la règle D1 existante.
  - **Rouvrir une capacité.** Une story qui rouvre une capacité (par exemple le serveur MCP du glossaire avec un processus par apprenant) amende ce tableau et apporte son isolement.

### AD-36 — Exécution : un processus, une instance, des séances bornées

- **Binds :** `cli` (`uvicorn.run`, `cli.py:304`), déploiement, `SessionRegistry`, `web` (limitation de débit).
- **Prevents :** deux répliques qui se partagent des apprenants en mémoire ; une saturation sans message ; une plateforme qui coupe un flux sans reprise.
- **Rule :**
  - **Un seul processus.** Un worker uvicorn ; une instance déployée (`max_scale = 1`), mise à zéro permise. Le mode serveur écoute sur `0.0.0.0:$PORT`, derrière le TLS de la plateforme.
  - **Chaque séance garde son thread de travail unique** (AD-24, `app_session.py:903`). Les séances s'exécutent en parallèle entre elles, et en série en leur sein.
  - **Limitation de débit.** Elle est faite par `owner_id`, en mémoire, avec une bibliothèque maintenue (`limits`, version épinglée) : intentions par minute, tours par minute. Le dépassement renvoie 429 avec une raison.
  - **Reprise des flux.** `/api/stream` envoie un battement toutes les 15 s, comme aujourd'hui, et le client reprend par `Last-Event-ID`. Une coupure de la plateforme (240 s chez Azure) n'est donc pas une panne.
  - **Santé.** `GET /healthz` est sans authentification et sans donnée.
  - **Repli.** La même image tourne sur une VM, derrière un proxy TLS. Aucun code ne dépend de la plateforme.

### AD-37 — Navigateur et serveur : ce qui tourne où

- **Binds :** `web/static`, schéma d'architecture pédagogique, toute story de calcul côté navigateur.
- **Prevents :** une clé ou un prompt système secret dans le navigateur ; un appel de modèle qui contourne le harnais ; un composant téléchargé d'un tiers sans contrôle.
- **Rule :**
  - **Le navigateur ne fait pas de requête de modèle.** Il ne construit aucune requête au modèle (AD-5) et n'appelle aucun fournisseur directement. Il ne garde aucune clé, aucun jeton d'accès (le cookie est `HttpOnly`) ni aucun secret.
  - **Le calcul côté navigateur est facultatif.** Tokenizer, BM25, embeddings, lecture de documents ou petit LLM : le serveur reste l'autorité. Leur résultat est une donnée d'entrée validée par le serveur.
    - Les fichiers sont servis depuis l'origine de HarnessLab et épinglés par empreinte (SHA-256 dans le manifeste).
    - Les en-têtes COOP et COEP ne sont posés que si un composant en a besoin.
  - **Le schéma d'architecture le montre.** Il étiquette chaque composant : *navigateur*, *serveur HarnessLab*, *fournisseur*.

### AD-38 — Journaux et données personnelles

- **Binds :** journalisation de `web` et de `session`, `hooks` (`audit.log`), `trace/otel.py`.
- **Prevents :** un prompt ou une clé dans un journal d'exploitation ; un journal gardé sans durée ; un apprenant identifiable par ses journaux.
- **Rule :**
  - **Format.** En mode serveur, les journaux d'exploitation sont des lignes JSON sur la sortie standard, collectées par la plateforme et gardées **6 mois**. Ils ne contiennent que l'`owner_id`, la route, le statut, la durée et des codes d'événement : jamais de texte de prompt, de réponse, de document ni de clé.
  - **Événements d'audit.** Connexion, échec de connexion, création et révocation de jeton, plafond atteint, effacement, capacité refusée.
  - **`audit.log` (hook H2).** Il devient un journal par séance, en mémoire, exportable par l'apprenant. Aucun fichier commun.
  - **Masquage.** Celui de `net/factory.py` reste la seule voie des traces sortantes.
  - **Pièces livrées avec le lot.** Une fiche de registre des traitements et une mention d'information (journalisation, durées, effacement), en français, en anglais et en allemand.

### AD-39 — Déploiement portable

- **Binds :** `Dockerfile`, `deploy/`, documentation d'exploitation.
- **Prevents :** un verrouillage chez un hébergeur ; une procédure de réplication non reproductible.
- **Rule :**
  - **L'image.** Une image OCI `linux/amd64` (inférieure à 1 Go conseillée), avec l'extra `server` (pilote PostgreSQL, Authlib, limits) et sans les extras des modèles locaux.
  - **Les modules OpenTofu.** `deploy/scaleway/` est la cible principale : Serverless Containers, Serverless SQL Database, Secret Manager ou variables secrètes. `deploy/azure/` est la cible client : Container Apps et PostgreSQL Flexible. Aucun stockage objet n'est requis tant que `BlobStore` reste en PostgreSQL.
  - **Les mêmes variables d'environnement partout.**
  - **Le runbook.** Il dit comment déployer chez un client en moins d'une heure, comment créer et révoquer les jetons, régler les plafonds chez les fournisseurs, sauvegarder et restaurer.

## Amendements des ADs existantes (IDs inchangés)

- **AD-3** : la règle « un seul écrivain » vaut **par séance**. Le `SessionRegistry` est le seul créateur de séances, et une séance ne touche jamais l'état d'une autre.
- **AD-8** : en mode serveur, aucun modèle génératif local ne se charge (AD-35), et le budget mémoire ne s'applique qu'aux composants non génératifs communs : embedding et reranker du corpus de démonstration, s'ils restent ouverts.
- **AD-15** : la liste d'hôtes est un réglage de l'opérateur, commun à toutes les séances. Un fournisseur ajouté ajoute son hôte (par exemple `api.scaleway.ai`).
- **AD-18** :
  - en mode serveur, `TrustedHostMiddleware` et la garde d'origine (`web/app.py:526-543`) lisent `HARNESS_LAB_PUBLIC_ORIGIN` ;
  - la garde d'identité (AD-30) précède toute route ;
  - le cookie de séance est `SameSite=Lax`, et la garde d'origine des `POST` suffit contre les requêtes intersites ;
  - le mode local ne change pas.
- **AD-20** : `data_dir()` reste la racine du mode local. En mode serveur, les écritures passent par `Store` et `BlobStore` (AD-34), et seul `config` résout l'un ou l'autre.

## Hors de cet amendement

| Sujet | Quand y revenir |
|---|---|
| Plusieurs instances (état sorti en Redis ou Postgres) | si I0 montre qu'une instance ne tient pas la charge visée, ou au-delà de quelques centaines d'apprenants simultanés |
| Modèle local partagé sur le serveur (llama-server, file d'attente) | si une formation l'exige ; voie chat N1 à N4 |
| Petit LLM et embeddings dans le navigateur | essais après le premier déploiement (décision 11) |
| Salle partagée (I-32) : un formateur voit les séances de sa salle | après les jetons et les rôles ; le schéma de données prévoit un `room_id` facultatif sur le jeton |
| SAML | seulement si un client l'exige |

## Questions ouvertes

1. Combien de séances et de flux SSE une instance de 2 vCPU et 4 Go tient-elle ? Comment se comporte Scaleway au-delà de la cible de 80 requêtes simultanées ? → essai I0, avant le registre de séances.
2. La base Serverless SQL Database accepte-t-elle le pilote et les types utilisés ? Combien dure son réveil ? → essai I0.
3. Quelle durée de conservation des journaux offre Scaleway Cockpit ? → à lire à la story de déploiement.
