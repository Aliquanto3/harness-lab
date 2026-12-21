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
| Mémoire | 98 Mo (budget COMPRESSOR) | 0 : le SLM déjà chargé, fenêtres de 192 tokens (jamais `logits_all` sur `n_ctx`) | 0 : le LLM actif |
| Durée | ~0 s | lente en CPU (banc J13 : 10 s sur 2 000 car., à remesurer sur le PC cible) | une génération par texte |
| Coût | aucun | aucun | local : aucun ; cloud : un appel par texte |
- **Surprise** : taux gardé 0,7 (le banc a trouvé 0,5 trop dur) ; les mots qui portent un chiffre et les sigles en majuscules sont gardés entiers (banc : « 06 07 08 » devenait « est6781 »). Le premier token de chaque fenêtre est toujours gardé. Les probabilités viennent de `LlamaCppEngine.window_surprisals` (batch bas niveau, logits demandés pour chaque token de la fenêtre).
- **Résumé** : `content/prompts/compression_summary.md` (consigne : moitié moins de mots, garder nombres, noms et identifiants), sortie bornée (`compaction_max_tokens`), même chemin d'appel que le résumé de compaction (rendu, jauge, trace, coût cloud compté par `run_call`).
- **Échec** (AD-16) : une variante qui lève (LLM en erreur, réponse vide, moteur sans probabilités) laisse le texte d'origine et écrit la raison dans l'étape (`session.compression.text_failed`) et un `harness_error` ; le tour continue.
- **Budget** : slot COMPRESSOR inchangé pour les règles ; surprise et résumé n'ajoutent rien (0 octet vérifié, pas de refus possible). Le moteur du SLM est prêté pendant l'étape : l'état du contexte principal est copié puis remis (`_save_main_state`, `_lab_restore`), comme pour le sous-agent.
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
