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
| Relance | Une seule, dans le même contexte et le même budget `[subagent] max_calls`. Le message du harnais y entre en `user` et se lit dans `context_rendered`. `subagent_ended.report_retries` et `report_refused_text` la gardent. Second refus : `error`. Plus d'appel disponible : `limit`. L'arrêt, les hooks et le plafond de dépense s'appliquent comme à tout appel |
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
