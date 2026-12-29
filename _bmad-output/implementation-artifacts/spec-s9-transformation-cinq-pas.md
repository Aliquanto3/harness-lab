---
title: 'Retours du 29/12, S9 : Transformation, les cinq premiers pas'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

L'étape Transformation de `/llm` montre ce que fait une couche en cinq pas (Des fiches, Regarder, Calculer, 28 fois, Le test), sur des valeurs mesurées à l'avance dans le modèle témoin, à la place du schéma illustratif.

## Réalisation

- `session/llm_transformation.py` lit `content/llm_transformation.json` et ajoute ce que la page dessine (AD-1) : `layers[].look` (part prise dans chaque mot, premier token écarté, pays regroupé) et `phases` (tranches de couches). `GET /api/llm_lab/transformation` le sert ; fichier illisible : 404, la page le dit et le reste fonctionne.
- `static/llm-transfo.js` réécrit. Un pas est une entrée de `STEPS` (`key`, `draw`) et un bloc `stages.transfo.steps.<key>`.
- Textes `stages.transfo` (fr, en, de) : nombres et mots du modèle arrivent par accolades. Un test refuse un chiffre ou un mot du modèle écrit en dur. `words` traduit les mots du modèle.
- « fiche » se dit « sheet » en anglais et « Steckbrief » en allemand ; « regarder », « look » et « schauen » ; « calculer », « compute » et « rechnen ».
- Lecture : « � » s'affiche « (caractère incomplet) », les blancs et espaces de largeur nulle « (blanc) ». Deux tokens qui ne diffèrent que par l'espace de tête sont distingués.

## Écarts à la maquette

- « Caché ailleurs, presque rien ne bouge » devient « reste entre {min} et {max} » ; pour « ville », même forme.
- Pas 3 : la phrase dépend des mesures, pas du pays choisi.
- Barre basse hachurée, pas seulement colorée ; les 28 barres sont lues une à une par un lecteur d'écran.

## Retiré

Dessin SVG, bandeau d'architecture (D4), dimensions du modèle actif et leurs textes ; les contrôles E2E qui les lisaient suivent. La session calcule toujours `dimensions` et `architecture`.

## Reports

- S10 : une entrée de plus dans `STEPS`, `placeArcs` et `drawPhrase` réutilisables, `film` déjà servi ; le bloc replié se pose sous `#transfo-stage` (repère dans `llm.html`).
- `stages.transfo.example_tokens` et `example_ids` ne servent plus qu'à l'exemple de l'Entrée : à déplacer avec S5.
- `dimensions.architecture` n'est plus lu par aucune page : à garder ou retirer dans une story de nettoyage.
