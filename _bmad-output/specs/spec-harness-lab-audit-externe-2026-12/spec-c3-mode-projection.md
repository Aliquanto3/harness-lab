---
title: C3 - Mode projection sur les six pages et volets en scène
status: review
lot: C
story: C3
date: 2026-12-20
---

# C3 - Mode projection sur les six pages et volets en scène (K-03, H-06, I-18, décision 13 b)

Maquette validée : `docs/audit-externe/maquettes/c3-projection-2026-12-20.html` (1280 × 720).

## Décisions d'Anaël (2026-12-20)
1. Harnais en projection : deux volets en scène, Vue humain et Contexte LLM par défaut ; les autres dans un bandeau ; un clic sur un volet du bandeau remplace le second volet en scène (rien ne s'ouvre par-dessus).
2. Défaut par module : `stage_pane` dans `scenarios.yaml` (niveau module, `ctx` par défaut, `orch` ou `schema`) ; « Skills et hooks » : `orch`.
3. La colonne des briques reste affichée en projection.
4. « 4 volets » dans le bandeau de projection (bascule `aria-pressed`, retour aux quatre volets).
5. Volets en scène : état d'affichage mémorisé (`harness_lab.stage`), non touché par « Réinitialiser » ni par un rechargement.

## Architecture
- `site-nav.js` porte le mode projection (avant : `initProjection` de `panes.js`, appelé par `app.js` et `mcp.js`) : bouton « Mode projection » dans « Affichage ▾ » des six pages (même HTML de barre), clé `harness_lab.projection`, `onProjectionChange(listener)` pour les pages qui se remettent en page (fils du schéma, scène). `theme.js` pose la classe avant le premier rendu.
- `stage.js` (nouveau) : `createStage` pose `body.stage-mode`, `data-stage-slot` 1 et 2 sur les volets en scène, `.is-offstage` sur les autres, et remplit `#stage-strip` (numéro, titre, « · lié », sous-titre, ▴ ; infobulle « Mettre le volet {pane} en scène »). Un choix du formateur vaut jusqu'au prochain module ; sans scénario actif (après « Réinitialiser »), il reste.
- `app.js` : `revealPane` met en scène le volet qu'un geste révèle (étape ouverte, comparaison, contexte d'un sous-agent).
- Les autres pages n'ont pas de scène : la rampe × 9/7 suffit (colonnes de sections).

