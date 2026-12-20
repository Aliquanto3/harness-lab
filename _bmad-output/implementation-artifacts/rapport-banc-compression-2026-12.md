# Rapport du banc J13 : variantes de compression (2026-12-20)

Statut : provisoire. Banc court, mesuré sur le poste de dev (Windows 11, CPU, autres sessions en cours : durées gonflées), à remesurer sur le PC cible de 16 Go.

SLM mesuré : `Qwen3.5-2B-Q4_K_M.gguf` (identifiant et quantification à vérifier), le seul GGUF présent sur le poste ce soir. Le choix du SPEC (Qwen3 4B, ou le modèle « pour débuter », `starter = "qwen3-4b"` dans `harness-lab.toml`) n'a pas été mesuré : aucun nouveau modèle ne pouvait être téléchargé ni chargé avec la RAM libre du poste. Le 2B est le modèle mesuré sur le PC cible dans `harness-lab.toml` (2026-09-27) ; un 4B sera plus lent, ce qui ne change pas le sens du verdict « non tenu » sur la surprise.

## Ce qu'Anaël doit lancer et décider

À rejouer par Anaël (PowerShell, depuis la racine du dépôt, une ligne chacune, un fichier de résultats par ligne, rien n'est écrasé ; `uv run python tools/bench/compression_variants.py commands` les réaffiche) :

1. Les serveurs rendent-ils les probabilités du texte d'entrée ? **Non vérifié, à rejouer par Anaël** : lancer d'abord le serveur vous-même, puis :
   `uv run python tools/bench/compression_variants.py probe-server --kind ollama --url http://127.0.0.1:11434 --model <nom-du-modele>`
   `uv run python tools/bench/compression_variants.py probe-server --kind llama-server --url http://127.0.0.1:8080 --model <alias>`
2. Les trois mesures du banc sur le PC cible (le chemin du SLM est celui du poste de dev, à adapter) :
   `uv run --extra compression python tools/bench/compression_variants.py measure rules --label headroom-0.38.0`
   `uv run python tools/bench/compression_variants.py measure surprisal --label "Qwen3.5-2B-Q4_K_M" --gguf "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"`
   `uv run python tools/bench/compression_variants.py measure abstractive --label "Qwen3.5-2B-Q4_K_M" --gguf "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"`
3. Le modèle de mesure de 0,5 à 0,6 milliard, **non mesuré, à rejouer par Anaël** une fois téléchargé par vos soins (aucun téléchargement ni chargement ce soir) :
   `uv run python tools/bench/compression_variants.py measure surprisal --label "mesure-0.6B" --gguf "C:\chemin\modele-0.6b-Q8_0.gguf"`
4. `uv run python tools/bench/compression_variants.py report` régénère le tableau à partir de tous les fichiers.

À décider avant J15 :

- **LLMLingua-2** : écarté pour l'instant (critère de la story : pas de poids ONNX sous licence compatible déclarée). À rouvrir seulement si une conversion ONNX à licence déclarée et compatible existe, ou si le projet décide de convertir lui-même le modèle officiel (voir « Recommandation »).
- **Modèle de mesure** (Décision 3) : le banc ne peut pas encore le juger (aucun modèle de 0,5 à 0,6 milliard sur le disque). Reco : ne pas décider avant la mesure 3 ci-dessus.

## Tableau (mesuré, poste de dev, à remesurer)

Dix textes français (5 résultats d'outils, 5 extraits RAG du corpus, de 506 à 2 207 caractères). « Taux » = part du texte gardée (plus petit = plus compressé). « Faits gardés » : deux faits clés par texte, 20 en tout, recherchés dans la sortie par comparaison de chaînes. Aucune exécution en erreur (0 sur 10 pour chaque variante).

| Variante | Modèle | Taille à télécharger | RAM ajoutée | Durée médiane / max par texte | Taux | Faits gardés |
|---|---|---|---|---|---|---|
| Règles (Headroom 0.38.0) | aucun | 0 | 98 Mo | 0,0 s / 3,2 s (le 1er appel) | 0,98 | 20/20 |
| Surprise, SLM chargé | Qwen3.5-2B Q4_K_M | 0 (déjà chargé ; fichier de 1 222 Mo) | 2 387 Mo (fichier projeté inclus, voir limites) | 10,5 s / 36,6 s | 0,57 | 5/20 |
| Surprise, modèle de mesure 0,5 à 0,6 Md | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| Résumé (SLM local) | Qwen3.5-2B Q4_K_M | 0 (déjà chargé) | 1 959 Mo | 31,6 s / 48,7 s | 0,46, dont une sortie dégénérée à 0,03 (`outil-liste-resultats`) ; 0,50 sans elle | 12/20 (sous-estimé, voir limites) |
| LLMLingua-2 | écarté, non téléchargé | 170 Mo à 2,1 Go selon le dépôt (à vérifier) | non mesuré | non mesuré | non mesuré | non mesuré |

Le tableau régénéré par `report` nomme désormais les sorties dégénérées (moins de 10 % du texte gardé) dans une colonne à part : elles restent comptées dans le taux moyen.

Seuil du SPEC (texte de 2 000 caractères mesuré sous 10 s) :

- Règles : tenu (0,0 s), mais sans effet sur la prose : 0,98 de taux, seul le JSON des commandes est réduit (0,78).
- Surprise avec le SLM de 2 milliards : **non tenu sur ce poste** (36,6 s sur le texte de 2 207 caractères ; 8 à 12 s sur les textes de 1 700 à 2 000 caractères). Le poste est chargé par d'autres sessions : à remesurer sur le PC cible avant de conclure définitivement.
- Résumé : non tenu non plus (12,6 s sur le seul texte long, dont la sortie est dégénérée : 3 % du texte gardé, à relire).

## Constats

- **Surprise : la qualité est mauvaise à 50 %.** Les chiffres, les numéros et les noms propres sont retirés : le tokeniseur de Qwen coupe les nombres en chiffres isolés, très prévisibles pour le modèle, donc retirés les premiers. Exemple relevé : « le numéro unique d est6781 » pour « 06 07 08 09 10 ». Un taux plus doux ou une protection des chiffres seraient à essayer avant d'écarter la variante ; c'est un point de départ de J14, pas une conclusion du banc.
- **Surprise : la mesure marche comme prévu** (évaluation par fenêtres de 192 tokens, jamais `logits_all` sur un long contexte), mais une fenêtre de 192 tokens coûte plusieurs secondes sur CPU avec un modèle de 2 milliards. Le modèle de mesure plus petit reste l'hypothèse à tester.
- **Résumé : lisible, mais il perd des faits** (12 faits sur 20 retrouvés par chaîne). La comparaison par chaînes sous-estime : « 4h30 » n'est pas reconnu pour « 4 heures et demie », « 130 € » pour « 130 euros ». Une relecture manuelle des sorties (dans les fichiers de résultats) est nécessaire pour la note de qualité réelle. Il est aussi le plus lent (génération).
- **Règles : sûres et gratuites, mais elles ne touchent que le texte structuré** (confirmé par la docstring de l'adaptateur).

## LLMLingua-2 : licence et formats (lu sur l'API publique du Hub le 2026-12-20, aucun poids téléchargé ; à vérifier)

Licences, tailles et commits sont recopiés à la main de cette lecture : **à vérifier** à la source avant J15.

| Dépôt | Licence | Poids |
|---|---|---|
| microsoft/llmlingua-2-xlm-roberta-large-meetingbank | MIT | model.safetensors 2,1 Go ; pas d'ONNX |
| microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank | Apache-2.0 | model.safetensors 677 Mo ; pas d'ONNX (commit 5f0c8279) |
| ldenoue/llmlingua-2-bert-base-multilingual-cased-meetingbank | non déclarée dans la fiche | onnx/model.onnx 677 Mo ; onnx/model_quantized.onnx 170 Mo (commit d7070a9b) |
| aablsk-chaptr/llmlingua-2-xlm-roberta-large-meetingbank-onnx | non déclarée | aucun .onnx listé |

Source : `https://huggingface.co/api/models/<dépôt>`, lu le 2026-12-20.

Lecture : les modèles officiels sont déclarés sous licence compatible (MIT, Apache-2.0, à vérifier) mais **sans ONNX officiel**. Une conversion communautaire existe pour le modèle BERT multilingue (170 Mo en quantifié), mais **sans licence déclarée** sur sa fiche : elle ne peut pas être retenue en l'état (que le dérivé reste sous Apache-2.0 est une hypothèse juridique à vérifier, pas un fait relevé). Les poids ont été entraînés sur des transcriptions de réunions en anglais (MeetingBank) : leur tenue sur du français n'est **pas mesurée**, ni la durée, ni la RAM. Critère de la story (« sans poids ONNX sous licence compatible, le rapport l'écarte, avec la raison et la source de la licence, datée ») : il joue, **LLMLingua-2 est écarté**. Raison : aucun poids ONNX sous licence compatible déclarée. Source : fiches du Hub lues via `https://huggingface.co/api/models/<dépôt>` le 2026-12-20.

## Recommandation (provisoire)

1. **LLMLingua-2 : écarté pour l'instant** (raison et source ci-dessus). Condition de réouverture : une conversion ONNX à licence déclarée et compatible (par exemple si l'auteur de la conversion BERT multilingue en déclare une, ou si le projet convertit lui-même le modèle officiel, licence à vérifier), puis une mesure de qualité sur ces dix textes et de durée sur le PC cible. D'ici là, J15 ne prévoit pas de carte LLMLingua-2.
2. **Modèle de mesure : décision différée.** Le SLM de 2 milliards ne tient pas les 10 s sur ce poste. Il faut mesurer un modèle de 0,5 à 0,6 milliard (commande 3) avant d'en faire une option téléchargeable.
3. **Surprise : ne pas la proposer à 50 % telle quelle** ; J14 doit protéger les chiffres et les identifiants, ou viser un taux plus doux, et la mesurer à nouveau.
4. **Probabilités du texte d'entrée par serveur (Ollama, llama-server) : non vérifié, à rejouer par Anaël.** Le banc ne lance pas de serveur. La sonde est prête (commande 1) ; en attendant, la variante surprise reste « GGUF en processus seulement », comme le prévoit le SPEC.

## Limites et à vérifier

- Poste de dev, autres sessions actives : durées gonflées, RAM libre autour de 5 Go, à remesurer sur le PC cible. La mesure de RAM est la différence du RSS (fichier du modèle projeté en mémoire inclus) entre avant et après, relevée à la fin de chaque texte : elle peut sous-estimer un pic intermédiaire.
- Les ordres de grandeur du temps varient beaucoup d'un texte à l'autre (2,7 s à 36,6 s pour la surprise) : un seul passage par texte, pas de répétition.
- La sonde des serveurs (`probe-server`) n'a jamais interrogé de vrai serveur Ollama ou llama-server ; elle est testée contre un faux serveur HTTP en boucle locale (proxys ignorés). Les noms de champs recherchés (`logprobs.token_logprobs`, `prompt_logprobs`) sont une hypothèse à confirmer au premier essai.
- La note de qualité automatique ne remplace pas la lecture ; les sorties complètes sont dans `tools/bench/results/2026-12-j13-compression/`.
- Le code du banc ne lit aucune clé ni variable d'environnement de fournisseur et n'appelle aucun service cloud ; la sonde n'appelle qu'une adresse de boucle locale, sans proxy. Aucun téléchargement de modèle : seules les lectures publiques de l'API du Hub (licences, tailles) sont sorties du poste, à la main.
- Les sorties enregistrées dans les trois fichiers de résultats du 2026-12-20 étaient abîmées (« Ã© » pour « é ») : le parent décodait la sortie UTF-8 de l'enfant avec la page de code du poste (cp1252). Réparées sans nouvelle mesure, par recodage cp1252 puis UTF-8 des seuls champs `output` des lignes ; contrôle : pour chaque ligne, la longueur réparée égale `chars_after` et le recomptage des faits égale `facts_found`, relevés par l'enfant sur le texte intact. Les chiffres du tableau n'en dépendaient pas.

## Revue

### Passe 1 (2026-12-21, SHA revu df04d0b7, CI absente)

Branche rebasée sur origin/main fb2a0b93 (1 commit, aucun perdu), non poussée : pas de CI de branche sur ce SHA. Aucun modèle chargé ni mesure relancée (RAM du poste basse).

- Important · medium · second avis 1 · corrigé : LLMLingua-2 « retenu sous condition » contredisait le critère de la story (sans ONNX sous licence compatible, l'écarter). Rapport et script : écarté pour l'instant, raison, source datée, condition de réouverture.
- Important · medium · second avis 2 · corrigé : licences, tailles et commits de LLMLingua-2 donnés comme relevés ; marqués « à vérifier » (script et rapport), et « le dérivé d'un Apache-2.0 reste Apache-2.0 » requalifié en hypothèse.
- Important · medium · second avis 3 · corrigé : `run_measure` décodait la sortie de l'enfant en cp1252 (reproduit : `text=True` rend « Ã »). `run_child` décode en UTF-8, l'enfant écrit du JSON ASCII ; test avec le vrai processus enfant. Trois JSON réparés par recodage contrôlé (voir limites).
- Nit · low · second avis 4 · corrigé : « aucune clé » reformulé (le code ne lit aucune clé) ; `commands` le dit en tête.
- Nit · low · second avis 5 · corrigé : la sonde passe par un opener sans proxy ; test contre un faux serveur local avec `HTTP_PROXY` pointé sur un port mort (échoue sans le correctif).
- Nit · low · second avis 6 · corrigé en partie : tests ajoutés hors fonctions pures (processus enfant réel, sonde HTTP réelle en boucle locale) ; les mesures avec modèle restent hors tests (aucun modèle en CI).
- Nit · low · second avis 7 · corrigé : la sortie dégénérée du résumé (0,03) est nommée dans le tableau du rapport et dans une colonne de `report`.
- Nit · low · second avis 8 · corrigé : identifiant du SLM marqué « à vérifier », et le rapport dit pourquoi ce fichier plutôt que Qwen3 4B.
- Nit · low · second avis 9 · corrigé : modèle de mesure et sonde des serveurs écrits « à rejouer par Anaël », commandes en place.
