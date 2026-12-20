---
title: H3 - Quiz de fin de module et « Que va-t-il se passer ? »
status: review
lot: H
story: H3
date: 2026-12-20
---

# H3 - Quiz de fin de module et « Que va-t-il se passer ? » (I-04, I-05)

## Décisions
1. Contenu dans `content/quiz.yaml` (+ `content/i18n/{en,de}/quiz.yaml`, `config.content_file`), jamais dans `scenarios.yaml` (E4 le modifie). `modules.m1` à `m11` : 2 ou 3 questions, `options_text`, `answer` (numéro à partir de 1 de la seule bonne option), `explanation_text` (une phrase). `predictions` : `scenario`, `prompt` (numéro à partir de 0), `brick_off` facultatif, `requires` facultatif (`hook_on:<id>`, `trio_broken` ; revue H3), `question_text`, `options_text`, `answer`, `happened_text`. Servi par `GET /api/quiz` (langue de la séance, repli français), chargeur `harness_lab/quiz.py`.
2. Sans modèle, rien d'écrit : la page corrige elle-même ; les réponses vivent dans la mémoire de `quiz.js` (pas de `localStorage`, pas de requête), remises à zéro par « Réinitialiser » (`harness_reset`) ; la prédiction est oubliée au lancement d'un scénario. Le message envoyé reste `{ message }` : rien dans le contexte du modèle ni la jauge.
3. Quiz : bouton « Quiz du module » (pictogramme, dans la ligne du champ, avant « Envoyer » ; revue H3, règle C1) quand tous les scénarios du module (du parcours affiché) sont faits ; dernière entrée de chaque module dans le sélecteur (« Quiz du module n », ne lance aucun scénario). Boîte flottante D3 (`quiz-panel`, une à la fois, Échap, focus rendu, Tab retenu), correction immédiate (icône + mot, pas la couleur seule), score, « Recommencer ».
4. Prédiction : cinq moments : `short_memory` 1 (mémoire éteinte), `native_tools` 1, `skills` 0, `hooks` 0, `lethal_trio` 0. Le bouton « Envoyer » (ou Entrée) ouvre une boîte flottante au-dessus du champ (la conversation ne change pas de hauteur, règle C1) quand le prompt envoyé est un prompt suggéré qui en a une, pas encore posée depuis le lancement. « Envoyer avec ma réponse » (sans choix : raison écrite), « Passer » (envoie), Échap (annule l'envoi, le message reste dans le champ). Après la réponse du modèle, une note sous la réponse rappelle la prédiction, le verdict et `happened_text`.
5. Parcours guidé (H1) : « Faire cette étape » n'ouvre jamais la prédiction (un clic doit suffire ; l'étape dit déjà ce qui se passe). La question reste posée à l'envoi à la main.
6. Projection : quiz et prédiction visibles (boîtes de la couche supérieure). Fenêtre `/formateur` : section « Question « Que va-t-il se passer ? » » avec la bonne réponse des prédictions du scénario en cours (lecture de `/api/quiz`, aucun état de séance).

## Critères
- Chaque module a son quiz ; chaque prédiction vise un scénario et un prompt existants ; une seule bonne réponse ; fr, en, de de même structure (`tests/test_quiz.py`, `tests/test_i18n.py`).
- Rien n'est écrit sur disque ; la requête d'envoi ne porte que le message.
- E2E `quiz_prediction` ; les autres E2E passent la prédiction d'eux-mêmes (script injecté `SKIP_PREDICTION_JS`) ; `programme` attend l'entrée `quiz:mN` de chaque module.

## Reports
- Une prédiction n'est pas rejouée par « ⋯ › Rejouer le dernier prompt » (autre chemin que l'envoi).
- Pas de vote en ligne ni de décompte pour la salle : le formateur compte à la main.

## Revue

