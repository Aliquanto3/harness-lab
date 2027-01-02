---
title: 'K2 : « Qu''est-ce que c''est ? » sur les libellés techniques'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-idees-reserve-2026-12/stories.yaml`, K2. Liste des 12 libellés validée par Anaël le 2027-01-02.

## Ce qui change

| Point | Choix |
|---|---|
| Liste | `content/glossary_labels.yaml` (clé `data-i18n` → terme), sans texte, servie par `/api/glossary` (`labels`) |
| « ? » | `.label-help`, 18 px (cible 32 px), caractère dessiné en CSS ; nom `common.glossary.what` |
| Placement | à côté d'un titre (`.label-help-row`), dans un `th` ou une `legend` (nom de l'hôte redit par `aria-label`) |
| En-tête de volet | écart et marge latérale réduits à 4 px quand il porte un « ? » : aucune hauteur de plus |

## Reports

- Jauge, bilan « Dépense », pages RAG et LLM : hors liste (acceptés par Anaël).
- Volets étroits déjà débordants sur `main` (390 px, projection « 4 volets ») : le « ? » ajoute au plus 8 px ; le débordement d'origine reste.
