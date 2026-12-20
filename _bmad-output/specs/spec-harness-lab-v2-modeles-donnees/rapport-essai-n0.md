---
status: review
story: N0
date: 2026-12-20
verdict: provisoire (aucun serveur lancé, aucun modèle chargé)
---

# Rapport de l'essai N0 : format chat des serveurs locaux, LFM3 en direct, cache KV

## À lire d'abord

Ce soir, **rien n'a été mesuré sur un vrai serveur** : le PC est partagé (environ 6 Go de RAM libre), donc ni Ollama, ni llama-server, ni modèle. Livré : le banc `tools/bench/v2n0_served_chat_trial.py` et ses 21 tests (faux transport httpx). Tous les verdicts ci-dessous sont **provisoires** et marqués « à rejouer par Anaël ».

### Ce qu'Anaël doit lancer (PC cible, un seul serveur à la fois)

`uv run python tools/bench/v2n0_served_chat_trial.py plan` réécrit ces commandes. Résultats sous `tools/bench/results/AAAA-MM-JJ-v2n0/`.

1. **Format chat, par serveur** (llama-server b11938 ou plus récent avec `--jinja`, sur Qwen3.5-2B puis LFM3-1.7B-QAD-Q4_0 ; puis Ollama ; puis LM Studio s'il est installé) :
   `uv run python tools/bench/v2n0_served_chat_trial.py trial --base-url http://127.0.0.1:8080 --label qwen3.5-2b --pid <PID du serveur>`
   (Ollama : `--base-url http://127.0.0.1:11434` ; LM Studio : `--base-url http://127.0.0.1:1234`.)
2. **LFM3 en direct** (environnement jetable, rien dans `pyproject.toml`) :
   `uv run --with llama-cpp-python==0.3.38 --index https://abetlen.github.io/llama-cpp-python/whl/cpu python tools/bench/v2n0_served_chat_trial.py direct --model <GGUF LFM3-1.7B-QAD-Q4_0>`
3. **Cache KV**, pour le modèle par défaut et LFM3, à 4 096 puis 16 384 tokens : lancer `llama-server -m <GGUF> --jinja -c <ctx> --cache-type-k f16 --cache-type-v f16`, puis
   `uv run python tools/bench/v2n0_served_chat_trial.py kv-run --base-url <URL> --label <modele>-f16-<ctx> --pid <PID>` ;
   arrêter, relancer avec `--cache-type-k q8_0 --cache-type-v q8_0 -fa on` (label `...-q8_0-<ctx>`), même `kv-run` ;
   enfin `uv run python tools/bench/v2n0_served_chat_trial.py kv-compare <f16.json> <q8_0.json>`.
   En direct, le même essai : `direct --type-k q8_0 --type-v q8_0 --flash-attn --n-ctx <ctx>`.

### Ce qu'Anaël doit décider ensuite

| Décision | Elle dépend de | Règle de lecture |
|---|---|---|
| **N1** (format chat, deux voies) : go ou option B | commande 1 : `chat.tool_call` vrai et `/apply-template` « gabarit montré » sur llama-server | si l'appel d'outil n'est reconnu que par la voie chat, la voie chat se justifie |
| **N3** (bouton « voir le gabarit ») | `apply_template.status` | « gabarit non montré » : N3 se réduit à la phrase, sans bouton |
| **N5** (LFM3 en direct) et mise à jour de llama-cpp-python (décision 7, option A) | commande 2 : `status` « charge » ou « refuse », message exact | « charge » **et** le modèle par défaut garde ses mesures : mise à jour possible |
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
- **Tokens « comptés par HarnessLab »** : approchés par `/tokenize` du prompt brut ; le compteur interne du produit n'est pas appelé.
- **Lancement des serveurs** : le banc ne démarre aucun serveur ; l'opérateur le lance (commandes ci-dessus). C'est la contrainte de ce soir, et cela garde le banc rejouable sur LM Studio et Ollama.
- **Mémoire ajoutée par le KV** : le banc relève la RSS totale de chaque configuration ; la mémoire ajoutée se lit par différence entre f16 et q8_0 (`rss_saved_mb`), pas contre un serveur sans contexte.
- **`flash_attn`** : l'essai passe `-fa on` à llama-server et `flash_attn=True` au constructeur ; si 0.3.38 refuse q8_0 pour V sans lui, le message exact apparaît dans `direct`.
- `/props` et `models/probe.py:161` (écart attendu de l'estimation de KV) ne sont pas confrontés : à lire sur la RSS réelle une fois les mesures prises.
