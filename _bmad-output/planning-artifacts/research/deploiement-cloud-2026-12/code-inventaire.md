# Inventaire du code pour le mode serveur — contexte projet, pas une preuve de recherche

Date : 2026-12-20. Relevé sur `main` (f9398d3c), avant les lots A à H et les quatre specs du 2026-12-20 : l'application au moment du lot I aura en plus le contrat `owner` (Q1), la voie chat locale (N1 à N4) et les nouveaux états rangés dans `AppSession`. Chemins relatifs à `src/harness_lab/`.

## 1. Application web (`web/app.py`)
- **Une seule séance.** `create_app(..., app_session=None)` crée `app_session = app_session or AppSession(session.cfg)` (`web/app.py:484`, docstring « the single application session » `:482`), rangée dans `app.state.app_session` (`:496`) et lue par fermeture dans toutes les routes : aucune dépendance FastAPI, aucune identité.
- **Lancement.** `cli.py:304-310` : `uvicorn.run(app, host="127.0.0.1", ...)`, un worker.
- **Protection.** `TrustedHostMiddleware` limité à `127.0.0.1:{port}` et `localhost:{port}` (`:526-529`) ; garde `_same_origin_post` (`:531-543`) : `Origin` égale à `http://127.0.0.1|localhost:{port}` sinon 403, `application/json` sinon 415, exception pour les chemins exposés au client MCP (`architecture_server.is_exposed_path`). Pas de CORS, pas de jeton CSRF, **aucune authentification**.
- **Routes.** Environ 105 ; intentions sous `/api/intentions/*`.
- **SSE.** `/api/stream` et `diagnostic_stream` (`:1881-1936`) lisent le journal **global** `get_journal()`, rejouent depuis `Last-Event-ID`, keep-alive toutes les 15 s ; **toute connexion reçoit tous les événements**.

## 2. `AppSession` (`session/app_session.py`, ~15 500 lignes)
- État tenu (constructeur `:850-1130`) : langue et textes, modèle et moteur actifs, fenêtre, historique et tours, briques (`_wanted`, outils, hooks, skills), mémoire (`RLock`), sous-agents, RAG (embedding, reranker, compresseur), garde-fous, ateliers (LLM nu, RAG, MCP, caches CAG), MCP (connexions, politique, `_security_journal`, `_github = GithubAuth()`), clé de décision (`_decision_key = rag_decision.read_key`, `:1009`).
- `_owner_id` : absent aujourd'hui (posé par Q1 du lot Q).
- **Concurrence** : `ThreadPoolExecutor(max_workers=1)` (`:903`), `_lock` (`:904`), `_emit_lock` (`:908`) ; un état de séance unique (idle, turn, model_load…) refuse les intentions concurrentes en 409 (`web/app.py:511-516`). **Un seul utilisateur actif par processus.**

## 3. État global hors séance
- **Journal d'événements** `trace/journal.py:98-101` : `_journal = Journal()`, `get_journal()` ; porte conversation et appels de modèle, nourrit le SSE.
- **Dépense cloud** `models/cloud_base.py` : `_spend_lock` (`:493`), `_spend` (`:535`, « depuis le lancement ») et `_spend_conv` (`:538`, « cette conversation ») sont des **variables de module** ; `record_spend` (`:662`), `session_spend` (`:706`), `reset_conversation_spend` (`:720`), `session_cap_error` (`:743`), `run_call` (`:1189`). Compteur **par processus**, vérifié le 2026-12-20.
- **Garde réseau** `net/guard.py` : `_resolved` (`:47`), `_proxies` (`:56`), `_confiscated` (`:57`), installée par `sys.addaudithook` (`:162`, depuis `cli.py:26`) ; liste d'hôtes globale.
- Compteurs de processus : `rag/exposed.py:337`, `session/agent_eval_runner.py:35`. Contenus d'ateliers en cache module : `mcp/lab.py:217`, `rag/lab.py:879`, `rag/lab.py:1501`. `@cache` sur des chargeurs de contenu dépendant de la **langue, globale** (`settings.json`) : `cloud.py:86`, `context/render.py:85,127`, `context/segments.py:94`, `greenops.py:101`, `messages.py:64,83`, `session/llm_lab.py:487,699`, `ui_texts.py:68` ; vidés par `config.py:2038` au changement de langue.
- Verrous de fichiers `config._SETTINGS_LOCK` (`:1932`) et `_API_KEYS_LOCK` (`:2074`) : sûrs entre threads, pas entre processus.
- `session.language = lambda: app_session.language` (`web/app.py:486`) ; `SecurityJournal` en mémoire, 500 entrées (`mcp/security_log.py:17`).

