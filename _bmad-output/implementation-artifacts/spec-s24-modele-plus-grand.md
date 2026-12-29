---
title: "S24 : Transformation avec un modèle plus grand, selon le PC"
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md', '_bmad-output/implementation-artifacts/spec-s11-texte-apprenant.md', '_bmad-output/implementation-artifacts/rapport-modeles-texte-apprenant.md']
---

Première étape faite : mesures et fiche, aucun code de l'application. Écrite sur S11 à 001249bf, encore en relecture : relire son code fusionné avant de coder. **[M]** : mesuré le 2026-12-29 ; **[S]** : supposé, à mesurer ou à relire.

## Intent

Pour « Essayer avec mon texte » seulement, une liste propose Granite 4.0 350M (par défaut), Granite 4.0 1B et Granite 4.2 3B. Les phrases mesurées et les autres parties de l'Atelier restent au témoin.

## Modèles retenus

| | Moyen : Granite 4.0 1B | Grand : Granite 4.2 3B |
|---|---|---|
| Fichier Q4_K_M, Apache-2.0 | 1 023 645 440 octets | 2 244 011 552 octets |
| Couches ; lectures du film [M] | 40 ; 81 | 40 ; 81 |
| Lecture de 20 / 64 tokens [M] | 0,79 / 1,04 s | 1,21 / 1,51 s |
| Chargement ; sha256, fichier en cache disque [M] | 1,2 ; 0,7 s | 2,2 ; 1,5 s |
| Tokens/s, lecture active [M] | 30,3 | 16,7 |
| Pic de RSS ajouté, avec mmap / sans [M] | 1 920 / 1 252 Mo | 3 745 / 2 432 Mo |
| Pic de mémoire privée, avec mmap / sans [M] | 1 488 / 1 796 Mo | 2 267 / 2 953 Mo |

Tous les critères d'admission sont tenus. Écartés : Ministral 3 3B (le moteur refuse le fichier de Mistral), MiniCPM5 2B (un seul grand modèle ; non revérifié). Adresses, révisions et sha256 : `CANDIDATES` de `tools/bench/larger_layer_model_bench.py`. Raisons : rapport.

## Déclaration

- `[[llm_lab.layer_models]]`, après la marque de fin du bloc `[llm_lab.witness]`, que le script de S2 réécrit. Champs de `ModelFiles`, plus `size_class` (`medium`, `large`), `cost_mb`, `share_mb` et `architecture`. Deux entrées au plus, une par classe, ids uniques et différents du témoin. Une entrée invalide est écartée avec sa raison, sans bloquer l'autre ni le témoin.
- `cost_mb` 1 400 et 2 700, `share_mb` 1 100 et 2 200 **[S]** : pics de RSS sans mmap arrondis au-dessus, RSS du modèle chargé arrondie au-dessous.
- **1B** : `load_path` à la racine, le fichier de l'installateur. **Ne pas l'ajouter aux fichiers exclus de `discovery.py`** : il disparaîtrait des modèles de conversation. **3B** : `llm_lab/granite-4.2-3b-Q4_K_M.gguf`, exclu, donc jamais modèle de conversation par défaut.
- `REVIEW.md` : `config.py` (validation), `models/other_models.py` et textes fr, en, de suivent.

## Porteur et lecture

1. **`Witness` devient paramétrable** : déclaration, emplacement, coût, part et `use_mmap` passent au constructeur. Le témoin garde ses valeurs ; `lease`, `release`, `status`, `file_key` et `loaded_key` ne changent pas. `LabModel.witness` reste vrai seulement pour le témoin.
2. **Un second porteur**, emplacement `llm_lab.layer_model`, sert les deux grands modèles : un seul chargé à la fois. Changer de choix ne charge rien ; la lecture suivante libère l'ancien, puis charge le nouveau.
3. **`LayerLab` reçoit le porteur à chaque appel** (`check`, `read`, `known_failure`) au lieu de le garder. Clé des résultats : version de llama-cpp-python, id du modèle, (taille, date) du fichier. Un échec du 3B ne grise donc ni le 1B ni le témoin. `_ready` reste lié au moteur chargé.
4. **`use_mmap=False`** pour ces deux modèles : paramètre optionnel de `LlamaCppEngine`, `True` par défaut. Sans lui, un poste de 16 Go, au budget plafonné à 4 096 Mo, n'accepte presque jamais le 3B.
5. `layer_reader.py` ne change pas : il a lu les deux fichiers tel quel [M]. Phrase de référence du premier clic : celle de S11, sortie à 92 % et 90 % [M].

## Sonde par architecture

- Les deux modèles retenus sont `granite` : `layer_probe.gguf` suffit. `layer_probe` lit `general.architecture` du fichier et choisit le mini-modèle dans une table `{architecture: fichier}`. Architecture sans mini-modèle, ou différente de la déclaration : refus nommé, rien n'est chargé.
- Ajouter une architecture : une fonction dans `make_tiny_gguf.py`, son fichier livré, une ligne dans la table, une exception au `.gitignore`. Un test exige un mini-modèle pour chaque architecture déclarée.
- Non couvert par la sonde : table séparée (`output.weight`), poids Q6_K, têtes groupées. Le contrôle à chaque lecture et le test `model` les couvrent.

