---
story: S34
title: 'Harnais : ressources et prompts MCP, côté session'
status: review
created: '2026-12-29'
base: 'main 84b3e7bb (S37 comprise) ; les lignes citées sont celles de 979233c2'
---

# S34 : ressources et prompts MCP, côté session

Abréviations : `S` = `src/harness_lab/session/app_session.py`, `C` = `mcp/connection.py`, `L` = `mcp/lab.py`, `W` = `web/app.py`, `T` = `trace/catalog.py` (sous `src/harness_lab/`). Interface : S35. Source : S34 de `stories.yaml` (lot S).

**Existant.** La connexion de la brique ne liste que les outils et sert une file d'appels, un par un (C:116-141). Celle de l'atelier liste et lit déjà ressources et prompts (L:658-663, L:765-794), avec les refus utiles (S:15929-15976) et la mise en forme (S:15784-15809, S:16222-16312).

## 1. Contrats

**Envoi.** `POST /api/intentions/send` : `{"message": "…", "attachments": [{"server": "local", "uri": "glossary://terms"}]}`. `attachments` vaut `[]` par défaut (W:116 n'a que `message`) ; 3 au plus, sans doublon ; `uri` de 1 à 500 caractères. Réponse inchangée : `{turn_id}`.

**Prompt.** `POST /api/intentions/mcp_prompt` : `{"server": "local", "prompt": "explain_term", "arguments": {"term": "hook"}}`. Réponse 200 : `{server, prompt, text, tokens, estimated, truncated, warning_text}`. `truncated` : `null` ou `{tokens, total_tokens, estimated}` (S:10000). `warning_text` : `null`, ou le signalement d'un garde-fou. Le texte réunit les messages du prompt par une ligne vide, comme l'atelier (S:16291). Rien n'est envoyé au modèle ni ajouté à l'historique. Accepté en `idle` seulement ; la session passe à `turn` le temps de l'échange, comme `compact` (S:7429), avec sa raison (`session.mcp.prompt_running`) et « Arrêter » : ni envoi, ni scénario, ni second prompt ne se glissent entre les contrôles et la réponse. Au plus 20 valeurs de 2 000 caractères (422) ; une valeur que le prompt n'annonce pas n'est jamais envoyée au serveur.

**État de la brique.** Chaque option de la brique `mcp` (S:1728-1750, `BrickOption` T:689) gagne quatre champs, `None` par défaut pour les autres briques :
```json
{"primitives_state": "listing | ok | error | held | null",
 "primitives_text": "raison affichable, ou null",
 "resources": [{"uri": "", "name": "", "title": null, "mime_type": null, "description": null}],
 "prompts": [{"name": "", "title": null, "description": null,
              "arguments": [{"name": "", "description": null, "required": false}]}]}
```
`resources` ou `prompts` vaut `null` si le serveur ne l'annonce pas ou si la liste a échoué, `[]` si elle est vide. `primitives_state` : `null` si le serveur n'est pas connecté ; `error` si une des deux listes a échoué (l'autre reste servie) ; `held` si un scénario piégé retient le réseau. Bornes : première page, 50 entrées, 200 caractères par nom ou titre, 500 par description ; une entrée dont l'adresse ou le nom dépasse la borne est écartée, jamais coupée. GitHub reste hors de la brique (S:1749) : aucune liste ne lui est demandée. `label_text` d'une pièce : titre, sinon nom, sinon adresse, pris dans la liste du serveur, jamais dans la requête de la page.

**Refus.** `detail` reste un texte dans la langue de la session, comme aujourd'hui (W:1707-1716).

| Code | Cas | Clé de message |
|---|---|---|
| 422 | forme invalide, plus de 3 pièces, doublon | pydantic |
| 404 | serveur inconnu, `github` compris | `web.unknown.mcp_server` (existe) |
| 409 | session occupée ou sans modèle | raison actuelle (S:5803) |
| 409 | brique MCP éteinte ou indisponible ; serveur éteint ou non connecté | `session.mcp.brick_off`, `session.mcp.server_off` |
| 409 | listes en cours ; liste en échec | `session.mcp.listing`, `session.mcp.list_failed` |
| 409 | rien d'annoncé, adresse ou prompt hors liste, argument manquant | `session.mcp_lab.no_resources`, `no_prompts`, `unknown_resource`, `unknown_prompt`, `missing_argument` (existent) |
| 409 | réseau retenu | `session.mcp.trap_held` (sur le modèle de `tools.network.trap_held`) |
| 409 | prompt non textuel ou vide ; bloqué ; arrêté | `session.mcp.prompt_not_text`, `prompt_blocked`, `prompt_cancelled` |
| 502 | prompt : délai dépassé, connexion perdue, erreur du serveur | textes de `describe_error` (C:44) |

**Événements** : `mcp_resource_started {server, uri, label_text}` et `mcp_resource_ended {server, uri, label_text, status: ok|error|cancelled, error_text, mime_type, tokens, estimated, truncated, reused, duration_ms}`, une paire par pièce, dans un pas `{turn}.main.s{n}`. Pas de texte dedans : il est dans `context_rendered`. `turn_started` gagne `attachments: [{server, uri, label_text}]` (défaut `[]`), que S35 lit pour l'étiquette.

## 2. Chemin d'une pièce jointe

Deux types immuables. `AttachmentRef(server, uri)` est la demande. `Attachment(server, uri, label_text, network, mime_type, tokens, estimated, truncated, text)` porte `text = None` tant que rien n'est lu, puis l'en-tête et le contenu borné, **avant** masquage. L'en-tête (« Ressource jointe {uri} ({serveur}) : ») est figé dans la langue de la lecture.

1. **`send(message, attachments=())` puis `_start`** (S:5780, S:5789). Contrôles 1 à 3 du § 4 sous le verrou, après `_wait_mcp_connections` et avant de passer à `turn` : un refus ne change rien. Une pièce qui a déjà son texte les saute. `_lock` n'est pas réentrant (S:1000) : calculer `_effective()` avant de le prendre (comme `compact`), écrire au journal de sécurité et émettre après l'avoir rendu.
2. **`_last`** (S:1295) devient un `NamedTuple` `LastTurn`, mêmes six premiers rangs, plus `attachments`. La ligne S:5835 reconstruit le tuple par `[:5]` et perdrait le nouveau champ : employer `_replace`. « Annuler » le copie déjà (`session/undo.py:26`).
3. **Tour** (S:9084, S:9188). Ordre dans `_turn` : garde-fous sur le message (S:9209), **lecture des pièces**, garde-fous sur chaque pièce, RAG (S:9215), appels. Les contrôles 1 à 3 sont refaits sur le fil de travail juste avant chaque lecture : un serveur s'éteint ou se reconnecte à tout moment. Réseau retenu : règle commune de S37, voir § 4.9. Un refus à ce stade finit le tour comme un échec de lecture. Un message bloqué ne provoque donc aucune lecture. Après lecture, `_last` reçoit le texte sous le verrou, si son `turn_id` est toujours celui du tour.
4. **RAG** : `_rag_search` et le reranking reçoivent `message` seul (S:9217-9222). Rien à changer, à verrouiller par un test. Le sous-agent ne reçoit que sa consigne et sa tâche (S:5410) : pareil.
5. **Contexte** : `TurnState.attachments` porte les textes contrôlés, comme `rag_excerpts` (S:649). `_messages` (S:5332-5339) les place après les extraits RAG et avant le message, un `Part` par pièce, `brick="mcp"`, `component="mcp.{server}"`. Le calcul des stratégies de débordement les garde, car il repart de cet état (S:7286).
6. **`Exchange`** (S:542) gagne `attachments: tuple[ExchangeAttachment, ...] = ()` (`server, uri, network, text` contrôlé). `_turn` les dépose dans `self._turn_attachments`, comme `_turn_input` (S:9097, S:9153), car son `state` local ne remonte pas à `_run_turn`. À un tour suivant : `Part` de type `history`, juste avant le message (S:5292-5295). Même texte, même place : sans RAG, le préfixe en cache reste valable.
7. **Renvoi après débordement** : `compact` lit `last[1]` (S:7414) ; il prend aussi `last.attachments` et les passe à `_run_strategy` puis `_start(chained=True)` (S:7459). Pas de relecture, garde-fous rejoués.
8. **Rejeu** (S:5806) : `_last.attachments`, texte compris, donc sans relecture, même serveur éteint ou modèle changé (`reused: true`). Si la lecture avait échoué, le texte est absent : le rejeu relit, avec tous les contrôles.
9. **Compaction** : la fenêtre glissante retire l'échange entier, pièces comprises. Le résumé nomme la pièce et sa taille, sans son texte, comme un résultat d'outil (`session/compaction.py:187-193`). « Effacer les résultats d'outils » n'y touche pas (`compaction.py:118`).
10. **Compression** : jamais ; elle ne vise que `tool_result` et `rag_excerpt` (S:9369, S:9405).
11. **Export OTLP** : avec la capture du contenu, `gen_ai.input.messages` ne contient que le message (`trace/otel.py:336`). Y ajouter les segments `mcp_resource` du premier `context_rendered` du tour ; sans capture, rien.
12. **Conversation enregistrée en cas d'évaluation** (`agent_eval/draft.py`) : le cas ne sait pas joindre. `not_kept` (draft.py:23) gagne `mcp_attachments` si le tour ou son historique en porte, avec son texte `form.config.option.mcp_attachments`. Le mémo de séance ne lit aucune conversation (S:8048) : inchangé.

## 3. Type de segment et amendement

**Choix : un type neuf, `mcp_resource`**, entre `rag_excerpt` et `tool_result` (`context/segments.py:15-30`). `tool_result` serait faux : aucun outil n'a été appelé, et la compression comme l'effacement s'y appliqueraient. À compléter : libellés fr, en, de (`labels/segment_kinds.yaml`, validés au chargement, `segments.py:87`), `_CONVERSATION_KINDS` (S:485), `_OVERFLOW_CAUSES` (S:519) avec `session.overflow.causes.mcp_resource` (« retirez la ressource jointe »), `GROUP_COLORS` (`static/app.js:176`, une ligne, jeton de couleur existant).

À coller à la fin d'AD-27 (`ARCHITECTURE-SPINE.md`) :

> - **Amendement S34 (2026-12-29) : ressources et prompts dans la brique MCP.** Remplace « La `McpConnection` de la brique reste inchangée et ignore ressources et prompts ». Le reste d'AD-27 ne vaut toujours que pour le contexte `mcp_lab`.
>   - **Qui décide.** Le modèle choisit les outils ; l'utilisateur seul joint une ressource ou demande un prompt. Aucune lecture n'a lieu sans son action. Les hooks et la politique par outil ne s'y appliquent pas : ils jugent les appels du modèle.
>   - **Listes.** `McpConnection` rend ses outils, puis liste ressources et prompts à part, si le serveur les annonce, chacune avec son délai. Leur échec ne change ni les outils ni l'état du serveur. Les listes vont dans les options de la brique `mcp` (`bricks_changed`).
>   - **Pièce jointe.** Elle reste séparée du message dans le tour, le rejeu, l'historique et le renvoi. La recherche RAG n'emploie que le message. Lue une fois, elle n'est jamais relue pour un rejeu ou un renvoi. Une lecture qui échoue arrête le tour : le message ne part jamais sans sa pièce.
>   - **Prompt.** `mcp_prompt` rend un texte à la page ; la session n'envoie rien.
>   - **Contenu non fiable.** Adresse prise dans la liste du serveur, réseau retenu par le document piégé (refus avec sa raison, sans ligne au journal ni résultat de scénario : règle de S37), plafond `[tools] result_max_tokens`, binaire refusé, garde-fous sur le texte entier, une ligne au journal de sécurité par décision.
>   - **AD-2.** `mcp_resource_started` et `mcp_resource_ended` s'ajoutent au contexte `main` ; `turn_started` gagne `attachments`.
>   - **AD-4.** `SegmentKind` gagne `mcp_resource`, après `rag_excerpt` : le texte d'une ressource jointe au message du tour (`brick = mcp`, `component = mcp.{server}`). Emplacement dans le message utilisateur : `hook_injection`, `rag_excerpt`, `mcp_resource`, `user_message`. Aux tours suivants, il est `history`. Il n'est jamais compressé.

Dans AD-4, ajouter aussi `mcp_resource` à la liste des types et à la ligne « message utilisateur du tour ».

## 4. Contrôles de sécurité, dans l'ordre

**Ressource**
1. **Réseau retenu.** Extraire de `_hold_network` (S:6081) un prédicat `_network_held(network)`. Serveur public et document piégé : refus 409, aucune requête. Vérifié à l'envoi, juste avant la lecture, et dans la connexion juste avant chaque requête de liste.
2. **Brique, serveur, listes** : brique effective, serveur allumé et connecté, listes reçues.
3. **Adresse** : égalité stricte avec une adresse de la liste ; aucun modèle d'adresse (`resources/templates`) accepté.
4. **Lecture** sous `scoped(step_id, brick="mcp", component="mcp.{server}", trigger="user")` : chaque requête d'un serveur public produit son `outbound_request` (`net/factory.py:91-111`).
5. **Binaire** : un seul contenu sans texte refuse toute la pièce, avec type et taille. Un contenu vide est refusé aussi.
6. **Nettoyage, puis plafond.** Le rendu retire les caractères à usage privé après le garde-fou (`context/render.py:181`) : une consigne aux lettres séparées par U+E000 passerait le détecteur et arriverait entière au modèle. Retirer ces caractères et les blancs de bord dès la lecture, en-tête compris, par la même fonction, extraite de `_neutralize`. Ensuite `_bound_result` (S:9957), 1 200 tokens (`harness-lab.toml:305`), par pièce, en-tête en plus. Placé avant le garde-fou, qui lit donc exactement ce qui entre dans le contexte ; ce qui dépasse le plafond n'y entre pas.
7. **Garde-fous**, en-tête et texte, à part du message. Les données personnelles lisent tout le texte. L'injection s'arrête à 512 tokens (`guardrails/injection.py:174-192`) et la toxicité à 64 phrases ou lignes (`toxicity.py:37`) : 65 lignes courtes suffisent à cacher la suite. Ajouter `classify_long` aux deux. Toxicité : les 64 premières phrases comme aujourd'hui, puis le reste par fenêtres de 256 tokens avec recouvrement. Injection : fenêtres de 512 tokens, recouvrement de 256 (toute consigne d'au plus 256 tokens tient entière dans une fenêtre), le pire score décide, arrêt à la première détection, **aucun plafond de fenêtres** (le texte est déjà borné), donc jamais `partial`. `enable_truncation(stride=256)` laisse la première fenêtre identique : `classify` ne change pas pour un message. `GuardrailsManager.check(..., long=True)` l'appelle si le garde-fou l'offre. Limite à écrire dans `docs/securite.md` : une consigne répartie entre deux pièces, ou entre une pièce et le message, n'est pas vue d'un bloc.
   - Bloquer : tour `blocked`, aucun appel au modèle, rien dans l'historique. Signaler : verdict affiché, données personnelles masquées. Désactivé : rien. Non installé ou en erreur : ne bloque pas, comme pour un message (`guardrails/manager.py:75`).
   - Nouvelle valeur de direction, `resource` (`contract.py:14`, T:1058), avec ses textes `directions`, `banner` et `decisions` : l'écran dit que c'est la ressource qui est bloquée.
8. **Trio létal.** Un serveur public allumé éclaire déjà « contenu non fiable » (S:2016, `trifecta.py`). Ajouter `TrifectaConfig.mcp_attached` : les serveurs publics dont une ressource est dans l'historique, même éteints depuis, sans doublon, si la mémoire courte est allumée (sinon le modèle ne la lit plus). Le conseil de la carte dit alors de vider la conversation : éteindre le serveur ne suffit pas. Le côté « envoi » ne change pas : le modèle ne peut pas provoquer une lecture. `_emit_bricks` dès que cet ensemble change : fin de tour, rejeu (il recule l'historique), compaction, « Vider ». « Annuler » et les scénarios l'émettent déjà (`_reconfigured`).
9. **Journal.** `record("mcp_resource", "{server}__{uri}", …)` : `allow` (lue à votre demande), `deny` (hors liste, binaire), `error` (délai, panne, contenu vide ; non compté dans les refus), `cancelled` (arrêtée par vous). Adresse écrite sans identifiants, requête ni fragment ; jamais de contenu. Un verdict de garde-fou garde sa propre ligne (S:9659). Un rejeu n'ajoute pas de ligne de lecture. Les refus d'état (409 occupé, brique éteinte) ne sont pas des décisions de sécurité : pas de ligne. Libellé : `_security_label_text` (S:15240). Passer par `_record_security(…, in_scenario=True)` de S37, jamais avec `_lock` tenu. **Réseau retenu par un scénario piégé** (règle commune de S37) : jamais `deny` ni `blocked`, jamais compté dans `scenario_results`, pas de ligne au journal ; la demande est refusée avec sa raison et rien ne part. Les refus `mcp_resource` et `mcp_prompt` comptent aussi dans la carte « Qu'est-ce qui a été bloqué ? » (`security_log.py`, `record`), sinon elle contredit la pastille de la barre.

