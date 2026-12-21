---
id: SPEC-harness-lab-audit-externe-2026-12
companions:
  - stories.yaml
sources:
  - docs/audit-externe/consolidation-2026-12-19.md
  - _bmad-output/planning-artifacts/sprint-change-proposal-2026-12-19-audit-externe.md
---

> **Contrat canonique.** Ce SPEC et `stories.yaml` disent quoi construire, tester et valider pour les lots A à H. La consolidation de l'audit (`docs/audit-externe/consolidation-2026-12-19.md`) donne les preuves : constats numérotés (K-, H-, L-, R-, P-, S-, Mo-, D-, E-), idées (I-) et lignes de code citées. Chaque story la cite par ces numéros ; la relire pour le détail d'un constat.

# Après l'audit externe du 2026-12-19 : lots A à H

## Why

Quatre audits de la version 2.3.1 (trois familles externes, Google, OpenAI et Mistral, plus un contrôle interne Anthropic) disent la même chose : **HarnessLab explique bien ce qu'il montre, mais il ne dit pas à l'apprenant quoi faire**. Le parcours repose sur le formateur. Sur 74 constats retenus, 73 se vérifient en tout ou en partie.

Anaël a tranché le 2026-12-19 (§ 8 de la consolidation). La décision 1 élargit le public : en plus du formateur qui projette, HarnessLab sert un **apprenant autonome**, salarié non spécialiste qui suit le programme seul, sans palier enfant à part. Les lots A à H en découlent. Le lot I (serveur partagé) est prévu, mais reporté après eux (`deferred-work.md`, PRD § 7.2).

## Décisions appliquées

| N° | Décision | Effet sur les lots |
|---|---|---|
| 1 | **B** : apprenant autonome, français par défaut écrit plus simplement, sans palier « Français simple ». | E3, E4 et E5 ; B3 (« à dire au client ») ; PRD § 2. |
| 2 | **b**, puis **c** : ligne « À faire » fixe au-dessus des prompts suggérés, bandeau en tête en projection. Les étapes qui avancent (« 1 sur 3 ») viennent après C1, avec H1. | A1 (b) ; H1 (c). |
| 3 | **a** : vert doux propre à HarnessLab pour « OK », pictogrammes ✓ ⚠ ✕, orange pour « à confirmer », pictogramme de personne pour « Demander ». Écart signalé à la charte générique. | C4, C6 ; `DESIGN.md`. |
| 4 | **a**, puis **b** : parcours guidé scripté, puis réponses tirées des contenus du dépôt. | H1 ; H7. |
| 5 | **a** : pas de dictée vocale maintenant. | H6 non ouverte (réserve). |
| 6 | **c** : retouches de l'ordre, plus un préliminaire facultatif « Qu'est-ce qu'un LLM ? » de 30 min dans l'atelier LLM, hors décompte. | E2 ; F7. |
| 7 | **a**, puis **b** : encadré daté sur la révision MCP 2026-07-28 ; puis le protocole sans état sur le serveur local du glossaire, après un essai d'une heure. | G1 ; G8. |
| 8 | **b** : mode formateur et mémo de séance exporté, qui n'est pas une relecture. | H4, H5 ; PRD § 7.2. |
| 9 | **b, reporté** : serveur partagé dans un lot I, après A à H. | Hors de ce SPEC. Contrainte « état dans la séance » ci-dessous. |
| 10 | **a** : outils MCP non nommés de data.gouv.fr et Microsoft Learn toujours autorisés par défaut ; le réglage est écrit. | B3. |
| 11 | **a** : fiches A2A, routage et planification maintenant ; démonstrations en V2. | G4. |
| 12 | **a** : préréglage Claude sur Haiku 5.5, après lecture de la page de prix d'Anthropic au moment de la story. | G3. |
| 13 | **b** : en projection, deux volets en scène, les autres en bandeau ; bouton « 4 volets » dans le bandeau de projection. | C3, effort L. |

## Epics

Un lot = un epic. Les stories sont dans `stories.yaml`, identifiants `A1` à `H7`.

### Lot A : savoir quoi faire (premier pas et parcours visible)

- **intent :** À chaque écran, l'apprenant seul sait par où commencer et quoi faire ensuite, sans fenêtre par-dessus la démonstration.
- **success :** Sur un poste neuf, un apprenant va de la page Modèles au Harnais, lance « Module 1 · LLM nu » depuis l'accueil et lit la consigne sans ouvrir le « i ». Dans l'atelier RAG, les onglets sont numérotés et « Comparer » vide renvoie à « Construire ». Constats : H-01, H-02, H-03, Mo-01, H-09, R-01 ; idée I-20.
- **stories :** A1 à A5.

