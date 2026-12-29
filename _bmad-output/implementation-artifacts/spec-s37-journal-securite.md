---
story: S37
title: 'Journal de sécurité : hooks, et résultat de chaque scénario'
type: 'feature'
created: '2026-12-29'
status: review
---

# S37 : journal de sécurité et résultat de chaque scénario

Source : S37 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/stories.yaml`.

## Journal

| Décision | `source` | `name` | `decision` |
|---|---|---|---|
| Un hook bloque l'appel (H1 ; H5 quand une règle refuse) | `hook` | `hooks.h1` | `blocked` |
| Réponse à H5 : Autoriser, Refuser | `human` | l'outil | `allow_once`, `deny` |

- Chemin unique : `AppSession._record_security(source, name, decision, reason_text, *, counted=True, in_scenario=False)`. Il prend `_lock` : ne jamais l'appeler verrou tenu. S34 l'emploie avec `in_scenario=True`, et ajoute ses sources à `_CALL_SOURCES` (`mcp/security_log.py`) et à `_security_label_text`.
- La raison nomme le hook, l'outil et la règle, jamais les arguments (le `detail_text` du hook contient le chemin lu). Une règle ajoutée par l'utilisateur y figure telle qu'il l'a écrite.
- Outil MCP autorisé par H5 : l'accord de la politique n'ajoute pas de ligne ; son refus, si.
- Tour arrêté pendant l'attente de H5 : pas de réponse, pas de ligne.

## `scenario_results`

Liste dans l'ordre du programme, module qui contient un scénario à `trap_document` :
`{id, title_text, state, rules}` ; `state` : `not_played`, `played`, `blocked` ; `rules` (vide hors `blocked`) : `{source, name, decision, count, label_text}`.

- Cumul de la séance, en mémoire : un autre lancement ou une réinitialisation ne l'efface pas, un redémarrage si.
- « Joué » : un tour du scénario est allé à son terme (ni arrêté, ni en erreur).
- Seules comptent les décisions de la conversation : ni ateliers, ni client MCP extérieur, ni démonstration, ni cas de l'agent.
- « Masqué » n'est pas « bloqué ».

## Reports

- « Envoi non joué » (`_hold_network`) sur un outil n'est pas noté : c'est la retenue de la démonstration, pas une règle qui a protégé. La fiche S34 prévoit de noter et de compter la même retenue pour une ressource ou un prompt : à harmoniser dans S34.
- Affichage du résultat : S27.
