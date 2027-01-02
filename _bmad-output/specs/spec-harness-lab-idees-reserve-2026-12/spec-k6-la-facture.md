---
title: K6 - Scénario « La facture »
status: review
lot: K
story: K6
date: 2027-01-02
---

# K6 - Scénario « La facture »

Story : entrée `K6` de `stories.yaml` ; textes français validés par Anaël le 2027-01-02 (décisions 7 et 8).

## Fait

- Scénario `invoice`, module « Cache » avant `cache_claude`, `model_need: cloud_priced`, mémoire courte et prompt système seuls ; surcouches en et de ; parcours guidé de huit étapes, toutes facultatives.
- `tests/test_lexique.py` et `tests/test_scenarios.py` exceptent la phrase validée « Le plafond de la séance bloque les appels payants une fois atteint. » de la règle « plafond de dépense ».

## Écart à la fiche

- « Détail par appel » (`.bar-flyout-link`, `data-href="/"`) recharge l'écran Harnais et n'affiche aucun appel : les tokens d'entrée par appel se lisent dans « Activité », ligne dépliée. La consigne validée est reprise mot pour mot ; le critère « Détail par appel montre une entrée croissante » n'est pas rempli tel qu'écrit.

## Reports

- Faire montrer à « Détail par appel » les appels et leurs tokens, ou revoir la consigne (à trancher par Anaël).
