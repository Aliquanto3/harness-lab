---
title: 'Lot S, story S16 : tiroir de détail commun et résumé de chaque brique'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Contrat « Tiroir de détail » du SPEC, employé ensuite par S17, S19 et S20, et une phrase de résumé par brique. Aucun écran ne l'emploie encore.

## Réalisation

- `web/static/detail-drawer.js` (API décrite en tête du fichier), styles dans `pages.css`, textes `common.detail_drawer` en fr, en et de.
- `summary_text` (90 caractères au plus) dans les douze `content/bricks/*.yaml` et leurs surcouches, champ de `BrickContent` et de la charge utile des briques.
- `floating.js` passe à `close` l'identifiant du panneau ouvert ; le panneau du glossaire passe au-dessus du tiroir.

## Vérification

`tests/test_bricks.py` (trois langues, borne à 90, charge utile) ; E2E `detail_drawer` sur une page de test.

## Reports

- S17 : ouvrir le tiroir de détail ne ferme pas `edit-drawer` ni `memory-drawer` déjà ouverts (seul le sens inverse est au contrat) ; à régler dans `app.js` quand le panneau des briques emploiera le module.
- S17 (`app.css`) : la bannière « Annuler » (`.d2-undo`, z-index 40) passe sous le tiroir de détail (42) ; à régler si une action du tiroir propose une annulation (mémoire, par exemple).

## Revue

### Passe 1 (2026-12-29, SHA revu 928efbdb79cd89f5f12cf5fac7b4474c4bfed49f, CI verte)

- **Important**, medium, second avis 1 : Échap fermait le tiroir avec, ou avant, le menu ouvert par-dessus (« Affichage », Journal, volets, « Fenêtre »), selon l'ordre de chargement. Reproduit sur l'écran principal, dans les deux ordres. **Corrigé** : l'état est lu en phase de capture, le menu se ferme d'abord. « Plus » (« ⋯ ») n'était pas touché quand le focus est dedans : il arrête lui-même la touche (lu dans le code, non joué).
- **Important**, medium, revue : au clavier, le résumé d'un élément hors de l'écran disparaissait aussitôt, à cause du défilement que provoque Tab (critère 3). Reproduit. **Corrigé** : il suit l'élément qui a le focus.
- **Nit**, low, second avis 4 : `openDetail` appelé depuis le contenu du tiroir perdait le focus à la fermeture. Reproduit. **Corrigé** : le premier déclencheur est gardé.
- **Nit**, low, second avis 5 : le glossaire à 43 sur tous les écrans passait au-dessus de la bannière « Annuler » (40), qu'il laissait visible avant la story (lu dans le CSS). **Corrigé** : 43 seulement quand le tiroir est ouvert, 20 sinon.
- **Nit**, low, second avis 3 : `r.check(True, …)`. Pas vide (l'`expect` qui précède échouait déjà), mais **corrigé** : la vérification porte sur le tiroir.
- **Nit**, low, second avis 2 : ouvrir le tiroir de détail ne ferme pas `edit-drawer` ni `memory-drawer`. Réel, **reporté** à S17 : aucun écran n'emploie encore le module, et `app.js` revient à S17.
- Complexité : 0 constat.
- E2E sur ce poste, correctifs compris : `detail_drawer`, `glossary` et `clavier_lecteur` réussis.
