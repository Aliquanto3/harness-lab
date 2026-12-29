---
title: "S24 : Transformation avec un modèle plus grand, selon le PC"
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md', '_bmad-output/implementation-artifacts/spec-s11-texte-apprenant.md', '_bmad-output/implementation-artifacts/rapport-modeles-texte-apprenant.md']
---

Mesures, fiche et code faits (voir « Réalisation »). Écrite sur S11 à 001249bf, réalignée sur 8720bb28. **[M]** : mesuré le 2026-12-29 ; **[S]** : supposé.

## Intent

Pour « Essayer avec mon texte » seulement, une liste propose Granite 4.0 350M (par défaut), un modèle moyen et un grand. Les phrases mesurées et les autres parties de l'Atelier restent au témoin.

## Modèles retenus

| Sans mmap, réglage retenu | Moyen : Granite 4.0 1B | Grand : Granite 4.2 3B (choix d'Anaël) |
|---|---|---|
| Fichier Q4_K_M, Apache-2.0 | 1 023 645 440 octets | 2 244 011 552 octets |
| Couches ; lectures du film [M] | 40 ; 81 | 40 ; 81 |
| Lecture de 20 / 64 tokens [M] | 0,81 / 1,07 s | 1,04 / 1,62 s |
| Chargement ; sha256, fichier en cache disque [M] | 1,1 ; 0,7 s | 2,0 ; 1,4 s |
| Tokens/s, lecture active [M] | 30,0 | 14,8 |
| Pic de RSS ajouté (avec mmap) [M] | 1 252 (1 920) Mo | 2 432 (3 745) Mo |
| Pic de mémoire privée (avec mmap) [M] | 1 796 (1 488) Mo | 2 953 (2 267) Mo |

Tous les critères d'admission sont tenus. Écartés : Ministral 3 3B (le moteur refuse le fichier de Mistral), MiniCPM5 2B (un seul grand modèle ; non revérifié). Adresses, révisions et sha256 : `CANDIDATES` de `tools/bench/larger_layer_model_bench.py`. Raisons : rapport.

## Déclaration

- `[[llm_lab.layer_models]]`, après la marque de fin du bloc `[llm_lab.witness]`, que le script de S2 réécrit. Champs de `ModelFiles`, plus `cost_mb` et `share_mb`. L'ordre du fichier est celui de l'écran. Ids uniques et différents du témoin ; une entrée invalide est écartée avec sa raison, sans bloquer l'autre ni le témoin (modèle : `_rag_lab_models`). « Deux au plus » se vérifie par un test sur le fichier livré.
- `cost_mb` 1 400 et 2 700 (pics de RSS sans mmap, arrondis au-dessus), `share_mb` 1 100 et 2 200 (RSS du modèle chargé, 1 174 et 2 337 [M], arrondie au-dessous). Le registre pèse la RSS : ces coûts ne valent qu'avec `use_mmap=False`. À refaire dans l'application sur le PC cible **[S]**.
- **1B** : `load_path` à la racine, le fichier de l'installateur, toujours proposé comme modèle de conversation. Téléchargé d'ici, il le devient aussi, et sans choix mémorisé il peut changer le démarrage : le dire près du bouton. **3B** : `llm_lab/granite-4.2-3b-Q4_K_M.gguf` ; `discovery.py` ignore le dossier `llm_lab/`, comme `embedding/`.
- `REVIEW.md` : `config.py` (validation), textes fr, en, de. `other_models.py` ne change pas : la page n'y montre pas le témoin, et un GGUF `granite` n'y est pas « non déclaré ».

## Porteur et lecture

1. **Une instance de `Witness` par modèle** : déclaration, emplacement (`llm_lab.layer_model.<id>`), coût, part et `use_mmap` au constructeur ; valeurs du témoin par défaut. Fichier vérifié, `loaded_key` et bail restent ainsi propres à chaque modèle. Changer de choix ne charge rien. L'autre grand modèle n'est libéré que si la mémoire manque.
2. **`LayerLab` reçoit le porteur à chaque appel** (`check`, `read`, `known_failure`). Clé des résultats : version de llama-cpp-python, id du modèle, (taille, date) du fichier : un échec du 3B ne grise ni le 1B ni le témoin. `_ready` reste lié au moteur chargé.
3. **`use_mmap=False`** : paramètre optionnel de `LlamaCppEngine`, `True` par défaut. La session ne le passe à la fabrique que pour ces modèles : témoin, moteur du Harnais et doublures de test inchangés.
4. `llm_layers` et `_witness_begin` prennent le porteur choisi : témoin absent, le 1B se lit quand même. `lease(cancel=None)` : arrêt vu avant le sha256, avant le chargement et après. `_run_layers` rend alors `cancelled`, jamais `error`. `layer_reader.py` ne change pas : il a lu les deux fichiers tel quel [M]. Phrase de référence de S11 : sortie à 92 % et 90 % [M].

## Sonde

- `layer_probe.gguf` est `granite`, comme les deux modèles : il suffit. Ajout : si `general.architecture` du fichier diffère de celle du mini-modèle, refus nommé, rien n'est chargé. Pas de table d'architectures tant qu'il n'y en a qu'une. Non couvert : table séparée (`output.weight`), poids Q6_K, têtes groupées. Le contrôle à chaque lecture et le test `model` les couvrent.

## Mémoire

- `LoadRegistry` : `release_witness` devient une **liste ordonnée de modèles libérables, grands d'abord, témoin ensuite**, mémoire relue après chaque libération. À reprendre partout où le témoin est seul nommé : `_without(witness=False)`, `make_room`, `check_component`, et dans `app_session.py` `_make_room` (« aucun libérable chargé »), le dépassement du CAG et `close`.
- **`base_with_witness` devient l'ensemble des libérables présents** quand la base du modèle actif a été mesurée ; `release` en retire la part de chacun. Sinon, la base d'un modèle actif chargé après le 3B compte encore le 3B une fois libéré, et un changement de modèle est refusé à tort (vérifié sur le registre actuel).
- Le modèle actif n'est jamais libéré pour un grand modèle. La lecture garde `LLM_LAYERS` et ses 200 Mo : pic de mémoire privée de 147 à 150 Mo [M], et elle tient dans le coût déjà accordé (1 174 + 200 et 2 337 + 200).
- **Refus** : `HarnessLab sans aucun libérable + coût − budget`, arrondi au Mo supérieur : « il manque {n} Mo », avec le conseil existant. Il passe avant « absent » : aucun téléchargement n'est proposé pour un modèle qui ne tiendrait pas. Le message actuel (`component_refused`) compte encore les libérables : il ne convient pas.
- **Sur 16 Go** (budget de 4 096 Mo au plus) : le 3B passe si HarnessLab, modèle actif compris, pèse 1 396 Mo au plus. Avec Qwen3.5-2B actif (fichier de 1,3 Go), il sera sans doute grisé **[S]** ; le 1B passe jusqu'à 2 696 Mo.
- Le budget est calculé une fois, au lancement : la mémoire prise ensuite par un autre logiciel n'est pas vue, comme pour tous les modèles de HarnessLab. Pas de seconde règle ici.

## Contrat

- `POST /api/intentions/llm_layers` `{text, model?}` ; `GET …/transformation/check?model=`. Absent : témoin, comportement de S11. Id inconnu : 422, sans chargement.
- `lab_state().layer_models` : les grands modèles seulement, chacun de la forme de `witness` (`state`, `reason_text`, `size_mb`, `license`, `download`…). `refused` : mémoire, fichier abîmé, ou contrôle déjà raté. La page met `witness` en tête.
- `llm_layers_ended` ajoute `model` (id). Toujours ni texte, ni tokens, ni lectures dans le journal ou les logs.
- **Quel modèle a produit la lecture** : `model`, `file` et `sha256` du document, remplis par le porteur qui a lu ; l'écran les lit là, jamais dans le choix en cours.
- **Téléchargement** : cible `llm_layers:<id>` dans `_download_target`, route et bouton existants, taille et licence écrites. Adresse épinglée, hôtes, taille, sha256, place disque et arrêt : `download_model` et `download_files`, inchangés, sans jeton. Jamais lancé par un choix dans la liste.
- **Cas de bord** : 1B actif dans le Harnais **et** choisi ici : deux exemplaires, comptés deux fois. Pas de partage. Fichier remplacé, abîmé ou retiré ; deux onglets avec deux choix : chaque requête porte le sien, la dernière lecture réussie est gardée avec son modèle. Une ville peut arriver plus tôt ou plus tard que dans le témoin : aucune conclusion ajoutée, règles d'écran de S11.

## Écran

- Un groupe de boutons (`choices()`), pas un `<select>` : une option grisée doit pouvoir dire sa raison au clavier. **Le choix vit dans la page seule** ; rechargement ou remise à zéro : 350M. Choix bloqué pendant une lecture.
- `layer_models` est relu avec `witness` (`refreshWitness`), à l'ouverture du pas et après chaque refus. **Retour à Granite 350M, raison écrite**, dès que le choix n'est plus `ready` ni `loaded`, ou que son contrôle échoue ; jamais pour une séance occupée, et sans relire tout seul.
- Choix changé après une lecture : elle reste affichée avec son modèle, « Lire le texte de l'étape 1 » apparaît aussi si `reading.model.id` diffère du choix.
- **Premier clic** (état `ready`) : « vérifie et charge {modele} : une dizaine de secondes, plus si le disque est lent ». Somme des mesures : 5 s pour le 1B, 7 à 8 s pour le 3B, fichier en cache **[S]**. Pas d'événement par étape. « Arrêter » : un sha256 ou un chargement commencé finit, puis l'arrêt s'applique.
- Textes qui disent « modèle témoin » en dur, à doubler avec {modele} dans les trois langues : `mine.tag_text`, `source_text`, `running_text` ; `session.llm_lab.witness.*` ; `layers.file`, et `layers.unreadable` qu'ajoute la revue de S11. Aucun 28, 40, 57 ni 81 en dur : « {couches} fois » et le film lisent déjà `model.layers` et `film.length`. Vérifier à 40 couches le sélecteur et le film, à 390 px et au clavier.

## Tests

- `test_llm_layers.py`, `test_llm_witness.py` : vrai moteur sur `layer_probe.gguf`, copié et déclaré comme second modèle dans `tmp_path`, RSS fournie par le test. 422, ordre de libération, base du modèle actif après la libération d'un grand modèle, « il manque » aux bornes (0 et 1 Mo), mémoire qui baisse entre l'état et le clic, échec de l'un sans effet sur l'autre, témoin absent, `model` du document, arrêt après le sha256 et après le chargement, `use_mmap` passé aux seuls grands modèles, architecture différente refusée. Déclaration : id double, entrée invalide. `test_discovery.py` : 1B toujours proposé, 3B jamais.
- Marqués `model`, hors CI : trois capitales et `max_gap` au plus 0,01 sur les deux fichiers ; pics de RSS sous les coûts ; lecture du témoin identique à S11.
- E2E `llm_transfo_film` et `llm_loop`, routes simulées : document à 40 couches, choix grisé avec la mémoire manquante, téléchargement proposé, retour au 350M. `tools/e2e/launch_app.py` remplace `Witness.status` et `_load` pour toute la classe : limiter ce faux moteur au témoin.

## Le grand modèle : décision d'Anaël du 2026-12-29

**Granite 4.2 3B est le grand modèle.** Aucun autre fichier de Ministral 3 3B ne sera essayé.

La story donnait MiniCPM5 2B. **Granite 4.2 3B** : rédaction 84 contre 69 (notes reprises, non rejouées), réponse dès la couche 36 sur 40 ; couches, mémoire et débit mesurés avec le lecteur de S11. **MiniCPM5 2B** : fichier de 1,56 Go, environ 1 900 Mo de coût **[S]**, donc proposé plus souvent sur 16 Go ; 18 tokens/s contre 14,8 (mesures différentes) ; réponse à la dernière couche seulement.

- **Granite 4.2 3B** : le critère 2 de la story (« 42 couches ») devient ici : « Given un modèle admis de 40 couches, When on lance « Essayer avec mon texte », Then le pas « 40 fois » et le film disent et montrent 40 couches. »
- **MiniCPM5 2B** : écarté. Il faudrait le mesurer avec le banc et ajouter un mini-modèle `llama` à la sonde.

**Ministral 3 3B** : écarté. Une copie corrigée tient les critères [M], mais n'est publiée nulle part.

**Non essayé** : PC cible de 16 Go, Linux, macOS, disque froid, modèle actif et grand modèle ensemble, `use_mmap=False` hors du banc, MiniCPM5 2B avec le lecteur de S11.

## Réalisation (2026-12-29)

- `config.llm_layer_models`, `Witness(model=…)`, `LayerLab` sans porteur propre, `LoadRegistry.releasable`, `shortfall` et `release_while`, `layer_probe` (architecture), écran dans `llm-transfo.js`.
- **Base du modèle actif** : le test `test_the_active_model_can_change_after_a_large_reading` échoue avec l'ancienne règle (« Changement refusé », alors que le modèle tient) et passe avec la nouvelle [M].

### Mesures dans l'application [M]

PC de développement, fichier en cache disque, routes HTTP, Granite 4.0 1B actif, budget de 6 000 Mo. Mémoire : RSS de HarnessLab et de ses enfants.

| Granite 4.2 3B | Durée | RSS |
|---|---|---|
| Avant | | 1 834 Mo |
| Contrôle du moteur, une fois | 1,2 s | |
| Premier clic (sha256, chargement, phrase de référence, 10 tokens) | 7,0 s | pic de 4 258 Mo (+2 424) |
| Lecture suivante, 10 puis 40 tokens | 1,2 puis 1,5 s | 4 182 Mo ensuite |
| Libération (sans modèle actif) | | 116 avant, 2 469 chargé, 134 après |

Au budget de 4 096 Mo avec le même modèle actif, le 3B est grisé : « il manque 433 Mo ». Cela confirme la supposition sur les PC de 16 Go.

### Écarts à la fiche

- **Liste repliée** (`<details>`, « Modèle : Granite 4.0 350M ») : dépliée d'office, elle portait le film à 922 px sur un écran de 768. Les raisons et les téléchargements se lisent en l'ouvrant.
- Un modèle absent ne se choisit pas : il est grisé, avec sa raison et son bouton de téléchargement.
- Message allemand du témoin absent raccourci, pour la même hauteur.
- Pendant son propre chargement, un grand modèle reste `ready` : sa mémoire partielle ferait sinon croire à un manque.
- « 28 fois » dans les boutons des pas suit le modèle montré ; S11 ne le mettait pas à jour.
- Une entrée invalide de `[[llm_lab.layer_models]]` est dite dans le log, pas à l'écran.
- Remise à zéro : le choix revient au 350M, avec ou sans lecture gardée (corrigé en revue de code).
- La part rendue est comptée à 2 200 Mo pour environ 2 335 mesurés : le registre peut surestimer HarnessLab de 135 Mo au plus dans la base du modèle actif, comme pour le témoin.

### Restes de S11, faits

- Fichier verrouillé ou abîmé entre le contrôle et la lecture : `unreadable`. `.llm-transfo-nav` n'a plus qu'une règle. Deux tests attendent un état, plus une durée.

### Non essayé

- PC cible de 16 Go, disque froid, Linux, macOS, vrai téléchargement des deux fichiers.

## Revue

### Revue de la fiche (2026-12-29, SHA revu 68865e19, branche sans PR ni CI)

- **Important**, corrigés : chiffres du tableau pris avec mmap alors que le réglage retenu est sans ; base mémoire et `make_room` liées au seul témoin ; « il manque » faux avec le message actuel ; 3B sans doute grisé sur 16 Go avec le modèle recommandé, non dit ; témoin absent bloquant le 1B ; faux témoin des E2E étendu aux grands modèles ; premier clic sans texte prévu ; comparaison avec MiniCPM5 sans la mémoire ni le débit sans mmap.
- **Simplifié** : un porteur par modèle, choix gardé par la page, `size_class`, `architecture`, `missing_mb` et table de sondes retirés, page Modèles inchangée. Complexité : 0 constat.

### Passe 1 (2026-12-29, SHA revu bb504926, CI verte sur e276564c, avant la fusion de Z4)

- **Important**, low, second avis, corrigé : le registre parcourait ses places pendant que le worker les modifie (« dictionary changed size during iteration » sur `GET /api/llm_lab`). Copie avant parcours ; le nouveau test échoue 3 fois sur 3 sans elle.
- **Important**, low, revue, corrigé : la remise à zéro gardait le grand modèle choisi quand aucune lecture n'était gardée, contre la fiche. La page suit `harness_reset`.
- **Nit**, second avis, rejeté : liste masquée si le témoin est absent. Un témoin non téléchargé garde son id, la liste reste affichée ; elle ne se masque que si `[llm_lab.witness]` est retirée ou invalide, faute de choix par défaut à montrer.
- **Nit**, second avis, corrigé : `shortfall` passait par une place qui n'existe jamais.
- **Nit**, second avis, rejeté, test ajouté : l'échec d'un téléchargement s'affiche bien sur la ligne du modèle. `harness_error` porte le contexte `llm` et la cible du modèle (test de session), la page l'écrit sur cette ligne seulement (E2E).
- **Nit**, second avis, corrigé en partie : `_same_architecture` n'est plus remplacée. Gardés : `probe_argv`, qui lance un vrai processus enfant (frontière externe), et `file_sha256`, un espion qui exécute la vraie fonction.
- **Nit**, corrigé : refus d'ouverture par ggml classé `unreadable`, sans test jusqu'ici ; raison du retour au 350M gardée dans l'ancienne langue après un changement de langue.
- **Nit**, accepté : surestimation de 135 Mo au plus, du côté prudent. Déclaration invalide dite dans le log seulement : la fiche ne demandait pas l'écran, et le fichier est livré.
- **Vérifié, sans constat** : la mention du 1B comme modèle de démarrage est à côté du bouton, avant le clic. Le nom du modèle vient du document lu, jamais du choix de l'onglet.
- **Mémoire, vrais fichiers [M]**, Granite 4.0 1B actif et témoin chargé : à 4 096 Mo, 3B refusé (« il manque 437 Mo »), rien n'est libéré ; à 4 700 Mo, le témoin part, pic de 4 230 Mo, puis le 3B part quand le témoin revient. Budget jamais dépassé.
- Complexité : 0 constat.
