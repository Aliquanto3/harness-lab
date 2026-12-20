---
title: C1 - En-tête compact de la Vue humain
status: review
lot: C
story: C1
date: 2026-12-20
---

# C1 - En-tête compact de la Vue humain (H-04)

## Décisions d'Anaël (2026-12-20)
1. Restent dans l'en-tête : « Vider la conversation », Mode focus, Masquer.
2. Dans un menu « ⋯ » (nom accessible « Autres actions », clés `main.c1_ui.more_actions`, fr/en/de) : « Afficher le raisonnement » (case `#show-reasoning`, même stockage), « Rejouer le dernier prompt », « Compacter » (compaction, fenêtre glissante), « Vider le cache ». Mêmes id qu'avant.
3. Le menu s'ouvre par-dessus la page (popover du navigateur, couche supérieure) : il peut couvrir le schéma.
4. Clavier : flèches haut/bas, Début/Fin, Échap ferme et rend le focus à « ⋯ », Tab quitte ; un seul panneau flottant à la fois (`floating.js`, id `more-menu`) ; options indisponibles par `setUnavailable` (D1).
5. Deux réglages : bande du schéma `clamp(160px, 24vh, 250px)` hors projection ; espacement de la Vue humain 8 px. Rien dans le mode projection (C3).
6. Les consignes des scénarios qui citent le rejeu disent « ⋯ › Rejouer le dernier prompt » (fr, en, de) : 10 scénarios, pas trois.

## Critères
- 1280 × 720 et 1440 × 900, fr et de : en-tête de la Vue humain au plus aussi haut que celui des autres volets ; conversation ≥ 138 px.
- « ⋯ », Entrée, flèche bas, Entrée sur « Rejouer » : le dernier prompt est rejoué ; Échap : menu fermé, focus sur « ⋯ ».
- Case « Afficher le raisonnement » : même clé de stockage (`harness_lab.showReasoning`).

## Fichiers
`index.html`, `app.js`, `app.css`, `content/ui.yaml` + surcouches, `content/scenarios.yaml` + surcouches, E2E `entete_vue_humain` (nouveau) et réalignement des E2E qui cliquent ces commandes.

## Reports
- Hauteur d'en-tête : Contexte LLM (121 à 155 px) et Orchestration (55 à 72 px) gardent leur propre hauteur ; en allemand, Panneau des briques fait 71,5 px contre 85 px pour la Vue humain (les deux lignes de boutons ne tiennent pas en une).
- `ui_language` : échec de la barre du bas en projection en allemand, déjà présent avant C1 (C2).
- Docs (`docs/guide.md`, `docs/modeles.md`, cahier de recette) citent encore « Rejouer le dernier prompt » sans « ⋯ ».
