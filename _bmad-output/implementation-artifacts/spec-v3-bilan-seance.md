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

## Revue

### Passe 1 (2027-01-01, SHA revu 2bb0384b, CI verte)

- Important, medium (second avis 1), corrigé : avec un appel au prix inconnu, les barres et les montants des économies ne portaient pas « * », alors que la case du coût le portait. E2E `spend_bilan`, état « prix inconnu, total partiel ».
- Nit, low (second avis 5), corrigé : le périmètre de l'eau et du carbone n'était plus vérifié à l'écran depuis son passage dans la méthode. `bar_footprint` la déplie par un clic et le lit. La phrase « Ce total mêle deux périmètres » reste vérifiée dans l'infobulle.
- Rejeté (second avis 2) : sans aucun chiffre d'eau, la case dit « non mesuré » ; il n'y a pas de total partiel à marquer.
- Rejeté (second avis 4) : la maquette validée écrit le coût dans le tableau et dans la barre ; la règle vise les phrases.
- Nit, low (second avis 3), non corrigé : quand « Où part l'argent » est affiché, les appels gratuits y sont comptés « sans prix déclaré », sans les mots « Offre gratuite ».
- Nit, low (second avis 6), non corrigé : la coupe entrée et sortie des barres a disparu ; c'est dit ici, pas dans `changes/V3.md`.
- Nit, low, non corrigé : les états chiffrés de `spend_bilan` viennent d'une réponse `/api/state` préparée ; le panneau est ouvert par de vrais clics, mais thème, projection et volets de la matrice de mesure sont posés par script. `cache_bilan` et `gemini_shape` passent par de vrais tours.
- Pre-existing : « Activité » hérite encore de Sora 600 (voir Report).
- Complexité : 0 constat. Fusion de `main` : l'écart ne contient que V3.
