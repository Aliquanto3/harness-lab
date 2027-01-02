---
id: SPEC-J16-comparer-variantes
status: review
story: J16 (lot J, cadrage AM-12d, § 4 bis) ; dépend de J14 (port Compressor, `compression_choice`, `compression_variants`) et J7
---

# J16 : vue « Comparer » des variantes de compression

## Objectif
Dans la carte de la brique Compression, un bouton « Comparer » passe le même texte par chaque variante (règles, surprise, résumé) et affiche les colonnes côte à côte. Aucune modale : le panneau s'ouvre dans la carte. La variante active de la brique ne change jamais.

## Contrat de l'intention
`POST /api/intentions/compression_compare {only?: [variante], confirm_cloud?: bool, text_id?: str}` (classe b, `idle` seulement, sinon 409 avec la raison de la séance). Sans modèle chargé : 409 (raison existante). Réponse :
`{source_kind: "tool"|"example", source_text, chars, text_id, active_text, columns: [...]}` ; une colonne : `id`, `label_text`, `active` (la variante de la brique), `state` (`done`, `unavailable`, `confirm`, `error`), `reason_text` (grisée ou en erreur), `notice_text` (cloud), `text` (texte obtenu), `rows` : `[{label_text, value_text}]` (tokens avant → après, taux, durée, RAM ajoutée, et coût réel d'une variante cloud).
- `only` : ne rejouer que ces variantes (le bouton « Envoyer et comparer » du résumé cloud ne renvoie que lui) ; absent : les trois.

## Texte comparé
Le dernier résultat d'outil (ou extrait RAG) que l'étape de compression a vu (`_compare_source`, vidé avec la conversation), sinon `compare_example_text` de `content/compression.yaml` (+ `en`, `de`) : un journal de serveur assez long pour dépasser `compression.min_chars`.

## Variantes
Réutilise J14 sans la dupliquer : `variant_states()` (disponibilité, raison de grisage), `_variant_compressor` et `_engine_lent` (copie transitoire de l'état du moteur), `estimate_usd` / `cost_text` (coût). Règles : le compresseur chargé s'il l'est, sinon un Headroom temporaire (budget vérifié, fermé après) ; sa raison de grisage vient de `variant_states()`.
Mesures : tokens par `_count_tokens` (comme l'étape), durée `monotonic`, RAM ajoutée = écart de `process_rss()` autour de la colonne (jamais négatif). Un échec (AD-16) = colonne `error` avec sa raison, le texte d'origine.

## Cloud : rien ne part sans rappel
Résumé avec un LLM cloud : sans `confirm_cloud` la colonne est `confirm` : `notice_text` dit « part vers <fournisseur> (<hébergement>) », le nombre de caractères et le coût estimé (prix déclarés, sinon « prix non déclaré »). Aucun appel n'est fait. Le bouton envoie ensuite `only: ["abstractive"], confirm_cloud: true, text_id` : l'accord vaut pour le texte montré (empreinte `text_id` de la réponse) ; texte changé depuis ou empreinte absente, la colonne redit le rappel pour le nouveau texte et rien ne part. Le coût réel de l'appel s'ajoute au total de séance une seule fois, par `run_call` (même si la variante s'arrête ou échoue après l'appel) ; la colonne le lit dans `_turn_costs`.

## La variante active n'a pas changé
La comparaison n'écrit jamais `settings.json`, n'appelle ni `select_other_model` ni `_release_compressor`, ne remplace pas `self._compressor`. Pendant le calcul la séance est en état `llm_lab` (comme l'atelier LLM : refus hors `idle`, « Arrêter » entendu), rendue à `idle` à la fin. Test : variante, réglage et compresseur chargé identiques avant et après.

## Textes
`compression.compare.*` dans `content/messages.yaml` (+ `en`, `de`) ; texte d'exemple dans `content/compression.yaml`. Le front affiche les textes de la réponse.

## Fichiers et tests
`session/compression_compare.py` (nouveau, hérité par `AppSession`), `session/app_session.py` (source retenue, carte), `web/app.py`, `web/static/app.js` (+ style), `content/compression.yaml`, `content/messages.yaml`, surcouches, `changes/J16.md`.
`tests/test_compression_compare.py` (nouveau : critères 1 et 2, refus hors `idle`, variante active inchangée, aucun appel cloud sans confirmation, échec d'une colonne), E2E `compression` étendu (comparer, 1280 × 720) et `other_models`.

## Revue

### Passe 1 (2026-12-21, SHA revu 21217cd9, CI absente : branche empilée sur J14, non poussée)
- Important, high, revue (second avis n° 1 requalifié) : corrigé. Le second avis disait la dépense perdue ; c'était l'inverse : `run_call` enregistre déjà le coût de chaque appel cloud (`record_spend`, chemins normal et d'erreur), et `_compare_one` l'enregistrait une seconde fois : toute comparaison cloud comptait double au total de séance (prouvé : `calls == 2`). Le second `record_spend` est retiré ; `_turn_costs` n'est plus lu que pour « Coût réel ». Tests : `test_a_confirmed_cloud_call_is_counted_once_in_the_session_spend`, `test_a_billed_call_whose_summary_is_refused_still_counts_its_cost` (appel payé puis résumé refusé : compté une fois).
- Important, medium, second avis n° 2 : corrigé. L'accord est lié au texte montré : la réponse porte `text_id` (empreinte SHA-256 du texte comparé), « Envoyer et comparer » le renvoie ; empreinte absente ou différente (un tour a changé la source), la colonne redit le rappel pour le nouveau texte et rien ne part. Le front remplace alors le panneau au lieu de fusionner. Test : `test_the_agreement_holds_for_the_text_shown_only` (séance et intention).
- Nit, info, second avis n° 11 : corrigé. Les captures 01b, 01c, 01d, 48a, 48b sont rendues à leur état de J14.
- Nit, low, second avis n° 3 : corrigé. `_emit_state()` passe dans le `try` : la séance revient à `idle` même s'il échoue.
- Nit, low, second avis n° 4 : corrigé. Un texte obtenu vide est une colonne `error` (« Cette variante n'a rendu aucun texte. ») et non « 100 % de moins » ; clé `compression.compare.empty` (fr, en, de). Test : `test_a_variant_that_gives_back_no_text_is_an_error_not_a_full_gain`.
- Nit, low, second avis n° 5 : corrigé. `_lab_top` (distribution de la dernière génération de l'atelier LLM) est gardé à travers `_lab_begin`. Test : `test_comparing_keeps_the_llm_screen_s_last_distribution`.
- Nit, low, second avis n° 6 : corrigé. Pendant que la carte charge Headroom (`_compression_loading`), la colonne des règles est refusée avec la raison de chargement au lieu de charger un second Headroom à côté. Test : `test_the_rules_are_refused_while_the_card_loads_headroom`.
- Nit, low, second avis n° 7 : corrigé. Les colonnes sont vérifiées (chiffres et texte, ou raison écrite) et « Envoyer et comparer » est joué contre le faux fournisseur local de l'E2E : un seul appel, le résumé chiffré, les autres colonnes gardées. Le clic sur « Comparer » ne tient plus une poignée détachée par le redessin de la carte (échec « Element is not attached » de la première exécution).
- Constat d'exécution : `other_models` a échoué deux fois enchaîné après `compression` (onglets du diagnostic, `#models-panel-llm` masqué), à deux endroits différents ; seul, il passe sur la base J14 (53/53) comme sur J16 (53/53) : instabilité de charge, non attribuée à la story.
- Nit, low, second avis n° 8 : corrigé (tests ajoutés : dépense, appel payé puis refusé, Headroom temporaire en échec fermé, état et `_turn_costs` rendus après exception : `test_a_failing_temporary_headroom_is_closed_and_the_state_put_back`). L'arrêt pendant un appel cloud n'a pas de test dédié : la dépense passe par `run_call` (couverte par les tests FinOps de `test_cloud`).
- Nit, low, second avis n° 9 : rejeté. « brique » est un terme du glossaire (`content/glossary.yaml`) employé dans toute l'interface, pas du jargon de code.
- Nit, low, second avis n° 10 : corrigé. `store.compressionCompare` est vidé à `conversation_cleared`, `harness_reset` et `model_load_started`.
- Nit, low, écart déclaré par le dev : reporté. Pendant la comparaison la séance est en `llm_lab` (texte d'occupation « Atelier LLM ») ; gêne faible (quelques secondes, le panneau dit « Comparaison en cours »), un état dédié `compression_compare` serait plus juste : à faire si l'élève le remarque.
- Info, second avis n° 12-13 : confirmés (aucun verrou tenu pendant le calcul ; rien ne part au cloud sans `confirm_cloud` ; variante active inchangée).

### Passe 2 (2026-12-21, SHA revu 58b15931, CI verte)
Périmètre : `git diff 58d45cee..58b15931` (correctifs de la passe 1), branche rebasée sur origin/main 6af62d70.
- Vérifié, correctif passe 1 n° 1 (coût) : tient. Seul `run_call` (`ended`, tous les chemins : fin, arrêt, erreur après une sortie) appelle `record_spend` pour un appel cloud ; un arrêt pendant `pace` n'envoie rien et ne compte rien ; `_compare_one` ne l'appelle plus. Les seuls lecteurs de `_turn_costs` sont la fin de tour (`_turn_cost`, réinitialisé au début de chaque tour) et la colonne : le `del` du `finally` ne retire que la tranche de la comparaison, hors tour, jamais du total de séance (registre `_spend`).
- Vérifié, correctif passe 1 n° 2 (accord lié au texte) : tient. `confirm = confirm and text_id == shown_id` côté séance ; la route transmet `text_id` (défaut `None`) : `confirm_cloud` sans empreinte ne part jamais (test séance et route). Le front renvoie `result.text_id` et remplace le panneau quand l'empreinte diffère.
- Vérifié, Nit de la passe 1 : `_emit_state` dans le `try`, clé `compression.compare.empty` (fr, en, de), `_lab_top` gardé, règles refusées pendant `_compression_loading`, store vidé aux trois événements, E2E « Envoyer et comparer » ; les captures 01b à 48b sont identiques à origin/main, la 24b montre bien la carte J16 (surprise grisée avec sa raison, résumé chiffré).
- Nit, low, revue : non corrigé. Empreinte différente, le panneau remplacé n'a plus que la colonne du résumé (réponse `only: ["abstractive"]`) : les colonnes règles et surprise disparaissent jusqu'au prochain « Comparer ». Conforme à la fiche, gêne faible.
Tests : `test_compression_compare.py`, `test_compression_variants.py`, `test_compression.py`, `test_web_app.py` (125 réussis, 5 ignorés), contrôle rapide vert.
