# Essai L8 : images chez les modèles cloud déclarés

Écrit le 2026-12-21, sans clé : **aucun appel n'a été fait chez un fournisseur.** Tout ce qui suit vient de la
documentation publique, lue le 2026-12-21, et des entrées `[[cloud.models]]` de `harness-lab.toml`. Ce qui demande un
appel réel est rangé à la fin, « à rejouer par Anaël ». Rien n'a été mesuré.

Ce rapport sert à trancher la **décision 19** de `decisions-specs-2026-12-20.md` (question 5 du `SPEC.md` du lot
`spec-harness-lab-v2-agents`) : garder ou retirer L9 et L10. Le plafond de dépense est la **décision 20** du même
fichier (question 6 du `SPEC.md`). Ce rapport ne cite les décisions que par ce numérotage.

## Sources lues (2026-12-21)

| Fournisseur | Page | Ce qu'elle donne |
|---|---|---|
| Anthropic | platform.claude.com/docs/en/build-with-claude/vision | forme du bloc image, formats, limites, règle des tokens |
| Anthropic | platform.claude.com/docs/en/about-claude/pricing | prix de Haiku 5.5 et Sonnet 5 |
| OpenAI | developers.openai.com/api/docs/guides/images-vision | `input_image`, limites, règle des tokens par patchs |
| OpenAI | developers.openai.com/api/docs/models/gpt-6-luna | entrées « Text, Image », prix |
| Google | ai.google.dev/gemini-api/docs/image-understanding (renvoie vers aistudio.google.com/docs) | formats, 20 Mo, tuiles de 258 tokens, `media_resolution` |
| Google | ai.google.dev/gemini-api/docs/openai | forme `image_url` sur l'adresse compatible OpenAI |
| Google | ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite et …/docs/pricing | entrées, prix (image au prix du texte) |
| Google | gemma.ai/models/gemma-4 (site non officiel : **à vérifier** sur ai.google.dev/gemma/docs) | Gemma 4 lit le texte et l'image, tous modèles |
| Mistral | docs.mistral.ai/inference/conversations/vision | forme `image_url`, table des tokens |
| Mistral | docs.mistral.ai/models et …/models/mistral-small-4-0-26-03 | `mistral-small-latest` = Mistral Small 4, entrée multimodale, prix |
| Groq | console.groq.com/docs/vision et …/docs/model/openai/gpt-oss-120b | modèles de vision ; gpt-oss : entrée texte seulement |
| Scaleway | dépôt public `scaleway/docs-content`, branche `main`, `pages/generative-apis/model-capabilities/supported-models.mdx` et `query-vision-models.mdx` (commit non relevé : **à vérifier**, la branche a pu bouger depuis) | modalités, formats, résolution, taille des patchs (le site scaleway.com renvoie 403 aux robots) |

## Résultat par modèle déclaré

Image de référence pour les calculs : **800 × 600 px** (taille conseillée plus bas). Prix : prix d'entrée de
`harness-lab.toml`, recoupé avec la page du fournisseur quand elle le donne. Aucun fournisseur ne facture l'image à
part : elle compte comme des tokens d'entrée au prix du texte. Les quatre prix Scaleway sont publiés en euros ;
`harness-lab.toml` les convertit en dollars au taux `eur_per_usd = 0,86` de `[finops]` (dollars = euros / 0,86) : les
coûts Scaleway ci-dessous sont donc des euros convertis, pas des prix en dollars du fournisseur.

