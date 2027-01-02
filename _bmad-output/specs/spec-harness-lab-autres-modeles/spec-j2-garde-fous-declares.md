---
id: spec-j2-garde-fous-declares
status: review
story: J2 (lot autres modèles, cadrage § 3, AM-2, D5 A)
depends_on: J1 (registre, route GET /api/other_models)
---

# J2 : garde-fous déclarés et téléchargés comme les autres modèles

## Objectif

Les deux classifieurs ONNX des garde-fous (injection : Llama Prompt Guard 2 22M ; toxicité : DistilBERT
multilingue) quittent leurs constantes Python (`FILES`, `_REPO`) pour une section `[[guardrails.models]]` de
`harness-lab.toml`. Une cible `guardrail:<id>` de `download_model` les télécharge. Fin du téléchargement
silencieux de la toxicité : fichiers absents = verdict `not_installed`, jamais de réseau au premier tour.

## Ce qui ne bouge pas

- Valeurs des constantes reprises à l'identique (urls épinglées, tailles, sha256, révision `865ad1b4…` pour la
  toxicité, `main` pour gravitee-io/Prompt Guard), commentaires de relevé **2026-10-16** conservés dans le toml.
- Dossiers de destination : `models/guardrails/injection` et `models/guardrails/toxicity`. Seuils, fenêtres,
  `MALICIOUS_LABEL`, `TOXIC_LABEL` restent en Python (comportement, pas déclaration).
- `check_licence` (sonde HEAD du dépôt Meta gated, `injection.py`), `install_prompt_guard(token)` et
  `install_guardrails_extra()` (`app_session.py`) : code, messages et enchaînement inchangés ; seule la source
  de la liste de fichiers change.
- Sans fichier de config déclarant la section, aucun repli silencieux : section absente = erreur de config
  lisible (comme `rag_lab_embeddings`), pas de constantes cachées.
- spaCy (PII) n'est pas un téléchargement : hors périmètre.

## Contrats

1. `harness-lab.toml` : `[[guardrails.models]]` avec `id`, `guardrail` (`"injection"` | `"toxicity"`),
   `label_text`, `license`, `measured_rss_mb`, `files` (liste de `{url, path, size, sha256}`) et, pour
   injection seulement, `gated_probe` (url de la sonde HEAD, sert à `check_licence`). Ids de J1 conservés :
   `llama-prompt-guard-2-22m`, `distilbert-multilingual-toxicity`.
2. `config.guardrail_models` (propriété mise en cache, comme `rag_lab_embeddings`) : `(modèles valides,
   [Message d'erreur par entrée invalide])`. Validation : id unique et <= 32 caractères, `guardrail` dans les
   deux valeurs, au plus un modèle par type de garde-fou (le premier valide gagne, les autres rejetés avec
   message), `files` non vide, chemins relatifs sans `..`, `url` https **sur un hôte Hugging Face**
   (voir décision 1), `gated_probe` exigé pour injection, ignoré pour toxicity.
3. `download_model {target: "guardrail:<id>"}` : cible inconnue = `KeyError` (404 comme les autres) ; fichiers sous
   `models/guardrails/<type>`, sha256 vérifiés ; trace sous la brique `guardrails`.
4. Contrat 1 de J1 : les entrées `guardrail:<id>` lisent la config (`label_text`, `license`, `measured_rss_mb`,
   fichiers) au lieu des constantes `INJECTION_ID`/`TOXICITY_ID`/`INJECTION_LICENSE` ; `download_target`
   passe de `null` à `guardrail:<id>` ; état `available` quand les fichiers sont présents (et, pour injection,
   jeton enregistré) ; `to_download` sinon ; `downloading` selon la cible en cours.
5. `ToxicityGuardrail.ensure_loaded` lève `NotInstalled` si des fichiers manquent (plus de `download_files`).

## Points de sécurité

- **Jeton** : `hf_token.json` reste la seule source ; jamais dans une réponse API, un log, une trace, un
  message d'erreur ni `other_models`. L'en-tête `Authorization` n'est posé que pour l'injection et masqué comme
  aujourd'hui. Test : jeton sentinelle, balayage des réponses et du journal.
- **Licence Meta** : tout poids de Prompt Guard passe par `check_licence` (401/403 = refus) avant le premier
  octet, y compris par la cible `guardrail:<id>`. Sans jeton enregistré : refus immédiat, raison « Jeton
  Hugging Face requis : installez-le depuis la brique Garde-fous », **zéro requête réseau**. Le jeton n'est
  jamais envoyé à la toxicité (modèle non gated).
