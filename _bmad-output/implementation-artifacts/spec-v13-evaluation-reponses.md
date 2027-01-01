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
| Réponse retenue par les garde-fous | Le texte vérifié (`turn_ended`), sinon « Réponse retenue par les garde-fous », dans le tableau aussi (revue) |
| Demande illisible | `arguments` porte la demande telle que le modèle l'a écrite |
| `GET /state` | Champ ajouté, `needs_model` : aucun modèle et aucun en route. Il distingue « à choisir » d'un chargement en cours |
| Encadré de départ | Visible aux trois étapes ; son bouton est alors le seul bouton plein de la page |
| Fiche du cas à l'étape 2 | Repliée (« Ce que ce cas demande et vérifie ») dès qu'il y a des réponses, pour que celles-ci viennent en premier |

## Reports

- `evaluation.js` garde l'état et les requêtes, « Les réponses » est dans `evaluation-answers.js` : la ligne d'étape guidée (V9) peut s'ajouter sans toucher au second.
- Arguments d'outil d'un modèle cloud perdus dans le tableau : corrigé en revue (ci-dessous).

## Vérifié

- E2E par le verrou : `agent_eval`, `evaluation_page`, `evaluation_reponses`, `barre_du_bas`, `disciplines`, `clavier_lecteur`, `ui_language`, `bar_footprint`.
- « Exécution oubliée » : E2E ajouté en revue (vingt exécutions lancées d'un second onglet).

## Revue

### Passe 1 (2027-01-01, SHA revu b95e3b10, CI verte)

| Étiquette | Gravité | Source | Constat | Suite |
|---|---|---|---|---|
| Important | medium | orchestrateur | Modèle cloud : les arguments d'un outil (du JSON) manquaient dans le tableau, deux chemins différents n'étaient pas marqués « Écart » | corrigé dans `steps.py`, lu une fois pour les deux vues ; test au format cloud |
| Important | medium | revue | Exécution oubliée par le serveur pendant que la page est ouverte : un bloc vide, sans un mot | corrigé (`evaluation.js`) : l'écran dit que les textes ne sont plus en mémoire ; E2E |
| Important | medium | second avis 1 | Essai arrêté en cours : ses étapes sous « Non lancé » et « Arrêté. » seulement | étapes gardées (utiles), une phrase dit que l'essai est incomplet et non vérifié ; test et E2E |
| Nit | low | second avis 3 | `ResizeObserver` : les cases redessinées n'étaient jamais relâchées | corrigé |
| Pre-existing | medium | revue | Plusieurs outils demandés dans un même appel : la règle non respectée s'écrit sur une autre étape (dernière demande, ou résultat du premier outil), dans le tableau comme dans « Les réponses » | corrigé ensuite, sur décision de l'orchestrateur (périmètre étendu à `/side_by_side`) : chaque demande est reliée au démarrage de son outil, dans l'ordre où le harnais les traite (une demande refusée ou bloquée est passée) ; tests local et cloud, et une vraie session |
| Pre-existing | low | second avis 2 | Réponse retenue puis vérifiée : « Les réponses » la montre, le tableau écrit « Ne répond rien » | corrigé ensuite, même décision : étape `answer` au texte vérifié ; si rien n'est rendu, « Réponse retenue par les garde-fous », distincte d'une réponse vide dans la comparaison |
| Nit | low | revue | Un essai arrêté finit par « Fin du tour : cancelled » : un mot technique anglais, repris du journal (`agent_eval.trace.ended`) | corrigé ensuite : « Tour arrêté avant la fin » et les autres fins (limite, fenêtre, erreur, blocage ; sous-agent aussi) en trois langues ; le journal technique garde son statut |

Complexité : 0 constat. E2E : `agent_eval` et `evaluation_page` sans échec, `evaluation_reponses` 44 sur 44 (après correction des vérifications ajoutées). Ajoutés : encadré de départ en trois langues, clair, sombre, projection, 390 et 1600 px ; cas ouvert au clavier à l'étape 3 ; essai arrêté ; anglais et allemand ; exécution oubliée.
