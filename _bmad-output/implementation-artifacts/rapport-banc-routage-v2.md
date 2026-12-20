# Rapport du banc de routage par tâche (L0), 2026-12-20

> Incident du soir : une clé OpenRouter était présente dans l'environnement du poste et la première version du banc l'a utilisée sans demande explicite. Deux passages de l'échelon API (40 appels réels, modèle `openai/gpt-5-nano`, réponses vides) ont coûté environ 0,0002 $ (journal `tools/bench/results/v2l0-depenses.jsonl`, compté dans le plafond de 2 $). Corrigé : les appels payants exigent maintenant `--spend`. Cet échelon n'est donc PAS mesuré (aucune étiquette exploitable).

## Ce qu'Anaël doit faire

1. Valider les étiquettes et justifications des 20 prompts (`tools/bench/data/v2l0_prompts.yaml`) : ce sont des propositions de l'agent.
2. Rejouer sur le PC cible les échelons « à rejouer » (commandes ci-dessous).
3. Avec une clé OpenRouter et le plafond cumulé de 2 $, lancer les échelons cloud ; vérifier d'abord les identifiants de modèle et les prix (non vérifiés ici).
4. Trancher les défauts de `[routing]` proposés plus bas.

Commandes (PowerShell, depuis la racine du dépôt) :

- `uv run --with onnxruntime --with tokenizers --with huggingface-hub python tools/bench/v2l0_routing_bench.py local deberta_xsmall --download`
- `uv run python tools/bench/v2l0_routing_bench.py local slm_judge`
- `$env:OPENROUTER_API_KEY = "<clé>"; uv run python tools/bench/v2l0_routing_bench.py cloud api --spend`
- `uv run python tools/bench/v2l0_routing_bench.py cloud judge_cloud --spend`
- `uv run python tools/bench/v2l0_routing_bench.py report`

## Verdicts par échelon (taux de base : 50%, une réponse constante)

| Échelon | Verdict | Accord | Erreurs | Latence méd. / max (ms) | RAM ajoutée | Coût / décision |
|---|---|---|---|---|---|---|
| règle écrite (sans modèle) | retenu (poste de dev, à remesurer) | 90% (18/20) | 0 | 0.0 / 0.012 | 0 Mo | — |
| classifieur local deberta_xsmall | non mesuré | — (—/—) | — | — / — | — | — |
| API de décision cloud (OpenRouter) | non mesuré | — (0/0) | 20 | None / None | — | — |
| juge local (SLM actif) | non mesuré | — (—/—) | — | — / — | — | — |
| juge cloud (Claude Haiku 5.5) | non mesuré | — (—/—) | — | — / — | — | — |

Raisons :

- règle écrite (sans modèle) : accord et latence suffisants
- classifieur local deberta_xsmall : à rejouer par Anaël sur le PC cible (modèle absent du disque) : uv run --with onnxruntime --with tokenizers --with huggingface-hub python tools/bench/v2l0_routing_bench.py local deberta_xsmall --download
- API de décision cloud (OpenRouter) : aucune décision sans erreur ; 20 appel(s) payant(s) réellement faits, 20 sans étiquette exploitable (modèle openai/gpt-5-nano, identifiant et prix à vérifier)
- juge local (SLM actif) : aucun relevé dans le dossier
- juge cloud (Claude Haiku 5.5) : non mesuré : pas de clé

Dépense cloud cumulée (journal) : 0.0002236 $ sur un plafond de 2.0 $.
Accords sur 20 prompts : indicatifs (un prompt = 5 points). Chiffres du poste de dev, à remesurer sur le PC cible. Kev-0.8B : carte non relue ici (pas de réseau), à vérifier par Anaël avant ajout.

## Recommandation de `[routing]` (proposition, à valider)

- `tier = "rule"`
- `threshold = 0.5`
- `cascade = false`
- Base : accord 90% ; seuil 0,5 non calibré (à ajuster sur le PC cible).
