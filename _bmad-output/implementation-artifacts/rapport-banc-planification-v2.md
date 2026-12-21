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

Démarrer un serveur compatible OpenAI (Ollama ou llama-server) avec le modèle, puis, depuis la racine du dépôt, dans PowerShell (une commande par ligne) :

```powershell
uv run python tools/bench/v2p0_planning_bench.py run --out v2p0_runs.json --local-url http://127.0.0.1:11434/v1 --local-model qwen3.5:2b
uv run python tools/bench/v2p0_planning_bench.py run --out v2p0_runs.json --local-url http://127.0.0.1:11434/v1 --local-model <nom de LFM3 sur le serveur>
$env:ANTHROPIC_API_KEY = "<clé>"
uv run python tools/bench/v2p0_planning_bench.py run --out v2p0_runs.json --cloud
uv run python tools/bench/v2p0_planning_bench.py report v2p0_runs.json
```

Chaque `run` fusionne dans `v2p0_runs.json` : un modèle mesuré remplace la ligne du même modèle, une ligne « non mesuré » ou sans exécution ne remplace jamais un relevé déjà fait. On peut donc jouer le local et le cloud dans des commandes séparées, dans n'importe quel ordre.

À vérifier avant le relevé : le nom du modèle local (`qwen3.5:2b`) sur le serveur ; l'identifiant cloud par défaut `claude-haiku-5-5` (option `--cloud-model`) ; les prix par million de jetons (0,10 $ en entrée, 0,50 $ en sortie, vérifiés le 2026-12-20 dans le catalogue `harness-lab.toml`, constante `CLOUD_PRICE_PER_MTOK`), dont dépend le plafond. Le tableau affiché remplace celui du haut de ce rapport.

## Ce que le banc mesure

Cinq demandes en plusieurs étapes (`tools/bench/data/v2p0_prompts.yaml`), trois exécutions chacune, soit 15 par modèle. Le modèle dispose de `write_todos(items)`, `delegate(role, brief)` (rôles explorateur et relecteur) et de deux outils d'action factices ; ces outils n'existent que dans le banc.

- **Planifié avant d'agir** : le premier appel d'outil de l'exécution est `write_todos`.
- **Briefs distincts** : `delegate` appelé pour les deux rôles, chaque brief d'au moins 4 mots, et recouvrement des mots (Jaccard, mots de 3 lettres et plus) strictement inférieur à 0,7. Le seuil de 0,7 est une convention à confirmer, pas une mesure : il écarte les copies quasi identiques, mais pas un même travail reformulé avec d'autres mots (faux positif possible). Les briefs sont gardés dans `v2p0_runs.json` (champ `calls`) : en lire quelques-uns avant de trancher la piste briefs.
- Une exécution dure au plus 8 réponses du modèle ; une erreur est notée et comptée à part, hors du dénominateur des taux (colonne « Exécutions » : « 12 (+3 en erreur) »), et le banc continue.

Seuils des verdicts : « utilisable en local » si planifié ≥ 80 % (piste planification) et briefs distincts ≥ 60 % (piste briefs) ; sinon « cloud d'abord, local avec avertissement ». Le verdict global exige les deux pistes.

## Dépense cloud

Plafond de 2 $ (décision 20), cumulé d'une commande à l'autre : le journal `v2p0_cloud_journal.jsonl` est relu au démarrage et chaque appel y est ajouté. Au plafond, le palier cloud s'arrête et garde les exécutions déjà payées (le verdict porte la mention « arrêté »). Le plafond dépend des prix, à vérifier ci-dessus. Ce soir : 0 $, aucun appel.

## Écarts

- Les deux questions sont posées dans la même exécution (outils tous présents), pas dans deux séries séparées : 15 exécutions au total, comme demandé.

## Revue

### Passe 1 (2026-12-20, SHA revu 9be4e261, CI absente)

Branche rebasée sur origin/main 447fdf19 (1 commit, aucun perdu), non poussée : pas de CI de branche sur ce SHA.

- Important · high · second avis 1 · corrigé : `run` écrasait `--out` avec les seuls paliers de l'appel (la commande cloud effaçait le relevé local). `merge_runs` fusionne par modèle ; une ligne sautée ou sans exécution ne remplace pas un relevé, le marqueur local part une fois un modèle local mesuré.
- Important · high · second avis 2 · corrigé : plafond non cumulatif. `AnthropicBackend` relit le journal au démarrage (`journal_spent`, lignes illisibles ignorées) ; le coût du palier est celui de l'appel.
- Important · medium · second avis 3 · corrigé : au plafond, `measure_model` garde les exécutions payées (l'exécution coupée est écartée) et note « arrêté » ; coût toujours inscrit ; chemin testé de bout en bout.
- Important · medium · second avis 4 · corrigé : les exécutions en erreur sortent du dénominateur, comptées à part (« 12 (+3 en erreur) ») ; tout en erreur donne « non mesuré ».
- Nit · medium · second avis 5 · corrigé en partie : un même travail reformulé passe pour distinct, limite d'une mesure lexicale ; le seuil de 0,7 est noté convention à confirmer, la lecture des briefs gardés est demandée, et un test fixe la borne exclusive. Pas de détecteur sémantique (hors périmètre d'un banc).
- Important · medium · second avis 6 · corrigé : commandes réécrites pour PowerShell, une ligne chacune, `$env:ANTHROPIC_API_KEY`.
- Nit · low · second avis 7 · rejeté pour le script et le rapport (ils citent déjà la décision 20) ; reste dans `stories.yaml` (critère 2 de P0) et `SPEC.md` (« décision 6 »), à corriger dans la spec.
- Nit · low · second avis 8 · corrigé : nom local, identifiant cloud et prix marqués « à vérifier » (le plafond en dépend).
- Nit · low · second avis 9 · corrigé : le test vérifie que `ANTHROPIC_API_KEY` n'est pas lue sans `--cloud`.
- Important · medium · revue · corrigé : sortie console en cp1252 (tube ou redirection PowerShell) plantait sur « ≥ » ; `main` passe la sortie en UTF-8.
- Nit · low · revue · laissé : l'en-tête du tableau cite 3 exécutions par demande même avec `--runs` différent.
- Complexité : 0 constat.
