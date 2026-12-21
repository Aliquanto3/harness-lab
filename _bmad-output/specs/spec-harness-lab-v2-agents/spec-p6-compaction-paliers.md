---
title: P6 - Compaction par paliers, retrait des anciens résultats d'outils et résumé en sections
status: review
lot: P
story: P6
date: 2026-12-21
---

# P6 - Compaction par paliers, retrait des anciens résultats d'outils et résumé en sections

## Décisions
1. `session/compaction.py` : `clear_tool_results(exchanges, keep, marker, count) -> Cleared` est pure (aucune I/O). Elle remplace par le marqueur (« [résultat retiré : N tokens] », `session.compaction.marker`) le contenu des étapes `role: tool` de genre `tool_result` des échanges plus anciens que les `keep` derniers ; une documentation (`tool_catalog`), un corps de skill, un résumé, un résultat vide, déjà retiré (`cleared`) ou plus court que son marqueur restent. L'étape retirée garde ses autres clés, perd `compressed_from` et reçoit `cleared` (ses tokens). `clear_plan` dit si le choix s'applique (`too_few`, `no_tool_results`). Noms stables pour P7 : `CLEAR_TOOL_RESULTS`, `ALL_STRATEGIES`, `Cleared`, `clear_plan`, `sectioned`, `AppSession.set_auto_clear`, `AUTO_CLEAR = "short_memory.auto_clear"`, `POST /api/intentions/auto_clear`.
2. `STRATEGIES` garde les deux stratégies qui retirent des échanges (cartes de débordement, `compaction_plan`, `on_overflow` des cas d'agent) ; `ALL_STRATEGIES` y ajoute le retrait, que `/api/intentions/compact` accepte hors débordement. Au débordement, la carte n'offre pas le retrait (refus `compact_stale`) : le texte « anciens résultats d'outils » reste sous « Autres stratégies ».
3. `compaction_state` porte un troisième choix, `clear_tool_results`, avec `count` (résultats retirés), `kept`, `saved_tokens` (estimation `chars_per_token`) et, grisé, sa raison écrite. Le front actuel l'ignore ; P7 l'affiche en tête.
4. Option `short_memory.auto_clear` (BrickOption de la carte Mémoire courte), décochée au lancement et à la réinitialisation (décision 8). Cochée, au début d'un tour dont la jauge de l'aperçu atteint `[context] clear_ratio` (0,6, borné à 0,05..0,95), le retrait est fait avant le premier appel, dans le tour, et `history_compacted` le dit (« retrait automatique : la jauge était à N %, seuil 60 % »). Le rejeu du tour est gardé. Brique éteinte : l'option est grisée par la raison de la brique (`markParentOff`), et rien ne se fait.
5. Le retrait met `_cache_cause = clear_tool_results` : nouvelle valeur de `PrefixCause`, avec ses textes (`session.prefix.causes`, `main.orch.prefix_causes`). L'acceptation disait « cause compaction » : une cause propre dit ce qui a changé.
6. `gauge()` reçoit `clear_ratio` ; la session l'émet dans `context_rendered`, `context_preview`, `context_reconciled` et le rendu du résumé.
7. Résumé en sections : les prompts `prompts/compaction.md` (fr, en, de) demandent « ## Objectif / Décisions / Faits établis / À faire » ; `sectioned` complète un résumé sans ces titres (tout sous le premier) ou à qui il en manque (ajoutés à la fin avec « Rien à signaler. »). Le reste de la compaction ne change pas.
8. `agent_eval/draft.py` ignore un `history_compacted` de retrait pour `on_overflow` (sinon un retrait automatique pendant le renvoi en ferait une valeur hors de son Literal).

## Critères
- Retrait demandé : `history_compacted` (stratégie, tokens avant et après, `removed_turn_ids` vide), ni tour ni `model_call_started`, le prochain appel trace `prefix_not_reused` cause `clear_tool_results`, le contexte rendu montre trois marqueurs et deux résultats entiers (`tests/test_clear_tool_results.py`).
- Option cochée et jauge au-dessus du seuil : retrait avant le premier appel, journalisé dans le tour ; décochée, ou jauge sous le seuil, ou mémoire courte éteinte : rien (même fichier).
- Résumé : quatre titres dans la langue de la séance, fr, en, de (même fichier) ; `tests/test_compaction.py` réaligné (résumé en sections, troisième choix grisé).

## Reports
- Affichage dans « Compacter ▾ », jauge à deux repères, note « cache perdu » de l'option : P7.
- Offrir le retrait sur la carte de débordement (calcul `fits` avec l'historique allégé) et comme `on_overflow` d'un cas d'agent : non fait, à décider avec P7.
- Le marqueur compte les tokens par l'estimation `chars_per_token`, pas par le tokenizer du modèle.

## Revue

### Passe 1 (2026-12-21, SHA revu 95619613, CI absente)
Branche rebasée sur origin/main 633052e2 (v2.7.0, sans conflit) ; branche non poussée, pas de CI de branche sur ce SHA.
- Rejeté · medium · second avis 1 (`_auto_clear` jamais remis à False au reset ni au scénario) : `reset()` et `launch_scenario()` passent par `_reconfigure` → `_apply_launch_config`, qui le remet à False ; couvert par `test_the_option_is_unticked_by_default_and_set_by_its_route` (reset) et `test_a_scenario_unticks_the_option_and_undoing_a_reset_ticks_it_again[scenario]`.
- Rejeté · medium · second avis 2 (résumé tronqué complété par « Rien à signaler. ») : un appel coupé à `compaction_max_tokens` rend `_ModelOutput("limit")` sans texte (chemins local et cloud) ; `_summarize` renvoie alors `limit`, la compaction échoue et l'historique reste. Aucun résumé tronqué n'arrive à `sectioned` ; prouvé par `test_a_summary_cut_at_its_bound_is_never_sectioned_nor_kept`.
- Important · low-medium · second avis 3 (titre cherché par sous-chaîne dans tout le texte) : corrigé, un titre ne compte que sur sa propre ligne (`##`, `**…:**` ou `Titre:` acceptés) ; test `test_a_title_counts_only_on_a_line_of_its_own`.
- Nit · low · second avis 4 (critère 1 de `stories.yaml` dit « cause compaction », le code émet `clear_tool_results`) : gardé (décision 5, plus juste : la cause dit ce qui a changé, valeur ajoutée à `PrefixCause` avec ses textes fr/en/de). **À amender par Anaël** : le critère 1 de l'entrée P6 de `stories.yaml` doit dire « cause `clear_tool_results` ».
- Important · low-medium · second avis 5 (`agent_eval/draft.py` : un retrait posait `history.compacted` et la note « compacted ») : corrigé, un `history_compacted` de stratégie `clear_tool_results` est ignoré (le brouillon ne garde aucun résultat d'outil) ; tests `test_clearing_the_old_tool_results_keeps_the_history_without_a_note`, `test_a_clearing_between_an_overflow_and_its_resend_is_not_its_strategy`.
- Nit · low · second avis 6 (`replayGone` sans test) : reporté à P7. Le serveur factice des E2E ne produit pas de résultat d'outil assez long pour un retrait automatique ; côté session, `test_the_automatic_clearing_runs_before_the_first_call_only_when_ticked` vérifie que le retrait automatique porte le `turn_id` du tour et garde `_last`, et le retrait du menu `turn_id` nul. Vérification à faire avec P7 : retrait automatique dans un tour, puis « Rejouer » actif dans la Vue humain.
- Nit · low · second avis 7 (`setOption` envoyait toute option de `short_memory` vers `/auto_clear`) : corrigé, seul l'id `short_memory.auto_clear` y va ; un autre id ne poste rien et redessine la carte.
- Nit · low · second avis 8 (`clear_tool_results(keep=0)` effaçait le dernier échange) : corrigé, `keep` borné à 1 dans la fonction ; test réaligné `test_keep_zero_or_less_still_keeps_the_last_exchange_whole`.
- Nit · low · revue : « Annuler » une réinitialisation ne rendait pas l'option cochée (`_auto_clear` absent de `undo.ATTRS`), et la fin d'un run de cas d'agent la laissait décochée (`CaseConfigSnapshot`) : corrigé (attribut ajouté aux deux) ; test `…[undo]`.
- Complexité : 0 constat (`clear_tool_results` linéaire en étapes, appelée une fois par tour et par `compaction_state`).
