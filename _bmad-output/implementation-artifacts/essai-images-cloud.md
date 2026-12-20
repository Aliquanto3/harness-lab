# Essai L8 : images chez les modèles cloud déclarés

Écrit le 2026-12-21, sans clé : **aucun appel n'a été fait chez un fournisseur.** Tout ce qui suit vient de la
documentation publique, lue le 2026-12-21, et des entrées `[[cloud.models]]` de `harness-lab.toml`. Ce qui demande un
appel réel est rangé à la fin, « à rejouer par Anaël ». Rien n'a été mesuré.

Ce rapport sert à trancher la question 5 du `SPEC.md` du lot (`spec-harness-lab-v2-agents`), qui est le point 19 de
`decisions-specs-2026-12-20.md` : garder ou retirer L9 et L10.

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
| Google | gemma.ai/models/gemma-4 | Gemma 4 lit le texte et l'image, tous modèles |
| Mistral | docs.mistral.ai/inference/conversations/vision | forme `image_url`, table des tokens |
| Mistral | docs.mistral.ai/models et …/models/mistral-small-4-0-26-03 | `mistral-small-latest` = Mistral Small 4, entrée multimodale, prix |
| Groq | console.groq.com/docs/vision et …/docs/model/openai/gpt-oss-120b | modèles de vision ; gpt-oss : entrée texte seulement |
| Scaleway | dépôt public `scaleway/docs-content`, branche `main`, `pages/generative-apis/model-capabilities/supported-models.mdx` et `query-vision-models.mdx` | modalités, formats, résolution, taille des patchs (le site scaleway.com renvoie 403 aux robots) |

## Résultat par modèle déclaré

Image de référence pour les calculs : **800 × 600 px** (taille conseillée plus bas). Prix : prix d'entrée de
`harness-lab.toml`, recoupé avec la page du fournisseur quand elle le donne. Aucun fournisseur ne facture l'image à
part : elle compte comme des tokens d'entrée au prix du texte.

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

## Recommandation pour la décision 5

**Garder L9 et L10 (option a)**, avec trois limites qui réduisent le risque de L9 :
1. **Base64 seulement**, une image par message, PNG seulement, images de `content/demo_files/images/` seulement.
2. **`vision = true` seulement sur les entrées marquées « oui »** ci-dessus ; `gemma` reste à `false` tant que l'appel
   de vérification n'a pas été rejoué.
3. **Cible de vision par défaut : `claude_haiku`.** Sa page est la plus précise (règle exacte, limites chiffrées), elle
   donne le coût le plus bas parmi les règles vérifiées, et le scénario « La facture » (point 8) s'appuie déjà sur ce
   modèle.

