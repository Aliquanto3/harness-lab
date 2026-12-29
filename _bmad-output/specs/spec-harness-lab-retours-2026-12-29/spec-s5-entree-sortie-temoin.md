---
title: S5 - Entrée et Sortie, un seul texte et un effet visible
status: review
lot: S
story: S5
date: 2026-12-29
---

# S5 - Entrée et Sortie, un seul texte et un effet visible

Story : entrée `S5` de `stories.yaml`.

## Fait

- L'Entrée et la Sortie calculent avec le modèle témoin (`engine: "witness"`), nommé dans leurs badges ; un découpage d'un autre modèle est ignoré par la page. L'étape 4 reste sur le modèle actif.
- « Découper en tokens » montre tokens et identifiants sans autre clic, annonce « n tokens. Étape 2 prête. » avec un lien vers l'étape 2, sans défilement ; les candidats du token suivant sont lus dans la foulée.
- Texte par défaut unique dans les trois langues, deux exemples cliquables, compteur « n / 2000 » (limite servie par `lab_state().text_limit`, écrite une seule fois).
- Un texte modifié retire l'ancienne distribution. Témoin absent : exemples enregistrés avec le témoin, étiquetés, raison et bouton de téléchargement avec la taille.
- La réponse top-k / top-p / min-p porte un bouton qui passe en « Complet » et y mène le focus.
- Ce que le modèle actif ne sait pas régler est dit à l'étape 4.
- 1366 × 768 : la raison du témoin absent est à côté de son bouton. 390 px : les deux valeurs d'une ligne de la Sortie passent l'une sous l'autre.

## Acceptation

| Critère | Vérification |
|---|---|
| Découper montre les tokens, « Étape 2 prête » | E2E `llm_screen`, `llm_loop` |
| Texte par défaut, exemple qui le remplace | `test_one_default_text_and_the_examples_offered`, E2E `llm_screen` |
| « 23 / 2000 » à chaque frappe | `test_the_field_s_limit_is_written_once_and_served`, E2E `llm_screen` |
| Candidats du texte découpé, modèle cloud actif | E2E `llm_screen` (témoin simulé par `tools/e2e/launch_app.py`) |
| Texte modifié : ancien résultat retiré | E2E `llm_screen` |
| Témoin absent : exemple étiqueté, téléchargement et taille | E2E `llm_screen`, `llm_loop` |

## Hors périmètre

- Étape 4 (Génération) sur le témoin : S6. Les puces de l'étape 4 ne redessinent plus la Sortie.
- Transformation : S10.
