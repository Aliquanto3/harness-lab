# Rapport du banc J13 : variantes de compression (2026-12-20)

Statut : provisoire. Banc court, mesuré sur le poste de dev (Windows 11, CPU, autres sessions en cours : durées gonflées), à remesurer sur le PC cible de 16 Go.

## Ce qu'Anaël doit lancer et décider

À lancer (PowerShell, depuis la racine du dépôt, une ligne chacune, un fichier de résultats par ligne, rien n'est écrasé ; `uv run python tools/bench/compression_variants.py commands` les réaffiche) :

1. Les serveurs rendent-ils les probabilités du texte d'entrée ? Lancer d'abord le serveur vous-même, puis :
   `uv run python tools/bench/compression_variants.py probe-server --kind ollama --url http://127.0.0.1:11434 --model <nom-du-modele>`
   `uv run python tools/bench/compression_variants.py probe-server --kind llama-server --url http://127.0.0.1:8080 --model <alias>`
2. Les trois mesures du banc sur le PC cible (le chemin du SLM est celui du poste de dev, à adapter) :
   `uv run --extra compression python tools/bench/compression_variants.py measure rules --label headroom-0.38.0`
   `uv run python tools/bench/compression_variants.py measure surprisal --label "Qwen3.5-2B-Q4_K_M" --gguf "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"`
   `uv run python tools/bench/compression_variants.py measure abstractive --label "Qwen3.5-2B-Q4_K_M" --gguf "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"`
3. Le modèle de mesure de 0,5 à 0,6 milliard, une fois téléchargé par vos soins (non téléchargé ce soir) :
   `uv run python tools/bench/compression_variants.py measure surprisal --label "mesure-0.6B" --gguf "C:\chemin\modele-0.6b-Q8_0.gguf"`
4. `uv run python tools/bench/compression_variants.py report` régénère le tableau à partir de tous les fichiers.

À décider avant J15 :

- **LLMLingua-2** : faut-il le garder ? Voir plus bas : licence compatible, mais pas de poids ONNX officiels, et rien n'est mesuré sur du français. Reco : ne le retenir que si une conversion ONNX sous licence claire est établie (voir « Recommandation »).
- **Modèle de mesure** (Décision 3) : le banc ne peut pas encore le juger (aucun modèle de 0,5 à 0,6 milliard sur le disque). Reco : ne pas décider avant la mesure 3 ci-dessus.

## Tableau (mesuré, poste de dev, à remesurer)

Dix textes français (5 résultats d'outils, 5 extraits RAG du corpus, de 506 à 2 207 caractères). « Taux » = part du texte gardée (plus petit = plus compressé). « Faits gardés » : deux faits clés par texte, 20 en tout, recherchés dans la sortie par comparaison de chaînes. Aucune exécution en erreur (0 sur 10 pour chaque variante).

| Variante | Modèle | Taille à télécharger | RAM ajoutée | Durée médiane / max par texte | Taux | Faits gardés |
|---|---|---|---|---|---|---|
| Règles (Headroom 0.38.0) | aucun | 0 | 98 Mo | 0,0 s / 3,2 s (le 1er appel) | 0,98 | 20/20 |
| Surprise, SLM chargé | Qwen3.5-2B Q4_K_M | 0 (déjà chargé ; fichier de 1 222 Mo) | 2 387 Mo (fichier projeté inclus, voir limites) | 10,5 s / 36,6 s | 0,57 | 5/20 |
| Surprise, modèle de mesure 0,5 à 0,6 Md | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| Résumé (SLM local) | Qwen3.5-2B Q4_K_M | 0 (déjà chargé) | 1 959 Mo | 31,6 s / 48,7 s | 0,46 | 12/20 (sous-estimé, voir limites) |
| LLMLingua-2 | non téléchargé | 170 Mo à 2,1 Go selon le dépôt | non mesuré | non mesuré | non mesuré | non mesuré |

Seuil du SPEC (texte de 2 000 caractères mesuré sous 10 s) :

- Règles : tenu (0,0 s), mais sans effet sur la prose : 0,98 de taux, seul le JSON des commandes est réduit (0,78).
- Surprise avec le SLM de 2 milliards : **non tenu sur ce poste** (36,6 s sur le texte de 2 207 caractères ; 8 à 12 s sur les textes de 1 700 à 2 000 caractères). Le poste est chargé par d'autres sessions : à remesurer sur le PC cible avant de conclure définitivement.
- Résumé : non tenu non plus (12,6 s sur le seul texte long, dont la sortie est dégénérée : 3 % du texte gardé, à relire).

## Constats

- **Surprise : la qualité est mauvaise à 50 %.** Les chiffres, les numéros et les noms propres sont retirés : le tokeniseur de Qwen coupe les nombres en chiffres isolés, très prévisibles pour le modèle, donc retirés les premiers. Exemple relevé : « le numéro unique d est6781 » pour « 06 07 08 09 10 ». Un taux plus doux ou une protection des chiffres seraient à essayer avant d'écarter la variante ; c'est un point de départ de J14, pas une conclusion du banc.
- **Surprise : la mesure marche comme prévu** (évaluation par fenêtres de 192 tokens, jamais `logits_all` sur un long contexte), mais une fenêtre de 192 tokens coûte plusieurs secondes sur CPU avec un modèle de 2 milliards. Le modèle de mesure plus petit reste l'hypothèse à tester.
- **Résumé : lisible, mais il perd des faits** (12 faits sur 20 retrouvés par chaîne). La comparaison par chaînes sous-estime : « 4h30 » n'est pas reconnu pour « 4 heures et demie », « 130 € » pour « 130 euros ». Une relecture manuelle des sorties (dans les fichiers de résultats) est nécessaire pour la note de qualité réelle. Il est aussi le plus lent (génération).
- **Règles : sûres et gratuites, mais elles ne touchent que le texte structuré** (confirmé par la docstring de l'adaptateur).

## LLMLingua-2 : licence et formats (relevé à la source le 2026-12-20, API publique du Hub, aucun poids téléchargé)

| Dépôt | Licence | Poids |
|---|---|---|
| microsoft/llmlingua-2-xlm-roberta-large-meetingbank | MIT | model.safetensors 2,1 Go ; pas d'ONNX |
| microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank | Apache-2.0 | model.safetensors 677 Mo ; pas d'ONNX (commit 5f0c8279) |
| ldenoue/llmlingua-2-bert-base-multilingual-cased-meetingbank | non déclarée dans la fiche | onnx/model.onnx 677 Mo ; onnx/model_quantized.onnx 170 Mo (commit d7070a9b) |
| aablsk-chaptr/llmlingua-2-xlm-roberta-large-meetingbank-onnx | non déclarée | aucun .onnx listé |

Source : `https://huggingface.co/api/models/<dépôt>`, lu le 2026-12-20.

Lecture : les modèles officiels sont sous licence compatible (MIT, Apache-2.0) mais **sans ONNX officiel**. Une conversion communautaire existe pour le modèle BERT multilingue (170 Mo en quantifié, dans l'ordre de grandeur « quelques centaines de Mo »), mais sans licence déclarée sur sa fiche : le dérivé d'un modèle Apache-2.0 reste sous Apache-2.0, à faire confirmer et à épingler. Alternative : convertir soi-même le modèle officiel (hors dépendance du projet). Les poids ont été entraînés sur des transcriptions de réunions en anglais (MeetingBank) : leur tenue sur du français n'est **pas mesurée**, ni la durée, ni la RAM. Ce critère du SPEC (« sans poids ONNX sous licence compatible, J15 ne garde que le modèle de mesure ») ne joue donc pas encore : la licence est bonne, le format est à établir.

## Recommandation (provisoire)

1. **LLMLingua-2 : à retenir sous condition**, version BERT multilingue quantifiée (170 Mo) : si Anaël confirme la licence de la conversion ou la refait, J15 la télécharge. À mesurer d'abord : qualité sur ces dix textes (le banc est prêt à accueillir une variante de plus) et durée sur le PC cible. Pas écartée, pas validée.
2. **Modèle de mesure : décision différée.** Le SLM de 2 milliards ne tient pas les 10 s sur ce poste. Il faut mesurer un modèle de 0,5 à 0,6 milliard (commande 3) avant d'en faire une option téléchargeable.
3. **Surprise : ne pas la proposer à 50 % telle quelle** ; J14 doit protéger les chiffres et les identifiants, ou viser un taux plus doux, et la mesurer à nouveau.
4. **Probabilités du texte d'entrée par serveur (Ollama, llama-server) : non vérifié.** Le banc ne lance pas de serveur. La sonde est prête (commande 1) ; en attendant, la variante surprise reste « GGUF en processus seulement », comme le prévoit le SPEC.

## Limites et à vérifier

- Poste de dev, autres sessions actives : durées gonflées, RAM libre autour de 5 Go, à remesurer sur le PC cible. La mesure de RAM est la différence du RSS (fichier du modèle projeté en mémoire inclus) entre avant et après, relevée à la fin de chaque texte : elle peut sous-estimer un pic intermédiaire.
- Les ordres de grandeur du temps varient beaucoup d'un texte à l'autre (2,7 s à 36,6 s pour la surprise) : un seul passage par texte, pas de répétition.
- La sonde des serveurs (`probe-server`) est écrite et testée sur ses fonctions pures seulement ; elle n'a jamais interrogé de vrai serveur. Les noms de champs recherchés (`logprobs.token_logprobs`, `prompt_logprobs`) sont une hypothèse à confirmer au premier essai.
- La note de qualité automatique ne remplace pas la lecture ; les sorties complètes sont dans `tools/bench/results/2026-12-j13-compression/`.
- Aucune clé, aucun appel cloud, aucun téléchargement de modèle : seules les lectures publiques de l'API du Hub (licences, tailles) sont sorties du poste.
