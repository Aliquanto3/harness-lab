# Story E2 : Retouches de l'ordre du programme

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (E2), constats H-07 et H-12, décision 6 c. Story lancée en dev-story direct (sans fiche de cadrage). Statut : review.

## Attendu

- Mémoire globale après les outils natifs (module 2) ; raisonnement facultatif en fin de module 1.
- « Agent » et « harnais » définis dès le premier scénario (LLM nu).
- Nouveau scénario « La boucle de l'agent » (module 2) : deux outils enchaînés, le plafond d'appels.
- Carte du harnais en conclusion (module 10) ; « Lire un bilan d'agent-cost-kit » en annexe, hors du tronc commun et des durées.
- Reprise par module : briques justes au démarrage de chaque module ; durées et total (8 h, dix modules) dans le guide, le README et `tools/demo/compose.py` ; commentaire H3 de `scenarios.yaml` corrigé.

## Revue

### Passe 1 (2026-12-20, SHA revu 3c79849d, CI absente)

CI de branche : aucune sur ce SHA (branche non poussée) ; elle tourne sur la PR. Rebasée sur origin/main 07cd4f67 (F3), sans conflit, 1 commit conservé.

- Important · medium · reviewer · corrigé : le scénario « La boucle de l'agent » n'était pas jouable par le faux moteur (`fake_openai._plan` ne voyait que « heure » : un seul outil), donc rien ne prouvait la boucle à deux outils. Branche ajoutée au faux moteur (prompt qui nomme get_datetime et calculator : les deux, dans l'ordre) et E2E `agent_loop` : get_datetime puis calculator réussis, trois appels au modèle, réponse finale, deux demandes d'outil dans Orchestration.
- Nit · low · second avis 1 · corrigé : le test « tient dans la fenêtre » parcourt aussi `annex` (cache_bilan).
- Nit · low · second avis 2 · corrigé : en-tête de `scenarios.yaml` « le premier scénario d'un module restaure la mémoire » faux au module 2 ; précisé (à partir du module 3 ; au module 2, le scénario Mémoire globale). Les surcouches en, de n'ont pas cet en-tête.
- Nit · low · second avis 3 · rejeté : `activeModule()` renvoie null pour l'annexe, mais `stage.js` retombe alors sur `ctx`, qui est justement le volet du module Cache (aucun `stage_pane` propre) : même vue en projection, même comportement que les transverses.
- Nit · low · second avis 4 · rejeté : agent_loop garde la mémoire du scénario précédent, comme tout scénario non premier d'un module (règle de l'en-tête) ; la note du formateur le dit justement.
- Nit · low · reviewer · reporté : faisabilité sur le modèle local de démarrage (qwen3-4b) non vérifiée ici (aucun modèle réel lancé). Le prompt nomme les deux outils, la consigne donne « Rejouer le dernier prompt » en secours (agent_loop ajouté à `FALLBACK_SCENARIOS`). Vérification à faire : lancer agent_loop sur qwen3-4b et noter si les deux appels viennent en deux passages (3 appels au modèle) ou en un seul appel groupé (2 appels) ; dans le second cas, la consigne reste juste mais compte moins de passages.
- Complexité : 0 constat.

Ordre vérifié : ponts A4 (`further_links` de bare_llm, rag, mcp_full) et carte « À faire » A1 inchangés et cohérents ; reprise par module testée (`test_resuming_a_reordered_module_has_the_right_bricks`, `test_a_module_start_restores_the_demonstration_memory`).

Tests : `controle_rapide` propre ; `test_scenarios`, `test_program`, `test_web_app`, `test_lexique`, `test_ui_texts`, `test_content_no_dev_notes`, `test_content_language`, `test_i18n`, `test_text_accuracy`, `test_compression` : 656 réussis, 5 sautés ; `test_e2e_fake_openai`, `test_compaction` : 61 réussis. E2E `programme scenario_todo global_memory native_tools agent_loop cache_bilan` : 140 réussies, 1 échec connu de main (native_tools, `--color-produced-soft`) ; `projection_pages harness_map` : 78 réussies, 1 échec connu de main (harness_map, style des boutons) ; `cache_module` : 31 réussies.

### Passe 2 (2026-12-20, SHA revu 785cb22e, CI absente de ce relevé)
- Aucun constat Important. Branche du faux moteur (get_datetime + calculator) : exige les deux noms dans le prompt ; aucun autre prompt du dépôt ne les cite ensemble, « heure » seul et « calcule » inchangés (plans vérifiés, tests du faux moteur verts).
- Nit · low · reviewer · reporté : pas de test unitaire de la nouvelle branche dans `tests/test_e2e_fake_openai.py` (couverte par l'E2E `s_agent_loop`, qui contrôle ordre, 3 appels, réponse 7006652 et 2 « Demande un outil »).
- Contrôle de fenêtre étendu à `annex` : juste. Note du formateur : honnête, la faisabilité qwen3-4b reste signalée non vérifiée (report passe 1).
- Tests : controle_rapide OK, 535 passés. E2E non relancé (aucun code modifié, main inchangée).