- **Hôtes** : la validation de config refuse toute URL hors hôtes Hugging Face ; test avec une url `evil.example`
  (entrée rejetée, jamais téléchargée). Les redirections de `download_files` restent celles de `net`.
- Cible demandée hors `idle` : `SendRefused`, jeton non écrit ni lu.

## Critères (Given / When / Then)

1. Given toxicité absente et garde-fou en `block`, When un tour passe, Then verdict `not_installed`, 0 octet
   téléchargé (faux transport qui échoue si appelé), tour non bloqué.
2. Given `download_model {target:"guardrail:distilbert-multilingual-toxicity"}` en `idle`, When le téléchargement
   finit, Then fichiers sous `models/guardrails/toxicity`, sha256 vérifiés, `/api/other_models` : `available`.
3. Given la cible d'injection sans jeton, When on la demande, Then refus avec la raison écrite, aucune requête.
4. Given jeton enregistré mais licence Meta non acceptée (sonde 403), When on demande la cible, Then refus
   `licence_refused`, aucun poids demandé.
5. Given un `[[guardrails.models]]` d'hôte non Hugging Face ou de chemin `..`, When la config se charge, Then
   l'entrée est écartée avec son message et n'apparaît pas dans le registre.
6. Given le jeton sentinelle, When on parcourt réponses, trace et messages d'un téléchargement réussi et d'un
   refus, Then il n'apparaît nulle part.
7. Given le toml, When on compare à l'ancien état, Then urls, tailles, sha256 identiques aux constantes d'avant.

## Tests à écrire

`tests/test_guardrail_models_config.py` (validation, hôtes, unicité, valeurs identiques aux constantes d'avant,
écrites en dur) ; extensions de `test_other_models.py` (`download_target`, états) ; cible `guardrail:` et refus
sans jeton / licence 403 / hors idle dans `test_guardrails_install.py` ; `not_installed` sans réseau dans
`test_guardrails_turn.py` ; test de non-fuite du jeton. Faux transport `httpx.MockTransport`, aucun appel
réel, tests sous `env -u OPENROUTER_API_KEY`. Textes neufs sous `guardrails.models.*` / `other_models.*`
(fr, en, de) ; fragment `changes/J2.md`.

## Tests existants à rejouer (et réaligner si constantes retirées)

`tests/test_guardrails.py`, `test_guardrails_injection.py`, `test_guardrails_install.py`,
`test_guardrails_turn.py`, `test_other_models.py`, `test_bricks.py`, `test_security_page.py`, `test_hooks.py`,
`test_security_landmarks.py`, `test_web_app.py` (grep : `FILES`, `PROMPT_GUARD`, `install_prompt_guard`,
`guardrail`), `tools/e2e/run_e2e.py` (scénarios security_page, hooks), puis les garde-fous de textes et
`tests/test_net_guard.py`.

## Report possible

Choix d'un autre classifieur par l'apprenant (D5 : non, réservé).

## Décisions de relecture (2026-12-21)

