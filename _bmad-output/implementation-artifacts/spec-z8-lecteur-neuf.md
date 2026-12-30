---
title: 'Z8 : la Transformation comprise par un lecteur neuf'
type: 'bugfix'
created: '2026-12-30'
status: 'review'
---

## Sort de chaque point

| Point | Sort |
|---|---|
| 1. « 38 % du regard » (pas 2 et 6) | corrigé : la plus grosse part au premier token d'abord, puis le reste ; dans le film, la phrase dépend des mesures de la couche |
| 2. « Diagnostic de démarrage en cours. » sans fin | corrigé à la source (`AppSession.no_model_ready`) : l'état reste `diagnostic`, seule la raison change ; vaut pour toutes les pages qui lisent `session_state.reason_text` |
| 3. Paris 100 % puis 77 % | corrigé : phrase de fin calculée sur les deux dernières lectures du film |
| 4. Liste de référence | corrigé |
| 5. « Lue avant » | corrigé : `look.trial_text`, qui remplace au pas 2 la phrase `added_text` du bas |
| 6. « Rome finit à 17 % » | corrigé : « toujours en tête », ou le token en tête s'il diffère |
| 7. « vecteur » | corrigé : introduction de la page et sous-titre de la Sortie |
| 8. « modèle témoin » | corrigé : « petit et fixe » dans la ligne de source de la Transformation |

## Reports

- En allemand, les raisons du témoin disent « Zeugen-Modell » et les textes de la page « Referenzmodell ».
- Page `/llm` sans modèle choisi : la ligne du haut dit « choisissez-en un dans l'atelier » et le bouton « page Modèles ».
