---
title: H3 - Quiz de fin de module et « Que va-t-il se passer ? »
status: review
lot: H
story: H3
date: 2026-12-20
---

# H3 - Quiz de fin de module et « Que va-t-il se passer ? » (I-04, I-05)

## Décisions
1. Contenu dans `content/quiz.yaml` (+ `content/i18n/{en,de}/quiz.yaml`, `config.content_file`), jamais dans `scenarios.yaml` (E4 le modifie). `modules.m1` à `m11` : 2 ou 3 questions, `options_text`, `answer` (numéro à partir de 1 de la seule bonne option), `explanation_text` (une phrase). `predictions` : `scenario`, `prompt` (numéro à partir de 0), `brick_off` facultatif, `question_text`, `options_text`, `answer`, `happened_text`. Servi par `GET /api/quiz` (langue de la séance, repli français), chargeur `harness_lab/quiz.py`.
2. Sans modèle, rien d'écrit : la page corrige elle-même ; les réponses vivent dans la mémoire de `quiz.js` (pas de `localStorage`, pas de requête), remises à zéro par « Réinitialiser » (`harness_reset`) ; la prédiction est oubliée au lancement d'un scénario. Le message envoyé reste `{ message }` : rien dans le contexte du modèle ni la jauge.
3. Quiz : lien « Quiz du module » parmi les prompts suggérés quand tous les scénarios du module (du parcours affiché) sont faits ; dernière entrée de chaque module dans le sélecteur (« Quiz du module n », ne lance aucun scénario). Boîte flottante D3 (`quiz-panel`, une à la fois, Échap, focus rendu, Tab retenu), correction immédiate (icône + mot, pas la couleur seule), score, « Recommencer ».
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
