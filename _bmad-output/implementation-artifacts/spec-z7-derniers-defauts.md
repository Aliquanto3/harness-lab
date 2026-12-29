---
title: 'Z7 : derniers défauts relevés pendant le run'
type: 'bugfix'
created: '2026-12-29'
status: 'review'
---

## Sort de chaque point

| Point | Sort |
|---|---|
| 1. Test du préfixe avec H3 | corrigé : heure figée dans le test. Voisins : passage à une horloge qui avance d'une minute à chaque lecture, seul ce test échoue sur sept fichiers touchant H3 ou le cache |
| 2. Phrase française sur `/llm` en et de | voulue (texte réellement donné au témoin, `#compare-prompt`, étape 4) : `lang="fr"` pour les textes fournis, exception nommée dans `_VISIBLE_TEXTS_JS`, limitée à `#compare-prompt[lang="fr"]` |
| 3. `test_a_second_tool_ends_the_workshop` | non corrigé : non reproduit (40 passages verts, machine chargée par une autre suite), cause inconnue |
| 4. « Ausgabereserve » à 390 px | corrigé : `.window-labels span` en `min-width: min-content` |
| 5. Réponse précédente sous l'erreur | corrigé : `#reading-body` masqué à l'envoi, redessiné à `llm_generation_started` |
| 6. `reasoning.same_text` | corrigé : phrase sortie en `reasoning.refused_text`, montrée si `sampling_sent(True)` est vide |
| 7. File MCP et fermeture avant `_task` | corrigé : la file est vidée dans `ended` ; `aclose` avant `start` interdit l'ouverture |
| 8. Lecture restée après « Réinitialiser » (350M) | corrigé : `transfoReset` retire la lecture affichée ; la session l'oublie avant d'émettre `harness_reset`, pour qu'une page qui redemande ne la relise pas |

## Constat (point 1), sans changement de comportement

L'application perd aussi le préremplissage quand la minute change entre le lancement du scénario et l'envoi : H3 écrit la date à la minute, avant le message, donc dans le préfixe prérempli. Sur le faux moteur (cache d'un modèle hybride), 4 851 tokens communs sur 5 047, et les 5 107 tokens du premier appel sont tous relus, sans `prefix_not_reused`. Avec llama.cpp, `prefill` et `generate` coupent le cache au préfixe commun quand la mémoire du modèle le permet, et repartent de zéro sinon (lu dans `models/engine.py`, non mesuré sur un vrai modèle).

## Reports

- Préremplissage perdu au changement de minute : choix de produit (date sans les minutes, ou injection figée au préremplissage).
- Partie B : les jetons et les mesures de la génération précédente sont masqués avec la réponse quand la demande suivante échoue ; la page ne les réaffiche pas.