### Lot B : des textes justes, sans jargon interne (fr, en, de)

- **intent :** Aucun texte visible ne contient une note de développement, un emplacement faux, une erreur technique ou une commande de terminal sans explication.
- **success :** Un test refuse « story », « AD-n », « CAP-n », « NFR-n » et les chemins d'outils internes dans `content/` et ses surcouches. Les limites de sécurité, la page MCP et le glossaire disent juste. La documentation et les captures de référence sont à jour. Constats : K-01, H-15, K-11, K-16, S-01 à S-05, P-02, R-06, L-03, D-01 à D-03, Mo-02, S-06 (messages), K-15.
- **stories :** B1 à B6.

### Lot C : lisible à l'écran et en salle

- **intent :** À 1280 × 720 comme au vidéoprojecteur, rien n'est tronqué, les états se distinguent sans la couleur seule et le mode projection existe sur les six pages.
- **success :** À 1280 × 720, la conversation montre une réponse entière, la barre du bas tient sur une ligne, et le mode projection met deux volets en scène. Les contrastes passent AA dans les deux thèmes (`tests/test_web_tokens.py`). Constats : H-04, H-05, H-06, K-03, K-04, K-05, K-07, S-07, Mo-03, H-18, K-13, K-06 ; idées I-17, I-18.
- **stories :** C1 à C6.

### Lot D : des gestes sûrs et des raisons visibles

- **intent :** Toute option grisée dit pourquoi en clair, tout effacement se confirme ou s'annule, et la page se parcourt au clavier.
- **success :** Aucune raison n'est donnée seulement en infobulle. « Réinitialiser », « Vider » et « Rétablir » s'annulent pendant 10 s. Dans la carte de validation, « Refuser » est mis en avant. Un seul panneau flottant est ouvert à la fois. Constats : K-02, H-13, H-14, Mo-04, K-08, K-09, H-16, K-14, K-10 ; idée I-16.
- **stories :** D1 à D4.

### Lot E : un programme complet

- **intent :** Le programme montre aussi la sécurité vécue (garde-fous, injection par un document, validation humaine), ses consignes sont courtes et simples, et le premier tour se lit sans connaître le JSON.
- **success :** Un module Sécurité se joue de bout en bout avec le faux moteur. Chaque consigne a trois blocs, « Ce que vous allez voir », « À faire », « À retenir ». Le glossaire est cité dès le module 1. Constats : H-07, H-08, H-10, H-11, H-12, H-17, K-12, S-06, S-09 ; idées I-09, I-11.
- **stories :** E1 à E6.

### Lot F : des ateliers plus digestes

- **intent :** Les ateliers LLM, RAG et MCP s'ouvrent sur une phrase simple en français. Ils mettent les chiffres bruts et les codes internes en second plan.
- **success :** L'introduction RAG tient en trois phrases en français. « Évaluer » s'ouvre sur une synthèse. « Fiches » n'a plus de code H. L'atelier LLM a un mode « essentiel » et un préliminaire facultatif. Constats : R-02 à R-05, R-07, L-01, L-02, P-03.
- **stories :** F1 à F7.

### Lot G : à jour fin 2026

- **intent :** Les contenus d'état de l'art sont datés et justes : MCP 2026-07-28, AI Act après l'Omnibus, OWASP, prix des fournisseurs, A2A, sorties structurées, traces OpenTelemetry.
- **success :** Chaque fait externe ajouté cite sa source et sa date de consultation. L'atelier MCP nomme la version qu'il montre. Une alerte signale un prix relevé il y a plus de 60 jours. Constats : P-01, S-08, S-09, Mo-05, Mo-06, E-01 à E-08, D-04 ; idées I-12, I-13, I-14, I-27.
- **stories :** G1 à G8.

### Lot H : guide et outils du formateur

- **intent :** Un parcours guidé scripté, sans modèle et désactivable, accompagne l'apprenant seul. Le formateur garde ses notes d'animation à part et peut exporter un mémo de séance.
- **success :** Parcours guidé activé, l'apprenant fait le module 1 sans aide extérieure. Le parcours ne clique jamais à sa place, sauf par « Faire cette étape », écrit au Journal. Le mémo exporté ne contient ni conversation ni secret. Idées : I-01 à I-07.
- **stories :** H1 à H5, H7. H6 (dictée vocale) n'est pas ouverte (décision 5).

