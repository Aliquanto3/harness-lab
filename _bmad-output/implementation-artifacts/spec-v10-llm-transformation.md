---
title: 'V10 : Atelier LLM, Transformation'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Source : section V10 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`.

## Sort de chaque critère

| Critère | Sort |
|---|---|
| « Mon texte » sur fond vert clair, choisi ou non, contour bleu s'il est choisi | fait ; bordure verte comme la maquette ; grisé (témoin absent), il perd le vert et prend l’aspect commun des boutons indisponibles (revue, passe 1) |
| « Ralenti » et texte désigné sur fond jaune clair | fait ; leurs contours passent du bleu à `--color-accent`, comme la maquette |
| 9 s par geste clé en « Normal » | fait (`HOLD_MS.key`) ; film mesuré à 62,4 s ; « Lent » 2,2 et « Rapide » 0,4 inchangés |
| Une, deux et trois flèches | fait, `icon("play")`, `aria-hidden` |

## Revue

### Passe 1 (2027-01-01, SHA revu a904f3b3, CI verte)

| Étiquette | Sévérité | Source | Constat | Sort |
|---|---|---|---|---|
| Important | medium | second avis 1 | « Mon texte » grisé gardait son fond vert : il paraissait disponible | corrigé : le vert et sa bordure ne valent que pour le bouton disponible |
| Important | medium | second avis 2 | E2E de « Mon texte » en clair et sombre à 1600 px seulement | corrigé : `_v10_mine` couvre choisi, libre et grisé, en clair, sombre, projection et à 390 px |
| Important | medium | orchestrateur | à 390 px, « Rapide » passait à la ligne | corrigé : écarts et marges réduits sous 600 px ; une seule ligne en fr, en et de. Projection à 390 px : l'allemand peut encore passer à la ligne, sans dépasser |
| Nit | low | second avis 3 | le test de jetons ne lit que le premier bloc | rejeté : la couleur calculée est contrôlée par l'E2E ; le test vise maintenant le sélecteur du bouton disponible |
| Nit | low | second avis 4 | bordure verte sur l'état non choisi | rejeté : elle est dans la maquette validée |

Complexité : 0 constat.
