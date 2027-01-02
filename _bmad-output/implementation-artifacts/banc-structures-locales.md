# Banc : construire une structure avec le modèle local (Q10)

Statut : **non mesuré, à rejouer par Anaël sur le PC cible**. Les valeurs ci-dessous viennent du faux générateur du script : elles ne mesurent rien et ne servent à aucune décision.

## À rejouer par Anaël

Chaque commande tient sur une ligne, à lancer dans PowerShell à la racine du dépôt (aucun appel cloud ; le banc ne lit aucune clé).

- `Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue; $env:HARNESS_LAB_DATA_DIR = Join-Path $env:TEMP ("hl-q10-" + (Get-Date -Format yyyyMMddHHmmss)); uv run python tools/bench/local_rebuild_bench.py run --model-path ($env:LOCALAPPDATA + "\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf") --window 4096 --objective-s 120`
- `Remove-Item Env:OPENROUTER_API_KEY -ErrorAction SilentlyContinue; $env:HARNESS_LAB_DATA_DIR = Join-Path $env:TEMP ("hl-q10-" + (Get-Date -Format yyyyMMddHHmmss)); uv run python tools/bench/local_rebuild_bench.py fake`

## Contexte

- Date : 2026-12-21 08:05
- Modèle : faux générateur (aucun modèle)
- Fenêtre de contexte : 4096 tokens
- Objectif d'une construction en direct : 120 s au plus (à valider par Anaël)
- Tailles (caractères tirés d'Exemplia, au plus) : 2000, 5000, 10000
- Résultats bruts : `tools/bench/results/2026-12-21-q10-gabarit/banc-structures-locales-20261221T080534.json`
- Pic RSS : le plus haut atteint par le processus de la structure (chaque structure tourne dans son propre processus, qui charge le modèle puis construit les tailles dans l'ordre croissant) ; il ne redescend pas, donc la valeur d'une taille compte aussi le modèle et les tailles plus petites.

## Structure × taille

| Structure | Taille (car.) | Appels | s / appel | Construction (s) | Tokens entrée | Tokens sortie | Pic RSS du processus (Mo) | Illisibles | Coupées | Exécutions en erreur |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM Wiki | 1853 | 1.0 | 1.00 | 1.0 | 507 | 7 | — | 0 % | 0 % | 0 / 1 |
| LLM Wiki | 4964 | 1.0 | 1.00 | 1.0 | 1285 | 7 | — | 0 % | 0 % | 0 / 1 |
| LLM Wiki | 9867 | 1.0 | 1.00 | 1.0 | 1544 | 7 | — | 0 % | 0 % | 0 / 1 |
| Arbre PageIndex | 1853 | 7.0 | 1.00 | 7.0 | 1186 | 49 | — | 0 % | 0 % | 0 / 1 |
| Arbre PageIndex | 4964 | 18.0 | 1.00 | 18.0 | 3156 | 126 | — | 0 % | 0 % | 0 / 1 |
| Arbre PageIndex | 9867 | 33.0 | 1.00 | 33.0 | 5203 | 231 | — | 0 % | 0 % | 0 / 1 |
| Graphe (GraphRAG) | 1853 | 5.0 | 1.00 | 5.0 | 1328 | 79 | — | 0 % | 0 % | 0 / 1 |
| Graphe (GraphRAG) | 4964 | 10.0 | 1.00 | 10.0 | 2599 | 169 | — | 0 % | 0 % | 0 / 1 |
| Graphe (GraphRAG) | 9867 | 19.0 | 1.00 | 19.0 | 4713 | 331 | — | 0 % | 0 % | 0 / 1 |
| RAPTOR | 1853 | 1.0 | 1.00 | 1.0 | 397 | 7 | — | 0 % | 0 % | 0 / 1 |
| RAPTOR | 4964 | 4.0 | 1.00 | 4.0 | 1372 | 28 | — | 0 % | 0 % | 0 / 1 |
| RAPTOR | 9867 | 6.0 | 1.00 | 6.0 | 2521 | 42 | — | 0 % | 0 % | 0 / 1 |

Les moyennes et les parts d'illisibles ne comptent que les exécutions réussies : une exécution en erreur sort du dénominateur et figure dans la dernière colonne. Illisible = réponse que la structure ne sait pas lire (graphe : `graph.parse_extraction` renvoie rien, sur les appels d'extraction ; autres : réponse vide). Coupées = part des appels dont la réponse s'arrête à la réserve de sortie (la structure la lit quand même).

## Borne d'une construction en direct

**Conclusion : aucune borne, non mesuré, à rejouer par Anaël sur le PC cible.**

## Durée par appel et par cible (Q9, source `bench`)

| Cible | s / appel |
|---|---|
| wiki | — |
| pageindex | — |
| graph | — |
| raptor | — |

## Valeurs pour `harness-lab.toml` (à coller après l'accord d'Anaël)

Le script n'écrit pas `harness-lab.toml`.

```toml
# non mesuré, à rejouer par Anaël sur le PC cible : aucune valeur à coller
```