## Faits MCP vérifiés pour G1 (2026-12-19)

Lus sur les pages officielles le 2026-12-19. L'encadré de G1 s'en tient à ces faits ; tout ajout est relu à la source au moment de la story.

| Fait | Révision | Source |
|---|---|---|
| Version courante du protocole : 2026-07-28. | 2026-07-28 | https://modelcontextprotocol.io/specification/versioning |
| Plus de poignée de main : `initialize` et `notifications/initialized` sont retirés ; plus de session ni d'en-tête `Mcp-Session-Id` (mode sans état, retrait et non option). | 2026-07-28 | https://modelcontextprotocol.io/specification/2026-07-28/changelog |
| `server/discover` : tout serveur doit l'implémenter ; le client l'appelle s'il le souhaite. | 2026-07-28 | idem |
| Chaque requête porte sa version et les capacités du client dans `_meta` (`io.modelcontextprotocol/protocolVersion`, `io.modelcontextprotocol/clientCapabilities`) ; en HTTP, la version va aussi dans l'en-tête `MCP-Protocol-Version`. | 2026-07-28 | changelog et page de versions |
| Roots, Sampling et Logging sont **dépréciés**, pas retirés. Les méthodes `ping`, `logging/setLevel` et `notifications/roots/list_changed` sont retirées. | 2026-07-28 | changelog 2026-07-28 |
| Les requêtes à plusieurs allers-retours (MRTR) remplacent les requêtes lancées par le serveur. | 2026-07-28 | idem |
| Les tâches longues quittent le cœur du protocole pour une extension officielle (`io.modelcontextprotocol/tasks`, suivi par `tasks/get`). | 2026-07-28 | idem |
| La demande d'information à l'utilisateur (elicitation) existe depuis 2025-06-18. | 2025-06-18 | https://modelcontextprotocol.io/specification/2025-06-18/changelog |
| La sortie structurée des outils existe depuis 2025-06-18. | 2025-06-18 | idem |
| Les tâches longues sont apparues, expérimentales, en 2025-11-25. | 2025-11-25 | https://modelcontextprotocol.io/specification/2025-11-25/changelog |

