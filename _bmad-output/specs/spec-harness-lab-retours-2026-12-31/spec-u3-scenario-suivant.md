---
title: "U3. Passer au scénario suivant depuis la fin d'un scénario"
status: review
---

# U3. Passer au scénario suivant depuis la fin d'un scénario

Demande : section U3 de `SPEC.md`. Empilée sur U2 (PR 408).

## Fait

- `app.js` : le bouton « Faire cette étape » (`#guide-do`) devient, parcours fini, « Scénario suivant : {titre} » ; il appelle `stepScenario(1)`, et sa cible vient de `scenarioTarget(1)`, la même que la flèche (parcours choisi compris).
- Avertissement « La conversation sera vidée. » écrit à côté (`aria-describedby`). Pendant un tour, blocage et raison de la flèche.
- Dernier scénario du parcours : « Parcours terminé. C'était le dernier scénario du parcours. », sans bouton.
- Le halo de la flèche est retiré. La phrase « Parcours terminé. Passez au scénario suivant. » reste pour le lecteur d'écran (et dans le bandeau de projection) mais n'est plus affichée à côté du bouton : à 1280 × 720, la conversation passait à 121 px (règle C1 : 138).
- Focus : le bouton n'est plus jamais `disabled` (`aria-busy`) ; après le lancement, il reste sur le bouton, sinon sur le compteur d'étapes (première étape sans action) ou le champ (scénario sans parcours).
- Double clic et touche maintenue ignorés.
- Trois langues, `docs/guide.md`, E2E `scenario_suivant` (nouveau) et `parcours_guide` (réaligné).

## Limites

- Seuls les quatre scénarios du module 1 ont un parcours guidé : ailleurs, pas de bouton. Aucun des parcours livrés ne finit sur l'un d'eux : le message de fin est joué en E2E avec un parcours « Découverte » modifié à l'entrée de la page.

## Revue

### Passe 1 (2026-12-31, SHA revu 5cced563, CI verte)

Puis fusion de `feat/u2-harnais-defauts` (429e1370) et de `main` (22829cd8), sans conflit.

- **Important, medium** (second avis 2) : « La conversation sera vidée. » jamais vérifié visible à 390 px ni en projection. Corrigé : l'E2E sonde les lignes du texte à l'écran ; tout se lit, le produit était juste.
- **Important, low** (second avis 3) : deux clics séparés pendant l'envoi lançaient deux fois le scénario. Reproduit (2 demandes), corrigé (`guideBusy`, `aria-busy`), E2E qui échoue sans le correctif.
- **Nit, medium annoncé** (second avis 1) : contrôle de largeur relatif à 390 px. Rejeté : la page déborde déjà sur `main` (correctif dans U15) ; le contrôle compare la page avec et sans le bouton (écart 0) et le bouton tient dans sa ligne.
- **Nit, low** (second avis 4) : Entrée maintenue sans test. E2E ajouté, la garde tient.
- **Nit, low** (second avis 5) : points de suspension. Rejeté : le test vérifie aussi que le texte dépasse sa boîte.
- **Nit, low** (revue) : focus après un scénario sans parcours guidé, sans test. E2E ajouté : il va au champ de message.
- **Nit, low** (revue) : bandeau « Annuler » affiché en même temps. E2E ajouté à 1600, 1280 et 390 px (Vue humain seule) : aucun recouvrement.
- **Nit, low** (revue) : neuf captures E2E commitées sans demande, `scenario_suivant` absent de `tools/e2e/README.md`. Corrigés.
- Complexité : 0 constat.

E2E `scenario_suivant parcours_guide guide_question` : 104 réussies, 0 en échec.
