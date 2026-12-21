---
id: SPEC-J14-compression-variantes
status: review
story: J14 (lot J, cadrage AM-12b, § 4 bis) ; dépend de J6 (mécanisme `active_models`) et J13 (banc) ; contrat 3 du SPEC
---

# J14 : variantes de compression « surprise » et « résumé »

## Objectif
Deux compresseurs de plus au contrat `Compressor` (AD-22), à côté des règles de Headroom : **surprise** (le SLM chargé lit le texte sans générer, on retire les tokens les plus prévisibles) et **résumé** (le LLM actif réécrit plus court). Le choix est `active_models.compression` ∈ `rules` | `surprisal` | `abstractive` (défaut `rules`, comme avant).

## Contrat
- `POST /api/intentions/select_other_model {category: "compression", id}` (même intention que J5/J6, `idle` seulement). Id hors des trois : 422. Variante grisée : 409 avec la raison. Même id que l'actif : 200 sans écriture.
- Réglé à deux endroits, même intention : la carte de la brique Compression (trois boutons « Règles / Surprise / Résumé », raison écrite sous le bouton grisé) et l'onglet Autres modèles (trois cartes `compression:rules|surprisal|abstractive`, « Rendre actif »).
- Écriture `settings.json` (`SettingWrite(merge=True)`) comme J5 ; un `settings.json` illisible n'est jamais réécrit (le choix reste pour la séance, `_active_unsaved`). Id périmé dans le fichier : `rules` sert.
- Le choix vaut au prochain texte compressé ; la brique recharge son compresseur (sans modèle à charger : rien de plus en mémoire).

## Les trois variantes
| | Règles | Surprise | Résumé |
|---|---|---|---|
| Entrée | texte ≥ `compression.min_chars` | idem | idem |
| Sortie | Headroom (inchangé) | les tokens gardés, recollés tels quels (pas de réécriture) | texte réécrit par le LLM |
| Mémoire | 98 Mo (budget COMPRESSOR) | pas de modèle de plus : le SLM déjà chargé, fenêtres de 192 tokens (jamais `logits_all` sur `n_ctx`) ; copie transitoire de l'état du contexte (voir Budget) | pas de modèle de plus : le LLM actif ; en local, même copie transitoire |
| Durée | ~0 s | lente en CPU (banc J13 : 10 s sur 2 000 car., à remesurer sur le PC cible) ; arrêt du tour entendu entre deux fenêtres, au-delà de 120 s (`MAX_SECONDS`) le texte part tel quel avec sa raison | une génération par texte, bornée à `compaction_max_tokens` |
| Coût | aucun | aucun | local : aucun ; cloud : un appel par texte |
- **Surprise** : taux gardé 0,7 (le banc a trouvé 0,5 trop dur) ; les mots qui portent un chiffre et les sigles en majuscules sont gardés entiers (banc : « 06 07 08 » devenait « est6781 »). Le premier token de chaque fenêtre est toujours gardé. Les probabilités viennent de `LlamaCppEngine.window_surprisals` (batch bas niveau, logits demandés pour chaque token de la fenêtre).
- **Résumé** : `content/prompts/compression_summary.md` (consigne : moitié moins de mots, garder nombres, noms et identifiants), sortie bornée (`compaction_max_tokens`), même chemin d'appel que le résumé de compaction (rendu, jauge, trace, coût cloud compté par `run_call`).
- **Échec** (AD-16) : une variante qui lève (LLM en erreur, réponse vide, résumé coupé à sa limite `limit`, lecture au-delà de `MAX_SECONDS`, moteur sans probabilités) laisse le texte d'origine et écrit la raison sur le texte (`session.compression.text_failed`) ; un seul `harness_error` par tour (celui de l'appel quand le fournisseur ou le serveur a refusé, avec l'effet « le tour continue »), et après un appel en erreur les textes suivants du tour ne repartent pas (`compression.variants.skipped`). Un texte que la variante n'a pas raccourci dit pourquoi (`compression.variants.not_shorter`, tokens avant et après). Le tour continue.
- **Budget** : slot COMPRESSOR inchangé pour les règles ; surprise et résumé ne chargent aucun modèle (slot accordé à 0 octet, pas de refus possible). Mais le moteur du SLM est prêté pendant l'étape : l'état llama.cpp du contexte principal (son cache KV) est copié puis remis (`_save_main_state`, `_lab_restore`), copie transitoire hors budget, même mécanisme AD-11 que le sous-agent et les ateliers LLM, MCP et RAG. Taille mesurée sur `tiny-llama.gguf` : 4 513 octets pour 31 tokens en cache ; sur un vrai modèle elle croît avec les tokens en cache (à mesurer par Anaël, voir « À rejouer »). La copie n'est faite que si la variante lit vraiment avec le moteur (`uses_engine` faux pour une surprise grisée). Si la copie ou la remise échoue, l'appel suivant le dit (`prefix_not_reused`, cause `compression`, nouvelle cause du catalogue).
- **Serveurs** : llama-server et Ollama n'ont pas de copie d'état (`snapshot` absent) ; la surprise y est grisée, le résumé y passe : le contexte principal est relu à l'appel suivant, que la trace dit (`prefix_not_reused`, cause `compression`, « ce moteur ne sait pas sauvegarder l'état »).
- **Mode serveur (AD-29)** : `ServerPolicy` n'existe pas encore (lot I, I1). Quand elle arrivera, l'intention `select_other_model` de catégorie `compression` et le résumé cloud (un appel payant par texte) devront y avoir leur ligne (rôle minimal, coût).
- Étape du tour : `compression_started.compressor_text` et le titre nomment la variante (« Compression (surprise) », « Compression (résumé) » ; « Compression (Headroom) » reste pour les règles).

