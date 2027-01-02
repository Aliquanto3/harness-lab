---
title: "S11 : Transformation avec le texte de l'apprenant"
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

Fiche relue le 2026-12-29 avant le code. Code après S5, S9 et S10 : relire leur code fusionné. **[M]** : mesuré le 2026-12-29 ; **[S]** : supposé.

## Intent

Dans « 28 fois » et « Le film », « Essayer avec mon texte » lit les couches du témoin sur le texte de l'Entrée, 64 tokens au plus. Les pas 1, 2, 3 et 5 gardent les phrases mesurées.

## Mesures

PC de développement (Windows 11, 8 fils), llama-cpp-python 0.3.35, témoin Q8_0, prototypes hors dépôt.

| Mesure [M] | Résultat |
|---|---|
| Lecture de 20 tokens ; de 64 tokens | 0,4 s ; 0,6 s (pire passage : 0,9 s) |
| Premier clic, en plus (sha256, chargement, en-tête, contexte) | 0,6 s |
| Mémoire après les essais (second contexte et lectures) | +102 Mo de RSS, +194 Mo de mémoire privée |
| Softmax des 57 lectures d'un bloc | pic de +136 à +169 Mo : une position à la fois |
| Dernière lecture contre sortie du moteur de S3, 12 textes | 0,02 point au plus |
| Trois phrases contre `llm_transformation.json` | 840 candidats, aucun texte différent, 0,0005 au plus |
| 20 ouvertures et fermetures du contexte | pas de fuite ; le témoin répond comme avant |
| Sans `flash_attn` coupé | `kq_soft_max` absent |
| `cb_eval` rend `False` | question (`ask`) : tenseur sauté, le calcul continue ; valeur : calcul arrêté. **`llama_decode` rend 0 dans les deux cas** |
| Sonde : mini-modèle `granite`, 3 couches, Q8_0, 48 Ko, processus enfant | 1,0 à 1,2 s, 50 Mo de RSS |
| Contrôle à 1 point, mini-modèle aux poids faibles (sortie à 0,8 % au plus) | **une lecture fausse passe** (0,16 point au plus) |
| Même contrôle, poids forts (sortie à 63 %) | juste : 0,03 point ; trois lectures fausses : 22 à 34 points |

## Moteur : `models/layer_reader.py`

1. **Il partage le modèle de S3** : second contexte par `llama_init_from_model(engine._llm.model, …)`, avec ses propres paramètres : `cb_eval`, `LLAMA_FLASH_ATTN_TYPE_DISABLED`, `n_ctx` 128, `n_batch` et `n_ubatch` 64, fils du témoin. `LlamaCppEngine`, `llama_context_default_params` et le cache de S3 ne changent pas. Moteur sans `_llm` : fonction indisponible.
2. **Le contexte vit le temps d'une lecture**, sous `Witness.lease()`. `finally` : `llama_free`, puis seulement l'abandon du rappel ctypes, dont la référence est gardée jusque-là. `Witness.release` attend le bail et `AppSession.close` attend `_executor` : le modèle ne se ferme jamais sous un contexte ouvert.
3. **Poids lus par `ggml-base`**, livré avec llama-cpp-python : `gguf_*`, `dequantize_row_*`, `ggml_bf16_to_fp32_row`, `ggml_fp16_to_fp32_row`. Table lue par `seek` et `read`, 4 096 lignes à la fois, ni projetée ni dépliée entière. `output.weight` s'il existe, sinon `token_embd.weight`.
4. **Arrondi à 8 bits de S2** (`as_engine_input`) avant la multiplication ; type de poids inconnu : refus nommé. Le script de S2 ne change pas, un test compare les deux.
5. **Rappel** : tenseurs lus par `ggml_nbytes`, sans recopier `ggml_tensor`. Une exception ou un arrêt est noté, et le rappel rend ensuite `False` à chaque appel. Après `llama_decode`, dans l'ordre : exception, jeton d'arrêt, code, puis présence de **tous** les tenseurs attendus. Un code 0 ne prouve rien.
6. Couches, têtes, largeur, epsilon et échelles viennent du fichier (échelle absente : 1). Aucun 28, 56 ou 57 dans le code ni dans les textes.

## Contrôle

