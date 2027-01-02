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

## Revue

### Passe 1 (2026-12-31, SHA revu f87053aa, CI verte)

- Important, medium, second avis : au pas 2, l'exemple écrit à la main est entre deux textes de mesures et seul un filet gris l'en sépare. Corrigé : il commence par « Exemple écrit à la main, sans mesure : » (fr, en, de) ; test.
- Important, low, second avis : « La place de chaque mot compte donc aussi » laissait croire que l'attention voit l'ordre d'elle-même. Corrigé : « L'attention reçoit donc aussi la place de chaque mot » (fr, en, de) ; test. La formule du second avis, « ajoutée aux vecteurs », est écartée : le modèle de la page (Granite 4.0 350M) utilise un codage rotatif (RoPE), appliqué dans le calcul de l'attention et non ajouté aux vecteurs.
- Nit, low, second avis : « vous écririez plutôt » compare sans second terme. Corrigé : « sans doute », comme « probably » et « wohl ».
- Nit, low, second avis : le test ne vérifie pas que le sens diffère. Rejeté : un test ne juge pas le sens ; il vérifie les mêmes mots dans un autre ordre.
- Complexité : 0 constat.
- Tests après correctifs : pytest ciblé 513 réussis. E2E `llm_transfo_film` : 1er passage 1 échec (pas 2 en allemand, 788 px pour 768) ; phrase allemande raccourcie ; 2e passage 64 réussies, 0 en échec.