## Grisage
- **Surprise** : grisée avec raison si le LLM actif est cloud, servi par Ollama ou llama-server (probabilités du texte non vérifiées, banc J13 : à rejouer par Anaël), ou si aucun modèle n'est chargé. Seul le GGUF en processus la sert.
- **Résumé** : jamais grisé si un LLM est chargé. Cloud : la carte dit « chaque texte compressé part vers <fournisseur> (<hébergement>) » et le coût estimé par texte de 2 000 caractères (prix déclarés ; sans prix : « prix non déclaré »). Local : « reste sur le poste, aucun coût ».
- **Règles** : grisée seulement si Headroom manque (raison existante).
- Hors `idle` : boutons grisés avec la raison de la séance (`setUnavailable`).

## Décisions techniques (fiche)
1. Pas de second modèle : la surprise lit avec le moteur déjà chargé (le banc rechargeait un second `Llama`, ce que le produit ne fait pas) ; le « modèle de mesure » reste à J15.
2. Les compresseurs reçoivent un `engine_getter`, pas le moteur : un changement de modèle ne laisse aucune référence périmée ; la variante inutilisable avec le nouveau modèle échoue texte par texte avec sa raison (original gardé), la carte la dit.
3. Pur partagé : `keep_mask`, `windows`, `log_softmax_at` vivent dans `compression/surprisal.py` ; le banc les importe (une seule copie).
4. Taux et fenêtre : constantes du module (`KEEP_RATIO`, `WINDOW`), pas de clé de configuration neuve.
5. Aucune dépendance nouvelle (numpy vient avec llama-cpp-python, importé dans le moteur seulement).

