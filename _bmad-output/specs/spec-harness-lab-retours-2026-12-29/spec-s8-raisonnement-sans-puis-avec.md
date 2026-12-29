---
title: S8 - Raisonner, sans puis avec, en deux colonnes
status: review
lot: S
story: S8
date: 2026-12-29
---

# S8 - Raisonner, sans puis avec, en deux colonnes

Story : entrée `S8` de `stories.yaml`.

## Fait

- Partie C : un bouton « Comparer sans et avec réflexion » (`llm_compare`, `reasoning: false`, `reasoning_b: true`), deux colonnes : réflexion, réponse, réglages envoyés, tokens, durée, coût et empreinte.
- La question est le texte de la partie B ; mêmes réglages de tirage (ceux de l'étape 3), dits à l'écran.
- Bouton grisé, raison écrite, pour un modèle qui raisonne toujours, jamais, ou dont on ne le sait pas.
- Cloud : avertissement et « deux appels payants » (ou prix non déclaré) avant le clic (`compare_cost_text`).
- La page ne suit que la comparaison dont son POST a reçu l'identifiant : C et l'étape 4 (ids `.a`/`.b` aussi) ne se mélangent pas.

## Choix

- La case « Raisonner avant de répondre » et les deux couloirs alimentés par la partie B sont retirés (annoncé par S6) : B envoie sans `reasoning`.
- Une réflexion reçue à gauche est montrée, avec « Ce modèle a réfléchi malgré la consigne ».
- « Non mesurés » : appel non démarré, ou en erreur sans rien de reçu.

## Acceptation

| Critère | Vérification |
|---|---|
| Gauche sans réflexion, droite réflexion avant la réponse | `test_llm_lab.py`, E2E `llm_screen` |
| Modèle qui ne raisonne pas : grisé, raison à côté | E2E `llm_screen` |
| Cloud avec prix : deux appels payants avant le clic | `test_llm_lab.py` |

## Reports

- Aucun. (La réflexion d'un modèle qui raisonne toujours est de nouveau visible en B, repliée : voir la revue.)

## Revue

### Passe 1 (2026-12-29, SHA revu 9990ebde, CI verte)

- Important, medium, second avis 1 : en B, une réponse vide ou coupée par la réflexion n'était pas expliquée. Corrigé : raison écrite avec la réserve, réflexion repliée sous la réponse avec son compte. Rejeté pour la coupe du harnais : elle ne peut pas arriver en B (elle demande une réflexion demandée sur un modèle local, et B n'en demande pas).
- Important, medium, second avis 2 : même silence en C, et « Les deux réponses sont là. » avec une réponse vide. Corrigé (réflexion reçue, non reçue, réponse coupée, modèle arrêté après sa réflexion).
- Important, medium, second avis 3 : flux de C testé seulement par l'E2E. Corrigé : `test_llm_around.py` joue en node les vrais événements de la session (tout reçu avant la réponse du POST, arrêt pendant la première, première en erreur, réserve pleine). Les quelques fonctions voisines de la page restent remplacées.
- Nit, low, second avis 4 : première réponse en erreur ou arrêtée annoncée « terminée ». Corrigé.
- Nit, low, second avis 5 : coupe non annoncée au lecteur d'écran. Corrigé (`role="status"`).
- Important, medium, revue : raison du bouton grisé en fragment technique (« le gabarit n'a pas de variable… ») sans conséquence. Corrigé : phrase entière ; « toujours » dit pourquoi la comparaison est impossible ; sans modèle, seule la ligne de la page parle.
- Important, medium, revue : B ignore la réflexion allumée dans l'atelier sans le dire. Corrigé dans la note de B, fr, en, de.
- Nit, low, revue : la note de C promettait les mêmes réglages alors qu'Anthropic et OpenAI n'en reçoivent aucun quand le modèle raisonne. Corrigé avant le clic (la différence était déjà dite après).
- Nit, low, revue : « Aucune réflexion. » affirmait plus que ce qui est mesuré. Corrigé : « Aucune réflexion demandée ni reçue. »
- Complexité : 0 constat (ajout de texte au fil des tokens, 1 536 au plus).
