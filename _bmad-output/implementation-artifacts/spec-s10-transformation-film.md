---
title: 'Retours du 29/12, S10 : Transformation, le film et « Pour aller plus loin »'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Le sixième pas de la Transformation rejoue chaque geste de chaque couche sur la phrase choisie, jusqu'au mot final. Sous les pas, un bloc replié donne les vrais noms et leur origine.

## Réalisation

- `static/llm-transfo.js` : entrée `film` dans `STEPS`. `filmSource()` réunit tout ce que le film lit : longueur dans `film.length`, barres dans `film_groups`, ralentis dans `key_layers` (facultatif). Aucun nombre de couches en dur, un test le vérifie.
- Une position de plus que les lectures : la dernière ajoute le mot à la phrase.
- La ligne en gras est celle du token le plus probable (`top`), jamais la barre la plus longue. S'il est hors des barres, « Tous les autres tokens » le nomme (« Florence », Italie, couche 27).
- Minuterie arrêtée par `renderStep` (pas, pays, langue), par la phrase devenue invisible (sous-onglet), par `visibilitychange` et `pagehide`. `llm.js` n'est pas modifié.
- Annonces : à la pause, à chaque geste demandé et à la fin ; jamais pendant la lecture.
- Bloc replié : `stages.transfo.more`, un fait et sa source par phrase, liens en `https` seulement.

## Écarts à la maquette

- « Le moment décisif : « de » prend l'information dans le pays » n'est pas mesuré : le film cite le test (probabilité finale si le pays est caché à cette couche).
- « Où la réponse se joue » devient ce qui est mesuré aux deux couches ralenties.
- « Le mot rejoint la phrase » : le film dit qu'il prend le mot le plus probable.
- Ni token ni geste coloré : contour tireté pour « calculer », deux rangées pour distinguer les gestes.
- Le geste en cours est à côté de la phrase, pour tenir à 1366 × 768.
- Le bloc replié est juste sous le cadre de l'étape, pas dedans : les six pas gardent leur hauteur.

## Sources du bloc, lues le 2026-12-29

| Fait | Source |
|---|---|
| 2014, aide à un traducteur automatique | arXiv 1409.0473, v1 du 1er septembre 2014, « a mechanism of attention in the decoder » |
| Juin 2017, huit auteurs chez Google, « Transformer », essais de traduction | arXiv 1706.03762, v1 du 12 juin 2017 ; deux auteurs sur huit le précisent en note (« Work performed while at Google Brain / Research ») |
| ChatGPT, 30 novembre 2022 | openai.com/index/chatgpt |
| Image en carrés, traités comme des tokens | arXiv 2010.11929, 2020 |
| Son, spectrogramme découpé en carrés | arXiv 2104.01778, 2021 |
| Mots et morceaux d'image dans un même modèle | arXiv 2102.03334, 2021 |
| « Generative Pre-trained Transformer » | arXiv 2303.10130, résumé |

## Reports

- S11 : `look` peut valoir `null` sous 3 tokens (fiche S11). `filmTexts` et `show` le lisent sans repli : à ajouter avec son texte.
- S11 : `filmSource()` prend `phrase()` et `measures` ; c'est là que la source « mon texte » se branche. Une clé de `film_groups` sans texte porte déjà le mot du modèle.
