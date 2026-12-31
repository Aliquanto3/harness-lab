---
title: 'U14 : Emprunts à l''article'
type: 'feature'
created: '2026-12-31'
status: 'review'
---

Source : section U14 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md`. Empilée sur U8.

## Sort de chaque critère

| Critère | Sort |
|---|---|
| Le dernier mot ne suffit pas | pas 1 « Des vecteurs » (avant l'attention), `steps.sheets.alone_text`, en fr, en, de |
| Mêmes mots, autre ordre | pas 2 « L'attention », `steps.look.order_text`, en fr, en, de |

## Choix

- Idées seulement : la page de l'article n'a pas été ouverte, les exemples sont écrits pour cette page.
- Exemples écrits à la main, non calculés : « vous écririez », sans chiffre ni résultat de modèle. Un filet à gauche les sépare de ce qui est mesuré.
- Une paire par langue (le dernier mot reste le même dans le premier exemple : « de », « of », « den »).

## Reports

- Aucun.

## Vérifications

- E2E `llm_screen llm_loop llm_transfo_film` après fusion de U8 et de `main` : 244 réussies, 0 en échec (le débordement du pas 2 en allemand et « OUTPUT, token de fin tiré » ne se reproduisent pas).
- Captures des deux pas regardées en fr, en et de à 1366 × 768 et 390 px, plus le pas 2 en sombre.
- À 390 px, la phrase en tokens et le tableau du vecteur défilent dans leur boîte, comme avant U14.
