---
title: "S11 : Transformation avec le texte de l'apprenant"
type: 'feature'
created: '2026-12-29'
status: 'draft'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

Fiche à relire avant le code. Code après S5, S9 et S10. **[M]** : mesuré le 2026-12-29 ; **[S]** : supposé.

## Intent

Dans « 28 fois » et « Le film », « Essayer avec mon texte » lit les couches du témoin sur le texte de l'Entrée, 64 tokens au plus. Les pas 1, 2, 3 et 5 gardent les phrases mesurées.

## Mesures

PC de développement (Windows 11, 8 fils, d'autres agents actifs), llama-cpp-python 0.3.35, témoin Q8_0. Prototype hors dépôt.

| Mesure [M] | Résultat |
|---|---|
| Lecture de 20 tokens : calcul + 57 lectures | 80 à 104 ms + 275 à 285 ms |
| Lecture de 64 tokens | 235 à 285 ms + 299 à 326 ms (pire passage : 0,9 s) |
| Premier clic, en plus | sha256 241 ms, chargement 292 ms, en-tête 32 ms, contexte 9 ms |
| Mémoire du second contexte | +19 Mo de RSS, +88 Mo de mémoire privée |
| Pic pendant une lecture | +40 à +77 Mo de RSS ; total après essais : +102 Mo de RSS, +194 Mo de mémoire privée |
| Même essai, softmax des 57 lectures d'un bloc | pic de +136 à +169 Mo : faire une position à la fois |
| Charger un second modèle à la place | +476 Mo de RSS |
| Dernière lecture contre sortie du moteur de S3, 12 textes | 0,02 point au plus (Q8_0) ; Q4_K_M 0,0001 et BF16 0,07 sur 7 textes |
| Trois phrases relues contre `llm_transformation.json` | 840 candidats, 0 texte différent, écart de 0,0005 au plus |
| 20 ouvertures et fermetures du contexte | pas de fuite ; le témoin répond comme avant |
| Sans `flash_attn` coupé | `kq_soft_max` absent : la coupure est nécessaire |
| `cb_eval` qui rend `False` | calcul interrompu, mais **`llama_decode` rend 0** |
| Mini-modèle fabriqué (3 couches, 517 Ko), dossier accentué | lu, écart de 0,0008 point |

## Moteur : `models/layer_reader.py`

1. **Il partage le modèle de S3.** `open_reader(engine, path)` crée un second contexte sur le modèle déjà chargé (`engine._llm.model`) par `llama_init_from_model` : ses propres paramètres, `cb_eval`, `LLAMA_FLASH_ATTN_TYPE_DISABLED`, `n_ctx` 128 (256 en pratique [M]), `n_ubatch` 64, fils du témoin. `LlamaCppEngine` et `llama_context_default_params` ne changent pas ; le cache de S3 n'est pas touché. Moteur sans `_llm` : fonction indisponible.
2. **Le contexte vit le temps d'une lecture**, sous `Witness.lease()`, fermé en `finally`. Rien à ajouter à `Witness.release`.
3. **Poids lus par `ggml-base`**, livré avec llama-cpp-python : `gguf_*` pour l'en-tête, `dequantize_row_*`, `ggml_bf16_to_fp32_row` et `ggml_fp16_to_fp32_row` pour les lignes. La table est lue par `seek` et `read`, 4 096 lignes à la fois, jamais projetée en mémoire ni dépliée entière. `output.weight` s'il existe, sinon `token_embd.weight`.
4. **Arrondi à 8 bits de S2** (`as_engine_input`) avant la multiplication : blocs de 32 (Q8_0) ou 256 (types K). Type inconnu : refus nommé. Le script de S2 n'est pas modifié ; un test compare les deux.
5. Lire les tenseurs par `ggml_nbytes`, sans recopier la structure `ggml_tensor`. Dans le rappel, attraper toute exception et la relever après le calcul.
6. `block_count`, têtes, largeur, epsilon, `logit_scale` et `embedding_scale` viennent du fichier : aucun 28, 56 ou 57 dans le code ni dans les textes.

**Pour S24** : `open_reader` prend tout moteur en process et son fichier. S24 ajoute le porteur du grand modèle, un champ `model` à l'intention et ses coûts. Un modèle à la lecture finale différente (Gemma, par exemple [S]) échoue au contrôle au lieu d'afficher du faux.

## Contrôle

- **À l'ouverture de la page, sans modèle** : `cb_eval` dans `llama_context_params._fields_`, symboles présents, en-tête lisible, type de poids connu. Résultat gardé par (taille, date) du fichier.
- **Au premier clic après le chargement** : lecture de la première phrase de `llm_transformation.json`. Toutes les couches annoncées doivent être là, chaque attention totaliser 1 à 0,01 près, et la dernière lecture être à 1 point au plus de la sortie, sur tout le vocabulaire.
- **À chaque lecture**, le même contrôle, sans coût : les logits réels sont là. Échec : rien n'est affiché, le bouton se grise pour ce fichier jusqu'au redémarrage.
- **Limite** : un nom de tenseur changé ne se voit qu'au premier clic, car le voir à l'ouverture obligerait à charger le modèle. Le contrôle ne prouve pas les lectures intermédiaires ; le test `model` les compare au JSON.

## Contrat

- `POST /api/intentions/llm_layers` `{text}` (1 à 2 000 caractères) rend `{request_id}` ; 409 et `detail` comme `llm_step` (séance occupée, témoin absent ou refusé, contrôle en échec).
- Ids : `_step_context(engine, …, text, [])`, donc exactement ceux de la Sortie, même texte non rogné.
- Événement `llm_layers_ended` : `request_id`, `status` (`completed`, `cancelled`, `limit`, `error`), `duration_ms`, `token_count`, `message_text`, `figures_text`. Il ne porte pas les lectures : le journal reste court.
- `GET /api/llm_lab/transformation/text` : la dernière lecture réussie, en mémoire de la séance ; 404 sinon. Remise à zéro de la séance : effacée. Une lecture ratée ou arrêtée garde la précédente.
- `lab_state().layers` : `{available, reason_text, token_limit}`. Témoin absent : `lab_state().witness` prime, avec son téléchargement.

**Données** : le document de S2, avec `live: true` et une seule entrée dans `phrases`.
- Mêmes champs : `model`, `file`, `llama_cpp_python`, `date`, `tokens`, `layers[]` (`attention`, `after_look`, `after_compute`, `numbers`, `look`), `output`, `answer`, `answer_output`, `film[]` (`groups`, `others`, `top`).
- `film_groups` : les 5 premiers candidats de la sortie, clés `t1` à `t5`, à la place des villes.
- Sans objet : `country_tokens` et `city_tokens` vides, `hidden: null`, `phases: []`, `key_layers: {}`, `similarity: {}`.
- En plus, calculés par la session (AD-1) : `settled`, la couche depuis laquelle le mot final reste en tête, et `lead_changes`, le nombre de changements de tête d'une couche à l'autre.
- `output` vient des logits du moteur, pas de la lecture.
- `look` de S9 échoue sous 3 tokens : `null` dans ce cas, et aucun trait.

## Mémoire et concurrence

- Emplacement `LLM_LAYERS` de `LoadRegistry`, 200 Mo (194 mesurés), accordé puis rendu à chaque lecture. `check_component` est appelé sous le bail : le témoin ne peut pas être libéré pour sa propre lecture, le refus dit les chiffres.
- Même chemin que `llm_step` : `_lab_begin`, état `llm_lab`, travail sur `_executor`. `_lab_begin` sans candidats efface `_lab_top` : garder ceux de la Sortie, qui n'a pas changé. Conversation, atelier et chargement de modèle s'excluent donc déjà ; les autres chargements attendent le bail (5 s) ou sont refusés.
- « Arrêter » : jeton lu dans le rappel et entre deux blocs de poids. Vérifier ce jeton **avant** le code de `llama_decode`, qui vaut 0 après un arrêt.
- Onglet quitté : la lecture finit seule. La page ignore un `request_id` qui n'est pas le sien. Au retour, elle relit la route `GET`.

## Écran

- Pas « 28 fois » et film : à côté des pays, « Essayer avec mon texte », puis « Mon texte » pressé. Choisir un pays ou un autre pas revient à la phrase mesurée ; la lecture est gardée.
- `phrase()` et `measures` de `llm-transfo.js` passent par une source unique, « mesurée » ou « mon texte ». L'étiquette « pas en direct », `source_text` et `other_text_text` ont leur variante : « calculé sur ce PC, à {heure}, dans {modèle} ».
- **Accroche pour S10** : le film lit ses barres dans `film_groups` (ordre et nombre), ses ralentis dans `key_layers` s'il y en a, et sa longueur dans `film.length`. Sans texte pour une clé, la barre porte le mot du modèle.
- Texte de l'Entrée changé depuis : une ligne cite le texte lu et propose de relire. Tokens ajoutés dans la Sortie : une ligne dit qu'ils ne sont pas compris dans la lecture.

**Honnêteté.** [M] Les lectures utiles des trois phrases ne se retrouvent pas partout : « Le chat dort sur le » finit sur « blog » à 3 %, « Bonjour » sur « , » à 2 %. L'écran ne donne que des faits, sans seuil ni verdict :
- le mot de tête à la sortie et sa probabilité, toujours en chiffres ;
- « en tête depuis la couche {settled} », ou « seulement à la dernière couche », et le nombre de changements ;
- toujours la même note : les lectures avant la fin sont ajoutées par la page, souvent sans rapport avec le texte, et ne disent pas ce que le modèle « pense » ;
- ni « couche décisive » (il faudrait cacher un mot), ni tranches « des villes arrivent », ni ralenti, ni « bonne réponse ».

## Cas de bord

- 65 tokens ou plus : `limit`, message avec le compte et la limite ; jamais de coupe silencieuse. 64 passe.
- 1 ou 2 tokens (« Bonjour » en fait 1), espace seul [M] : lecture affichée, sans trait.
- Caractère coupé, blancs, retours à la ligne, code : `readable` de S9. Deux tokens de même texte : clés `t1` à `t5`, jamais le texte.
- Texte spécial (`<|end_of_text|>`) : découpé comme dans la Sortie.
- Témoin libéré entre deux clics : rechargé. Fichier remplacé : signature différente, contrôle refait.
- Valeur non finie : contrôle en échec. Changement de langue : le document n'a aucun texte d'interface.

## Tests

- `tests/test_layer_reader.py`, **vrai moteur en CI, sans téléchargement** : mini-modèle écrit dans `tmp_path` par `tests/gguf_writer.py`, à étendre aux tenseurs. Écart de 1 point au plus, 3 couches donc 7 lectures, 1, 2, 64 et 65 tokens, arrêt puis nouvelle lecture, contexte fermé, blocs de tailles différentes au même résultat, type de poids refusé, dossier accentué, table des mots abîmée donc contrôle en échec.
- Interface changée : fausse bibliothèque sans `cb_eval` ou sans un symbole, frontière externe. Raison exacte, phrases mesurées toujours servies.
- `test_llm_witness.py`, `test_llm_transformation.py` : contrat, 409, mémoire refusée en chiffres, arrêt, 404, lecture précédente gardée, `settled` et `lead_changes` aux bornes, aucun nombre de couches en dur.
- Test `model` avec le témoin : les trois phrases redonnent le JSON à 0,01 près ; texte de 20 tokens, 28 lectures, `output` égal aux candidats de `llm_step` à 1 point près.
- E2E, dans `llm_transfo_film` et `llm_loop`, routes simulées comme `_LoopLab` : bouton, document à **3 couches**, bouton grisé avec raison, retour au pays, texte modifié ; clair, sombre, projection, 390 px, clavier.

## Non essayé

Linux, macOS (bibliothèques `.so` et `.dylib`, autres bits de calcul), PC cible, modèles de S24, poids autres que Q8_0, Q6_K et BF16. Un plantage natif ne se rattrape pas en Python : le contrôle sans modèle et la version figée dans `uv.lock` réduisent ce risque sans le supprimer.
