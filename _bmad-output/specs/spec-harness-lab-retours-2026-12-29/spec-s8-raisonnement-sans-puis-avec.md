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
| Gauche sans réflexion, droite réflexion avant la réponse | `test_llm_lab.py`, E2E `llm_live` |
| Modèle qui ne raisonne pas : grisé, raison à côté | E2E `llm_screen` |
| Cloud avec prix : deux appels payants avant le clic | `test_llm_lab.py`, E2E |

## Reports

- Le modèle qui raisonne toujours ne montre plus sa réflexion dans l'Atelier LLM (B n'affiche que la réponse).
