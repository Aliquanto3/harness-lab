---
status: review
story: N0
date: 2026-12-20
verdict: provisoire (aucun serveur lancé, aucun modèle chargé)
---

# Rapport de l'essai N0 : format chat des serveurs locaux, LFM3 en direct, cache KV

## À lire d'abord

Ce soir, **rien n'a été mesuré sur un vrai serveur** : le PC est partagé (environ 6 Go de RAM libre), donc ni Ollama, ni llama-server, ni modèle. Livré : le banc `tools/bench/v2n0_served_chat_trial.py` et ses 29 tests (faux transport httpx). Tous les verdicts ci-dessous sont **provisoires** et marqués « à rejouer par Anaël ».

### Ce qu'Anaël doit lancer (PC cible, un seul serveur à la fois)

`uv run python tools/bench/v2n0_served_chat_trial.py plan` réécrit ces commandes. Résultats sous `tools/bench/results/AAAA-MM-JJ-v2n0/`. Chaque commande tient sur une ligne (à coller telle quelle dans PowerShell). Le PID se lit par `(Get-Process llama-server).Id` (Ollama : `(Get-Process ollama).Id`, le processus `ollama serve` ; ses enfants sont comptés).

1. **Format chat, par serveur** (llama-server b11938 ou plus récent avec `--jinja`, sur Qwen3.5-2B puis LFM3-1.7B-QAD-Q4_0 ; puis Ollama ; puis LM Studio s'il est installé) :
   `uv run python tools/bench/v2n0_served_chat_trial.py trial --base-url http://127.0.0.1:8080 --label qwen3.5-2b --pid <PID du serveur>`
   (Ollama : `--base-url http://127.0.0.1:11434 --model <nom Ollama, ex. qwen3.5:2b>` ; LM Studio : `--base-url http://127.0.0.1:1234 --model <id>` ; sans `--model`, le banc prend le premier modèle de `/v1/models`.)
   Le fichier relève aussi ce que le serveur dit de lui (`server` : `build_info` et clés de `/props` pour llama-server, version pour Ollama). Sans `--jinja`, llama-server refuse un tour avec outil : la raison du serveur est recopiée dans `errors` (ligne `chat:`).
2. **LFM3 en direct, puis le modèle par défaut** (environnement jetable, rien dans `pyproject.toml`) :
   `uv run --with llama-cpp-python==0.3.38 --index https://abetlen.github.io/llama-cpp-python/whl/cpu python tools/bench/v2n0_served_chat_trial.py direct --model <GGUF LFM3-1.7B-QAD-Q4_0> --label lfm3`
   `uv run --with llama-cpp-python==0.3.38 --index https://abetlen.github.io/llama-cpp-python/whl/cpu python tools/bench/v2n0_served_chat_trial.py direct --model <GGUF du modèle par défaut> --label defaut`
   `uv run python tools/bench/v2n0_served_chat_trial.py direct --model <GGUF du modèle par défaut> --label defaut` (version verrouillée du projet, 0.3.35)
   Chaque fichier `direct-<label>-<version>-…json` donne `llama_cpp_version` (vérifier qu'il dit bien 0.3.38), `status`, le message exact s'il refuse, la RSS, le débit, `tool_call` et les réponses aux cinq questions. « Le modèle par défaut garde ses mesures » se lit en comparant les deux fichiers `defaut` (débit, RSS, `tool_call`, réponses) ; « face à llama-server » se lit contre le `trial` de la commande 1 (débit de la voie chat, RSS après 1 requête).
   Index : `--index` sur la ligne de commande passe avant PyPI, et le projet interdit déjà de compiler llama-cpp-python (`no-build-package`) : si la roue 0.3.38 manquait sur l'index d'abetlen, uv s'arrête avec un message de résolution au lieu de compiler (pas de `--index-strategy unsafe-best-match`, qui irait chercher les sources sur PyPI). La roue Windows 0.3.38 était listée sur cet index le 2026-12-20 (SPEC.md) ; non revérifié ce soir, sans réseau.
3. **Cache KV**, pour le modèle par défaut et LFM3, à 4 096 puis 16 384 tokens : lancer `llama-server -m <GGUF> --jinja -c <ctx> --cache-type-k f16 --cache-type-v f16`, puis
   `uv run python tools/bench/v2n0_served_chat_trial.py kv-run --base-url <URL> --label <modele>-f16-<ctx> --pid <PID>` ;
   arrêter, relancer avec `--cache-type-k q8_0 --cache-type-v q8_0 -fa on` (label `...-q8_0-<ctx>`), même `kv-run` ;
   enfin `uv run python tools/bench/v2n0_served_chat_trial.py kv-compare <f16.json> <q8_0.json>`.
   En direct, le même essai : `direct --model <GGUF> --label <modele> --n-ctx <ctx>` (f16), puis la même avec `--type-k q8_0 --type-v q8_0 --flash-attn`, et `kv-compare` sur les deux fichiers `direct-…json` (même forme que `kv-run`).

### Ce qu'Anaël doit décider ensuite

| Décision | Elle dépend de | Règle de lecture |
|---|---|---|
| **N1** (format chat, deux voies) : go ou option B | commande 1 : `chat.tool_call` (appel rendu structuré par le serveur, pas une simple mention du nom) et `raw.tool_call` (bloc `<tool_call>` écrit dans le texte), `/apply-template` « gabarit montré » sur llama-server | si l'appel d'outil n'est reconnu que par la voie chat, la voie chat se justifie |
| **N3** (bouton « voir le gabarit ») | `apply_template.status` | « gabarit non montré » : N3 se réduit à la phrase, sans bouton |
| **N5** (LFM3 en direct) et mise à jour de llama-cpp-python (décision 7, option A) | commande 2 : `status` « charge » ou « refuse » pour `lfm3`, message exact ; fichiers `defaut` sous 0.3.38 et 0.3.35 | « charge » **et** le modèle par défaut garde ses mesures (débit et RSS proches, même `tool_call`, réponses identiques ou proches) : mise à jour possible |
| **N8** (cache KV q8_0 par défaut) | commande 3 : `q8_0_default` par cas | un « non » ou un « indéterminé » sur un cas : N8 pose le réglage éteint |

## Critères d'acceptation

| Critère | Statut | Preuve |
|---|---|---|
| Tour `get_weather` en texte brut puis en format chat : appel reconnu, raisonnement séparé, tokens serveur et HarnessLab, débit | Banc prêt, mesure **à rejouer par Anaël** | `run_trial`, tests `test_run_trial_full_shape_and_rss_steps`, `test_chat_turn_reports_tool_call_reasoning_and_tokens`, `test_raw_turn_recognises_tool_call_in_text` |
| LFM3 en direct avec llama-cpp-python 0.3.38 : « charge » ou « refuse » avec le message exact, RSS et débit | Banc prêt, chargement **à rejouer par Anaël** (charge un modèle) | `run_direct`, tests `test_run_direct_refusal_keeps_exact_message`, `test_run_direct_load_reports_speed_tool_call_and_kv_types` |
| Serveur sans `/apply-template` : « gabarit non montré » sans erreur du banc | **Vérifié** (faux transport : 404, panne de connexion, réponse sans champ) | `test_apply_template_missing_is_classified_not_an_error`, `..._connection_failure_...`, `..._reply_without_prompt` |
| Cache KV f16 contre q8_0, deux modèles, 4 096 et 16 384 : mémoire, débit, cinq réponses, conclusion pour N8 | Banc et règle de verdict prêts, mesure **à rejouer par Anaël** | `run_kv`, `kv_verdict`, tests `test_kv_verdict_*` |
| Mode `--dry-run` sur faux transport | **Vérifié** | `test_cli_dry_run_writes_results_and_plan_prints` |

RSS après 1, 20 et 40 requêtes (entrée « la RSS de llama-server croît ») : lue par `trial` (clé `rss_mb_after_requests`), à rejouer par Anaël.

## Verdicts par question (tous provisoires)

| Question | Verdict ce soir |
|---|---|
| llama-server expose `/apply-template` et `/tokenize` | non mesuré ; la classification « gabarit non montré » est vérifiée |
| Appel d'outil et raisonnement séparé, voie chat contre voie brute | non mesuré |
| Ollama et LM Studio | non mesuré |
| llama-cpp-python 0.3.38 lit `lfm3` | non mesuré (les essais du 2026-10-28 avaient échoué avec 0.3.36) |
| Le modèle par défaut garde ses mesures sous 0.3.38 | non mesuré |
| RSS de llama-server après 1, 20, 40 requêtes | non mesuré |
| **q8_0 par défaut : oui ou non** | **indéterminé** ; règle fixée : oui seulement si les cinq réponses sont identiques ou proches (rapport de similarité d'au moins 0,8), si le débit reste au-dessus de 80 % de celui de f16, et si la RSS baisse |

## Écarts à la spec

- **Rendu de HarnessLab** : « égal ou non au rendu de HarnessLab » est comparé à un ChatML simple (`chatml()`), pas au rendu du produit, car le banc n'importe rien de `src/` (consigne : aucun code de `src/` touché). Si le gabarit du serveur diffère du ChatML, Anaël doit comparer à la main avec le prompt réel de la voie brute.
- **Voie brute** : le même tour, outil annoncé. Le prompt est le rendu du serveur avec l'outil (`/apply-template` avec `tools`, le même gabarit GGUF que HarnessLab rend lui-même), sinon un ChatML avec un bloc d'outil Hermes (`prompt_source` le dit). La voie brute passe par `/completion`, qui n'existe que sur llama-server : sur Ollama et LM Studio, elle n'est **pas couverte** (une ligne `raw` dans `errors`), seule la voie chat y est mesurée.
- **Tokens « comptés par HarnessLab »** : approchés par `/tokenize` du prompt brut ; le compteur interne du produit n'est pas appelé.
- **Lancement des serveurs** : le banc ne démarre aucun serveur ; l'opérateur le lance (commandes ci-dessus). C'est la contrainte de ce soir, et cela garde le banc rejouable sur LM Studio et Ollama.
- **Mémoire ajoutée par le KV** : le banc relève la RSS totale de chaque configuration ; la mémoire ajoutée se lit par différence entre f16 et q8_0 (`rss_saved_mb`), pas contre un serveur sans contexte.
- **`flash_attn`** : l'essai passe `-fa on` à llama-server et `flash_attn=True` au constructeur ; si 0.3.38 refuse q8_0 pour V sans lui, le message exact apparaît dans `direct`.
- `/props` et `models/probe.py:161` (écart attendu de l'estimation de KV) ne sont pas confrontés : à lire sur la RSS réelle une fois les mesures prises.

## Revue

### Passe 1 (2026-12-20, SHA revu 19fa65c9, CI absente)

- Important, medium, second avis 1 : `tool_call` vrai sur une simple mention de `get_weather` ; la voie brute envoyait de plus un prompt sans l'outil (tour non comparable). Corrigé : la voie chat ne compte que l'appel structuré (`tool_call_in_text` à part), la voie brute exige un bloc `<tool_call>` et annonce l'outil (`/apply-template` avec `tools`, sinon ChatML + Hermes).
- Important, medium, second avis 2 : seul `ImportError` capturé à l'import de `llama_cpp`, et un tour en échec après chargement plantait. Corrigé (`refuse` avec le message ; `turn_error` après chargement).
- Important, medium, second avis 3 : aucune commande pour « le modèle par défaut garde ses mesures », et `direct` réécrivait le même fichier pour deux modèles. Corrigé : `--label`, nom de fichier avec la version, réponses aux cinq questions (`kv-compare` lit les fichiers `direct`), commandes 0.3.38 et 0.3.35 dans le plan et le rapport.
- Rejeté, second avis 4 : `--index` en ligne de commande passe avant PyPI et `no-build-package` fait échouer proprement ; `unsafe-best-match` irait chercher les sources sur PyPI. Rapport complété ; non revérifié sans réseau.
- Important, medium, second avis 5 : ni version du serveur ni trace de `--jinja`. Corrigé : `server` (`/props`, `/api/version`) et raison du serveur recopiée dans `errors`.
- Rejeté, low, second avis 6 : la trace existe (`spec-harness-lab-lfm3/SPEC.md:3`, essais du 2026-10-28 avec 0.3.36 ; v2 `SPEC.md:56`).
- Nit, low, second avis 7 : RSS étiquetée 20 et 40 après une erreur. Corrigé (arrêt à la première erreur, `rss_requests_sent`).
- Nit, low, second avis 8 : `rss_budget_mb` jamais appliqué. Corrigé (retiré).
- Nit, low, second avis 9 : réponse non JSON et erreurs HTTP de `kv-run` non capturées. Corrigé (`errors`, verdict « indéterminé (réponses incomplètes) »).
- Nit, low, second avis 10 : `/completion` absent d'Ollama et de LM Studio. Corrigé dans le rapport (voie brute non couverte sur ces serveurs).
- Nit, low, second avis 11 : `trust_env` actif. Corrigé (`trust_env=False`).
- Important, medium, relecture : commandes du plan coupées par `\`, qui ne marche pas dans PowerShell ; Ollama testait le premier modèle listé. Corrigé (une ligne par commande, `--model`).
- Complexité : 0 constat (40 requêtes au plus, aucune structure qui grossit).