- **À l'ouverture du pas** (« 28 fois » ou film), une sonde dans un **processus enfant** (`python -m harness_lab.models.layer_probe`, garde réseau comme `probe.py`), sans charger le témoin : lecture complète d'un mini-modèle livré, `models/layer_probe.gguf`, puis en-tête et type de poids du fichier du témoin s'il est là. Elle voit un champ, un symbole, un nom de tenseur ou une structure changés ; un plantage natif tue l'enfant, pas l'application. Le critère « interface changée, bouton grisé à l'ouverture » est tenu.
- `GET /api/llm_lab/transformation/check` rend `{available, reason_text, token_limit}`. Une seule sonde à la fois ; résultat gardé en mémoire par version de llama-cpp-python et (taille, date) du fichier. Pendant la sonde, bouton grisé, « Vérification du moteur… ». Au-delà de 30 s : grisé avec sa raison, non gardé, refait à la prochaine ouverture. Témoin absent : `lab_state().witness` prime, avec son téléchargement.
- **Mini-modèle** : écrit par `make_tiny_gguf.py` étendu (architecture `granite`, 3 couches, échelles différentes de 1, Q8_0, poids forts), même fichier pour les tests. Sa sortie dépasse 50 %, sinon le contrôle à 1 point ne prouve rien. Ajouter son exception au `.gitignore`, qui écarte `*.gguf` (hatchling le suit aussi).
- **Au premier clic après le chargement** : lecture de la première phrase de `llm_transformation.json` sur le vrai fichier. **À chaque lecture**, même contrôle : toutes les couches, attention totale à 1 (0,01 près), valeurs finies, dernière lecture à 1 point au plus de la sortie sur tout le vocabulaire. Échec : rien n'est affiché, bouton grisé pour ce fichier jusqu'au redémarrage.
- **Limites** : sur une sortie plate (« Bonjour », 2 %), ce contrôle est faible, d'où la phrase de référence. Il ne prouve pas les lectures intermédiaires : le test `model` les compare au JSON.

## Contrat

- `POST /api/intentions/llm_layers` `{text}` (1 à 2 000 caractères) rend `{request_id}`. 409 et `detail` pour ce qui se sait avant le calcul : séance occupée, témoin absent ou refusé, contrôle déjà en échec. Mémoire refusée, chargement ou contrôle raté pendant le travail : `llm_layers_ended` en `error`.
- Ids : `_step_context(engine, …, text, [])`, ceux de la Sortie, texte non rogné.
- Événement `llm_layers_ended` : `request_id`, `status` (`completed`, `cancelled`, `limit`, `error`), `duration_ms`, `token_count`, `message_text`, `figures_text`. **Ni le texte, ni ses tokens, ni les lectures** dans le journal, les logs ou un message d'erreur.
- `GET /api/llm_lab/transformation/text` : dernière lecture réussie, en mémoire seulement ; 404 sinon. Effacée à la remise à zéro ; une lecture ratée ou arrêtée garde la précédente.
- **Document** : celui de S2 avec `live: true` et une phrase, construit sans `complete()` de S9, qui exige `key_layers`. `film_groups` : les 5 premiers candidats de la sortie, clés `t1` à `t5`. `answer` : le premier. Vides : `country_tokens`, `city_tokens`, `phases`, `key_layers`, `similarity` ; `hidden: null`. `look` : `null` si celui de S9 lève (moins de 3 tokens).
- `output` vient des logits du moteur. Calculés par la session (AD-1), par id de token, sur `after_compute` : `settled`, première couche depuis laquelle `answer` reste en tête jusqu'à la fin (`null` si la dernière lecture en met un autre en tête, cas d'une quasi-égalité), et `lead_changes`, changements de tête d'une couche à la suivante.

## Mémoire et concurrence

- Emplacement `LLM_LAYERS`, 200 Mo, accordé puis rendu en `finally`. `check_component` est appelé sous le bail, par le fil qui le tient : `release` y rend `False`, le témoin n'est pas libéré pour sa propre lecture, et le refus dit les chiffres.
- Chemin de `llm_step` : `_lab_begin`, état `llm_lab`, `_executor`. `_lab_begin` sans candidats efface `_lab_top` : garder ceux de la Sortie. Les autres chargements attendent le bail (5 s) ou sont refusés.
- « Arrêter » : jeton lu dans le rappel et entre deux blocs de poids. Onglet quitté : la lecture finit, la page ignore un `request_id` étranger et relit la route `GET` au retour.

## Écran

