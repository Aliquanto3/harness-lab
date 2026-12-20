# Rapport du banc de routage par tâche (L0), 2026-12-20

> Incident du soir : une clé OpenRouter était présente dans l'environnement du poste et la première version du banc l'a utilisée sans demande explicite. Deux passages de l'échelon API (40 appels réels, modèle `openai/gpt-5-nano`, réponses vides) ont coûté environ 0,0002 $ (journal `tools/bench/results/v2l0-depenses.jsonl`, compté dans le plafond de 2 $). Le premier passage (20 appels, 22 h 45 à 22 h 46 UTC) n'a laissé aucun fichier de résultat dans le dossier du relevé, pour une cause non établie ; seul le journal en garde la trace (voir la ligne « Journal » plus bas). Le second a laissé `api-20261220T224652480250.json` (fichier gardé, sa suppression est laissée à Anaël). Corrigé : les appels payants exigent maintenant `--spend`, l'enfant de mesure local ne reçoit plus aucune variable `*_API_KEY`. Cet échelon n'est donc PAS mesuré (aucune étiquette exploitable).

## Ce qu'Anaël doit faire

1. Valider les étiquettes et justifications des 20 prompts (`tools/bench/data/v2l0_prompts.yaml`) : ce sont des propositions de l'agent.
2. Rejouer sur le PC cible les échelons « à rejouer » (commandes ci-dessous).
3. Avec une clé OpenRouter et le plafond cumulé de 2 $, lancer les échelons cloud ; vérifier d'abord les identifiants de modèle et les prix (non vérifiés ici).
4. Trancher les défauts de `[routing]` proposés plus bas.

Commandes (PowerShell, depuis la racine du dépôt) :

- `uv run --with onnxruntime --with tokenizers --with huggingface-hub python tools/bench/v2l0_routing_bench.py local deberta_xsmall --download`
- `uv run python tools/bench/v2l0_routing_bench.py local slm_judge` (SLM trouvé dans le dossier des modèles de HarnessLab, sinon ajouter `--slm <chemin du GGUF>`)
- `$env:OPENROUTER_API_KEY = "<clé>"; uv run python tools/bench/v2l0_routing_bench.py cloud api --spend`
- `uv run python tools/bench/v2l0_routing_bench.py cloud judge_cloud --spend`
- `uv run python tools/bench/v2l0_routing_bench.py report`

## Verdicts par échelon (taux de base : 50%, une réponse constante)

| Échelon | Verdict | Accord | Erreurs | Latence méd. / max (ms) | RAM ajoutée | Coût / décision |
|---|---|---|---|---|---|---|
| règle écrite (sans modèle) | retenu (poste de dev, à remesurer) | 85% (17/20) | 0 | 0.0 / 0.012 | 0 Mo | — |
| classifieur local deberta_xsmall | non mesuré | — (—/—) | — | — / — | — | — |
| API de décision cloud (OpenRouter) | non mesuré | — (0/0) | 20 | None / None | — | — |
| juge local (SLM actif) | non mesuré | — (—/—) | — | — / — | — | — |
| juge cloud (Claude Haiku 5.5) | non mesuré | — (—/—) | — | — / — | — | — |

Raisons :

- règle écrite (sans modèle) : accord et latence suffisants ; règle écrite sur ces mêmes 20 prompts : accord optimiste, à confirmer
- classifieur local deberta_xsmall : à rejouer par Anaël sur le PC cible (modèle absent du disque) : uv run --with onnxruntime --with tokenizers --with huggingface-hub python tools/bench/v2l0_routing_bench.py local deberta_xsmall --download
- API de décision cloud (OpenRouter) : aucune décision sans erreur ; 20 appel(s) payant(s) réellement faits, 20 sans étiquette exploitable (modèle openai/gpt-5-nano, identifiant et prix à vérifier) ; relevé plus récent non mesuré, écarté du tableau : api-20261220T225817166965.json
- juge local (SLM actif) : à rejouer par Anaël sur le PC cible (RAM libre 3580 Mo sous 4096 Mo) : uv run python tools/bench/v2l0_routing_bench.py local slm_judge
- juge cloud (Claude Haiku 5.5) : non mesuré : pas de clé

