# Rapport du banc Q0 : lire, importer et indexer les documents de l'apprenant

Généré par `tools/bench/v2q0_user_docs_bench.py report` à partir des relevés. Chiffres du poste de développement partagé : « poste de dev, à remesurer » sur le PC cible.

## À lancer et à décider (Anaël)

À lancer, poste libre, dans l'ordre (chaque commande écrit son relevé sous `tools/bench/results/`) :

1. `uv run python tools/bench/v2q0_user_docs_bench.py index --confirm-idle` (indexation de 50 000, 150 000 et 300 000 caractères, embedding de la brique puis fastembed).
2. `uv run python tools/bench/v2q0_user_docs_bench.py hostile --confirm-idle` (cas hostiles).
3. `uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle` (modèles de docling-rs, sources et licences).
4. `uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle` (docling-rs en trois modes, pypdf, pypdfium2).
5. Facultatif, après avoir lu la licence d'OCRia-nano : `uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle --ocria-nano --accept-ocria-license`.
6. `uv run python tools/bench/v2q0_user_docs_bench.py report` : réécrit ce rapport.

À décider : (a) la voie de lecture parmi les trois du verdict ci-dessous, et la version figée à inscrire dans l'extra `docs` de Q1 (essayée ici : docling-rs 2.114.0) ; (b) si l'écart de mémoire et de qualité de LiteParse avec OCRia-nano vaut une licence commerciale (décision 12).

## Verdict

Voie : **à décider après le relevé complet sur le PC cible**.

| Critère | Verdict |
|---|---|
| installation et premier téléchargement sans droits administrateur | à mesurer |
| miroir hors ligne fonctionnel | à mesurer |
| aucune licence de modèle qui interdise un usage commercial | à mesurer |
| texte seul : pic <= 300 Mo et <= 1 s par page | à mesurer |
| mise en page et OCR : pic <= 3072 Mo et <= 15 s par page | à mesurer |
| au moins 90 % des mots de référence retrouvés sur le PDF scanné | à mesurer |
| au moins une table de référence lue avec ses lignes et colonnes justes | à mesurer |

## Poste

Date 2026-12-20, win32, Python 3.13.15, 12 coeurs, RAM 31861 Mo dont 3202 Mo libres au lancement. Polices : [{'count': 666, 'dir': 'Fonts'}] (elles changent la mise en page lue). Versions : docling-rs 2.114.0, pypdf 7.4.2, pypdfium2 5.15.2, LiteParse 2.26.0 (code Apache-2.0).

## 1. Indexation

À rejouer par Anaël sur le PC cible : commande 1 ci-dessus.

## 2. Cas hostiles

- PDF sans texte : 1 page, 0 caractère lu, refus comme vide : True.
- PDF de 500 pages : 155056 octets, 20391 caractères lus par le lecteur naïf du banc.
- DOCX de 52428800 octets de borne : arrêt sur la borne True, arrêt aussi sur le flux compté sans se fier à la taille déclarée : True, archive de 356223 octets, croissance de RSS 102 Mo (seuil du banc 400 Mo), sous le seuil : True.
- Fichier renommé : page.pdf contient en réalité du png, refusé : True.

## 3. Modèles de docling-rs (sources et licences)

À rejouer par Anaël : commande 3 ci-dessus.

## 4. Lecture : mémoire, secondes par page, qualité

| Lecteur | Document | Pages | Pic RSS (Mo) | s/page | Mots retrouvés | Table lue | Erreur |
|---|---|---|---|---|---|---|---|
| pypdf (repli, texte seul) | scanned.pdf | 1 | 81 | 0.864 | 0% | False |  |
| pypdf (repli, texte seul) | tables.pdf | 1 | 81 | 0.676 | 100% | False |  |
| pypdf (repli, texte seul) | text.pdf | 3 | 80 | 0.484 | 100% | False |  |
| pypdfium2 (repli, texte et rendu) | scanned.pdf | 1 | 43 | 0.327 | 0% | False |  |
| pypdfium2 (repli, texte et rendu) | tables.pdf | 1 | 43 | 0.363 | 100% | False |  |
| pypdfium2 (repli, texte et rendu) | text.pdf | 3 | 43 | 0.112 | 100% | False |  |

Chiffres annoncés par le projet : pic de 2800 Mo en mise en page, tableaux et OCR, 74 Mo en texte seul, 41 Mo en Word.

### Word, images et rendu de page (docling-rs)

À rejouer : commande 4.

### Installation hors ligne (DOCLING_RS_MODELS_URL)

Non essayé ici : à rejouer par Anaël en servant le dossier de modèles téléchargé par la commande 3 sur un miroir local, puis `DOCLING_RS_MODELS_URL=<miroir> uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle --models-dir <autre dossier>` ; comparer les sha256.

## 5. Comparaison avec LiteParse et OCRia-nano (évaluation)

OCRia-nano Model License : recherche, enseignement non lucratif et évaluation gratuits ; usage commercial limité (au-delà de 2 M$ de chiffre d'affaires, licence payante). Jamais candidat à la voie par défaut.

Cet essai relève de l'évaluation, cas gratuit de la licence des poids. OCRia-nano n'est jamais candidat à la voie par défaut : sa licence échoue au critère « aucune licence de modèle non commerciale ».

Non lancé (licence non acceptée par Anaël) : commande 5 ci-dessus. Le banc note aussi la version d'ONNX Runtime que LiteParse installe, à comparer à celle du projet (1.23.2).

## Notes du relevé

- Relevé de ce run (poste de dev partagé, 31 Go dont 3 à 5 Go libres, à remesurer sur le PC cible) : cas hostiles et lecteurs de repli pypdf et pypdfium2 seulement. Les secondes par page de pypdf et pypdfium2 comptent le démarrage de l'interpréteur et l'import : à relire comme un majorant.
- docling-rs 2.114.0 s'installe par `uv run --with` sans droits administrateur (MIT, dépend de docling-core et pydantic) ; son API (DocumentConverter, option text_layer_only, PdfPipelineOptions, download_models) a été inspectée. Aucun passage de docling-rs ni téléchargement de modèles : RAM libre mesurée à 3 Go, sous le seuil de 4 Go fixé pour ce run. Donc aucun critère de docling-rs n'est jugé ici.
- LiteParse 2.26.0 s'installe (Apache-2.0) ; OCRia-nano n'a pas été téléchargé (licence à accepter par Anaël).
- Indexation avec l'embedding de la brique et fastembed : modèles absents de ce poste, relevé à rejouer par Anaël (le banc la prévoit, vérifiée ici avec un faux embedding de 8 dimensions).
- Le PDF scanné est fabriqué par pypdfium2 (rendu 200 ppp de la page de texte, image seule, sans couche de texte) : lu à vide par pypdf et pypdfium2, comme attendu (0 % de mots).
- Miroir hors ligne (DOCLING_RS_MODELS_URL), modèles et licences, DOCX/PNG/JPEG et rendu de page par docling-rs : non essayés ici.

## 6. Bornes pour [user_docs] et temps d'attente à annoncer

À proposer après le relevé complet : fichiers max 20 (décision), DOCX décompressé max 50 Mo (borne testée ci-dessus), temps d'attente = secondes par page du mode retenu × pages max.