- À côté des pays, « Essayer avec mon texte », puis « Mon texte » pressé. Un pays ou un autre pas ramène à la phrase mesurée ; la lecture est gardée. `phrase()` et `measures` passent par une source unique ; étiquette, `source_text` et `other_text_text` ont leur variante « calculé sur ce PC, à {heure}, dans {modèle} ».
- **Pour S10** : barres lues dans `film_groups`, ralentis dans `key_layers` s'il y en a, longueur dans `film.length`. Clé sans texte : le mot du modèle.
- Texte de l'Entrée changé : une ligne cite le texte lu et propose de relire. Tokens ajoutés dans la Sortie : une ligne dit qu'ils ne sont pas lus.
- **Aucune conclusion** [M : « Le chat dort sur le » finit sur « blog » à 3 %]. Le mot de tête à la sortie et sa probabilité ; « en tête depuis la couche {settled} », « seulement à la dernière couche », ou rien si `null` ; le nombre de changements. Toujours la note : ces lectures avant la fin sont ajoutées par la page, souvent sans rapport avec le texte, et ne disent pas ce que le modèle « pense ». Ni couche décisive, ni tranches, ni ralenti, ni « bonne réponse ».

## Cas de bord

65 tokens : `limit`, avec le compte et la limite, jamais de coupe ; 64 passe. 1 ou 2 tokens, espace seul : lecture sans trait. Caractère coupé, blancs, code : `readable` de S9. `<|end_of_text|>` : découpé comme dans la Sortie. Témoin libéré entre deux clics : rechargé. Fichier remplacé : contrôle refait.

## Tests

- `test_layer_reader.py`, **vrai moteur en CI, sans téléchargement**, sur le mini-modèle : sortie au-dessus de 50 %, écart de 1 point au plus, 7 lectures, 1, 2, 64 et 65 tokens, arrêt puis nouvelle lecture, exception dans le rappel, contexte fermé, blocs de tailles différentes, type refusé, dossier accentué. **Le contrôle échoue** avec une échelle fausse, l'avant-dernière couche, ou la table d'un autre fichier (abîmer le fichier commun changerait aussi le moteur et ne prouverait rien).
- Interface changée, doublure de llama-cpp-python ou ggml seulement : champ ou symbole absent, nom de tenseur changé ; enfant qui meurt ou dépasse le délai. Raison exacte, phrases mesurées servies, témoin non chargé.
- `test_llm_witness.py`, `test_llm_transformation.py` : contrat, 409, mémoire refusée en chiffres, 404, lecture précédente gardée, `settled` (dont `null`) et `lead_changes` aux bornes, texte sentinelle absent du journal et des logs.
- Test `model` : trois phrases égales au JSON à 0,01 près ; 20 tokens, 28 lectures, `output` égal à `llm_step` à 1 point près.
- E2E, routes simulées, dans `llm_transfo_film` et `llm_loop` : document à **3 couches**, bouton grisé avec raison, retour au pays, texte modifié ; clair, sombre, projection, 390 px, clavier.

## Pour S24 et non essayé

- S24 ajoute le porteur du grand modèle, un champ `model`, ses coûts et un mini-modèle par architecture admise. Une couche sans attention ou une lecture finale différente échoue au contrôle au lieu d'afficher du faux. 42 couches : 85 lectures, durée à mesurer.
- Non essayé : Linux, macOS (`.so`, `.dylib`), PC cible, autres poids que Q8_0, Q6_K et BF16. La sonde ne couvre pas un plantage propre au vrai fichier ; `uv.lock` fige la version.

## Réalisation (2026-12-29)

