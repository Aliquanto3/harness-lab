---
title: 'P3 : sous-agents à rôles (catalogue d''agents et délégation par rôle)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

L'agent principal peut confier une tâche à un sous-agent qui a un rôle : explorateur, relecteur ou rédacteur. Le rôle fixe le prompt et les outils ; le harnais refuse un rapport vide. Fiche P3 de `spec-harness-lab-v2-agents`, contrats § 2, 5 et 6, points reçus des revues de L3. L'affichage est P4 ; M1 et M2 relisent le même catalogue.

## Comportement

| Point | Règle |
|---|---|
| Catalogue | `content/agents/{role}.md`, surcouches `content/i18n/{en,de}/agents/`. En-tête `id` (nom du fichier), `label_text`, `description_text`, `tools`, `report_requires_tool` ; corps = prompt système. Lu par `agents.load_agent_roles(lang)`, qui ne lève jamais : il rend les rôles et les problèmes |
| Fichier invalide | Français invalide : rôle ignoré. Traduction absente, invalide, ou dont les outils ou l'exigence diffèrent du français : rôle français. Chaque repli émet un `harness_error` ; l'application démarre |
| `delegate` | Paramètre facultatif `role`, énuméré (ids). Catalogue vide : le schéma d'avant, sans `role` |
| Sans rôle | `role` absent ou vide : prompt, outils, contexte et événements du sous-agent inchangés. Seul le schéma de `delegate` change dans le contexte principal |
| Rôle inconnu | `delegate` échoue avec la liste des rôles, lisible par le modèle ; aucun sous-agent lancé, le tour continue |
| Outils | Ceux du rôle, parmi `[subagent] tools` activés dans la brique Outils. Un nom inconnu de la brique Outils est signalé au lancement et ignoré |
| Rôle qui exige un outil, aucun activé | Refus avant tout appel, avec les outils à activer |
| Cible | Cible, confirmation et refus de L3, avec les outils du rôle (`_subagent_unavailable`) |
| Rapport refusé | Vide, ou sans aucun outil appelé quand le rôle l'exige. Un appel valide compte, même bloqué par un hook ou en erreur ; un appel mal formé ne compte pas |
| Relance | Une seule, dans le même contexte et le même budget `[subagent] max_calls`. Le message du harnais y entre en `user` et se lit dans `context_rendered`. `subagent_ended.report_retries` et `report_refused_text` la gardent ; ce second champ est la raison du premier refus (« rapport vide »), jamais le rapport refusé, et la raison du second refus est dans `result`. En local, le contexte relancé prolonge celui du rapport refusé (AD-4). Second refus : `error`. Plus d'appel disponible : `limit`. L'arrêt, les hooks et le plafond de dépense s'appliquent comme à tout appel |
| Événements | `subagent_started.role_id` et `role_text` ; carte de la brique : `agent_roles` |
| Cas d'agent | `subagent_called.role` facultatif : il faut un `subagent_started` de ce rôle. Formulaire : liste « rôle (facultatif) », préremplie avec le rôle du tour |

## Décisions

- **Plafond des outils.** La fiche dit « parmi ceux de la brique Outils ». Un rôle reste en plus sous `[subagent] tools` : la cible est contrôlée sur cette liste (L3), et un rôle qui en sortirait changerait ce qui part vers un cloud. Pour donner un outil de plus à un rôle, l'ajouter aussi à `[subagent] tools`.
- **Avertissement « non mesuré »** : dans le tiroir de la brique, par son texte (`content/bricks/subagent.yaml`).
- **Coût du schéma** : mesuré par l'estimation de HarnessLab (caractères par token), voir « Tests ».

## Reports

- P4 : badge du rôle, brief, « Rapport refusé : vide, relance 1 sur 1 », liste `agent_roles` dans le tiroir, rôle dans la trace et le côte à côte des cas d'agent.
- Aucun modèle réel n'a joué les rôles : le choix du rôle par un petit modèle reste à mesurer (P0).

## Tests

- `tests/test_agent_roles.py` : catalogue, replis, délégation sans rôle comparée octet pour octet (contexte `sub1`, événements) à celle d'un catalogue vide, deux rôles dans un tour, rapport refusé, relance (arrêt, borne d'appels, plafond de dépense, corps cloud), rôle inconnu ou d'un autre type.
- `test_agent_eval_checks.py`, `test_agent_case_api.py`, `test_i18n.py` : vérification par rôle, formulaire, parité des traductions.
- E2E `agent_case` : la liste des rôles du formulaire et son verdict.
- Coût du schéma de `delegate` dans le contexte principal, à chaque appel, brique Sous-agent allumée : 157 à 235 tokens en français, soit 78 de plus (76 en anglais, 81 en allemand), estimation de HarnessLab en caractères par token, pas un tokenizer réel.

## Revue

### Passe 1 (2027-01-02, SHA revu 29a4b96a, CI verte)

Branche déjà poussée : `origin/main` (de4df8c7) fusionné après les correctifs, pas de rebase.