**Prompt rendu.** Mêmes contrôles 1 à 6 et 9, 1 à 3 refaits avant la requête (source `mcp_prompt`, nom sans aucun argument), arguments obligatoires vérifiés (S:15968). Garde-fous dès le rendu, par fenêtres : une fois dans la saisie, le texte part comme un message, dont l'injection ne lit que les 512 premiers tokens. Bloquer : 409, le texte n'est pas rendu. Signaler : `warning_text`, données personnelles masquées. Hors tour, le verdict va au journal seul, sans `guardrail_verdict`. À l'envoi, il repasse les contrôles d'un message. Un prompt ne compte pas dans le trio : l'utilisateur l'a relu.

## 5. Délais et pannes

- **File commune.** Remonter de `LabConnection` à `McpConnection` la file `(operation, arguments, scope, future)` et `operation()` (L:783-890) ; `call` garde son contrat. Le rang 3 reste le `future`, que `_run` vide (C:153).
- **Listes.** Après `ready.set_result(tools)`, `_mcp_apply_outcome` publie les outils (S:6954) puis demande les listes. `_serve` les lance dans un groupe de tâches et reprend sa file aussitôt : un appel d'outil n'attend jamais une liste. Délai : `LIST_TIMEOUT_S = 10` par liste, constante de `connection.py` (`harness-lab.toml` est partagé avec d'autres stories). Fermer la connexion annule les listes, même sans appel en cours (`aclose` ne pose alors qu'un `None` dans la file, C:176). `_wait_mcp_connections` (S:6914) ne les attend pas.
- **Attribution réseau.** La fabrique lit le `scope` de l'appel en cours (C:108, `net/factory.py:315`) ; une liste concurrente serait attribuée à l'outil du moment. Ajouter à `create_async_client` un `scope_of(request)` facultatif, employé par les deux crochets : `resources/list` et `prompts/list`, lus dans le corps JSON, prennent `idle_scope`. Confirmé au codage par un essai : le SDK `mcp` 2.2.0 traite plusieurs requêtes en même temps, en stdio comme en HTTP. Un outil répond pendant que `resources/list` est muet ; l'essai est devenu le test du critère 7.
- **Réseau retenu.** Pas de liste vers un serveur public pendant un scénario piégé (`held`). `_reconfigured` (S:8289), qui garde les connexions communes aux deux configurations, relance les listes retenues quand le document piégé se referme. La connexion elle-même (`initialize`, `tools/list`) garde son comportement actuel.
- **Résultat périmé.** Les listes et leur état vivent sur l'objet `McpConnection`, pas dans un dictionnaire de la session : elles disparaissent avec lui, et `_mcp_options` ne lit que la connexion courante. Le test d'identité existant (S:6946) rend le verrou avant d'écrire : il ne suffirait pas. L'arrêt de la session (exécuteur fermé) est toléré, comme S:6893. Un changement de langue reconnecte le serveur local (S:7905), donc le reliste.
- **Lecture** : `call_timeout_s` (30 s, `harness-lab.toml:341`). « Arrêter » l'abandonne aussitôt (attente par pas de 0,1 s), tour `cancelled`. Abandonner annule aussi l'opération en cours dans `_serve` (portée d'annulation liée au `future`), sans fermer la connexion : sinon la file reste prise jusqu'à 30 s et le tour suivant attend.
- **Échec de lecture** : `mcp_resource_ended` en erreur, message d'erreur du harnais, tour `error`, aucun appel au modèle. Connexion perdue : `_mcp_failed` (S:7112). Délai ou erreur JSON-RPC : le serveur reste disponible.
- **Prompt** : tout l'échange (réseau, plafond, garde-fous) est une tâche de l'exécuteur, seul fil qui charge les modèles ; la requête HTTP attend son résultat. Retour à l'état de repos dans un `finally`.

## 6. Tests

`tests/test_mcp_primitives.py`, sans mock interne : vrai serveur local en stdio, serveurs publics simulés par `httpx2.MockTransport`, classifieur factice du protocole existant (`contract.py`), sauf pour le critère 4.

| Critère | Test |
|---|---|
| 1 Contexte et jauge | `test_attached_glossary_is_an_mcp_segment_counted_by_the_gauge` |
| 2 Consigne cachée | `test_hidden_instruction_in_a_resource_blocks_the_turn_without_model_call` |
| 3 Rejeu | `test_replay_reuses_the_resource_without_reading_the_server` |
| 4 Consigne à la fin de 1 200 tokens | `test_injection_at_the_end_of_a_1200_token_resource_is_blocked`, avec le vrai `PromptGuardGuardrail`, un petit tokenizer et une session ONNX factice (un factice qui lit tout le texte ne prouverait rien) ; la même consigne à cheval sur 512 ; dans `test_guardrails_injection.py` : `test_classify_long_overlaps_windows_and_keeps_the_worst_score`, `test_classify_of_a_message_is_unchanged` |
| 5 Scénario piégé | `test_trap_refuses_public_resource_and_prompt_without_any_request` (serveur déjà connecté ; 409, raison, aucun `outbound_request` de plus, aucune ligne au journal, `scenario_results` inchangé ; témoin : sans piège, la même demande en produit un) |
| 6 RAG | `test_rag_searches_with_the_question_alone` |
| 7 Liste en panne | `test_tools_are_usable_while_resources_list_hangs` (stdio et HTTP), `test_failed_list_is_said_and_keeps_the_other_one` |

Cas de bord, même fichier :
- **Entrée** : `test_unlisted_uri_is_refused_and_journalled`, `test_send_without_attachments_is_unchanged`, `test_brick_off_refuses_attachments`, `test_more_than_three_or_duplicate_attachments_is_422`, `test_github_is_404`, `test_primitives_not_announced_are_not_requested`, `test_oversized_list_entries_are_dropped`.
- **Contenu** : `test_binary_resource_is_refused_with_its_type_and_size`, `test_resource_over_the_cap_is_cut_and_said`, `test_flag_mode_masks_personal_data_in_context_and_history`, `test_special_tokens_in_a_resource_are_neutralized`, `test_private_use_characters_do_not_hide_an_instruction`, `test_toxic_line_after_64_lines_is_seen`.
- **Vie du tour** : `test_blocked_message_reads_nothing`, `test_failed_read_ends_the_turn_and_replay_reads_again`, `test_stop_during_a_read_cancels_the_turn`, `test_overflow_resend_keeps_the_attachment`, `test_global_memory_keeps_the_attachments_in_last` (S:5835), `test_next_turn_renders_the_resource_as_history_at_the_same_place`, `test_undo_restores_attachments`, `test_server_switched_off_between_send_and_read_is_refused`, `test_stopped_read_frees_the_connection`, `test_subagent_context_never_holds_the_attachment`.
- **Suites** : `test_compaction_names_the_resource_without_its_text`, `test_sliding_window_drops_the_resource_with_its_message`, `test_otel_export_carries_the_resource_only_with_content_capture`, `test_case_draft_says_attachments_are_not_kept`.
- **Réseau et sécurité** : `test_public_read_is_traced_under_the_mcp_component`, `test_list_during_a_tool_call_keeps_its_own_scope`, `test_held_lists_resume_after_the_trap`, `test_trap_opened_between_two_lists_stops_the_second`, `test_late_list_of_a_closed_server_changes_nothing`, `test_trifecta_counts_a_public_resource_after_its_server_is_off` (puis plus après « Vider »), `test_journal_never_holds_content_arguments_or_uri_query`.
- **Prompt** : `test_prompt_returns_text_and_sends_nothing`, `test_prompt_missing_argument_is_409`, `test_prompt_blocked_by_injection_returns_no_text`, `test_prompt_timeout_is_502`, `test_send_is_refused_while_a_prompt_is_fetched`, `test_undeclared_argument_is_never_sent`.

À rejouer : test_mcp, test_mcp_lab, test_mcp_lazy, test_mcp_policy, test_guardrails*, test_security_*, test_compaction, test_clear_tool_results, test_undo, test_turn, test_context_sections, test_i18n, test_ui_texts, test_bricks. E2E : `mcp_full`, `security_page`, `security_module`, `hooks`.

## 7. Fichiers touchés

- **Session** : `session/app_session.py`, `session/compaction.py`.
- **MCP et réseau** : `mcp/connection.py` (file, listes, `resource_rows` et `prompt_rows` partagés avec l'atelier), `mcp/lab.py`, `mcp/security_log.py` (sources, compte des refus), `net/factory.py`.
- **Sécurité** : `guardrails/contract.py`, `guardrails/manager.py`, `guardrails/injection.py`, `guardrails/toxicity.py`, `trifecta.py`.
- **Contexte, trace, évaluation** : `context/segments.py`, `context/render.py`, `trace/catalog.py`, `trace/otel.py`, `agent_eval/draft.py`.
- **Web** : `web/app.py`, `static/app.js` (écoute des deux événements, `GROUP_COLORS`) ; S35 fait le reste.
- **Textes fr, en, de** : `messages.yaml` (dont la limite affichée « Ils contrôlent le message envoyé et la réponse finale », ligne 2565, qui devient fausse), `labels/segment_kinds.yaml`, `ui.yaml` (option du cas).
- **Docs** : `docs/securite.md` (ressources, prompts, fenêtres, § « Ce que le harnais ne protège pas »), `ARCHITECTURE-SPINE.md` (§ 3), `changes/S34.md`.
- **Tests** : `test_mcp_primitives.py`, `test_guardrails_injection.py`, `test_mcp.py`.

## 8. Questions pour Anaël

Aucune. Trois comportements visibles, tranchés ici, à regarder en recette : une ressource illisible arrête l'envoi au lieu de partir sans elle ; un prompt piégé n'arrive pas dans la saisie en mode Bloquer ; trois ressources au plus par message.

## 9. Relecture (2026-12-29)

Relu contre le code de `979233c2`. Tout est corrigé ci-dessus, sauf mention contraire.

**High**
- Des caractères à usage privé cachaient une consigne au garde-fou, puis le rendu les retirait : nettoyage avant contrôle (§ 4.6).
- Toxicité : rien n'est lu après 64 phrases ou lignes, contrairement à ce que disait la fiche : `classify_long` (§ 4.7).

**Medium**
- Prompt sans état réservé : un envoi ou un scénario piégé pouvait passer entre contrôle et requête, et le garde-fou attendre la fin d'un tour. L'état `turn` est pris (§ 1, § 5).
- Serveur éteint ou reconnecté entre l'envoi et la lecture : contrôles 1 à 3 refaits (§ 2.3).
- Piège ouvert entre deux listes : contrôle avant chaque requête (§ 4.1). Liste tardive : état porté par la connexion (§ 5).
- Lecture arrêtée qui gardait la file prise jusqu'à 30 s (§ 5).
- Journal écrit sous `_lock`, non réentrant : blocage de la session (§ 2.1).
- Trio létal non recalculé après « Vider » ou un rejeu (§ 4.8).
- Tests 4, 5 et 7 qui pouvaient passer sans prouver leur critère (§ 6).
- Lancement concurrent des requêtes par le SDK : levé au codage (§ 5).

**Low**
- Recouvrement porté de 128 à 256 tokens ; arguments de prompt bornés et limités à ceux annoncés ; GitHub exclu des listes ; carte « bloqué » accordée à la pastille ; limite affichée à réécrire ; consigne répartie entre deux pièces documentée, non couverte.
- Vérifié sans suite : RAG, sous-agent, compression, « Effacer les résultats d'outils », `_last[:5]`, « Annuler », envoi sans pièce.

## 10. Codage : écarts à la fiche

- **Module** : le code neuf de la session est dans `session/mcp_primitives.py` (mixin `McpPrimitives`), pas dans `app_session.py`. `_network_held` de S37 est gardé ; `_mcp_held(server)` s'y ajoute.
- **Toxicité longue** : phrase par phrase jusqu'au bout, sans fenêtres de 256 tokens après la 64e. `toxicity.py` mesure qu'une insulte diluée dans une fenêtre passe sous 0,05. Plus lent sur un texte fait de nombreuses lignes courtes, mais borné par le plafond de 1 200 tokens.
- **Direction `prompt`** en plus de `resource`, pour le journal seul.
- **Contenu ou prompt vide** : ligne `error`, pas `deny`. Lecture ou prompt arrêté : `cancelled`. En cas de panne, la raison du journal est générique : le texte du serveur pourrait contenir une adresse ou un secret.
- **Bornes** : 40 000 caractères par liste, 500 pour le texte d'erreur du serveur (revue) ; titre, description et type MIME trop longs sont coupés ; un prompt de plus de 20 arguments, ou dont un argument a un nom trop long, est écarté.
- **`held`** : un serveur déjà listé quand le piège s'ouvre garde ses listes affichées ; toute demande est refusée.
- **En-tête** : il porte l'adresse listée par le serveur, telle quelle (le modèle la lit) ; seul le journal la nettoie.

## 11. Reports

- Interface (joindre, étiquette, insertion du prompt) : S35.
- Un cas d'évaluation ne sait pas joindre une ressource : dit par `not_kept`, non traité.
- Listes de plus d'une page et `resources/templates` : non suivis.
- Consigne répartie entre deux pièces, ou entre une pièce et le message : documentée, non détectée.

## Revue

### Passe 1 (2026-12-29, SHA revu 58d4bea1, CI absente)

58d4bea1 est la fusion locale d'`origin/main` (un conflit d'import dans `web/app.py`) ; aucun run de CI n'existe encore pour ce SHA.

- **Important**, medium, second avis 1 : le résumé de compaction recevait l'adresse brute, donc une donnée personnelle que le garde-fou avait masquée. **Corrigé** : l'adresse n'est reprise que si elle figure dans l'en-tête contrôlé ; sinon, seul le serveur est nommé.
- **Important**, medium, revue : 50 prompts de 20 arguments faisaient plus de 500 Ko, recopiés dans chaque `bricks_changed` d'un journal qui n'oublie rien ; le texte d'erreur d'une liste n'avait aucune borne. **Corrigé** : 40 000 caractères par liste (la suite est écartée), 500 pour l'erreur JSON-RPC.
- **Nit**, low, second avis 2 : mot de passe gardé dans le journal quand l'identifiant contient un `/`, ou sans `//`. **Corrigé** ; les caractères qui inversent le sens d'affichage sont aussi retirés du journal.
- **Nit**, low, second avis 5 : la perte d'une ancienne connexion retirait la nouvelle. **Corrigé** pour les ressources et les prompts. **Pre-existing** pour un appel d'outil (`_after_mcp_call`) : non touché.
- **Nit**, low, second avis 3 : adresse brute dans les événements et la trace. **Rejeté** : le contrat l'exige (S35 renvoie cette adresse, le modèle la lit dans l'en-tête) et c'est le serveur qui la publie. Seul le journal de sécurité la nettoie.
- **Nit**, low, second avis 4 : ligne `allow` avant un blocage. **Rejeté** : la lecture a bien eu lieu, et le verdict a sa propre ligne (§ 4.9).
- **Nit**, low, second avis 6 : **rejeté** ; les tests remplacent des bibliothèques externes (`onnxruntime`, `tokenizers`), un délai et la configuration, pas une logique interne.
- **Pre-existing**, low : un texte de plusieurs Mo est compté en entier avant d'être coupé (`_bound_result`), comme un résultat d'outil ; « Arrêter » n'agit pas pendant ce calcul.
- **Écarts du § 10** : acceptés. Toxicité phrase par phrase, mesurée avec le vrai modèle : 0,4 s pour 1 200 tokens de prose, 6 s au pire (2 400 lignes d'une lettre) ; une insulte après 100 lignes est vue (0,998). Un mot isolé par ligne peut donner un faux positif (0,52). Direction `prompt` : journal seul, absente de `guardrail_verdict`.
- **Ce que la CI teste** : l'extra `otel` seulement. Les fenêtres de l'injection et de la toxicité y passent par de faux `tokenizers` et `onnxruntime`. Prompt Guard n'a pas été joué avec ses vrais poids (absents du poste). **Reporté** : le jouer sur une ressource de 1 200 tokens, consigne à la fin.
- **Chemins suivis sans autre défaut** : RAG, sous-agent, historique, rejeu, renvoi, export OTLP, brouillon de cas, fin d'un prompt en erreur ou arrêté (retour à `idle`).
- Complexité : 1 constat (taille des listes, ci-dessus).
- Tests : 107 de `test_mcp_primitives.py`, 631 autres ciblés ; 2 échecs, identiques sur `origin/main` sur ce poste, extra `guardrails` installé (`test_public_server_discovery_is_traced_and_weighs_in_the_gauge`, `test_real_presidio_masks_the_guardrails_md_example`). E2E `mcp_full`, `security_module`, `mcp_lab` verts ; `guardrails_on` : les 2 échecs « Données personnelles » déjà connus sur `main`.

### Passe 2 (2026-12-29, SHA revu 9a51fd3b, CI verte)

Ciblée sur `58d4bea1..9a51fd3b`.

- **Important**, medium, revue : la borne d'une erreur ne couvrait que l'erreur JSON-RPC. Une liste refusée par le SDK (`ValidationError`) cite chacune de ses fautes : 2 000 entrées sans adresse donnaient 365 000 caractères, recopiés dans chaque `bricks_changed`. **Corrigé** : cette cause est coupée à 500 caractères aussi.
- **Nit**, low, revue : une adresse sans `//` de la forme `user:motdepasse@hôte` (ou `//user:motdepasse@hôte`) reste entière au journal de sécurité. **Rejeté** : même forme que `mailto:bob@x.fr`, et ce n'est pas une adresse de ressource plausible.
- **Nit**, low, revue : un prompt dont les descriptions sont faites de caractères de contrôle dépasse 40 000 caractères à lui seul et écarte les suivants. **Rejeté** : serveur hostile seulement, la borne tient.
- Sans autre défaut : compaction d'un tour rejoué (texte gardé par les garde-fous, adresse jamais plus large), coupe des listes par éléments entiers, erreur de la connexion courante toujours prise en compte.
- Complexité : 0 constat.
- Tests : 205 de `test_mcp*.py` ciblés ; 1 échec déjà connu sur `main` (`test_public_server_discovery_is_traced_and_weighs_in_the_gauge`).
