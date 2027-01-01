---
title: 'V3 : bilan de la séance, résultats d''abord, méthode repliée'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, V3, et `fiche-v3.md`. Panneau seul : le bouton et la pastille de la barre sont inchangés (V4).

## Où va chaque texte

| Avant | Après |
|---|---|
| Phrase complète (`detailSentence`) en bas du panneau | infobulle du bouton seulement, inchangée |
| Plafond et total (« 0,02 $ sur 5 $ ») | pied : le plafond seul, le total est dans le tableau |
| Remise à zéro | pied, même phrase |
| « (partiel) » dans une case | « * », expliqué sous le tableau (appels non mesurés, prix inconnu, eau) |
| Mélange cloud et local | ligne « * » visible ; périmètres dans la méthode |
| Prix inconnu | ligne « * » quand un montant est affiché ; sinon la case le dit et le compte est dans la méthode |
| Offre gratuite | case du coût ; compte dans la méthode, ou dans « Où part l'argent » s'il est affiché |
| Appels payants, appels mesurés | méthode |
| « Sans optimisation » et sa définition | « Sans cache ni compression », qui n'a plus besoin de définition |
| Économies, surcoût | section « Économies » ; la part de la compression n'est écrite que si elle existe |
| Temps évité en local (phrase et deux colonnes) | une ligne du tableau du cache |
| « Sans cache : … » par colonne | sous le tableau, sauf montant déjà écrit dans les barres |
| Deux listes du cache | un tableau, lignes sans valeur omises |
| « Rien de compté » | « — » dans la colonne vide |
| Deux anneaux et deux légendes | « Où part l'argent », replié : un tableau, un anneau par colonne, légende commune |
| « Ce que l'estimation ne compte pas » | méthode |

Disparus : la coupe entrée et sortie des barres et sa légende (le détail par poste, sortie comprise, est dans « Où part l'argent ») ; la somme d'électricité cloud et local, le nombre d'appels de « Sans cache » quand le montant est celui de la barre (la somme reste dans l'infobulle) ; le nombre d'appels hors anneau de la conversation quand aucun appel n'est chiffré.

## Choix à connaître

- Les deux `<details>` sont dans le HTML des sept pages ; `bar.js` n'en redessine que le contenu : état et focus gardés pendant un tour.
- Maquette et spec divergent sur le plafond : la maquette répète le total, la spec interdit un chiffre répété. La spec l'emporte.
- `footprintTable` accepte `partialMark` ; les autres écrans gardent « (partiel) ».
- La colonne « Cette conversation » devient « Conversation » : scénario « Lire un bilan » et docs réalignés.

## Report

- « Activité » (`#bar-log-panel`) hérite encore de Sora 600.

## Vérifications

- `tests/test_footprint_table.py` : signe du tableau, ordre du HTML, volets repliés, sept pages.
- E2E `spend_bilan` (huit états, ordre, clavier, contraste, police, chiffres uniques, débordement), `cache_bilan` (vrais tours, panneau ouvert pendant un tour), `bar_panels`, `bar_footprint`, `bar_journal`, `gemini_shape`.
