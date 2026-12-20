# Essai I15 : préréglage Scaleway Generative APIs

Écrit le 2026-12-20, sans clé : rien n'a été appelé chez Scaleway.

## Vérifié (sans clé)
- Les quatre entrées chargent (`CloudModel`), l'hôte `api.scaleway.ai` passe la garde réseau.
- Sans `SCW_SECRET_KEY`, les modèles sont grisés : « Désactivé : saisissez d'abord la clé API de Scaleway. »
- Prix : euros du 2026-12-20 convertis à 0,86 (voir commentaires de `harness-lab.toml`).

## Non vérifié, à essayer avec la clé
- Flux avec `usage` (`stream_usage = true` posé d'après l'API OpenAI, pas mesuré).
- Appel d'outils : déclaré `tools = true` pour Mistral Small 3.2 et gpt-oss-120b seulement ; `false` pour Gemma 4 et Qwen 3.6 par prudence.
- Raisonnement : gpt-oss en `always` (format `field`, rien d'envoyé en plus) ; Qwen sans déclaration. Champ réel du raisonnement à relever (le test l'affiche) ; si `think_in_text` vaut `true` pour Qwen, déclarer `format = "think_tags"`.
- 429 (limite de débit) : non provoqué par le test, à relever si l'essai en rencontre un.
- Fenêtre de contexte : 131 072 partout, valeur prudente à relever.
- Liste des modèles (`GET /models`, format `openai`).
- Identifiants exacts des modèles : repris de la consigne, la recherche ne donne que des noms courts.

## Commande
PowerShell, depuis la racine du dépôt `harness-lab` une fois I15 fusionnée (avant la fusion, depuis la racine du worktree de la branche `feat/i15-scaleway-generative-apis`) :
```
$env:SCW_SECRET_KEY = "<clé Scaleway>"; uv run pytest -m cloud -s -q tests/test_cloud_scaleway_live.py
```
- `-m cloud` exactement : c'est cette expression seule qui ouvre la garde réseau des tests à `api.scaleway.ai` (et à lui seul) ; toute autre expression la laisse fermée et l'essai échoue sur un refus réseau.
- La garde ne se désinstalle pas : ne pas joindre à cet essai un test qui réinstalle la garde dans le même processus (`install([])`), il refermerait l'hôte.
- La clé n'est jamais imprimée ; fermer la fenêtre PowerShell (ou `Remove-Item Env:SCW_SECRET_KEY`) après l'essai.
Chaque modèle imprime une ligne `SCALEWAY I15 {...}` (flux, usage, champs de raisonnement, outil appelé).

## Décision selon le résultat
Un modèle qui échoue à l'appel d'outils sort du préréglage (ou garde `tools = false`) ; ce rapport le consigne ici.

## Revue

### Passe 1 (2026-12-20, SHA revu 6208700a, CI absente : branche non poussée, tests ciblés locaux)
- Important · medium · second avis · corrigé · `tests/conftest.py` : `_KEY_ENVS` ne lisait que les `key_env` des modèles ; `SCW_SECRET_KEY` et `MISTRAL_API_KEY` (posées sur le fournisseur) restaient visibles des tests. La fixture lit aussi les fournisseurs et ne s'applique pas aux tests marqués `cloud` ; le `delenv` local de `test_cloud.py` est retiré.
- Important · medium · second avis · corrigé · `harness-lab.toml` : commentaire de `tools = true` ramené à « documenté par Scaleway, non vérifié par essai (I15, à lancer avec SCW_SECRET_KEY) ».
- Nit · low · second avis · corrigé (commentaire et rapport) · Qwen3 : le format `think_tags` n'est pas déclaré sans preuve (on/off inconnus) ; un champ `reasoning`/`reasoning_content` est lu sans déclaration ; l'essai imprime `think_in_text` pour trancher. gpt-oss en `field` : même lecture, sans risque.
- Nit · low · second avis · reporté (documenté ci-dessus, § Commande) · garde non désinstallable : un second `install([])` dans le processus refermerait `api.scaleway.ai`.
- Nit · low · revue · reporté · critère « 429 » de l'essai non couvert par le test live (non provoquable sans coût) ; à relever pendant l'essai.
- Nit · low · revue · rejeté · les critères 1 et 3 (tour réel, échec d'outil) exigent la clé : report à l'essai d'Anaël, déjà prévu ici.

### Passe 2 (2026-12-20, SHA revu 1e4eb07d, CI verte après correctif)
- Important · medium · CI (run 50606545328, quart 4, Ubuntu et Windows) · corrigé · `tests/test_security_page.py` fixait encore 6 fournisseurs (5 sans OpenRouter) ; Scaleway en fait 7 : comptes passés à 7 et 6, la boucle par fournisseur vérifie déjà l'hôte et `key_sent` de Scaleway.
- Vérifié sans constat · fixture `_no_cloud_key_variables` : `_KEY_ENVS` couvre les 7 variables (modèles et fournisseurs) ; `monkeypatch` est rendu à chaque test, donc un test `cloud` du même processus ne laisse rien à un test ordinaire ; les clés sont lues à l'appel (`os.environ.get`, sans cache ni chargement de `.env`) ; les tests qui font `setenv` d'une clé passent (fixture autouse exécutée avant). Tests ciblés identiques avec et sans fausses clés dans l'environnement (327 réussis, 5 ignorés).