### Passe 1 (2026-12-20, SHA revu 79c4de14, CI absente)
Rebase sur origin/main (E4 #268, R7 #269) : conflit simple dans `trainer.js` (citations E4 en texte et bonne réponse H3 gardées). CI de branche non lancée avant la revue (branche non poussée) : jugée sur les tests ciblés et les E2E.
- Important · medium · second avis 1 · corrigé : règle C1. Mesure E2E à 1280 × 720 sur native_tools : sans la puce (module non fini, comme main) 97 px (fr) et 81 px (de) ; avec la puce dans `#suggested-prompts` 61 et 45 px (une rangée de plus). En fin de ligne « À faire », 81 px en fr (la ligne passe à trois rangées). Le bouton est désormais un pictogramme dans la ligne du champ, avant « Envoyer » : 97 et 81 px, aucune rangée ajoutée (le champ perd 40 px de large). Contrôle E2E ajouté (hauteur de la conversation inchangée quand le bouton apparaît).
- Pre-existing · medium · revue · reporté : native_tools ne garde que 97 px (fr) et 81 px (de) de conversation à 1280 × 720 sur main, sans H3 : trois rangées de prompts suggérés (104 px) et la ligne « À faire » sur deux ou trois rangées. Hors périmètre.
- Important · low · second avis 2 · corrigé : prédictions `hooks` et `lethal_trio` posées hors de l'état que leur bonne réponse suppose. Champ `requires` (`hook_on:h1` : brique Hooks allumée et h1 coché ; `trio_broken` : `trifecta.complete` faux), validé par `quiz.py`, testé (`test_quiz.py`) et en E2E.
- Important · low · second avis 3 · corrigé : m8 Q2, explication reformulée (la compression vise les répétitions ; ce qu'elle coupe n'entre plus dans le contexte), fr, en, de, d'après le scénario compression.
- Nit · low · revue · corrigé : m9 Q1, « seul le nouveau message est écrit » oubliait la réponse précédente (fr, en, de).
- Important · low · second avis 4 · corrigé : un redimensionnement fermait la prédiction et annulait l'envoi sans un mot ; la boîte reste ouverte, replacée au-dessus du champ (E2E).
- Important · low · second avis 5 · corrigé : `/formateur` dessinait chaque scénario rejoué (notes et bonnes réponses d'anciens scénarios en passant) ; `trainer.js` ne dessine qu'une fois le journal rejoué jusqu'au `seq` de `/api/state` (repli à 8 s). `_trainer_settled` n'attend plus 1,5 s : il vérifie qu'aucun scénario antérieur ne s'affiche. `SKIP_PREDICTION_JS` gardé : `quiz_prediction` couvre envoi, « Passer », Échap, Entrée, redimensionnement et parcours guidé.
- Vérifié sans constat : 25 questions et 5 prédictions relues contre le contenu des scénarios ; un seul panneau flottant (D3) ; rien en stockage ni dans le contexte ; projection ; textes fr/en/de ; `GET /api/quiz` sans état de séance (mode serveur : contenu statique par langue de séance).

### Passe 2 (2026-12-20, SHA revu cc7f673a, CI absente)

Rebase sur origin/main (00c2bcd7, R8 #270). Revue ciblée sur les correctifs de la passe 1 ; aucun constat Important.

- Nit, low, reviewer, reporté : `trainer.js` attend 8 s (repli) seulement si `/api/state` annonce un `seq` jamais atteint par le flux (journal tronqué) ; une séance sans journal (`seq` 0) ou vide n'attend pas, et un événement arrivé pendant le rejeu n'est pas perdu (il est appliqué, le dessin a lieu au `seq` de tête).
- Vérifié sans défaut : `requires` validé par motif, aligné fr/en/de (test de structure), état lu à l'envoi (`predictionStep`) ; bouton pictogramme nommé (aria-label et title traduits), cible 32 px, focus visible, conversation inchangée (contrôle E2E) ; explications m8 Q2 et m9 Q1 exactes ; redimensionnement : le panneau est replacé, plus fermé.
- Vérifications : controle_rapide, 509 tests ciblés verts, E2E `quiz_prediction` et `trainer_mode` : 70 réussis, 0 échec.
