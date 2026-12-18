---
title: 'Densité de la page Modèles (C4, F12)'
type: 'feature'
created: '2026-12-18'
status: 'review'
baseline_revision: '14b2e321'
---

# Densité de la page Modèles (C4, F12)

Source : `spec-fournisseurs-cloud-catalogue.md` (F12, T7 « Densité », CA9, découpage point 4),
sur la page refaite par `spec-modeles-focus-utilisables.md`. La refonte en cartes fournisseurs
(C5) n'est pas faite ici : les cartes cloud actuelles passent en vue compacte telles quelles.

## Comportement
- Vue **compacte par défaut** : classe `is-compact` sur `#candidates` et `#cloud-models`, grille
  `repeat(auto-fill, minmax(260px, 1fr))`, carte basse sur deux lignes (logo, nom, pastille ;
  taille ou fournisseur), sans la ligne des sources ni l'origine. Le nom coupé a un `title`.
- Groupes d'éditeurs et de fournisseurs en `<details open>` (`<summary>` d'une ligne avec le
  nombre de modèles), repliables à la souris et au clavier ; le choix de repli tient aux
  repeints. Carte dépliée : toute la largeur de sa ligne, détail inchangé.
- Bouton « Vue détaillée / Vue compacte » (`#models-view-toggle`, dans la bande des filtres) :
  la vue détaillée rend la présentation d'avant (section + `h3`, cartes hautes).
- Mémorisation : `POST /api/intentions/settings {models_view: "compact"|"detailed"}` écrit
  `settings.json` (422 pour toute autre valeur, 500 si l'écriture échoue) ; `GET /api/diagnostic`
  sert `models_view` (`config.current_models_view()`, `compact` si absent ou inconnu).
- Textes `models.view.*` (ui.yaml fr, en, de) et `web.settings_not_saved` (messages.yaml).

## Critères
- CA9 : vue par défaut à 1600 x 900, au moins 16 cartes visibles sans défilement quand la pile
  en compte 16 ; « Vue détaillée » rend la présentation actuelle, le choix tient au rechargement.
- Tests : `tests/test_web_app.py` (réglage, repli sur `compact`) ; E2E `diagnostic` (grille
  compacte et détaillée, CA9, repli au clavier, persistance, captures `01c`, `01d`).

## Report
- La pile E2E n'a que 14 cartes et le panneau des contrôles, ouvert à un avertissement, plus la
  zone locale poussent les cartes cloud sous la ligne de flottaison (1 carte visible à
  1600 x 900) : le contrôle est proportionné (5 colonnes, 5 cartes d'un groupe sur une ligne,
  cartes de 59 px). Atteindre 16 visibles demande une décision (panneau des contrôles replié en
  vue compacte, ordre des zones) : à arbitrer avec C5.

## Décision de l'orchestrateur (2026-12-18) : CA9 doit tenir
Le report ci-dessus est levé. En vue **compacte seulement** (la vue détaillée garde le
comportement de la PR #184) :
- « Contrôles » reste replié, même à un avertissement ; son résumé d'une ligne porte un signe
  d'état (⚠, ✕, ✓, jamais la couleur seule). Il s'ouvre d'office à un échec **bloquant**.
- Le champ du chemin GGUF passe dans un bloc repliable « Ajouter un fichier… » (`<details
  id="select-model">`, replié par défaut en compact, toujours ouvert en détaillé ; l'état
  « X est actif » reste hors du bloc).
- Filtres sur une seule ligne dès 1200 px ; résumé « n modèles utilisables » masqué ; titres et
  aides resserrés ; la section « non utilisable » replié devient une cellule de la grille.
- Les groupes eux-mêmes se rangent en colonnes (260 px au moins) ; un groupe de plus de 2 cartes
  s'étend sur 2 ou 3 colonnes ; un groupe qui contient la carte dépliée prend toute la ligne.
- Mesure E2E (pile de 14 cartes, 1600 x 900) : 14 cartes visibles sans défilement sur 14 ; le
  contrôle exige au moins min(16, nombre de cartes).