## Fichiers et tests
`compression/surprisal.py`, `compression/abstractive.py` (nouveaux), `compression/port.py` (champs `CompressionContent`), `session/compression_choice.py` (choix, disponibilité, coût ; nouveau), `session/compression_variants.py` (la logique de session, héritée par `AppSession`) et `session/refused.py` (`SendRefused`, réexporté), `session/active_models.py` (catégorie), `session/app_session.py`, `models/engine.py` (`window_surprisals`), `models/other_models.py`, `web/app.py`, `web/static/app.js`, `other-models.js`, `content/compression.yaml`, `content/messages.yaml`, `content/prompts/compression_summary.md` + surcouches `en`, `de`, `changes/J14.md`.
`tests/test_compression_variants.py` (nouveau : faux moteur aux probabilités connues, faux LLM, trois critères), `tests/test_compression.py` et `tests/test_other_models.py` réalignés. E2E : `compression`, `other_models`. À rejouer par Anaël : surprise avec un vrai GGUF (`window_surprisals` n'a jamais tourné sur un modèle réel ici), durées sur le PC cible.

## Revue

### Passe 1 (2026-12-21, SHA revu 9030e3e1, CI absente : branche non poussée, CI sur PR seulement)
Base à jour (origin/main f59fe525, pas de rebase). La passe interrompue du matin (note du commit 9030e3e1) est remplacée par celle-ci. Les 11 constats du second avis sont confirmés et corrigés ; un douzième trouvé en lisant le code.

| # | Étiquette | Sévérité | Source | Constat | Suite |
|---|---|---|---|---|---|
| 1 | Important | medium | second avis | `_rewrite_text` acceptait le statut `limit` | corrigé : `limit` refusé avec sa raison (`compression.variants.cut`) ; un arrêt rend le texte tel quel sans erreur |
| 2 | Important | medium | second avis | surprise sans arrêt ni borne de durée entre fenêtres | corrigé : `stopped` (jeton du tour) lu avant chaque fenêtre, `MAX_SECONDS` = 120 s (`too_slow`) |
| 3 | Important | medium | second avis | `window_surprisals` jamais exécuté sur un vrai contexte llama.cpp | corrigé : test sur `tiny-llama.gguf` (forme, `inf` puis valeurs finies > 0, mêmes valeurs à la relecture, mémoire vide après, état rendu par snapshot/restore et cache réutilisé, fenêtre > `n_batch` refusée) |
| 4 | Important | medium | second avis | la fiche disait « 0 octet » : copie transitoire du cache KV oubliée | corrigé : fiche (Budget, Mémoire), mesure tiny-llama 4 513 octets / 31 tokens ; copie évitée quand la variante ne lit pas (`uses_engine` dynamique) |
| 5 | Important | low | second avis | pas de raison par texte quand le texte n'est pas raccourci | corrigé : `CompressionItem.unchanged_text` (chiffres avant/après), affiché par `app.js` à la place de la phrase de l'étape |
| 6 | Important | medium | second avis | plusieurs `harness_error` par tour (cloud : celui de l'appel plus celui de l'étape ; surprise : un par texte) | corrigé : un par tour, aucun doublon après un appel déjà tracé, effet « le tour continue » passé à l'appel (`error_effect`), textes suivants non renvoyés après un appel en erreur |
| 7 | Important | low | second avis | assertions trop larges (`pytest.raises(Exception)`, `saved and len(restored) >= 1`) | corrigé : `KeyedError` et clés exactes ; une copie, une remise, conversation tenue par le moteur avant lecture, préfixe réutilisé |
| 8 | Important | medium | second avis, complexité | regex `\S*\d\S*` quadratique (un mot de 200 000 octets sans chiffre : plus de 2 min, test tué) et `any()` pièces × spans | corrigé : un passage par mot (`\S+`, puis chiffre ou sigle dedans) et un balayage à deux index ; même résultat que l'ancienne regex sur trois textes mélangés, 200 000 octets en moins de 2 s |
| 9 | Important | low | second avis | en-tête du banc muet sur l'import de `harness_lab` | corrigé : en-tête et `commands` (première ligne `$env:HARNESS_LAB_DATA_DIR`) |
| 10 | Important | low | second avis | llama-server/Ollama sans copie d'état : rien dans la fiche | corrigé : note « Serveurs » ; la trace le dit (cause `compression`) |
| 11 | Nit | low | second avis | `ServerPolicy` absente du raisonnement | corrigé : note « Mode serveur (AD-29) » pour I1 |
| 12 | Important | high | revue | copie ou remise d'état en échec (ou moteur sans copie) : `_lab_restore(…, "compression")` posait une cause sans texte (`session.prefix.causes.compression` absent, `PrefixCause` sans elle : `MessageError` au premier appel du tour suivant) ; dans le tour, la trace accusait le sous-agent | corrigé : cause `compression` au catalogue, textes fr/en/de (messages, `ui.yaml`), cause du milieu de tour lue avant « sous-agent » ; test (restauration en échec) |

Complexité : 1 constat (n° 8).
Tests : `test_compression_variants.py` (38, dont 10 nouveaux, tous rouges sur le code d'avant), `test_engine_cache.py` (5, dont 1 nouveau), `test_compression.py`, `test_other_models.py`, `test_cache_gauge_texts.py`, `test_catalog_v2_agents.py`, `test_compression_variants_bench.py` verts ; garde-fous de textes ; contrôle rapide ; E2E `compression` et `other_models` (résultats dans le rapport de passe).
À rejouer par Anaël : la surprise sur un vrai GGUF (Qwen3.5-2B) et sa durée sur le PC cible ; la taille de la copie d'état pendant l'étape (trace `prefix_not_reused` absente = remise réussie) ; le résumé avec llama-server (contexte relu, cause `compression`).

### Passe 2 (2026-12-21, SHA revu 2bba38a3, CI en cours sur la PR : correctifs relus sur le code, tests ciblés verts localement)
Base : origin/main d8a70be0 (Z2 et Q10, rebase de l'orchestrateur sans conflit). Périmètre : `00fa7a1f..2bba38a3`, les correctifs de la passe 1.

| # | Étiquette | Sévérité | Source | Constat | Suite |
|---|---|---|---|---|---|
| 1-12 | — | — | revue | les 12 correctifs de la passe 1 tiennent : `limit` refusé, arrêt rendu tel quel ; `stopped` et `MAX_SECONDS` lus avant chaque fenêtre ; test tiny-llama exécuté (non sauté) ; fiche à jour ; `unchanged_text` affiché ; `error_effect` facultatif (aucun autre appelant de `_call_model` ne le passe, effet inchangé sinon) ; `protected_tokens` identique à l'ancienne regex sur 20 000 textes tirés au hasard (fuzz) ; cause `compression` lue au milieu du tour seulement quand une remise a échoué, les autres causes (compaction, rejeu, ateliers, sous-agent) gardent leur chemin | vérifié |
| 13 | Nit | low | revue | un arrêt pendant la surprise ou le résumé rend le texte tel quel, et l'étape affichait alors « Inchangé : le résultat (N tokens) n'est pas plus court… », chiffres faux pour un texte non lu | corrigé : pas de `unchanged_text` après un arrêt ; test |
| 14 | Nit | low | revue | un `ServerError` `UnsupportedArchitecture` pendant un résumé local pose encore le retour en arrière en attente (`_unsupported`) alors que l'effet affiché dit « le tour continue » | reporté : cas d'un modèle déjà actif qui ne se charge pas, sans effet réel ici |
| 15 | Nit | low | revue | « un seul `harness_error` par tour » s'applique aussi aux règles de Headroom (même `_compress_one`) | rejeté : comportement voulu, aucun test ne supposait l'ancien |

Complexité : 0 constat.
Tests : `test_compression_variants.py`, `test_compression.py`, `test_other_models.py`, `test_active_models.py`, `test_engine_cache.py` (143 verts, puis 144 avec le test ajouté) ; `test_subagent.py`, `test_cache_bilan.py`, `test_cache_gauge_texts.py`, `test_cloud.py`, `test_llm_lab.py`, `test_compaction.py`, `test_catalog_v2_agents.py`, `test_reasoning_budget.py` et garde-fous de textes. Pas d'E2E : aucun code d'interface modifié dans cette passe.
