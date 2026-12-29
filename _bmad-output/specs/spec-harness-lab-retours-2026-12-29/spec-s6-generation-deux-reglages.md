---
title: S6 - Génération, deux réglages côte à côte
status: review
lot: S
story: S6
date: 2026-12-29
---

# S6 - Génération, deux réglages côte à côte

Story : entrée `S6` de `stories.yaml`.

## Fait

- Étape 4 sur le modèle témoin (`llm_compare`, `engine: "witness"`) : le texte de l'Entrée affiché en tête, deux colonnes A et B, un bouton « Générer », « Arrêter ». A = réglages de l'étape 3 (dit à l'écran) ; départ 0,2 et 1,5.
- Candidats de chaque token au survol, au focus, au clic et au toucher ; case à cocher et option de raisonnement retirées de l'étape 4.
- Mêmes réglages dans A et B : signalé. « Deux fois à température 0 » gardé, verdict de la séance.
- La page ne suit que la demande dont son POST a reçu l'identifiant ; les colonnes d'un autre texte sont retirées.
- Témoin absent : `content/llm_generation_example.json`, enregistré avec Granite 4.0 350M Q8_0, marqué « Exemple ».
- Restes de S5 : Entrée et Sortie disent la même chose quand le témoin part ; lecture relancée à son retour ; curseurs de l'étape 3 à 390 px en projection.

## Choix

- 40 tokens au plus par colonne du témoin (`llm_lab.COMPARE_TOKENS`).
- Température 0,2 au départ à l'étape 3 quand rien n'est mémorisé ; « Revenir aux valeurs du harnais » donne toujours 0,7.
- La génération du modèle actif, qui nourrit les sections B et C, garde un bouton « Envoyer ce prompt » en B et la case « Raisonner » en C : sans cela ces deux sections n'avaient plus de déclencheur avant S7 et S8.

## Acceptation

| Critère | Vérification |
|---|---|
| Les deux colonnes continuent le texte, A puis B, sous leurs réglages | E2E `llm_screen` |
| Candidats au survol et au clavier, sans case | E2E `llm_screen` |
| « Arrêter » arrête les deux, textes gardés | E2E `llm_screen` |
| 390 px sans débordement | E2E `llm_screen` |

## Reports

- S7 : champ propre à la partie B, réponse en texte, mise en page de A et B.
- S8 : comparaison sans et avec raisonnement ; la case de la partie C disparaît alors. Les textes de coût de K4 (`session.llm_lab.twice_zero.cost*`) sont retirés : les reprendre dans l'historique si S8 en a besoin.
- `peek()` et `store.dist.lost` gardés : une génération, du témoin ou du modèle actif, remplace toujours la mémoire de la séance.