## Mémoire

- `LoadRegistry` : `release_witness` devient une liste ordonnée, **grand modèle d'abord, témoin ensuite**. `_without(witness=False)`, `make_room` et la libération sur dépassement (`app_session.py`) suivent. Tout autre chargement passe avant eux ; le modèle actif n'est jamais libéré pour un grand modèle.
- La lecture garde `LLM_LAYERS` et ses 200 Mo : pic de mémoire privée de 147 à 150 Mo [M].
- `status(preview=True)` de chaque choix, sans rien charger ni libérer. Refusé : choix grisé, « il manque {n} Mo », soit `HarnessLab sans l'emplacement + coût − budget`. Nouvelle clé : le refus d'aujourd'hui donne les termes, pas la différence. Recalcul à l'ouverture de la liste, puis au clic, qui fait foi.
- **Retour à Granite 350M** si le choix devient impossible (mémoire, fichier retiré, contrôle raté), avec la raison écrite. Jamais au milieu d'une lecture, et sans relire tout seul.

## Contrat

- `POST /api/intentions/llm_layers` `{text, model?}` ; `GET …/transformation/check?model=`. Absent : témoin, comportement de S11. Id inconnu : 422, sans chargement.
- `lab_state().layer_models` : `id`, `label_text`, `size_class`, `state`, `reason_text`, `missing_mb`, `size_mb`, `download`. Le témoin y est en tête.
- `llm_layers_ended` ajoute `model` (id). Toujours ni texte, ni tokens, ni lectures dans le journal ou les logs.
- **Quel modèle a produit la lecture** : `model`, `file` et `sha256` du document, remplis par le porteur qui a lu, jamais par le choix en cours. `mine.tag_text` et `mine.source_text` disent aujourd'hui « modèle témoin » en dur : une variante avec {modele}, dans les trois langues.
- Choix changé après une lecture : elle reste affichée avec son modèle, et une ligne propose de relire.

## Téléchargement

- Cible `llm_layers:<id>` dans `_download_target`, bouton de l'application existant, taille et licence écrites. Hôtes, taille, sha256 et arrêt : `download_files`, inchangé. Aucun téléchargement en choisissant dans la liste.
- Absent : l'entrée reste visible, « à télécharger, 2,2 Go ». Mémoire déjà insuffisante : le dire avant de proposer le téléchargement. Page Modèles : relire `other_models.py` pour y ranger les deux fichiers **[S]**.

## Couches et arrêt

- Aucun 28, 40, 57 ni 81 dans le code ou les textes : `model.layers` et `film.length`. Vérifier à 40 couches le sélecteur et le film, à 390 px et au clavier.
- « Arrêter » : entre sonde, sha256, chargement, phrase de référence et lecture, en plus des points de S11. Un chargement commencé finit (2,2 s [M]), puis l'arrêt s'applique. Premier clic sur le 3B : environ 8 s **[S]**, somme des mesures ; dire l'étape en cours.

## Cas de bord

- 1B actif dans le Harnais **et** choisi ici : deux exemplaires chargés, comptés deux fois. Pas de partage.
- Fichier remplacé, abîmé ou retiré, choix changé ou deux onglets pendant une lecture ; remise à zéro : lecture oubliée, choix rendu au témoin. Témoin absent mais 1B présent : le 1B se lit quand même.
- Une ville peut arriver plus tôt ou plus tard que dans le témoin : aucune conclusion ajoutée, règles d'écran de S11.

## Tests

- `test_llm_layers.py`, `test_llm_witness.py`, `test_layer_reader.py` : vrai moteur sur `layer_probe.gguf`, déclaré comme second modèle dans `tmp_path`. Choix, 422, un seul grand modèle chargé, ordre de libération, `missing_mb` aux bornes (0 et 1 Mo), retour au témoin, échec de l'un sans effet sur l'autre, `model` du document après un changement de choix, arrêt après le chargement.
- `test_discovery.py` : 1B toujours proposé, 3B jamais. Déclaration : id double, troisième entrée, architecture sans sonde.
- Marqués `model` : trois capitales et `max_gap` au plus 0,01 sur les deux fichiers ; lecture du témoin identique à S11.
- E2E `llm_transfo_film` et `llm_loop`, routes simulées : document à **42 couches** (critère de la story), choix grisé avec la mémoire manquante, téléchargement proposé, retour au 350M.

## Non essayé

PC cible de 16 Go, Linux, macOS, premier chargement à disque froid, modèle actif et grand modèle ensemble, `use_mmap=False` hors du banc, MiniCPM5 2B avec le lecteur de S11.

## À trancher par Anaël

1. **Grand modèle** : la fiche prend Granite 4.2 3B, alors que la story donnait MiniCPM5 2B par défaut.
2. **Ministral 3 3B** : une copie corrigée tient tous les critères [M], mais elle n'est publiée nulle part. Mesurer une autre conversion demande un nouvel accord de téléchargement (environ 2 Go).