## Réglages
- Bande du schéma en projection (« 4 volets ») : `clamp(160px, 36vh, 320px)` (259 px à 720 px de haut).
- Espacement de la Vue humain : 8 px en projection aussi (C1 l'avait laissé à 12 px en attendant C3).
- Barre commune en projection sous 1200 px : rampe normale (12 et 18 px) ; elle faisait défiler la page de 34 à 105 px (840 à 911 px, `linked_view`) et de 78 px en allemand à 1152 px.
- Barre du bas en projection de 1280 à 1700 px : gardée sur une ligne à 13 px. Deux lignes à 15 px prendraient environ 40 px de haut à 720 px, soit la place gagnée par la scène pour la conversation ; les 13 px restent au-dessus des 12 px hors projection.

## Mesures (E2E, 1280 × 720, projection, fr)
- Scène : Vue humain et Contexte LLM de 484 × 458 px chacun ; conversation de 460 × 259 px, prompt et réponse entiers (129 px utiles). En « 4 volets » : 320 × 240 px par volet, conversation de 37 px.
- Aucun défilement horizontal sur les six pages en fr et en de, ni en allemand à 1152 px.

## Critères
- Six pages à 1280 × 720, fr et de : même bouton, mémorisé d'une page à l'autre, textes à 18 px, aucun défilement horizontal.
- Harnais : scène par défaut, bandeau, clic qui remplace le second volet, « Skills et hooks » → Orchestration, retour au module 1 → Contexte LLM, gardé au rechargement et après « Réinitialiser », « 4 volets » mémorisé ; « 4 volets » et bandeau atteints par Tab, focus visible ; textes fr/en/de (`main.c3_ui`).
- `linked_view` passe en projection étroite.

## Fichiers
`site-nav.js`, `panes.js`, `stage.js` (nouveau), `theme.js`, `app.js`, `mcp.js` (import et zone `initProjection` seulement), `index.html` et les cinq autres pages (rangée du bouton), `app.css`, `pages.css`, `scenarios.py`, `content/scenarios.yaml` et `content/ui.yaml` + surcouches ; tests `test_web_app.py` (périmètre réaligné), `test_scenarios.py`, `test_i18n.py` ; E2E `projection_pages` (nouveau), `_toggle_projection(page, stage=False)` garde « 4 volets » pour les contrôles écrits pour les quatre volets.

## Reports
- En allemand, projection à 840 px (1280 px zoomé à 150 %) : la page défile encore de 25 px (non mesuré avant C3 ; `linked_view` ne contrôle ces largeurs qu'en français).
- En projection, le titre du Panneau des briques (23 px) pousse ses boutons ⛶ et « — » hors du volet de 280 px (déjà avant C3).
- En scène, le menu « Volets ▾ » garde ses cases : elles valent pour la vue « 4 volets », sauf pour les deux volets en scène, toujours affichés (revue, passe 1).
- Documentation (`docs/guide.md`) : le mode projection est maintenant sur les six pages, avec la scène du Harnais.

## Revue

### Passe 1 (2026-12-20, SHA revu 7c50431c, CI absente : branche non poussée avant la revue, CI sur PR)
Rebasée sur origin/main (F1, G4), sans conflit.
- Important · medium · second avis 1 · corrigé : un volet masqué par « — » en « 4 volets » s'affichait en scène (règle `[data-stage-slot]` plus forte que `.is-hidden`) avec sa puce « + Nom » et sa case décochée. Un volet mis en scène est désormais démasqué (`unhide` de `createStage`, enregistré, puce et menu redessinés) ; `revealPane` démasquait déjà. E2E `projection_pages`.
- Important · low · second avis 2 · corrigé : un choix fait sans module (transverse, après « Réinitialiser ») était effacé au premier module ; il est maintenant rattaché au module suivant, et seul un passage entre deux modules non nuls différents le remet à zéro. E2E réaligné (choix fait dans le module 1 avant « Skills et hooks ») et cas transverse ajouté.
- Nit · low · second avis 3 · corrigé : `barre_du_bas` contrôle la barre du bas en scène (défaut de la projection) ; le défilement horizontal en scène était déjà couvert.
- Nit · low · second avis 4 · rejeté : « 4 volets » gardé au changement de module, voulu (état d'affichage).
- Nit · low · revue · corrigé : `_tab_to` partait du dernier élément cliqué (point de départ de la navigation séquentielle), « 4 volets » manqué après un clic dessus ; il part du lien d'évitement.
- Pre-existing · low · revue · reporté (C2) : en allemand à 1280 × 720 en projection, après « Unterhaltung leeren », la jauge (« … · nächste Runde ») tronque la pastille « NETZWE… » et le nom du modèle « harness-la… » ; `barre_du_bas` ne contrôle pas cet état.
- Rendu vérifié (captures E2E, 1280 × 720, fr et de) : scène lisible, conversation entière, aucun défilement horizontal ; clavier (Tab, Entrée) et focus visible sur le bandeau et « 4 volets ».

### Passe 2 (2026-12-20, SHA revu 51bb3280, CI verte)
Base origin/main inchangée (6b9aa9b8), pas de rebase. Relu : `stage.js`, `app.js`, `run_e2e.py` (projection_pages, barre_du_bas, `_tab_to`).
- Volet masqué puis mis en scène : `unhide` retire le masquage, l'enregistre, redessine puces et menu ; `panes.render()` n'appelle pas `stage.render()`, donc pas de boucle ; le retour à « 4 volets » laisse le volet visible. Aucun constat.
- Choix des volets : rattachement au module suivant, remise à zéro entre deux modules non nuls différents, survie au rechargement et à « Réinitialiser » (aucune réinitialisation de `harness_lab.stage`). Aucun constat.
- E2E : les contrôles (volet masqué : `hidden_four is None` puis `staged` non nul sans puce ; transverse ; `_tab_to` depuis le lien d'évitement) mordent, rien d'affaibli. Aucun constat.
- Tests : controle_rapide, 557 tests ciblés verts. E2E non relancé (aucun code modifié).
