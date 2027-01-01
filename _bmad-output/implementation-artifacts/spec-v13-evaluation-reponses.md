---
title: 'V13 : Évaluation, mode d''emploi et réponses lisibles'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

# V13. Évaluation : mode d'emploi et réponses lisibles

Source : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, section V13, et sa fiche `fiche-v13.md` (contrat d'API, écran, tests).

## Choix

| Sujet | Choix |
|---|---|
| Une seule lecture des enveloppes | `agent_eval/steps.py` décide de ce qu'est une étape ; `side_by_side.py` en coupe les textes, `transcript.py` les donne entiers. `/side_by_side` est inchangé (ses tests aussi) |
| Texte écrit avec un appel d'outil | Dans le champ `text` de la première étape `ask` de l'appel, pas dans une étape de plus : les étapes restent celles du tableau. La réflexion suit la même règle |
| Réponse retenue par les garde-fous | Le texte vérifié (`turn_ended`), sinon « Réponse retenue par les garde-fous ». Le tableau dit toujours « Ne répond rien » |
| Demande illisible | `arguments` porte la demande telle que le modèle l'a écrite |
| `GET /state` | Champ ajouté, `needs_model` : aucun modèle et aucun en route. Il distingue « à choisir » d'un chargement en cours |
| Encadré de départ | Visible aux trois étapes ; son bouton est alors le seul bouton plein de la page |
| Fiche du cas à l'étape 2 | Repliée (« Ce que ce cas demande et vérifie ») dès qu'il y a des réponses, pour que celles-ci viennent en premier |

## Reports

- `evaluation.js` garde l'état et les requêtes, « Les réponses » est dans `evaluation-answers.js` : la ligne d'étape guidée (V9) peut s'ajouter sans toucher au second.
- Défaut préexistant, non corrigé (« Ne bouge pas » : l'alignement et `/side_by_side`) : avec un modèle cloud, les arguments d'un outil arrivent en JSON (une chaîne) et `side_by_side` ne lit qu'un dictionnaire. Le tableau écrit donc `read_file()` sans chemin et ne marque pas « Écart » deux chemins différents. « Les réponses » montre les arguments.

## Vérifié

- E2E par le verrou : `agent_eval`, `evaluation_page`, `evaluation_reponses`, `barre_du_bas`, `disciplines`, `clavier_lecteur`, `ui_language`, `bar_footprint`.
- « Exécution oubliée » n'a pas d'E2E : la page retire d'elle-même une exécution que le serveur ne liste plus. Cas couvert par les tests Python et par le rendu du module sous node.
