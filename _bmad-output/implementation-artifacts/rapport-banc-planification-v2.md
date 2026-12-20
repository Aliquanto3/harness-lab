---
story: P0
status: review
---

# Rapport du banc de planification (P0)

## À lire en premier : ce soir, rien n'est mesuré

Aucun modèle n'a été chargé (PC partagé, RAM libre d'environ 5 Go) et aucune clé n'a été lue : le banc est livré, testé sans réseau, mais **le relevé reste à faire par Anaël**. Les verdicts ci-dessous sont donc « non mesuré ».

| Modèle | Exécutions | Planifié avant d'agir | Briefs distincts | Latence | Coût | Verdict |
|---|---|---|---|---|---|---|
| Qwen3.5-2B (local) | 0 | — | — | — | — | à rejouer par Anaël sur le PC cible |
| LFM3 (local, si utilisable) | 0 | — | — | — | — | à rejouer par Anaël sur le PC cible |
| Claude Haiku 5.5 (cloud) | 0 | — | — | — | 0 $ | non mesuré : pas de clé |

**Ce qu'Anaël doit décider après le relevé** : le verdict de chaque piste (planification, briefs) fixe le texte d'avertissement local de P1 et de P3. Si une piste est « cloud d'abord, local avec avertissement », l'avertissement s'écrit pour elle ; si elle est « utilisable en local », pas d'avertissement. Il doit aussi confirmer les seuils (ci-dessous) et le nom exact du modèle cloud et ses prix.

## Rejouer

Démarrer un serveur compatible OpenAI (Ollama ou llama-server) avec le modèle, puis, depuis la racine du dépôt :

```bash
uv run python tools/bench/v2p0_planning_bench.py run --out v2p0_runs.json \
    --local-url http://127.0.0.1:11434/v1 --local-model qwen3.5:2b
# LFM3 en plus : ajouter  --local-model <nom du modèle sur le serveur>
# Cloud (clé dans ANTHROPIC_API_KEY, plafond 2 $, journal v2p0_cloud_journal.jsonl) :
uv run python tools/bench/v2p0_planning_bench.py run --out v2p0_runs.json --cloud
uv run python tools/bench/v2p0_planning_bench.py report v2p0_runs.json
```

Le nom du modèle local (`qwen3.5:2b`) est à vérifier sur le serveur ; le modèle cloud par défaut est `claude-haiku-5-5` (option `--cloud-model`), et les prix par million de jetons (1 $ en entrée, 5 $ en sortie) sont des valeurs à contrôler dans `CLOUD_PRICE_PER_MTOK`. Le tableau affiché remplace celui du haut de ce rapport.

## Ce que le banc mesure

Cinq demandes en plusieurs étapes (`tools/bench/data/v2p0_prompts.yaml`), trois exécutions chacune, soit 15 par modèle. Le modèle dispose de `write_todos(items)`, `delegate(role, brief)` (rôles explorateur et relecteur) et de deux outils d'action factices ; ces outils n'existent que dans le banc.

- **Planifié avant d'agir** : le premier appel d'outil de l'exécution est `write_todos`.
- **Briefs distincts** : `delegate` appelé pour les deux rôles, chaque brief d'au moins 4 mots, et recouvrement des mots (Jaccard) inférieur à 0,7.
- Une exécution dure au plus 8 réponses du modèle ; une erreur est notée, le banc continue.

Seuils des verdicts : « utilisable en local » si planifié ≥ 80 % (piste planification) et briefs distincts ≥ 60 % (piste briefs) ; sinon « cloud d'abord, local avec avertissement ». Le verdict global exige les deux pistes.

## Dépense cloud

Plafond de 2 $ (décision 20), arrêt du palier cloud au dépassement, chaque appel ajouté au journal. Ce soir : 0 $, aucun appel.

## Écarts

- Les deux questions sont posées dans la même exécution (outils tous présents), pas dans deux séries séparées : 15 exécutions au total, comme demandé.
