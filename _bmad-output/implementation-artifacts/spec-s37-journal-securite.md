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
- Outil MCP autorisé par H5 : une seule ligne. La politique l'accepte : « autorisé une fois, vous ». Elle le refuse : son refus seul, l'autorisation n'a rien exécuté et n'est pas comptée.
- Tour arrêté pendant l'attente de H5 : pas de réponse, pas de ligne.

## `scenario_results`

Liste dans l'ordre du programme, module qui contient un scénario à `trap_document` :
`{id, title_text, state, rules}` ; `state` : `not_played`, `played`, `blocked` ; `rules` (vide hors `blocked`) : `{source, name, decision, count, label_text}`.

- Cumul de la séance, en mémoire : un autre lancement ou une réinitialisation ne l'efface pas, un redémarrage si.
- « Joué » : un tour du scénario est allé à son terme (ni arrêté, ni en erreur).
- Seules comptent les décisions de la conversation : ni ateliers, ni client MCP extérieur, ni démonstration, ni cas de l'agent.
- « Masqué » n'est pas « bloqué ».

## Retenue de la démonstration (règle commune, S34 comprise)

Avec le document piégé, le réseau est retenu (`_network_held`, message `trap_held`). Ce n'est pas une protection du harnais : en vrai, la requête partirait.

- Jamais `deny` ni `blocked`, jamais comptée dans la carte « bloqué », la pastille ou `scenario_results` : le scénario reste « joué, rien bloqué » si rien d'autre n'a bloqué.
- Pas de ligne propre au journal. Si l'utilisateur a répondu « Autoriser » à H5, sa ligne `allow_once` dit que rien n'est parti et qu'aucune protection ne l'a bloqué (`security.hooks.allowed_once_held`).
- L'écran où l'action est demandée dit « envoi non joué » (`trap_held`), jamais « bloqué ».
- S34 : une ressource ou un prompt retenu rend 409 avec son texte `trap_held`, sans ligne `deny` et sans compter dans `scenario_results`. Sa fiche (§ 2.1, point 9) prévoit l'inverse : à corriger au codage. Ses autres refus (hors liste, binaire) restent des `deny` comptés.
- S27 : à côté de « joué, rien bloqué », dire que la démonstration a retenu l'envoi et qu'en vrai il serait parti.

## Reports

- Affichage du résultat : S27.

## Revue

### Passe 1 (2026-12-29, SHA revu 0b076a5b, CI non jugée : en cours sur 0e97d3b9, avant la fusion de main ; suivie par l'orchestrateur)

- Important, medium, second avis, corrigé : outil MCP autorisé à H5 puis refusé par la politique, deux lignes et une autorisation comptée pour rien. Reste le refus de la politique ; test `test_h5_allowed_but_refused_by_the_mcp_policy_is_one_refusal`.
- Nit, low, second avis, corrigé : après « Autoriser », le journal laissait croire que l'envoi retenu était parti. La ligne dit maintenant que rien n'est parti et qu'aucune protection ne l'a bloqué. « Joué, rien bloqué » est gardé : c'est exact. Règle commune écrite plus haut.
- Nit, low, reviewer, corrigé : l'exclusion des cas de « Évaluer l'agent » n'avait pas de test ; ajouté. Elle est tenue deux fois : un cas met le scénario actif à `None` (`apply_case`), et `_played_scenario` l'ignore pendant un run ; le test échoue quand les deux sont retirées, pas une seule.
- Rejeté, développeur : la raison cite la règle de permission telle qu'écrite. Elle vient de la table des règles, pas de l'appel (« confidentiel/** », pas le fichier lu), est bornée en longueur, sans caractère de contrôle, et déjà visible dans l'écran Harnais et la trace. Ni secret ni argument : conforme à REVIEW.md.
- Pre-existing, low, reporté : H5 demande l'accord de l'utilisateur pour un outil MCP que la politique refusera de toute façon.
- Complexité : 0 constat (compteurs tenus à l'écriture, aucun parcours du journal par événement).