1. **Une seule liste d'hôtes** : les URL de `[[guardrails.models]]` (fichiers et `gated_probe`) sont validées par
   `is_host_allowed` de `net/guard.py` sur `[net].allowed_hosts` (`harness-lab.toml:10-11`). Pas de seconde
   liste ; `*.huggingface.co` est retiré de la fiche. Les redirections restent contrôlées par `net`
   (`follow_redirects`, hook `_check_hop`/`_check_and_trace`, `Authorization` retiré hors de l'origine).
2. **Jamais d'exception au démarrage** : section absente = `([], [config.guardrail_models.absent])`, toml
   illisible = message distinct (`unreadable`) ; les deux cartes sont grisées avec la raison écrite.
3. **Une seule source de la sonde** : `check_licence(token, probe=...)` reçoit le `gated_probe` du toml ;
   la constante `_GATED_PROBE` disparaît. `FILES` disparaît de `injection.py` et de `toxicity.py`.
4. **Chemins** : chaque partie de `PureWindowsPath(path).parts` est contrôlée (ni `..`, ni absolu, ni
   lecteur, par `ModelFile`), les fichiers sont sous `guardrails/<type>/` de leur garde-fou, et le chemin
   résolu reste sous cette destination. Test avec `guardrails/../../x`.
5. **Jeton** : « jeton enregistré » = `config.hf_token()` (fichier ou variable `HF_TOKEN`).
6. **Section lue dans le toml seul** (comme `rag_lab`) : `settings.json` ne peut pas la remplacer.
7. **Ordre conservé** : le jeton est enregistré avant la vérification de licence (`install_prompt_guard`) ; un
   refus de licence ne le supprime pas (il est à l'utilisateur, jamais affiché).
8. **Au plus un modèle par type** : le premier valide gagne, le second est écarté avec message (test).
9. **Tests ajoutés** : pas d'`Authorization` pour la toxicité ; sonde comptée avant le premier GET ; second
   modèle du même type ; `..` ; `HF_TOKEN` ; cible hors `idle` sans lecture du jeton ; non-fuite du jeton
   balayant réponses, trace, `settings.json` et le message d'échec d'`install_prompt_guard`.

## Revue

### Passe 1 (2026-12-21, SHA revu 48d97a28, CI absente)

Branche rebasée sur `origin/main` (26cc6897 : J3, N6, J13, L8, L1) ; seul conflit, quatre captures E2E
binaires `01*-diagnostic-*.jpg`, résolues du côté de `main`. CI de branche non lancée : consigne de
l'orchestrateur, pas de push.

- **Important** · medium · second avis (1) · corrigé : jeton enregistré et fichiers de Prompt Guard absents, le
  `classify` d'un tour lançait `check_licence` puis ~81 Mo en silence (atteignable si les fichiers disparaissent
  après la pose du mode). `classify` charge sans télécharger (`_load(download=False)`) : verdict `not_installed`
  avec `guardrails.injection.not_installed` (fr, en, de) ; seuls « Installer » (`ensure_loaded`) et la cible
  `guardrail:<id>` téléchargent. Test `test_prompt_guard_with_a_token_but_no_file_is_not_installed_and_downloads_nothing`.
- **Nit** · low · second avis (2) · corrigé : un id déjà pris par un autre type (`same` en injection et
  toxicity) passait ; rejeté avec `config.guardrail_models.duplicate_id`, test.
- **Nit** · low · second avis (3) · reporté : `declared()` et `is_installed()` relisent `load_config()` (~11 ms)
  au lieu de `self.cfg`. Le manager construit ses classifieurs sans argument et lit `is_installed` sur la
  fabrique : passer la cfg demande de refondre les fabriques. Section lue du toml seul (décision 6), donc
  pas d'écart de valeur avec `self.cfg` ; coût seulement sur la carte injection non chargée.
- **Nit** · low · second avis (4) · corrigé : `INJECTION_ID`, `TOXICITY_ID`, `INJECTION_LICENSE` retirés ;
  sans déclaration valide, la carte grisée a pour clé `guardrail:injection` / `guardrail:toxicity` et pas de
  licence.
- **Nit** · low · second avis (5) · corrigé en partie : le test du tour sur la toxicité ne remplace plus
  `download.download_files` / `create_client` mais refuse le réseau (`socket`) ; le test hors `idle` ne remplace
  plus `config.hf_token` (prouvé par la raison du refus, sans jeton enregistré). Restent, justifiés :
  `om._find_spec` (présence des extras du poste, comme les tests de J1), `config.repo_root` (dossier du toml
  dans `tmp_path`), `injection.create_client` (seul point d'injection du `MockTransport` sur le chemin
  `install_prompt_guard`), modules `onnxruntime`/`tokenizers` factices (paquets tiers).
- **Nit** · low · second avis (6) · corrigé : `_host_ok` exige https et refuse la boucle locale (que
  `is_host_allowed` laisse passer) pour les fichiers et `gated_probe` ; tests `127.0.0.1`, `localhost`, http.
- **Nit** · low · second avis (7) · corrigé : tests d'unicité, de premier tour avec jeton, de cible injection
  sans jeton avec fichiers présents.
- **Nit** · low · revue · noté : sans déclaration valide d'un type, la raison affichée est la première erreur
  de la section, qui peut concerner l'autre type (les messages ne portent pas le type).
- **Nit** · low · revue · noté : le commit de code embarque des captures E2E régénérées (`14-hooks-h1-bloque.jpg`,
  `e1-*.jpg` neuves), sans lien avec J2 ; laissées.

Tests : `test_guardrail_models`, `test_guardrails_turn`, `test_other_models`, `test_guardrails*`,
`test_net_guard`, `test_bricks`, `test_security_page`, `test_hooks`, `test_security_landmarks`,
`test_rag_attack*`, garde-fous de textes : verts. E2E security_page, hooks, security_module : 85 PASS, 0 échec ;
guardrails_on SKIP (extra `guardrails` absent du poste) : à rejouer par Anaël avec l'extra
(`uv sync --extra guardrails`, puis la commande E2E `--only guardrails_on`).
