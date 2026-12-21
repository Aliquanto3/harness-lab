---
title: P7 - Jauge à deux paliers et choix dans « Compacter ▾ »
status: review
lot: P
story: P7
date: 2026-12-21
---

# P7 - Jauge à deux paliers et choix dans « Compacter ▾ »

## Décisions
1. `context/window.py` : `gauge()` ajoute `gauge_tier` (`none`, `clear` dès `clear_ratio`, `near` dès `near_limit_ratio`) quand `clear_ratio` est donné, déclaré dans `ContextWindowPayload`. Le JS n'affiche que ce que la session dit.
2. Jauge : un repère en pointillé à `clear_ratio` près du repère plein de `near_limit_ratio` ; entre les deux, texte « Premier palier atteint (60 %) : … » avec le pictogramme `info` ; au second palier, le texte et le pictogramme `warn` existants.
3. « Compacter ▾ » : le retrait (`clear_tool_results`) passe en tête, avec `saved_tokens` de `compaction_state` (« Gain estimé : environ N tokens ») et sa raison grisée sinon ; en bas, l'option automatique (`short_memory.auto_clear`), cochable par la même route que la carte.
4. Jauge du cache : « · début du contexte relu » quand une cause de préfixe précède l'appel (moteur local seulement ; le faux fournisseur cloud n'en émet pas).
5. Le marqueur « [résultat retiré : N tokens] » vient de P6 : rien de plus côté Contexte LLM.

## Critères
- Jauge à 65 % : texte, pictogramme, deux repères ; retrait en tête de « Compacter ▾ » (E2E `clear_tool_results`).
- Retrait fait : marqueur dans le contexte rendu (E2E) ; palier testé aux bornes dans `tests/test_clear_tool_results.py`.

## Reports
- Jauge du cache « relue » vérifiée seulement avec un moteur local : à rejouer par Anaël avec llama-server.
- Retrait automatique dans un tour puis « Rejouer » (report de P6) : non rejoué ici.

## Revue

### Passe 1 (2026-12-21, SHA revu 01513013, CI absente)
Base : à jour d'`origin/main` (203aea1d), pas de rebase nécessaire. CI de branche non lancée (branche non poussée avant la revue) ; les tests ciblés et les E2E ont tourné en local.

- Important · medium · second avis 1 · corrigé : « Premier palier atteint (60 %) : les anciens résultats d'outils peuvent être retirés » ne suivait que le ratio ; à 65 % avec un seul échange la jauge promettait un retrait que « Compacter ▾ » grisait. La promesse n'est écrite que si le choix `clear_tool_results` de `compaction_state` est disponible, sinon « Premier palier atteint (60 %) » (`main.gauge.tier_clear_bare`, fr, en, de) ; E2E `clear_tool_results` vérifie l'absence de promesse.
- Important · low · second avis 5 · corrigé : « début du contexte relu » était faux pour `history`, `in_turn`, `clear_tool_results`… (le moteur relit à partir de l'écart, pas du début) et quand rien n'est relu (`again_tokens` nul). Le texte court dit maintenant « N tokens relus » (`main.orch.rows.again_tokens`, déjà traduit), seulement si `again_tokens > 0` ; clé `main.cache_gauge.prefix_reread` retirée. Même défaut dans le gain du menu (« Le moteur relira ensuite tout le contexte ») : « … le contexte à partir du premier résultat retiré » (fr, en, de).
- Important · medium · second avis 2 · corrigé en partie : le critère 2 (jauge du cache) est vérifié en mode local par `local_server` (`_compaction_cache` : texte court après fenêtre glissante et compaction, même chemin de code pour toute cause) ; la cause `clear_tool_results` est prouvée par `test_clearing_from_the_menu_calls_no_model_and_the_next_call_reads_again`. Le SKIP de `clear_tool_results` reste (faux fournisseur cloud) et renvoie au report ci-dessus (llama-server réel).
- Nit · low · second avis 3 · corrigé : fenêtre nulle ou réserve ≥ fenêtre → `near` (comme `near_limit`) ; `test_a_gauge_with_no_usable_room_stands_at_its_second_tier`.
- Nit · low · second avis 4 · corrigé : `gauge_tier == "none"` écrit en dur (historique allégé à 59 %).
- Nit · low · second avis 8 · corrigé : l'option automatique était un `menuitemcheckbox` hors menu ; bouton à bascule (`aria-pressed`) comme les autres boutons du groupe.
- Nit · low · second avis 7 · rejeté : sans `compaction_state` (aucun modèle chargé), le bouton « Compacter ▾ » est lui-même indisponible avec sa raison (état non `idle` ou conversation vide) : le menu ne s'ouvre pas ; comportement identique pour les deux stratégies d'avant P7.
- Nit · low · second avis 6 · reporté : « L'historique montre les résultats retirés » est tenu par le Contexte LLM (marqueurs de P6, E2E). La Vue humain ne dit rien après un retrait depuis le menu (`removed_turn_ids` vide, `message_text` jamais affiché) : à décider (bulle « N anciens résultats d'outils retirés »), avec le report P6 du retrait sur la carte de débordement, non traité par P7.
- Complexité : 0 constat (rendu en O(choix) à chaque événement, pas de parcours qui grossit).

### Passe 2 (2026-12-21, SHA revu e9f63a3f, CI absente)
Base : déjà sur `origin/main` (K12, Q14 compris), pas de rebase. Relu : correctifs de la passe 1 seulement. Aucun constat nouveau.

- Vérifié · premier palier : la promesse du retrait dépend du choix `clear_tool_results` de `compaction_state` ; `renderGauge` est rappelé à chaque enveloppe, le texte suit donc le changement d'état.
- Vérifié · « N tokens relus » : seulement si une cause existe et `again_tokens > 0` ; `prefix_reread` n'est plus lue nulle part (grep src, content, tools, tests).
- Vérifié · bouton de l'option automatique : `aria-pressed` posé depuis `option.enabled`, clic vers `setOption` puis `/api/intentions/auto_clear`, comme la carte P6.
- Vérifié · fins de ligne : index en LF sur les 13 fichiers touchés, aucun fichier passé de CRLF à LF (diff de 308 lignes, sans réécriture entière).
- Vérifié · nouveaux tests : valeurs écrites en dur (paliers 500/600/799/800/950, fenêtres sans marge).
- Tests : 384 réussis (liste demandée) ; contrôle rapide vert ; E2E `compaction` et `clear_tool_results` : 42 réussis, 0 échec (SKIP cloud connu) ; captures restaurées.
- Complexité : 0 constat.