L'encadré sépare donc « nouveau en juillet 2026 » (sans état, `server/discover`, version et capacités dans chaque requête, MRTR, tâches en extension, dépréciations) de « existait déjà, absent de l'atelier » (demande à l'utilisateur et sortie structurée, 2025-06-18 ; tâches longues, 2025-11-25).

## Constraints

- Textes en français ; surcouches `content/i18n/{en,de}/` mêmes clés, dans la même story (`config.content_file`).
- **Aucune fenêtre modale sur la zone de démonstration** (`EXPERIENCE.md`, Information Architecture) : accueil, confirmations, parcours guidé et mode formateur restent dans la page.
- **Aucune information au seul survol** : une raison, une consigne ou une aide est écrite à l'écran ; l'infobulle ne fait que la répéter.
- Couleurs par jetons de `tokens.css` seulement. Le vert « OK » est un jeton propre à HarnessLab (`ok-soft`, `DESIGN.md`), pas une modification de la charte générique.
- **État dans la séance** (décision 9) : la progression (H2), le mode formateur (H4) et le mémo (H5) sont rangés dans l'état de la séance (`AppSession`), jamais dans un état global de l'application, pour ne pas compliquer le lot I.
- Le parcours guidé (H1) et les réponses tirées des contenus (H7) ne cliquent jamais à la place de l'apprenant, sauf par un bouton « Faire cette étape » explicite, écrit au Journal. Ils n'appellent aucun modèle et ne touchent ni le cache, ni le journal du tour, ni les compteurs.
- Fait externe (prix, date, version, chiffre d'étude) : relu à sa source au moment de la story, avec la date de consultation dans le texte ou dans un commentaire de `content/`. Sinon, ne pas l'écrire.
- Fichiers partagés : `content/scenarios.yaml`, `content/ui.yaml`, `content/messages.yaml`, `static/app.js`, `static/pages.css`, `static/tokens.css`. Deux stories qui touchent le même fichier ne vont pas dans la même vague ; rebaser avant la revue.
- Pas de nouvelle dépendance Python ou JS sans accord d'Anaël.
- Les sélecteurs E2E existants restent valides, ou la story réaligne les scénarios qu'elle casse et les nomme dans son rapport.

## Non-goals

- Un palier « Français simple » complet en surcouche (décision 1, option C).
- Un tuteur fondé sur un modèle (décision 4, option c).
- La dictée vocale (décision 5) : réserve, seulement si un besoin d'accessibilité réel se présente, et jamais la dictée du navigateur.
- La refonte du programme en 11 modules (décision 6, option b).
- Les démonstrations A2A et le routeur de modèles (V2, décision 11).
- La réécriture de la mémoire globale, et l'isolation des outils par conteneur ou micro-VM (non-objectifs du lot du 2026-10-24).
- Changer la charte générique (décision 3, option b).
- Passer les outils MCP non nommés à « demander » (décision 10).
- Le serveur partagé, l'authentification et les séances par apprenant (lot I, reporté).

## Ordre conseillé

| Vague | Stories | Après |
|---|---|---|
| V1 | Lot A et lot B, répartis par fichiers touchés | |
| V2 | Lot D, puis lot C (C1 et C2 avant toute consigne plus visible que la ligne « À faire ») | V1 |
| V3 | Lots E, F et G | V2 ; E3 ← B1 ; F7 ← F4 ; G8 ← G1 et un essai d'une heure |
| V4 | Lot H | H1 ← E3 et C1 ; H7 ← H1 ; H5 ← H2 |

Le plan de run (vagues par fichiers, au plus N stories en parallèle) se fait au sprint planning, dans `run-autonome.md`.

## Idées en réserve

Rangées par la consolidation dans un lot, mais sans story au § 7 : à rattacher seulement si une story a de la marge, ou dans un lot suivant. I-08 (dictée, décision 5) ; I-10 (mode découverte) ; I-15 (défis) ; I-19 (exemple enregistré en secours) ; I-21 (carte du harnais qui se remplit) ; I-22 (repère léger, moyen, lourd) ; I-23 (« Qu'est-ce que c'est ? ») ; I-24 (ancres RAG) ; I-25 (rejeu pas à pas dans Comparer) ; I-26 (scénario « La facture ») ; I-28 (deux fois à température 0 sur un modèle cloud) ; I-29 (fin de tour annoncée, légende des éléments cliquables) ; I-30 (animation du trajet, carte de chaleur). I-31 (sous-agent sur un autre modèle) va en V2 ; I-32 (salle partagée) va au lot I.

## Success signal

- Un apprenant qui ne connaît pas HarnessLab fait le module 1 seul, parcours guidé activé, sans demander « et maintenant ? ».
- Le même prompt d'audit (`docs/audit-externe/prompt-audit.md`), rejoué sur la version livrée, ne relève plus aucun des constats signalés par trois familles (H-01, R-01, P-01, S-08, E-01, D-01, K-15).
- Chaque lot livré a son numéro de version, son tag et sa release.

## Open Questions

- Identifiants du run : `sprint-status.yaml` garde les lignes `b1-…`, `c1-…` et `d1-…` du run du 2026-12-18. Avant le run des lots A à H, les archiver en commentaire, pour que B1, C1 et D1 ne se confondent pas dans `avancement-run`.
- G3 : le palier de prix de Haiku 5.5 au-delà de 100 000 tokens, signalé par un rapport, est à lire sur la page de prix d'Anthropic au début de la story.
- R-07 et les points non vérifiés du § 4 de la consolidation : à reproduire en direct au début de F6 et de D3 ; s'ils ne se reproduisent pas, ne rien changer.

## Revue

### A1 · Passe 1 (2026-12-19, SHA revu 81723b0f, CI absente : branche locale non poussée, sur origin/main 7d9ed253 à jour)

- Important · medium · second avis 1 · corrigé (931f0c63) : `.scenario-todo` en nowrap + ellipsis, consigne tronquée dans la Vue humain à 1280 px (fr jusqu'à 91 car., de jusqu'à 114) et lisible nulle part ailleurs (le « i » montre la description). Retour à la ligne (`white-space: normal`, `overflow-wrap: anywhere`, `flex: 0 0 auto`) ; la `.chat` (`flex: 1; min-height: 0`) cède la hauteur.
- Important · medium · second avis 2 · corrigé (931f0c63) : même ellipse sur `#scenario-todo-banner` en projection ; même règle partagée.
- Nit · low · second avis 4 · corrigé : l'E2E ne voyait pas la troncature (`inner_text`) ; contrôle `scrollWidth/scrollHeight <= client…` ajouté sur la ligne et le bandeau. `chat height >= 60` gardé.
- Nit · low · second avis 3 · corrigé : le contrôle « sans scénario » sautait en silence ; il imprime désormais `SKIP` (aucun geste ne ramène à « sans scénario », le reset garde le scénario actif).
- Nit · low · second avis 5 · rejeté : `.layout` a déjà `flex: 1; min-height: 0` (pages.css), le bandeau `flex: 0 0 auto` ne déborde pas du body 100vh.
- Nit · low · second avis 6 · rejeté : exclure `todo_text` du miroir est voulu (textes traduits) ; sa présence par langue est testée par `test_every_scenario_has_a_short_todo_text_in_each_language`.
- Nit · low · reviewer · reporté : l'E2E ne joue que `reasoning` (85 car.) ; les textes de les plus longs (22 au-delà de 80 car.) prennent trois lignes à 1280 px, à regarder à la recette (capture `scenario-todo-de-1280`), raccourcir si la réponse manque de place.
- Complexité : 0 constat.

### G6 · Passe 1 (2026-12-19, SHA revu dfde2c38, CI absente : branche locale non poussée, sur origin/main 7d9ed253 à jour)

- Important · medium · second avis 1 · corrigé (2ff72b73) : l'export prenait le modèle chargé au moment de l'export (`_rag_lab_model_info`) ; un modèle changé après le tour faussait `gen_ai.request.model`, `gen_ai.provider.name` et le SpanKind. Désormais `trace_otel.turn_model(active_model)` lu dans le `turn_started` du tour. Test `test_model_is_the_one_the_turn_ran_on_not_the_one_loaded_at_export` (échoue sans le correctif).
- Nit · low · second avis 2 · corrigé : outils appariés par `(call_id, step_id)` (une étape par appel d'outil, `{turn}.main.s{n}`) au lieu de l'ordre FIFO ; `call_id` seul ne suffit pas, il est celui de l'appel modèle et peut porter plusieurs outils.
- Nit · low · second avis 3 · rejeté : `gen_ai.provider.name` n'est pas exigé sur `gen_ai.invoke_agent.internal` (registre v0.1.0 relu le 2026-12-19). Relecture : `gen_ai.agent.invocation.root` y est conditionnellement requis (invocation non imbriquée) → ajouté, avec `gen_ai.request.model` (Recommended).
- Nit · low · second avis 4 · rejeté : clé `rag_lab.otel.no_turn` sous `rag_lab`, accepté par l'orchestrateur (mêmes messages que l'export de l'atelier).
- Nit · low · second avis 5 · corrigé en partie : test d'outil en erreur ajouté (`error.type`, statut ERROR, tour non en erreur) ; sous-agent, compaction, erreur de modèle et tour interrompu non testés (non bloquant). Les refus sont sautés sans l'extra otel, comme dans `test_rag_lab_otel.py`.
- Complexité : 0 constat (export sur demande, un parcours du journal par export).

### F2 · Passe 1 (2026-12-19, SHA revu 33b013a9, CI absente : branche locale non poussée, sur origin/main aeacf4db à jour)

- Important · medium · second avis 1 · corrigé (f5ffda67) : `asked()` prenait la dernière entrée de `ev.runs`, or `Map.set` sur une clé existante garde sa place (Q1, Q2, Q1 rejouée → Q2 affichée). `collectRun` supprime puis réinsère la clé, et `asked()` lit d'abord `store.run.question`, la question de la dernière exécution de la page.
- Nit · low · second avis 2 · corrigé : « trop peu pour conclure » écrit sous la barre quand `too_few` (ligne pleine largeur `.rag-eval-bar-few`), plus seulement dans le détail.
- Nit · low · second avis 3 · corrigé : une question libre n'entre pas dans `ev.runs` ; la synthèse retombait sur la première question du jeu avec « aucune exécution de cette session ». Elle affiche désormais la question libre avec `summary.question_free_text` (fr/en/de) : les barres portent sur le jeu.
- Nit · low · second avis 4 · rejeté : le dépôt n'a aucun test qui exécute du JS par node ; ordre de la Map vérifié par `node -e`, comportement couvert par l'E2E `s_rag_lab_evaluate`.
- Complexité : 0 constat (barres et synthèse : un parcours des agrégats par rendu, liste bornée par architectures × mesures).

### B3 · Passe 1 (2026-12-19, SHA revu 5f37b73c, CI absente : branche locale non poussée, sur origin/main aeacf4db à jour)

- Important · medium · second avis 1 · corrigé : « plus faibles hors de l'anglais » (fr/en/de, docs/securite.md) restait un fait externe sans source relue. Remplacé par « HarnessLab ne mesure pas leur taux d'erreur, en français comme en anglais », vérifiable sans source externe.
- Important · medium · second avis 2 · corrigé : renvoi à un atelier « Attaques RAG » qui n'existe pas. Remplacé par les vrais libellés : carte « Document piégé » (Atelier RAG, onglet « 3 Attaquer ») ; en « Trapped document » (RAG workshop, « 3 Attack ») ; de « Präpariertes Dokument » (RAG-Werkstatt, « 3 Angreifen »), relus dans rag_attack.yaml, rag_lab.yaml et ui.yaml de chaque langue.
- Nit · low · second avis 3 · corrigé : la liste bannie de `test_security_texts_state_the_true_limits` couvre aussi « llama-guard », « hors de l'anglais » (et en/de), « attaques rag » (et en/de), sur les YAML et la doc ; la doc doit citer la carte « Document piégé ».
- Nit · low · second avis 4 · rejeté : « passeport non détecté » est conforme à guardrails/pii.py (aucun motif passeport) ; texte gardé.
- Vérifié contre le code : 22M (guardrails/injection.py), `github_token.json`, `api_keys.json`, `hf_token.json` dans `data_dir()`, aucun usage de keyring ni DPAPI dans src/ ; seule la section `security` touchée dans messages.yaml et ui.yaml.
- Complexité : 0 constat (textes et test statique).

### B4 · Passe 1 (2026-12-19, SHA revu c513079b, CI absente : branche locale non poussée, sur origin/main df5607c8 à jour)

- Important · high · second avis 1 · corrigé : « le score va de −1 à 1 » faux pour l'atelier (`score_of` borne à [0, 1]). Le texte (fr/en/de) dit la similarité cosinus de −1 à 1 en théorie, ramenée à 0 pour les valeurs négatives, score affiché de 0 à 1 ; le test vérifie les deux mentions et exécute `score_of` (distance 2 → 0).
- Important · high · second avis 2 · corrigé : commentaire « Consulté le 2026-12-19 … cursor.com » sans lecture réelle, retiré ; le test interdit « Cursor » dans tout le fichier, commentaires compris.
- Important · medium · second avis 3 · corrigé : URL arXiv ajoutées aux commentaires RAPTOR et CRAG (fr/en/de) ; résumés relus le 2026-12-19 (API arXiv) : RAPTOR « recursively embedding, clustering, and summarizing », CRAG « large-scale web searches are utilized as an extension », cités dans les commentaires. Contresens fr « embarque » → « calcule les embeddings ». Test de présence des URL.
- Important · medium · second avis 4 · corrigé : « chez un fournisseur cloud, 0 ne garantit pas… » sans source, remplacé (glossaire et llm_lab, fr/en/de) par « HarnessLab ne vérifie pas que c'est le cas chez un fournisseur cloud ».
- Nit · low · second avis 5 · corrigé : juge LLM de l'atelier RAG : onglet Évaluer (juges local et cloud, rag/evaluation.py) et décisions sous le seuil seulement cascade activée (rag/decision.py) ; « petit modèle local » retiré (le panel d'Évaluer a aussi un juge cloud).
- Nit · low · second avis 6 · corrigé : « ; Der Agent » → « ; der Agent ».
- Important · medium · second avis 7 + reviewer · corrigé : le correctif avait fait diverger l'allemand (messages « Baustein „Leitplanken“ » contre tuile « Schutzmechanismen » et « In der Kachel „Schutzmechanismen“ ändern »). Tout passe à « Leitplanke(n) », terme du glossaire et de rag_attack : bricks/guardrails.yaml, ui.yaml (2067, 2126-2128, 2149), messages.yaml (1982), lignes existantes seulement. demo_files/guide_harnais.md (corpus) non touché.
- Nit · low · second avis 8 · corrigé : test allemand étendu à tous les YAML de i18n/de (ni « garde-fou » ni « Schutzmechanism »), test MCP exige « GitHub », test Cursor sur tout le fichier.
- Vérifié contre le code : quatre serveurs MCP (glossaire stdio, data.gouv.fr et Microsoft Learn publics dans `[mcp.urls]`, GitHub par jeton dans mcp/github_auth.py) ; RAPTOR de l'atelier sur vecteurs tf×idf sans embedding (rag/raptor.py).
- Complexité : 0 constat (textes et tests statiques).