## 4. Plafond de dépense
- `[finops] max_session_usd` : défaut 5 (`config.py:229`), propriété `Config.max_session_usd` (`:1346-1351`), contrôle `_finops_capped()` (`app_session.py:11748-11753`) contre `session_spend(...)` (`:11746`), donc contre le compteur du processus.
- `rag/decision.py` : `CappedApi` (`:542-574`) ; clé `OPENROUTER_API_KEY` (`:39`) lue par `read_key` (`:360-368`) dans `os.environ` puis `HKCU\Environment`, **jamais par `api_keys.json` ni `config.cloud_key`**.

## 5. Config, clés et fichiers de `data_dir()`
- `data_dir()` (`config.py:47-69`) : `HARNESS_LAB_DATA_DIR`, sinon `%LOCALAPPDATA%\HarnessLab` ou `~/.local/share/harness-lab`. Seule variable d'environnement propre lue ; clés par `key_env` (`config.py:2163`).
- `settings.json` (`:2061`) fusionné sur `harness-lab.toml` ; `save_setting` (`:1948`). `cloud_key(entry, cfg)` (`:2163`), seul lecteur des clés.
- Fichiers, tous **globaux** : `settings.json`, `api_keys.json`, `hf_token.json` (`:2287`), `models/`, `memory.json` (`:2319`), `agent_cases.json` (`:2324`), `audit.log` (`:2329`), `rag_lab/` (`:2314`), `github_token.json` (`mcp/github_auth.py:71`, jeton OAuth en clair, un pour tout le processus), `mcp_sandbox/` (`mcp/sandbox.py:45`, non isolé par utilisateur, avertissement `sandbox_not_isolated` `app_session.py:424`).

## 6. Outils
- Natifs (`tools/native.py`) : `calculator` (AST), `get_datetime`, `read_file` et `search_documents` bornés au dossier de démo ; pas d'exécution de code ni d'écriture.
- Réseau (`tools/network.py:106`) sous la garde AD-15 (`net/factory.py:49`, `net/guard.py:138`).
- MCP : serveur local en **processus fils stdio** (`mcp/connection.py:106`, `mcp/local_server.py:179`, `mcp/lab.py:650-652`) ; serveurs publics en Streamable HTTP ; GitHub par flux d'appareil.

## 7. Modèles locaux
- llama-cpp-python dans un processus fils, llama-server, Ollama ; un seul modèle actif (`_active`, `_engine`) ; `LoadRegistry` mesuré sur la RSS du processus (AD-8).

## 8. Journaux
- Journal en mémoire, enveloppes sans masquage propre ; masquage des clés dans `net/factory.py` (`_masked_body` `:71`, `_masked` `:145`, `_headers` `:160`). `audit.log` unique. Export OTLP à la demande, contenu seulement si `[otel] capture_content = true`.

## 9. Front (`web/static/`)
- `localStorage` : affichage du raisonnement, mode de contexte, prompt et échantillonnage du LLM nu, vue d'architecture MCP ; `sessionStorage` : carte d'accueil, journal des appels de l'onglet.
- **Aucun calcul côté navigateur** (ni tokenizer, ni BM25, ni WebAssembly, ni Worker) ; tokenisation du LLM nu côté serveur (`web/app.py:625-629`).
