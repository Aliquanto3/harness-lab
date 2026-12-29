---
title: S29 - Sécurité, frise de l'AI Act et limites regroupées
status: review
lot: S
story: S29
date: 2026-12-29
---

# S29 - Sécurité : frise de l'AI Act et limites regroupées

Story : entrée `S29` de `stories.yaml`. Maquette : vue Sécurité, onglet 5.

## Fait

- `ol.sec-timeline > li > time` : une colonne par date, verticale quand la boîte fait moins de 48em. Un bouton par date (`aria-pressed`) affiche son texte sous la frise.
- « Aujourd'hui » est une entrée de la liste, placée après la dernière date atteinte, d'après le jour local du poste, lu une fois par dessin de la page. Choisi à l'ouverture, il dit le nombre d'échéances passées et à venir.
- « Passée », « Aujourd'hui » (le jour même) ou « À venir » est écrit sous chaque date.
- Titres courts de la maquette sous les dates ; textes juridiques, dates et source inchangés.
- Familles dans `_LIMIT_FAMILIES` (`app_session.py`), champ `family` de `limits`. Familles et nombres affichés viennent de ces données.
- `/security#limit-<id>` ouvre l'onglet et la famille, et donne le focus à la limite.

## Acceptation

| Critère | Vérification |
|---|---|
| Au 29 décembre 2026, « Aujourd'hui » entre le 2 décembre 2026 et le 2 décembre 2027 ; au 3 décembre 2027, après cette date | E2E `security_page` et `clavier_lecteur` (date simulée, aussi avant la première et après la dernière) |
| Douze limites, chacune une fois | E2E (mêmes scénarios), `test_each_limit_has_exactly_one_family` |

## Reports

- La page ouverte à minuit garde la date de son dessin jusqu'au rechargement.
