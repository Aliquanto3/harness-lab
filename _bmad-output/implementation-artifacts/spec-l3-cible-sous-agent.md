---
title: 'L3 : sous-agent sur un autre modèle (séance, intention et schéma)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

Le sous-agent tourne sur le même modèle que l'agent principal (défaut), sur un modèle cloud déclaré avec clé, ou sur un modèle local quand l'agent principal est cloud. Le serveur calcule les choix et leurs raisons ; l'écran est L4. Fiche L3 de `spec-harness-lab-v2-agents`, contrat § 1 à 4, et points reçus de la revue de L2.

## Comportement

| Point | Règle |
|---|---|
| Intention | `POST /api/intentions/subagent_model {target_id, confirmed}`, classe (b), en `idle` seulement. Refus 409 `{detail, reason}`, `reason` étant la dernière partie de la clé (`unconfirmed`, `no_key`, `two_local`…), `memory` ou `unavailable` ; cible inconnue : 404. Rien ne change après un refus |
| Confirmation | Gardée dans la séance, par modèle ; choisir ce modèle comme modèle principal (`acknowledged`) vaut confirmation. Contrôlée au choix et à chaque délégation |
| Réglage | `[subagent] model = "same"`, remplacé par `subagent.model` de `settings.json`, écrit au choix (après chargement réussi pour un modèle local) |
| Modèle local | Chargé au choix, dans le créneau génératif, sur le thread de travail, en `model_load` ; budget contrôlé avant, refus chiffré. Ses `model_load_*` portent `brick = subagent`. Rechargé quand un modèle cloud en remplace un autre |
| Agent principal local | La cible locale revient à « même modèle », raison dans `note_text` de la brique |
| Cible indisponible | La délégation échoue avec sa raison, sans repli. Un réglage illisible ou un modèle disparu reste la cible, avec la raison `unknown` |
| Réinitialisation | Retour au réglage (`settings.json`, sinon `harness-lab.toml`), pas à « même modèle » d'office |
| Relecture | La cible cloud est relue dans la configuration à chaque usage ; `/api/state` et les routes de clé, de prix et de liste renvoient `bricks_changed` si un choix change |
| Trace | `subagent_started.model` (absent = même modèle) ; l'export OTel reçoit un span `invoke_agent` par sous-agent, à son modèle, parent de ses appels (ils n'étaient pas exportés) ; nœud `core.model_sub` selon l'hébergement de la cible |
| Exécution de cas d'agent | Garde la cible de la séance ; `Run.subagent_model` l'enregistre |

## Écart assumé

FR-43 reprend un choix mémorisé sans avertissement. Ici, une cible cloud reprise d'un réglage attend une confirmation dans la séance : la délégation échoue avec `unconfirmed` d'ici là (consigne de l'orchestrateur, « aucun contenu vers le cloud sans confirmation dans la séance »).

## Reports

- L4 : sélecteur, avertissement, nom du modèle dans Orchestration et au schéma ; textes « même modèle » de `content/bricks/subagent.yaml` et `main.arch.sub_robot`.
- Fenêtre d'un sous-agent local : celle réglée à son chargement ; un changement de fenêtre sous un agent principal cloud ne le recharge pas.
- `trace/tree.py` ne lit que l'atelier RAG, sans sous-agent : rien à y changer.

## Tests

`tests/test_subagent_target.py` : faux moteur local, adaptateurs cloud réels sur `httpx.MockTransport`.
