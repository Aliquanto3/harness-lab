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

## Revue

### Passe 1 (2027-01-01, SHA revu a052de31, CI verte)

Écrans regardés en clair, sombre et projection, à 390, 601, 768, 900 et 1920 px. Exception : les lignes d'un appel, invisibles à 390 et 601 px dans l'état du scénario, vues à partir de 768 px.

- Important, medium, second avis n° 3, corrigé : en Évaluation, le tableau dépassait sa carte (598 px pour 406 à 900 px d'écran ; aussi à 601 px, et à 768 px en projection) ; « Total » était coupé. Colonne de grille bornée, colonnes resserrées dans une carte de moins de 520 px ; `_measures_look` contrôle tout tableau à 601, 768 et 900 px. L'Atelier LLM et le bilan ne débordent pas.
- Important, low, captures, corrigé : coûts du RAG, l'icône du coût restait seule sur sa ligne, « Dollars » dessous (900 px ; 390 px en projection). Le nom ne se coupe plus, la valeur passe à la ligne ; contrôle ajouté à `_rag_lab_costs`, prédicat vérifié en défaisant le correctif.
- Nit, low, second avis n° 2, corrigé : « clock » interdit dans `llm.js` et `rag.js` ; ailleurs c'est aussi un état ou un outil.
- Nit, second avis n° 1, rejeté : aucune mesure n'est dessinée sur un fond doux ; l'E2E mesure 4,1:1 sur le fond réel, et le test unitaire garde 3:1 sur les autres.
- Pre-existing, low, noté : Évaluation à 390 px en projection, quatre colonnes dépassent la carte (371 px pour 332, avec défilement) ; 420 px avec la police d'avant V2.
- Pre-existing, low, noté : en-tête de tour à 1920 px en projection, la phrase des coûts est coupée à droite (`nowrap`) ; à voir avec V5.
- Complexité : 0 constat.
- Proposé pour REVIEW.md : « Tableau ou icône ajoutés dans une carte : mesurer le débordement à 601, 768 et 900 px, où la carte est plus étroite que l'écran, et vérifier que l'icône reste sur la ligne de son nom. »
