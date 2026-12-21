---
id: SPEC-J16-comparer-variantes
status: review
story: J16 (lot J, cadrage AM-12d, § 4 bis) ; dépend de J14 (port Compressor, `compression_choice`, `compression_variants`) et J7
---

# J16 : vue « Comparer » des variantes de compression

## Objectif
Dans la carte de la brique Compression, un bouton « Comparer » passe le même texte par chaque variante (règles, surprise, résumé) et affiche les colonnes côte à côte. Aucune modale : le panneau s'ouvre dans la carte. La variante active de la brique ne change jamais.

## Contrat de l'intention
`POST /api/intentions/compression_compare {only?: [variante], confirm_cloud?: bool}` (classe b, `idle` seulement, sinon 409 avec la raison de la séance). Sans modèle chargé : 409 (raison existante). Réponse :
`{source_kind: "tool"|"example", source_text, chars, active_text, columns: [...]}` ; une colonne : `id`, `label_text`, `active` (la variante de la brique), `state` (`done`, `unavailable`, `confirm`, `error`), `reason_text` (grisée ou en erreur), `notice_text` (cloud), `text` (texte obtenu), `rows` : `[{label_text, value_text}]` (tokens avant → après, taux, durée, RAM ajoutée, et coût réel d'une variante cloud).
- `only` : ne rejouer que ces variantes (le bouton « Envoyer et comparer » du résumé cloud ne renvoie que lui) ; absent : les trois.

## Texte comparé
Le dernier résultat d'outil (ou extrait RAG) que l'étape de compression a vu (`_compare_source`, vidé avec la conversation), sinon `compare_example_text` de `content/compression.yaml` (+ `en`, `de`) : un journal de serveur assez long pour dépasser `compression.min_chars`.

## Variantes
Réutilise J14 sans la dupliquer : `variant_states()` (disponibilité, raison de grisage), `_variant_compressor` et `_engine_lent` (copie transitoire de l'état du moteur), `estimate_usd` / `cost_text` (coût). Règles : le compresseur chargé s'il l'est, sinon un Headroom temporaire (budget vérifié, fermé après) ; sa raison de grisage vient de `variant_states()`.
Mesures : tokens par `_count_tokens` (comme l'étape), durée `monotonic`, RAM ajoutée = écart de `process_rss()` autour de la colonne (jamais négatif). Un échec (AD-16) = colonne `error` avec sa raison, le texte d'origine.

## Cloud : rien ne part sans rappel
Résumé avec un LLM cloud : sans `confirm_cloud` la colonne est `confirm` : `notice_text` dit « part vers <fournisseur> (<hébergement>) », le nombre de caractères et le coût estimé (prix déclarés, sinon « prix non déclaré »). Aucun appel n'est fait. Le bouton envoie ensuite `only: ["abstractive"], confirm_cloud: true`. Le coût réel de l'appel s'ajoute au total de séance (`record_spend`).

## La variante active n'a pas changé
La comparaison n'écrit jamais `settings.json`, n'appelle ni `select_other_model` ni `_release_compressor`, ne remplace pas `self._compressor`. Pendant le calcul la séance est en état `llm_lab` (comme l'atelier LLM : refus hors `idle`, « Arrêter » entendu), rendue à `idle` à la fin. Test : variante, réglage et compresseur chargé identiques avant et après.

## Textes
`compression.compare.*` dans `content/messages.yaml` (+ `en`, `de`) ; texte d'exemple dans `content/compression.yaml`. Le front affiche les textes de la réponse.

## Fichiers et tests
`session/compression_compare.py` (nouveau, hérité par `AppSession`), `session/app_session.py` (source retenue, carte), `web/app.py`, `web/static/app.js` (+ style), `content/compression.yaml`, `content/messages.yaml`, surcouches, `changes/J16.md`.
`tests/test_compression_compare.py` (nouveau : critères 1 et 2, refus hors `idle`, variante active inchangée, aucun appel cloud sans confirmation, échec d'une colonne), E2E `compression` étendu (comparer, 1280 × 720) et `other_models`.