- `models/layer_reader.py` (lecture), `models/layer_probe.py` et `layer_probe.gguf` (enfant), `session/llm_layers.py` (`LayerLab` : contrôle, mémoire, document), `llm-transfo.js` (`source()` : mesures ou lecture de l'apprenant).
- **`look: null`** : le film tel que S10 l'a livré aurait échoué. Le geste « regarder » s'affiche sans trait et dit pourquoi (`mine.no_arc_text`).

### Écarts à la fiche

- `check` rend aussi `read` : une lecture est gardée. La page la relit au retour sans provoquer de 404, et l'oublie après une remise à zéro.
- Les métadonnées du GGUF passent par `gguf_meta.read_metadata`, déjà dans le projet, et non par `gguf_get_val_*`, dont un mauvais type arrête le processus. `ggml-base` donne l'emplacement et le type des tables, et les déplie.
- Chaque position du film porte `lead`, la barre du token de tête par son id : deux tokens peuvent se lire pareil (caractère coupé).
- `model` ne porte que ce que la page lit (id, nom, couches, têtes, largeur, vocabulaire).
- L'enfant est lancé par `extras.run_program`, qui l'arrête avec l'application et sur « Arrêter ». Une requête sans contrôle préalable le lance d'abord.
- Passer directement de « 28 fois » au « Film » garde « Mon texte » ; tout autre pas ramène à la phrase mesurée.
- Une échelle d'entrée fausse ne changerait que la position de départ, hors du contrôle à 1 point : seul le test `model` la compare.
- Un fichier modifié sous un témoin chargé : refus sans blocage durable, la lecture repart une fois le témoin rechargé.
- Les mots du modèle ne sont pas traduits sur le texte de l'apprenant : la liste `words` est faite pour les phrases mesurées.
- La Sortie écrit un demi-caractère « ⟨E8⟩ », la Transformation « (caractère incomplet) », comme pour les phrases mesurées.
- `source_text` : « Rien n'est calculé en direct pour elles » remplace « ici », devenu faux à côté du bouton.

## Revue

### Passe 1 (2026-12-29, SHA revu 001249bf, CI verte)

Base à jour. **[M]** : exécuté pendant la revue.

- **Important**, medium (revue) : la règle CSS `.llm-transfo-nav` avait disparu, « Précédent » et « Suivant » étaient collés dans les six pas. Corrigé (règle rétablie, contrôle E2E).
- **Important**, medium (second avis 8) : plusieurs demandes en attente pendant une sonde trop longue en relançaient chacune une de 30 s, au-delà des 45 s de la page, qui disait « injoignable ». Corrigé : celles qui attendaient reçoivent la réponse de la sonde arrêtée ; test.
- **Important**, medium (second avis 3) : témoin tenu par un autre programme, absent ou tronqué classé « moteur changé », bouton grisé jusqu'au redémarrage. Corrigé : code `unreadable`, raison propre, réessayé à la prochaine ouverture ; `MemoryError` devient `context`. Enfant qui répond `ok` puis meurt en fermant : `crashed`. Tests.
- **Important**, low (revue) : après une première lecture refusée, une lecture retrouvée ensuite (autre onglet) pouvait mettre ses mots sous « Mesuré à l'avance ». Corrigé (`wanted` remis à faux) ; E2E.
- **Important**, low (second avis 5) : en allemand, « Sie haben oft nichts mit dem Text zu tun » se lisait « Vous n'avez… ». Corrigé : « Diese Lesungen ».
- **Nit**, low (revue) : « a changé depuis son chargement (changed) ». Corrigé : le détail technique est retiré de cette phrase.
- **Nit** (second avis 1) : le test `model` hors CI suit la règle du dépôt ; rejoué ici, vert [M]. Manque réel : en CI, rien ne prouvait les lectures intermédiaires. Ajouté : le « calculer » des trois couches du mini-modèle refait depuis le fichier, sans llama.cpp (écart de 0,7 à 1,7 % [M], 5 % admis).
- **Nit**, low (second avis 6 et 7) : chemin accentué joué dans l'enfant ; l'arrêt prouvé par un enfant qui écrit et cesse d'écrire ; 422 vérifié sans le texte. Corrigés. Livraison du `.gguf` : présent dans la roue construite [M], pas de test ajouté.
- Rejeté (second avis 2) : la dernière lecture reste montrée si le contrôle échoue ensuite. C'est le contrat (« une lecture ratée ou arrêtée garde la précédente ») : elle a passé son contrôle, et la page dit « calculées sur ce PC, à {heure} » et le fichier, jamais « en direct ».
- Rejeté (second avis 4) : `probe_argv` remplace un processus, frontière externe ; le vrai enfant est joué par la route et par `test_layer_reader.py`.
- Vérifié sans défaut : rappel et tampons ctypes gardés jusqu'à `llama_free`, exceptions du rappel rendues après le calcul ; `release` demandé par un autre fil et `close` à quatre moments d'une lecture sur le vrai témoin, sans blocage (1,4 s au plus) ni plantage ; mémoire stable sur 12 lectures (1 148 à 1 150 Mo), 617 Mo après libération [M] ; texte absent du journal, des logs et du 422.
- Complexité : 0 constat.
- Reporté : macOS (pas de CI : aucune roue llama-cpp-python sur cet index) et PC cible, à vérifier à la recette.
- **Pour S24** : `Weights` et `read_layers` inchangés. Nouveau code `unreadable` (sonde), `{detail}` retiré de `layers.file`.
