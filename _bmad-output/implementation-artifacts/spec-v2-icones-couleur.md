---
title: 'V2 : icônes de mesure en couleur, tableau coût et empreinte resserré'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, V2.

## Contrat pour V3, V4, V5 et V11

- `measureIcon(kind)`, exportée par `static/footprint-table.js` ; `kind` : `duration`, `cost`, `energy`, `carbon`, `water`. Classes posées : `ico measure-icon measure-<kind>`. Aucune autre voie pour colorer une icône de mesure (`test_a_measure_is_coloured_by_measure_icon_only`).
- Jetons `--color-measure-duration`, `-cost`, `-energy`, `-carbon`, `-water` et `--color-measure-energy-fill`, clair et sombre, repris dans `DESIGN.md`.
- L'éclair de `icons.svg` lit `--measure-fill`, posée par la seule classe `measure-energy` ; sans elle, il reste au trait.

## Ce qui change

| Point | Choix |
|---|---|
| Tableaux | largeur du contenu au-delà de 600 px, 28 px entre deux colonnes ; le bilan garde la largeur de sa fenêtre ; à 600 px et moins, rien ne change |
| Chiffres | Atkinson, normal, `tabular-nums` ; seuls les en-têtes de colonne sont en gras |
| En-tête de tour | électricité et carbone par `measureIcon` |
| Coûts du RAG | durée et coût reçoivent leur icône, comme électricité et carbone |
| Chargement du modèle (Atelier LLM) | l'horloge des durées passe par `measureIcon` ; même gris qu'avant |

## Choix à connaître

- Fond de l'éclair en sombre : la spec ne donne qu'une valeur, `#F0D27A`. Elle sert au trait et au fond ; la maquette laissait l'éclair au trait en sombre.
- Contraste de l'électricité en clair : 4,69:1 sur une carte, 4,41:1 sur la page, les deux fonds où une mesure s'affiche. Sur les fonds teintés, où aucune n'est dessinée, il descend à 3,87:1 (`danger-soft`) ; le test y exige 3:1.
- En-tête de tour : la durée et le coût y sont écrits dans une même phrase, sans icône ; inchangé.

## Report

- Corps d'un appel, sous-agent et en-tête de tour : chiffres encore en Sora 600 (V5).

## Vérifications

- E2E sous Edge, `_measures_look` : couleur de chaque icône, contraste sur son fond réel, nom écrit, fond de l'éclair lu dans les pixels d'une capture, police, écart entre les textes (`Range`) ; à 1920 px en clair, sombre et projection, puis largeur du tableau à 390 px. Appelé dans `gemini_shape` (en-tête de tour, lignes d'un appel), `bar_footprint` (bilan), `llm_screen` (Sortie, Génération, Lecture, Raisonnement en trois langues, chargement), `llm_structured` (Format), `agent_eval` (Évaluation), `rag_lab` (coûts du RAG).
- « Activité » emploie `footprintLines`, comme le corps d'un appel ; pas de contrôle E2E propre.