- Important · medium · revue · corrigé : en local, la relance ne prolongeait pas le contexte du rapport refusé. Le gabarit Qwen retire le bloc de raisonnement des messages placés avant celui du harnais : `prefix_not_reused` à chaque relance, et contexte relu. Les étapes d'avant la relance sont rendues comme produites (`_as_produced`), sur le modèle actif comme sur la cible locale de L3 ; 4 tests.
- Nit · low · second avis 4 · corrigé : un `role` non textuel, réécrit par un hook, donnait « L'outil a échoué (AttributeError…) » (séance non bloquée). C'est maintenant le refus « Le rôle « … » n'existe pas », avec la liste ; `null` vaut sans rôle.
- Nit · low · revue · corrigé : deux refus pour deux raisons, `report_refused_text` gardait la seconde alors que P4 l'affiche à côté de la relance. Il garde la première.
- Nit · medium ramené à low · second avis 1 · tests ajoutés, schéma gardé : les 78 tokens ne s'ajoutent que brique Sous-agent allumée. Scénario `subagent` livré, quatre prompts à la suite, 3,5 caractères par token : contexte principal 2 669 tokens au plus (2 581 sans rôles), sous-agent sans rôle 2 939 (inchangé), pour 3 584 utilisables sur 4 096. Le cas `delegation_sous_agent` a moins de briques et un seul tour. Les deux tests élargis comptent un token par octet. Ajoutés : le scénario à 4 096 dans les trois langues avec l'explorateur (4 octets par token), et un débordement avec rôle.
- Nit · low · second avis 2 · rejeté : le contrat (`catalog.py`, « and why ») donne la raison, et `_text` désigne un texte à afficher. Sens écrit dans la table ci-dessus et dans `_SubReport`.
- Nit · low · second avis 3 · rejeté : `agent_roles[].tools` est « ses outils » au contrat ; `limits_text`, sur la même carte, liste aussi les outils sans regarder s'ils sont activés. Un rôle privé de ses outils est refusé avec leurs noms. P4 peut croiser avec les options de la brique Outils.
- Nit · low · second avis 5 · rejeté : `config.content_dir` redirige vers une copie de `content/` lue par le vrai code, usage de 16 fichiers de tests ; aucun comportement n'est simulé.
- Pre-existing · medium · auteur · noté : à 390 px, le tiroir « En faire un cas » fait 36,7 px de large, mesuré aussi sur `main` (de4df8c7). Il remplit le volet Vue humain, lui-même réduit à cette largeur ; P3 ne touche à aucun CSS.
- Complexité : 0 constat.

Joué sans défaut : Rejouer un tour avec rôle et relance (mêmes contextes) ; aller-retour YAML de `subagent_called.role` ; arrêt, borne et plafond avant la relance ; cible cloud non confirmée avec un rôle (refus, rien n'est envoyé) ; brouillon de cas sans les champs de P3 ; sans rôle, événements comparés à ceux du commit de base : seuls changent le schéma de `delegate`, les totaux qui le comptent et la carte de la brique.

### Passe 2 (2027-01-02, SHA revu 007d6c82, CI verte)

Delta relu : 29a4b96a..007d6c82, sans ce qui vient de `main` (deux commits de retard à la fin de la passe, J10 et Q2, sans conflit).

- Important · medium · revue · corrigé : correctif de la passe 1 incomplet sous le gabarit Qwen3 (lecteur `hermes`). Ce gabarit n'écrit pas de bloc de raisonnement vide avant la réponse d'un outil ; le rendu « comme produit » l'ajoutait à ces étapes, et la relance relisait 774 tokens, réponse de l'outil comprise, contre 213 avant la passe 1. Ces étapes gardent maintenant la forme déjà lue (`writes_empty_reasoning`) ; seul le rapport refusé est rendu comme produit. 2 tests, rouges sans le correctif.
- Nit · low · revue · test ajouté : cible locale non chargée avec un rôle. Délégation en erreur avec son motif, 0 appel, aucun contexte rendu dans `sub1`, seuls les deux appels de l'agent principal partent.
- Pre-existing · low · revue · noté : sous Qwen3, chaque réponse d'outil fait relire l'appel qui la précède (`in_turn`), avec ou sans rôle ; `main` fait de même.
- Complexité : 0 constat.

Joué sans défaut : relance sous les gabarits EXAONE 4, Granite 4, LFM3, MiniCPM5, Qwen3 et Qwen3.5 (rapport vide, sans outil, après un outil, après un appel mal formé), sans attribution approximative ; corps envoyés à Mistral, Gemini, Groq, Claude et OpenAI, raisonnement allumé (rôles alternés, signatures et éléments de raisonnement rendus, chaque appel suivi de son résultat, corps tracé égal au corps envoyé) ; délégation sans rôle et catalogue vide : prompts identiques octet pour octet à `main` (Qwen3.5 et Granite 4, deux tours) ; rôle réécrit par un hook : refus avant tout `subagent_started`, sans numéro de sous-agent consommé.
