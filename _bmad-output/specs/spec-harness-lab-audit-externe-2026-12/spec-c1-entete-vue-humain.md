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

## Revue

### Passe 1 (2026-12-20, SHA revu a57391c9, CI absente)
Base origin/main b716c6a0 à jour, pas de rebase ; CI de branche non jouée (branche non poussée, consigne de l'orchestrateur) : jugé sur contrôle rapide, pytest ciblés et E2E ciblés.
- Important · medium · second avis 1 · corrigé : l'espacement de 8 px s'appliquait aussi en projection ; 12 px gardé en projection, 8 px sous `:root:not(.projection)`.
- Important · medium · second avis 2 · corrigé : un refus de compaction depuis le menu n'était jamais affiché (`setCompactMenu(true)` effaçait l'erreur posée juste avant) ; erreur posée après réouverture, E2E `compact_button` couvre le refus (route 409 simulée : menu rouvert, raison écrite, focus sur « Compacter »).
- Nit · low · second avis 3 · corrigé : `docs/guide.md` (3 endroits), `docs/modeles.md`, `docs/cache-de-prompt.md`, cahier de recette Chrome disent « ⋯ › … ».
- Nit · low · second avis 4 · corrigé : `aria-haspopup` retiré de « ⋯ » et de « Compacter ▾ » (panneaux `role="group"`, motif disclosure avec `aria-expanded`/`aria-controls`) ; navigation par flèches inchangée.
- Nit · low · second avis 5 · corrigé : `entete_vue_humain` borne aussi l'en-tête à 90 px (deux lignes de boutons au plus).
- Écarts déclarés par le dev, acceptés : en-tête de 85 px en allemand (deux lignes, décision 1), gap de 4 px de l'en-tête, « Compacter » déplié dans le menu, id flottant `more-menu`.
- Complexité : 0 constat (aucune structure qui grossit touchée).

### Passe 2 (2026-12-20, SHA revu 8017cf09, CI absente)
origin/main toujours b716c6a0, pas de rebase ; relu `a57391c9..8017cf09` et ses effets sur la story. Contrôle rapide, pytest ciblés (`test_docs_links`, `test_d3_keyboard`, `test_i18n` : 233 passés), E2E `compact_button` (32/32) et `entete_vue_humain` (44/44).
- Correctif 1 tient : `:root:not(.projection) .pane-body-human` (8 px) l'emporte sur la règle de base (12 px), seule règle de gap du volet ; la classe `projection` est bien posée sur `documentElement` (panes.js).
- Correctif 2 tient : l'erreur est posée après `setCompactMenu(true)`, remise à null sur succès ; refus simulé affiché, focus sur « Compacter ».
- Correctifs 3 à 5 tiennent : plus de mention sans « ⋯ › » dans docs/ et content/ (fr, en, de) ; aucun test ne supposait `aria-haspopup` sur ces boutons ; borne de 90 px utile en plus de « ≤ autres volets + 2 ».
- Aucun constat nouveau. Complexité : 0 constat.
