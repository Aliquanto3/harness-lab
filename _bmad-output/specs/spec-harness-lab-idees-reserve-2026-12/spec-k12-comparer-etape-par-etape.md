---
title: K12 - « Comparer » étape par étape
status: review
lot: K
story: K12
date: 2026-12-21
---

# K12 - « Comparer » étape par étape

Story : entrée `K12` de `stories.yaml`. Sous les quatre lignes de « Comparer » (Atelier RAG), une vue repliable « Étape par étape » met côte à côte, étape par étape, l'exécution épinglée et la courante, avec ◀ ▶ et « Étape n sur m : nom ». Le premier écart est écrit (« Premier écart : … ») et la vue s'ouvre dessus ; une étape présente d'un seul côté est dite absente de l'autre ; une épingle illisible (sans noms d'étapes) laisse les quatre lignes et dit pourquoi la vue manque. Rien n'est relancé : la vue lit les étapes déjà gardées par l'épingle.

## Revue

### Passe 1 (2026-12-21, SHA revu fde0d381, CI absente)
Branche rebasée sur `origin/main` (2f0daee4, K7) sans conflit. CI absente : `ci.yml` ne tourne que sur les PR et sur `main`.
- Important · medium · revue · corrigé : une épingle faite avant Q7 n'a pas de `decision_text`. La signature d'étape lisait `undefined` (sérialisé `null`) contre `""` côté courant, donc la vue annonçait « Premier écart : Chunking » sur deux exécutions identiques. Le texte absent se lit maintenant comme vide. Vérifié par mutation : sans le correctif, l'E2E `rag_lab_compare_steps` échoue sur « Premier écart : Chunking ».
- Nit · low · second avis 1 · corrigé : `renderCompare` est rappelé à chaque événement de l'atelier et ramenait la vue au premier écart. L'étape lue est gardée tant que ce sont les deux mêmes exécutions (clé : dates et questions de l'épingle et de la courante).
- Nit · low · revue (complexité) · corrigé : la construction poussait les frames une à une, et `createStepper` redessinait l'étape à chaque `push` (n dessins par rendu). Remplacé par un seul `load`, avec une garde dans `show` pour une liste vide.
- Pre-existing · low · second avis 2 · rejeté pour la story : le bouton de droite de `createStepper` (« Dernière étape », `aria-pressed`) est la convention du module pour les pas fixes (lot 6, `liveText`), déjà employée par `llm.js`. À traiter dans `diagram.js` s'il faut le changer, pas dans K12.
- Nit · low · second avis 3 · rejeté : une étape présente d'un seul côté fait diverger la chaîne : ses passages n'existent que d'un côté. La compter comme premier écart suit le critère 1 (« marquée absente du côté épinglé »). Dans le cas du critère 2, la fusion précède le reranking et reste bien le premier écart (vérifié par l'E2E).
- Nit · low · second avis 4 · rejeté : c'est inatteignable, puisque `check_chain` (rag/lab.py) refuse une chaîne qui contient deux fois le même `kind` (message `once`).
- Nit · low · second avis 5 · rejeté (garde ajoutée quand même) : une exécution terminée `ok` a toujours des étapes. Seule une épingle bricolée dans `localStorage` pourrait n'en avoir aucune, et alors toutes les étapes courantes sont dites absentes côté épinglé. Le cas « aucune étape des deux côtés » ne peut pas arriver ; `show` l'ignore désormais sans erreur.
- Nit · low · second avis 6 · rejeté : la courante sort de `snapshotOf` à partir des étapes de la séance, qui portent toujours `kind` et `label_text`. Seule l'épingle peut donc être illisible, et le message a raison de parler d'elle.
- Important · medium · second avis 7 · corrigé : la logique n'était testée par aucun test, et l'E2E `rag_lab_views` ne tourne pas sur ce poste (un échec antérieur sur main l'arrête à `embed_passages`). `stepsView` est maintenant exporté, et un nouvel E2E, `rag_lab_compare_steps`, sans modèle ni index, le dessine à partir de deux instantanés fixes au format de `snapshotOf`. Il couvre le premier écart à la fusion (critère 2), ▶ vers « Reranking » absent côté épinglé (critère 1), ◀ ◀ vers une étape identique, l'étape lue gardée après un nouveau dessin, l'absence d'écart (deux exécutions égales, épingle d'avant Q7) et l'épingle illisible (critère 3). Le dépôt n'a pas de tests Node. Ajouté à `tools/e2e/README.md`.
- Nit · low · second avis 8 · corrigé : la docstring de `s_rag_lab_views` cite maintenant la vue « Étape par étape », et l'entrée README de ce scénario aussi.
- Reporté : le contrôle K12 de l'E2E `rag_lab_views` (vraie exécution épinglée puis relancée) ne peut pas tourner sur ce poste. À rejouer par Anaël : `uv run --with playwright==1.56.0 python tools/e2e/run_e2e.py --channel msedge --only rag rag_rerank rag_lab_views rag_lab_compare_steps`
- Tests : 6679 passés (rag_lab, rag_lab_views, rag_lab_self_rag, ui_texts, i18n, backend_messages, text_accuracy, content_language) ; contrôle rapide et ruff au vert ; E2E `rag_lab_compare_steps` : 6 contrôles au vert ; captures restaurées.

### Passe 2 (2026-12-21, SHA revu 83120fc6, CI absente)

- Nit, low, relecture : `stageSignature` avec `?? ""` ne masque pas d'écart réel. Une valeur présente d'un côté (« x ») et absente de l'autre (undefined) donne « x » contre « » : écart signalé. Seule l'absence contre le vide est tenue pour égale (épingle d'avant Q7). Une épingle d'avant Q7 comparée à une exécution courante qui a une phrase de décision est signalée comme écart : acceptable, la phrase n'existait pas. Aucune action.
- Aucun constat : l'étape lue est gardée pour la même paire (`at` + question des deux côtés) et réinitialisée sur le premier écart quand l'épingle ou la courante change (E2E : « redessinée », puis `t3`/`t4` : étape 1).
- Aucun constat : l'export de `stepsView` ne change rien pour la page (appel inchangé dans `renderCompare`, aucun effet de bord à l'import).
- Aucun constat : l'E2E `rag_lab_compare_steps` vérifie des textes et des positions exacts (« Étape 6 sur 9 : Fusion (RRF) », absence côté épinglé, verdicts) ; chaque contrôle peut échouer.
- Aucun constat : K12 ne touche pas `rag.js` ; rien ne cohabite mal avec les ancres de K11 (rebase propre).
- Tests : 360 passés (suites ciblées) ; E2E `rag_lab_compare_steps` et `rag_lab_attack` : 46 vérifications, 0 en échec ; captures restaurées.