| Entrée (`id`) | Modèle | API du dépôt | Vision | Règle des tokens d'une image | Tokens pour 800 × 600 | Coût d'une image |
|---|---|---|---|---|---|---|
| `claude_haiku` | claude-haiku-5-5 | anthropic_messages | **oui** | ⌈l/28⌉ × ⌈h/28⌉, plafond 4 784 (bord long réduit à 2 576 px) | 29 × 22 = 638 | 0,000064 $ (0,10 $/M) |
| `claude_sonnet` | claude-sonnet-5 | anthropic_messages | **oui** | même règle | 638 | 0,0013 $ (2,00 $/M) |
| `openai_luna` | gpt-6-luna | openai_responses | **oui** | ⌈l/32⌉ × ⌈h/32⌉ patchs, plafond 2 500 en `detail: high`, × multiplicateur | 25 × 19 = 475 × 1,2 = 570 (multiplicateur **à vérifier**) | 0,000057 $ (0,10 $/M) |
| `gemini` | gemini-3.5-flash-lite | openai_chat (adresse compatible Google) | **oui** | 258 tokens par tuile ; unité = petit côté ÷ 1,5 ; Gemini 3 plafonne par `media_resolution` (valeurs non publiées sur la page lue : **à vérifier**) | 2 × 2 tuiles = 1 032 (**à vérifier**) | 0,00031 $ (0,30 $/M) |
| `gemma` | gemma-4-26b-a4b-it (Google AI Studio) | openai_chat | **inconnu** | le modèle lit les images (fiche Gemma 4) ; l'acceptation d'une image par cette offre gratuite n'est pas écrite | inconnu | 0 $ (offre gratuite) |
| `mistral` | mistral-small-latest | openai_chat | **oui** | Mistral Small 3.2 : (l × h) / 784, max 1 540 × 1 540 ; Small 4 absent de la table (**à vérifier**) | ≈ 612 si la règle de 3.2 vaut | 0,000092 $ (0,15 $/M) |
| `groq` | openai/gpt-oss-120b | openai_chat | **non** | entrée « Text » seulement | — | — |
| `scaleway_mistral_small` | mistral-small-3.2-24b-instruct-2506 | openai_chat | **oui** | patchs de 28 × 28, max 1 540 × 1 540 | 29 × 22 = 638 | 0,00011 $ (0,17 $/M) |
| `scaleway_gpt_oss` | gpt-oss-120b | openai_chat | **non** | modalité « Text » | — | — |
| `scaleway_gemma` | gemma-4-26b-a4b-it | openai_chat | **oui** | patchs de 64 × 64, max 896 × 896 | 13 × 10 = 130 (**à vérifier**, le calcul exact du modèle n'est pas publié) | 0,000038 $ (0,29 $/M) |
| `scaleway_qwen` | qwen3.6-35b-a3b | openai_chat | **oui** | patchs de 32 × 32, max 4 096 × 4 096 | 25 × 19 = 475 | 0,00014 $ (0,29 $/M) |

Le fournisseur `openrouter` est déclaré mais aucune entrée `[[cloud.models]]` ne le vise : rien à classer.

En clair : une image de démonstration coûte **moins d'un dixième de centime** sur chaque modèle qui la lit. Huit
entrées sur onze lisent une image, deux ne la lisent pas (les deux gpt-oss), une reste à vérifier (Gemma chez Google).

## Formes, formats et limites par API

| API du dépôt | Forme de la partie image | Formats | Taille maximale |
|---|---|---|---|
| `anthropic_messages` | `{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "…"}}` dans `content` du message `user` (aussi `url` ou `file_id`) | JPEG, PNG, GIF (1re image), WebP | 10 Mo en base64 par image, 8 000 × 8 000 px, 128 Mo par requête |
| `openai_responses` | `{"type": "input_image", "image_url": "data:image/png;base64,…", "detail": "auto"}` dans `input` (aussi URL ou `file_id`) | PNG, JPEG, WebP, GIF non animé | 512 Mo par requête, 30 000 patchs par image |
| `openai_chat` (Google, Mistral, Scaleway) | `{"type": "image_url", "image_url": {"url": "data:image/png;base64,…"}}` dans `content` | Google : PNG, JPEG, WebP, HEIC, HEIF ; Mistral et Scaleway : voir la table ci-dessus | Google : 20 Mo par requête en ligne ; Mistral : erreur au-delà de 10 000 × 10 000 px ; Scaleway : seule la résolution maximale du modèle (réduction automatique) |

Points d'attention :
- La page Mistral montre `"image_url": "<url>"` (chaîne seule) ; la forme objet d'OpenAI y est en principe acceptée
  aussi (**à vérifier** par l'appel Mistral plus bas).
- Une image en base64 voyage en entier à chaque tour, car le corps renvoie tout l'historique.
- Envoyer une URL fait télécharger l'image par le fournisseur : à éviter, l'image doit partir du poste (base64).

## Ce que L9 et L10 demanderaient

**L9 (effort L)** :
- Une partie « image » dans le message pivot, écrite par chacun des trois traducteurs sous sa forme native (tableau
  ci-dessus). Un message sans image garde son corps identique à l'octet.
- Un champ `vision` sur `CloudModel` : `true` pour les huit entrées « oui », `false` pour les deux gpt-oss, `false`
  pour `gemma` tant que l'essai n'est pas rejoué.
- Une règle d'estimation des tokens d'image par famille, et non le compte des caractères : le base64 d'une image de
  50 Ko ferait environ 17 000 « tokens » de texte au lieu de 600. Quatre familles suffisent : patchs de 28 px
  (Anthropic, Mistral, Scaleway Mistral), patchs de 32 px avec multiplicateur (OpenAI, Scaleway Qwen), patchs de 64 px
  (Scaleway Gemma), tuiles de 258 tokens (Gemini).
- La raison `no_vision` quand aucune cible de vision n'est utilisable, et la règle de routage « une image est jointe ».

**L10 (effort M)** : la liste fermée d'images de démonstration, l'aperçu et le texte de remplacement, l'option grisée
avec sa raison, le segment « image » dans Contexte LLM, la ligne de routage dans Orchestration, le scénario E2E avec un
faux modèle cloud.

### Deux images de démonstration proposées
Toutes deux dessinées pour le projet, donc sous la licence du dépôt (Apache 2.0, voir `LICENSE` et `NOTICE`) : aucune
licence tierce à suivre, rien de confidentiel.
1. `schema-harnais.png`, 800 × 600 px : le schéma des briques du harnais avec leurs noms. Question type : « Que montre
   ce schéma ? ». La leçon : le modèle lit le texte d'une image.
2. `ticket-fictif.png`, 800 × 600 px : un ticket de caisse inventé (montants et enseigne fictifs). Question type :
   « Quel est le total ? ». La leçon : extraire une donnée d'une image, et voir ce qu'elle coûte en tokens.

800 × 600 tient sous toutes les résolutions maximales relevées (la plus petite : 896 × 896 pour Gemma chez Scaleway),
donc aucun fournisseur ne la réduit, et l'estimation reste exacte à la règle près. Une photo libre (par exemple une
image de la NASA, domaine public aux États-Unis) reste possible, licence **à vérifier** fichier par fichier.

## Recommandation pour la décision 19

**Garder L9 et L10 (option a)**, avec trois limites qui réduisent le risque de L9 :
1. **Base64 seulement**, une image par message, PNG seulement, images de `content/demo_files/images/` seulement.
2. **`vision = true` seulement sur les entrées marquées « oui »** ci-dessus ; `gemma` reste à `false` tant que l'appel
   de vérification n'a pas été rejoué.
3. **Cible de vision par défaut : `claude_haiku`.** Sa page est la plus précise (règle exacte, limites chiffrées), elle
   donne le coût le plus bas parmi les règles vérifiées, et le point 8 du fichier de décisions (scénario « La
   facture ») retient déjà ce modèle.

Les deux options et ce qu'elles changent au run (25 stories au lot, vagues V0 à V9 du `SPEC.md`) :

| | (a) Garder L9 et L10 | (b) Retirer L9 et L10 |
|---|---|---|
| Stories restantes du lot | 25 (L8 comprise, faite) | 23 : L9 (effort L) et L10 (effort M) sortent ; L8 reste comme trace de l'essai |
| Longueur du run | inchangée | même nombre de vagues (V4 garde P2 et M1, V9 garde P9) : le run n'est pas plus court en vagues, mais il compte deux développements et deux revues de moins, dont la plus grosse story du lot |
| Fichiers partagés | L9 touche `app_session.py` et `harness-lab.toml` en V4 ; L10 touche `app.js` en V9 | moins de rebasages sur ces fichiers en V4 et en V9 |
| Ce que voit l'apprenant | une image de démonstration envoyée vers un modèle qui sait la lire, avec son coût en tokens | rien sur l'image ; le routage montre seulement le choix selon la tâche (L5, L6) |
| Ce qui casse | rien : sans image, les corps restent identiques à l'octet | rien : aucune autre story ne dépend de L9 ni de L10 |

Pourquoi garder : huit modèles déclarés sur onze lisent une image, chacun pour moins d'un dixième de centime ; les
trois API ont une forme simple et documentée ; la leçon (le harnais envoie l'image vers un modèle qui sait la lire, et
montre ce qu'elle coûte) se voit en une démonstration. Le risque principal est l'effort de L9 sur les corps figés ; la
règle « sans image, corps identique à l'octet » le contient.

Pourquoi on pourrait retirer : si le run doit consommer moins de temps de développement et de revue, retirer L9 et L10
économise deux stories, dont la plus grosse du lot, sans toucher au reste.

## À rejouer par Anaël

Aucun appel n'a été fait. Les vérifications passent par un script versionné, `tools/bench/v2l8_image_trial.py`, testé
sans réseau (`tests/test_v2l8_image_trial.py`). Sans `--spend`, il affiche le plan et ne lit aucune clé ; avec
`--spend`, il envoie six requêtes, une par vérification, chacune avec la seule image donnée (PNG de 2 Mo au plus) :

| Vérification | Modèle (`id`) | Ce qu'elle tranche | Coût estimé |
|---|---|---|---|
| `anthropic_count` | `claude_haiku` | règle des 638 tokens, par le comptage de tokens (gratuité **à vérifier**) | 0 $ |
| `anthropic_turn` | `claude_haiku` | un vrai tour avec image | ≈ 0,0002 $ |
| `gemma` | `gemma` (Google AI Studio) | le « inconnu » de Gemma | 0 $ (offre gratuite) |
| `gemini` | `gemini` | les tokens de Gemini (taille des tuiles) | ≈ 0,0008 $ |
| `mistral` | `mistral` | la forme objet `image_url` et la règle de Mistral Small 4 | ≈ 0,0002 $ |
| `openai` | `openai_luna` | le multiplicateur de gpt-6-luna | ≈ 0,0002 $ |

Ensemble, moins de 0,01 $. Plafond de la décision 20 : 2 $ pour tout le run, cumulé d'une commande à l'autre. Le
script relit au démarrage le journal `_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl`, plus
les journaux d'autres bancs passés par `--also-count` (celui de P0, par exemple), et n'envoie pas une vérification dont
le pire cas (5 000 tokens d'entrée, 200 de sortie) dépasserait le plafond. Chaque appel ajoute une ligne au journal
(UTF-8 sans BOM, jamais d'écrasement) : date, vérification, modèle, image (nom, SHA-256, taille en pixels), tokens,
coût en dollars aux prix de `harness-lab.toml`, cumul et début de la réponse. Une erreur HTTP s'écrit à part (champ
`error`, coût 0) et les vérifications suivantes continuent. La clé n'est ni affichée ni écrite.

Avant de lancer : poser un PNG non confidentiel de 800 × 600 px dans `$env:TEMP\demo.png` (en attendant L10, une
capture du schéma des briques). Les clés se lisent dans les variables que nomme `harness-lab.toml` : `ANTHROPIC_API_KEY`,
`GEMINI_API_KEY` (Gemini et Gemma), `MISTRAL_API_KEY`, `OPENAI_API_KEY`. `GROQ_API_KEY` et `SCW_SECRET_KEY`, aussi
nommées par le fichier, ne servent pas ici : les deux gpt-oss ne lisent pas d'image, et la page Scaleway est assez
précise pour ne pas demander d'appel. `OPENROUTER_API_KEY` n'est jamais lue. Une clé absente fait sauter sa
vérification. Pour poser une clé dans la session sans qu'elle entre dans l'historique de PowerShell (la saisie de
`Read-Host` n'y est pas enregistrée, contrairement à `$env:NOM = "…"`), une ligne par clé, la valeur tapée masquée :

```powershell
$env:ANTHROPIC_API_KEY = [Net.NetworkCredential]::new("", (Read-Host -AsSecureString "Clé Anthropic")).Password
```

Puis, depuis la racine du dépôt, le plan seul (aucun envoi), puis l'envoi (payant, quelques millièmes de dollar) :

```powershell
uv run python tools/bench/v2l8_image_trial.py --image "$env:TEMP\demo.png"
```
```powershell
uv run python tools/bench/v2l8_image_trial.py --image "$env:TEMP\demo.png" --spend --also-count v2p0_cloud_journal.jsonl
```

Une seule vérification : ajouter `--check gemma` (répétable). L'en-tête `anthropic-version: 2023-06-01` est la valeur
stable documentée. Après l'envoi, reporter dans ce rapport les tokens relevés et passer `gemma` à « oui » ou « non ».

## Écarts relevés hors du périmètre (rien de changé)
- `mistral-small-latest` désigne maintenant Mistral Small 4 (`mistral-small-2603`, fenêtre de 256 K selon sa page) ;
  `harness-lab.toml` déclare 131 072 tokens. Prix inchangés (0,15 $ / 0,60 $). Report.
- La page Groq de gpt-oss-120b affiche 0,33 $ / 0,71 $ par million, le dépôt 0,15 $ / 0,60 $
  (relus le 2026-09-29) : **à vérifier**, report.
- `gpt-6-luna` n'a pas de multiplicateur dans la table d'OpenAI (`gpt-6-astra` et `gpt-5.6-luna` : 1,2).

## Revue

### Passe 1 (2026-12-21, SHA revu 3e8c6126, CI absente)
Branche rebasée sur `origin/main` (26cc6897) ; branche non poussée, aucun run de CI pour ce SHA. Aucun appel cloud,
aucune clé lue pendant la revue.
- Important, medium, second avis : les commandes à rejouer n'avaient ni option de dépense ni plafond cumulatif relu au
  démarrage (règles « Bancs et essais » et « Clés »). Corrigé : script `tools/bench/v2l8_image_trial.py`, envoi
  seulement avec `--spend`, plafond de la décision 20 relu dans le journal et dans `--also-count`.
- Important, medium, second avis : le journal ne portait pas le coût en dollars (critère 2 de L8). Corrigé : coût aux
  prix de `harness-lab.toml`, cumul et image (nom, SHA-256, taille) sur chaque ligne.
- Important, medium, second avis : une erreur HTTP de `Invoke-RestMethod` laissait écrire une ligne vide comptée comme
  normale. Corrigé : erreur journalisée à part (champ `error`, coût 0), vérifications suivantes maintenues ; testé.
- Important, medium, second avis : la clé se tapait en clair (`$env:NOM = "…"`), donc dans l'historique de
  PowerShell. Corrigé : saisie masquée par `Read-Host -AsSecureString`, clé jamais affichée ni journalisée (testé).
- Nit, low, second avis : `GROQ_API_KEY` et `SCW_SECRET_KEY` absentes de la liste. Corrigé : nommées, avec la raison
  pour laquelle elles ne servent pas.
- Nit, low, second avis : BOM de `Add-Content -Encoding utf8` sous PowerShell 5.1. Corrigé par le script (UTF-8 sans
  BOM, testé ; un BOM dans un journal existant est toléré à la lecture).
- Nit, low, second avis : conversion des prix Scaleway d'euros en dollars à 0,86 non dite. Corrigé.
- Nit, low, second avis : source Gemma non officielle et source Scaleway sans commit. Corrigé : marquées « à
  vérifier » (pas de lecture réseau pendant la revue).
- Nit, low, second avis : « décision 5/6 » et « 19/20 » mélangés. Corrigé : numérotage du fichier de décisions, renvoi
  aux questions du `SPEC.md`.
- Nit, low, second avis : effet sur la longueur du run non chiffré. Corrigé : tableau des deux options (25 ou 23
  stories, mêmes vagues, deux développements et deux revues de moins).
- Nit, low, revue : « La facture s'appuie déjà sur ce modèle » alors que c'est une décision retenue, pas un scénario
  livré. Corrigé.
