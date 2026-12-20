# Rapport du banc Q0 : lire, importer et indexer les documents de l'apprenant

Généré par `tools/bench/v2q0_user_docs_bench.py report` à partir de `tools/bench/results/2026-12-20-v2q0-poste-dev/results.json`.

## À lancer et à décider (Anaël)

À lancer, poste libre, dans l'ordre, depuis la racine du dépôt (chaque commande ajoute son relevé à `tools/bench/results/v2q0/results.json`) :

1. `uv run python tools/bench/v2q0_user_docs_bench.py index --confirm-idle` (indexation de 50 000, 150 000 et 300 000 caractères en 20 fichiers, embedding de la brique puis fastembed 0.9.1 de l'atelier).
2. `uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle` (installation de docling-rs 2.114.0 par uv, compte courant, et téléchargement de ses modèles, environ 700 Mo, dans `--models-dir`).
3. Lire la liste des licences de la section 3, puis `uv run python tools/bench/v2q0_user_docs_bench.py licences --decision ok` (aucune n'interdit l'usage commercial) ou `--decision ko`.
4. `uv run python tools/bench/v2q0_user_docs_bench.py mirror --confirm-idle` (installation hors ligne : les modèles de l'étape 2 servis sur 127.0.0.1 par DOCLING_RS_MODELS_URL, puis comparés par sha256).
5. `uv run python tools/bench/v2q0_user_docs_bench.py hostile --confirm-idle` (cas hostiles, lus aussi par pypdf, pypdfium2 et docling-rs en texte seul).
6. `uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle` (docling-rs en trois modes, pypdf, pypdfium2 ; puis contrôle du LoadRegistry avec le modèle par défaut). Relancer un seul lecteur : `--only docling_text`.
7. Facultatif, après avoir lu la licence d'OCRia-nano : `uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle --only liteparse_ocria --ocria-nano --accept-ocria-license`.
8. `uv run python tools/bench/v2q0_user_docs_bench.py report` : réécrit ce rapport.

À décider : (a) la voie de lecture parmi les trois du verdict ci-dessous, et la version figée à inscrire dans l'extra `docs` de Q1 (version essayée par le banc : docling-rs 2.114.0) ; (b) si l'écart de mémoire et de qualité de LiteParse avec OCRia-nano vaut une licence commerciale (décision 12).

## Verdict

Voie : **à décider après le relevé complet sur le PC cible**.

| Critère | Verdict |
|---|---|
| installation et premier téléchargement sans droits administrateur | à mesurer |
| miroir hors ligne fonctionnel | à mesurer |
| aucune licence de modèle qui interdise un usage commercial | à mesurer |
| texte seul : pic <= 300 Mo et <= 1 s par page | à mesurer |
| mise en page et OCR : pic <= 3072 Mo et <= 15 s par page | à mesurer |
| mise en page et OCR : le contrôle du LoadRegistry passe avec le modèle par défaut chargé | à mesurer |
| au moins 90 % des mots de référence retrouvés sur le PDF scanné | à mesurer |
| au moins une table de référence lue avec ses lignes et colonnes justes | à mesurer |

## Poste

Date 2026-12-20, win32, Python 3.13.15, 12 coeurs, RAM 31861 Mo dont 6103 Mo libres au lancement. Polices : [{'count': 666, 'dir': 'Fonts'}] (elles changent la mise en page lue). Versions : docling-rs 2.114.0, pypdf 7.4.2, pypdfium2 5.15.2, LiteParse 2.26.0.

## 1. Indexation

À rejouer par Anaël sur le PC cible : commande 1 ci-dessus.

## 2. Cas hostiles

- PDF sans texte (1 page) et PDF de 500 pages (155056 octets) : fabriqués par le banc ; leur lecture par les vrais lecteurs est dans le tableau ci-dessous.
- DOCX à 356223 octets d'archive, au-delà de la borne de 52428800 octets une fois décompressé (lecture bornée du banc, bibliothèque standard, celle du repli Word) : arrêt sur la borne True, arrêt aussi sur le flux compté sans se fier à la taille déclarée True, croissance de RSS 103 Mo (seuil du banc 400 Mo), sous le seuil : True.
- Fichier renommé : page.pdf contient en réalité du png ; reconnu par la signature des premiers octets (contrôle du banc) : refusé True.

| Lecteur | Document | Pages | Caractères lus | s/page | Pic RSS (Mo) | Erreur |
|---|---|---|---|---|---|---|
| pypdf (repli, texte seul) | blank.pdf | 1 | 0 | 0.632 | 82 |  |
| pypdf (repli, texte seul) | many_pages.pdf | 500 | 20890 | 0.002 | 82 |  |
| pypdfium2 (repli, texte et rendu) | blank.pdf | 1 | 0 | 0.272 | 43 |  |
| pypdfium2 (repli, texte et rendu) | many_pages.pdf | 500 | 20890 | 0.001 | 44 |  |

Un PDF sans texte est vide (0 caractère) pour un lecteur sans OCR : Q1 le signale comme tel.

## 3. Modèles de docling-rs (sources et licences)

À rejouer par Anaël : commande 2 ci-dessus.

### Installation hors ligne (DOCLING_RS_MODELS_URL)

À rejouer par Anaël : commande 4 ci-dessus.

## 4. Lecture : mémoire, secondes par page, qualité

| Lecteur | Document | Pages | Pic RSS (Mo) | s/page | Mots retrouvés | Table lue | Erreur |
|---|---|---|---|---|---|---|---|
| pypdf (repli, texte seul) | scanned.pdf | 1 | 81 | 0.544 | 0% | False |  |
| pypdf (repli, texte seul) | tables.pdf | 1 | 81 | 0.449 | 100% | False |  |
| pypdf (repli, texte seul) | text.pdf | 3 | 82 | 0.194 | 100% | False |  |
| pypdfium2 (repli, texte et rendu) | scanned.pdf | 1 | 43 | 0.221 | 0% | False |  |
| pypdfium2 (repli, texte et rendu) | tables.pdf | 1 | 43 | 0.22 | 100% | False |  |
| pypdfium2 (repli, texte et rendu) | text.pdf | 3 | 43 | 0.079 | 100% | False |  |

Le pic est celui du processus enfant (un fil de traitement des pages) ; les secondes par page comptent le démarrage de l'interpréteur et l'import (majorant).

Chiffres annoncés par le projet : pic de 2800 Mo en mise en page, tableaux et OCR, 74 Mo en texte seul, 41 Mo en Word.

### Contrôle du LoadRegistry avec le modèle par défaut chargé

À rejouer : commande 6 (après une lecture de docling-rs en mise en page et OCR). Si le modèle par défaut n'est pas trouvé sous le dossier des modèles : `uv run python tools/bench/v2q0_user_docs_bench.py registry --starter-gguf <chemin du GGUF>`.

### Word, images et rendu de page (docling-rs)

À rejouer : commande 6.

## 5. Comparaison avec LiteParse et OCRia-nano (évaluation)

OCRia-nano Model License : recherche, enseignement non lucratif et évaluation gratuits ; usage commercial limité (au-delà de 2 M$ de chiffre d'affaires, licence payante). Jamais candidat à la voie par défaut.

Cet essai relève de l'évaluation, cas gratuit de la licence des poids. OCRia-nano n'est jamais candidat à la voie par défaut : sa licence échoue au critère « aucune licence de modèle non commerciale ».

Non lancé (licence non acceptée par Anaël) : commande 7 ci-dessus. Elle note aussi la version, les sha256 et la licence de l'ONNX Runtime que LiteParse télécharge, à comparer à celui du projet (1.23.2).

## Notes du relevé

- Relevé du poste de développement partagé (RAM libre de 3 à 6 Go, d'autres sessions en cours), à remesurer sur le PC cible : cas hostiles et lecteurs de repli pypdf et pypdfium2 seulement. Les secondes par page comptent le démarrage de l'interpréteur et l'import : à lire comme un majorant.
- docling-rs n'a lu aucun document ici et ses modèles n'ont pas été téléchargés (RAM libre trop faible sur ce poste partagé) : aucun critère de docling-rs n'est jugé. Le miroir hors ligne a seulement été vérifié avec de petits fichiers factices (31 fichiers servis, sha256 identiques), pas avec les vrais modèles.
- OCRia-nano n'a pas été téléchargé (licence à accepter par Anaël) ; LiteParse n'a lu aucun document ici.
- Indexation avec l'embedding de la brique et fastembed : non lancée ici (modèles absents de ce poste) ; la chaîne est vérifiée par le mode --dry-run avec un faux embedding de 8 dimensions.
- Le PDF scanné est fabriqué par pypdfium2 (rendu 200 ppp de la page de texte, image seule, sans couche de texte) : lu à vide par pypdf et pypdfium2 (0 % de mots), comme attendu sans OCR.

## 6. Bornes pour [user_docs] et temps d'attente à annoncer

À proposer après le relevé complet : fichiers max 20 (décision), DOCX décompressé max 50 Mo (borne testée ci-dessus), temps d'attente = secondes par page du mode retenu × pages max.
