---
title: 'Retours du 29/12, S4 : deux sous-onglets de l’atelier LLM'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

La page `/llm` se range en « Dans le modèle » (1 Entrée, 2 Transformation, 3 Sortie, 4 Génération) et « Autour du modèle » (A Charger, B Lire le prompt, C Raisonner, D Imposer le format). Le contenu des sections ne change pas.

## Réalisation

- `llm.html` : deux panneaux `tabpanel` ; D reprend la sortie structurée dans `#sec-structured`. Ids existants gardés.
- `llm.js` : sous-onglets au clic et au clavier (flèches, Début, Fin), adresses `#dans-le-modele` et `#autour-du-modele`, le lien d'une section ouvre son sous-onglet ; changer de sous-onglet ne fait que masquer.
- `llm-transfo.js` : la Transformation, déplacée telle quelle (`initTransfo` lui passe ce qu'elle lit de la page).
- Textes `llm.tabs.*` (fr, en, de), renvois aux numéros réalignés (`llm_lab.yaml`, `docs/guide.md`, E2E). `scenarios.yaml` et `glossary.yaml` n'en citaient aucun.

## Reports

- C (Raisonner) et B (Lire le prompt) restent remplis par « Générer », qui est à l'étape 4 de l'autre sous-onglet : S6 à S8.
