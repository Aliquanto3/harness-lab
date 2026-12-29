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

## Revue

### Passe 1 (2026-12-29, SHA revu 765e2235, CI en cours, surveillée par l'orchestrateur)

Second avis repris, film regardé en temps réel (Edge, 1366 × 768, France, trois vitesses), mesures relues phrase par phrase.

- **Important**, medium, revue : le ralenti ne laissait pas lire. 2,2 s à « Normal » et 4,8 s à « Lent » pour environ 45 mots à la couche 27 (11 s à 4 mots par seconde). Corrigé : 5 s à « Normal », 11 s à « Lent », 2 s à « Rapide » ; écart assumé à la maquette (2,2 s). Film entier : environ 47 s, 1 min 43 et 19 s.
- **Nit**, low, revue : les autres gestes (0,2, 0,5 ou 1,1 s) ne se lisent à aucune vitesse. Durée gardée, les barres et les traits se suivent ; l'introduction dit maintenant de mettre en pause pour lire. Corrigé.
- **Nit**, low, second avis 1 : « C'est une ville » sans vérification. Rejeté : `test_the_shipped_film_holds_what_its_texts_say` exige à cette couche un des quatre noms de ville, différent de la réponse ; sans `key_layers` (S11), la phrase ne sort pas.
- **Nit**, low, second avis 2 : « le T de GPT » sans lien. Rejeté : c'est le sens d'un sigle, sourcé dans le YAML (arXiv 2303.10130, relu). Le fragment ne promet plus une source que pour les faits. Corrigé.
- **Nit**, low, second avis 3 : `reducedMotion` inutilisée. Rejeté : `llm.js` l'importe. En mouvement réduit, rien ne part à l'ouverture ; après un clic sur « Lancer le film », les positions se suivent sans animation, et « Pause » arrête.
- **Nit**, low, second avis 4 : `setTimeout` remplacé pour toute la page. Rejeté : seuls les appels dont la pile contient `llm-transfo.js` sont retenus, les autres passent à la vraie minuterie.
- Faits du bloc : les cinq articles relus sur arXiv (titres, dates de v1, auteurs, résumés), conformes. L'annonce d'OpenAI n'a pas été rouverte.
- Complexité : 0 constat ; la durée d'un geste ne dépend que du nombre de couches.

## Reports

- S11 : `look` peut valoir `null` sous 3 tokens (fiche S11). `filmTexts` et `show` le lisent sans repli : à ajouter avec son texte.
- S11 : `filmSource()` prend `phrase()` et `measures` ; c'est là que la source « mon texte » se branche. Une clé de `film_groups` sans texte porte déjà le mot du modèle.