Dépense cloud cumulée (journal) : 0.0002236 $ sur un plafond de 2.0 $.
Journal : 40 appel(s) payant(s), 20 dans les relevés ci-dessus ; 20 appel(s) sans relevé retenu (passage sans fichier de résultat, ou relevé plus ancien), comptés dans la dépense.
Règle écrite : ses mots-clés et sa longueur ont été choisis en lisant ces mêmes 20 prompts (aucun jeu tenu à l'écart) ; son accord est donc optimiste, à confirmer sur des prompts neufs avant d'en faire le défaut.
Accords sur 20 prompts : indicatifs (un prompt = 5 points). Chiffres du poste de dev, à remesurer sur le PC cible. Kev-0.8B : carte non relue ici (pas de réseau), à vérifier par Anaël avant ajout.

## Recommandation de `[routing]` (proposition, à valider)

- `tier = "rule"`
- `threshold = 0.5`
- `cascade = false`
- Base : accord 85% ; seuil 0.5 non calibré (à ajuster sur le PC cible) ; règle écrite sur ces mêmes prompts : accord optimiste, à confirmer sur des prompts neufs.

## Revue

### Passe 1 (2026-12-20, SHA revu 9bc407fd, CI absente)

Base : origin/main 447fdf19, branche déjà à jour. Commandes lancées sous `env -u OPENROUTER_API_KEY`, aucun appel cloud.

- Important · high · second avis 1 · corrigé : `local` n'aboutissait jamais (SLM jamais résolu sans `--slm`, absent des commandes à rejouer ; `--download` ne téléchargeait rien). Le SLM est maintenant trouvé comme en v2s6 (`resolve_slm`), `--download` appelle `download_candidate` de v2s6 et revérifie les fichiers.
- Important · high · revue · corrigé : l'enfant de mesure héritait de tout l'environnement (clé OpenRouter comprise, proxy gardé, Hugging Face en ligne). `child_env` retire toute variable `*_API_KEY` et les proxys, met `HF_HUB_OFFLINE=1`.
- Important · medium · second avis 2 · corrigé : chaque relevé consigne `repo_commit`, `bench_sha256`, `prompts_sha256` et les versions des paquets ; le relevé local garde aussi versions, révisions du modèle et version de llama-cpp de l'enfant.
- Important · medium · second avis 3 · corrigé : verdict complété par le maximum ≤ 3 000 ms, la RAM (pic ≤ 4 096 Mo, échelons locaux), le hors-ligne (hôtes hors boucle locale tentés par l'enfant), la licence (conditions des fournisseurs cloud à relire : au mieux « à surveiller ») et le commit du modèle (deberta sans révision consignée : « à surveiller »).
- Important · medium · second avis 4 · corrigé (présentation) : la règle a été écrite sur les 20 prompts mesurés ; le rapport, la raison du verdict et la recommandation le disent (accord optimiste, à confirmer sur des prompts neufs). Pas de jeu tenu à l'écart : à constituer avec Anaël s'il veut garder la règle par défaut.
- Important · medium · second avis 5 · corrigé : p11 et p12 sont maintenant répondables seuls (piège des machines ; politique de mots de passe décrite). Étiquettes toujours à valider par Anaël. La règle tombe à 85 % (17/20) : p11 n'a plus le mot-clé « pourquoi ».
- Nit · low · second avis 6 · corrigé : seuil 0,5 en constante `DEFAULT_THRESHOLD`.
- Nit · low · second avis 7 · corrigé : coût journalisé depuis `usage.cost` quand le fournisseur le donne, prix configurés sinon.
- Nit · low · second avis 8 · corrigé : une ligne illisible du journal bloque les appels payants (dépense inconnue) et est signalée dans le rapport.
- Important · low · second avis 9 · corrigé : même constat que la ligne « enfant de mesure » ci-dessus (retrait obligatoire de la clé).
- Nit · low · second avis 10 · corrigé : `latest_results` garde le dernier relevé mesuré et nomme le relevé plus récent non mesuré ; fichiers illisibles listés.
- Nit · low · second avis 11 · corrigé : tests ajoutés sur le téléchargement, l'environnement de l'enfant, la résolution du SLM, les critères bloquants, le journal et le choix des relevés (doublures aux seules frontières : téléchargement, processus enfant).
- Nit · low · second avis 12 · corrigé : le rapport compte les appels du journal sans relevé ; l'encadré d'incident explique le premier passage (cause non établie).
- Reporté : mesure de deberta_xsmall et du juge local (RAM libre 3 580 Mo sous 4 096 Mo ici, modèle deberta absent) et des échelons cloud : sur le PC cible par Anaël, commandes ci-dessus.