Pourquoi garder : huit modèles déclarés sur onze lisent une image, chacun pour moins d'un dixième de centime ; les
trois API ont une forme simple et documentée ; la leçon (le harnais envoie l'image vers un modèle qui sait la lire, et
montre ce qu'elle coûte) se voit en une démonstration. Le risque principal est l'effort de L9 sur les corps figés ; la
règle « sans image, corps identique à l'octet » le contient.

Pourquoi on pourrait retirer : si le run doit rester court, L9 est la plus grosse story du lot, et L8 à L10 se retirent
sans toucher au reste.

## À rejouer par Anaël

Plafond de la décision 6 du lot (point 20 du fichier de décisions) : 2 $ en tout. Les cinq commandes ci-dessous coûtent
ensemble moins de 0,01 $ (estimation). Chacune s'exécute depuis la racine du dépôt, dans PowerShell, avec une image de
démonstration seulement : en attendant L10, poser n'importe quel PNG non confidentiel de 800 × 600 px dans
`$env:TEMP\demo.png` (par exemple une capture du schéma des briques). Chaque commande ajoute sa ligne `usage` au
journal `_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl`, sans écraser les précédentes. Les
clés se saisissent par Anaël ; ce rapport ne les a pas lues.

1. Anthropic, comptage gratuit des tokens (gratuité **à vérifier**), vérifie la règle des 638 tokens :
```powershell
$b = @{model="claude-haiku-5-5";messages=@(@{role="user";content=@(@{type="image";source=@{type="base64";media_type="image/png";data=[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:TEMP\demo.png"))}},@{type="text";text="Que montre cette image ?"})})} | ConvertTo-Json -Depth 8; $r = Invoke-RestMethod -Method Post -Uri "https://api.anthropic.com/v1/messages/count_tokens" -Headers @{"x-api-key"=$env:ANTHROPIC_API_KEY;"anthropic-version"="2023-06-01"} -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($b)); (@{date=(Get-Date -Format s);fournisseur="anthropic";appel="count_tokens";usage=$r} | ConvertTo-Json -Compress) | Add-Content -Encoding utf8 "_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl"; $r
```
2. Anthropic, vrai tour (≈ 0,0001 $) :
```powershell
$b = @{model="claude-haiku-5-5";max_tokens=60;messages=@(@{role="user";content=@(@{type="image";source=@{type="base64";media_type="image/png";data=[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:TEMP\demo.png"))}},@{type="text";text="Que montre cette image ? Une phrase."})})} | ConvertTo-Json -Depth 8; $r = Invoke-RestMethod -Method Post -Uri "https://api.anthropic.com/v1/messages" -Headers @{"x-api-key"=$env:ANTHROPIC_API_KEY;"anthropic-version"="2023-06-01"} -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($b)); (@{date=(Get-Date -Format s);fournisseur="anthropic";modele="claude-haiku-5-5";usage=$r.usage} | ConvertTo-Json -Compress) | Add-Content -Encoding utf8 "_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl"; $r.content[0].text
```
3. Google, Gemma par l'adresse compatible OpenAI (0 $, offre gratuite), tranche le « inconnu » ; remplacer le modèle
   par `gemini-3.5-flash-lite` pour relever les tokens de Gemini (≈ 0,0005 $) :
```powershell
$b = @{model="gemma-4-26b-a4b-it";max_tokens=60;messages=@(@{role="user";content=@(@{type="text";text="Que montre cette image ? Une phrase."},@{type="image_url";image_url=@{url="data:image/png;base64,"+[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:TEMP\demo.png"))}})})} | ConvertTo-Json -Depth 8; $r = Invoke-RestMethod -Method Post -Uri "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions" -Headers @{Authorization="Bearer $env:GEMINI_API_KEY"} -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($b)); (@{date=(Get-Date -Format s);fournisseur="google";modele=$r.model;usage=$r.usage} | ConvertTo-Json -Compress) | Add-Content -Encoding utf8 "_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl"; $r.choices[0].message.content
```
4. Mistral, forme objet `image_url` sur `mistral-small-latest` (≈ 0,0001 $) :
```powershell
$b = @{model="mistral-small-latest";max_tokens=60;messages=@(@{role="user";content=@(@{type="text";text="Que montre cette image ? Une phrase."},@{type="image_url";image_url=@{url="data:image/png;base64,"+[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:TEMP\demo.png"))}})})} | ConvertTo-Json -Depth 8; $r = Invoke-RestMethod -Method Post -Uri "https://api.mistral.ai/v1/chat/completions" -Headers @{Authorization="Bearer $env:MISTRAL_API_KEY"} -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($b)); (@{date=(Get-Date -Format s);fournisseur="mistral";modele=$r.model;usage=$r.usage} | ConvertTo-Json -Compress) | Add-Content -Encoding utf8 "_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl"; $r.choices[0].message.content
```
5. OpenAI, `input_image` sur `gpt-6-luna`, relève le multiplicateur (≈ 0,0001 $) :
```powershell
$b = @{model="gpt-6-luna";max_output_tokens=60;store=$false;input=@(@{role="user";content=@(@{type="input_text";text="Que montre cette image ? Une phrase."},@{type="input_image";detail="high";image_url="data:image/png;base64,"+[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:TEMP\demo.png"))})})} | ConvertTo-Json -Depth 8; $r = Invoke-RestMethod -Method Post -Uri "https://api.openai.com/v1/responses" -Headers @{Authorization="Bearer $env:OPENAI_API_KEY"} -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($b)); (@{date=(Get-Date -Format s);fournisseur="openai";modele=$r.model;usage=$r.usage} | ConvertTo-Json -Compress) | Add-Content -Encoding utf8 "_bmad-output/implementation-artifacts/essai-images-cloud-depenses.jsonl"; $r.output_text
```

Les noms de variables de clés (`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `MISTRAL_API_KEY`, `OPENAI_API_KEY`) sont ceux
que nomme `harness-lab.toml` ; si la clé est saisie dans le panneau plutôt que dans l'environnement, la poser d'abord
dans la session (`$env:NOM = "…"`). L'en-tête `anthropic-version: 2023-06-01` est la valeur stable documentée.

## Écarts relevés hors du périmètre (rien de changé)
- `mistral-small-latest` désigne maintenant Mistral Small 4 (`mistral-small-2603`, fenêtre de 256 K selon sa page) ;
  `harness-lab.toml` déclare 131 072 tokens. Prix inchangés (0,15 $ / 0,60 $). Report.
- La page Groq de gpt-oss-120b affiche 0,33 $ / 0,71 $ par million, le dépôt 0,15 $ / 0,60 $
  (relus le 2026-09-29) : **à vérifier**, report.
- `gpt-6-luna` n'a pas de multiplicateur dans la table d'OpenAI (`gpt-6-astra` et `gpt-5.6-luna` : 1,2).
