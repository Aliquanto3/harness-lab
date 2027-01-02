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

## À savoir

- « Détail par appel » (`.bar-flyout-link`, `data-href="/"`) recharge l'écran Harnais, sans vue propre : l'entrée de chaque appel se lit dans Orchestration, où les tours précédents sont repliés (l'apprenant déplie le premier pour comparer). Vérifié par l'E2E `facture` ; consigne validée reprise mot pour mot.

## Reports

- Dire dans la consigne de déplier le premier tour, ou faire du lien une vraie vue par appel (à trancher par Anaël).
