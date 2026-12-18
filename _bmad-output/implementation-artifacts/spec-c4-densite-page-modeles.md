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

## Report (levé, voir la décision ci-dessous)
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

## Revue

### Passe 1 (2026-12-18, SHA revu 9364e5dc, CI absente)
Branche rebasée sur `origin/main` (cab775a5, B2 et D2) ; seul conflit, la capture `59-gemini-raisonnement.jpg` (version de main gardée) ; non poussée (consigne de
l'orchestrateur), donc pas de run de CI de branche : tests ciblés et E2E en local.
- Important · medium · second avis 1 · corrigé : `save_setting` sans verrou ni écriture
  atomique, désormais appelé aussi par l'intention web (fil du pool) ; un fichier lu tronqué se
  lisait `{}` et la réécriture effaçait tout. `_SETTINGS_LOCK` (RLock) sur lecture et écriture,
  fichier temporaire unique puis `os.replace` ; test de 6 fils concurrents (échouait avant).
- Important · medium · second avis 2 · corrigé : libellé de la bascule qui change avec
  `aria-pressed` (« Vue compacte, enfoncé » en vue détaillée). Le libellé dit l'action,
  `aria-pressed` retiré.
- Important · medium · second avis 3 · corrigé : aucun E2E de l'ouverture de « Contrôles » à un
  échec bloquant en vue compacte. Cas ajouté au scénario `model_catalog`.
- Nit · low · second avis 4 · corrigé : un contrôle qui devient bloquant rouvre « Contrôles »
  même après un repli de l'utilisateur (`wasBlocking`).
- Nit · low · second avis 5 · corrigé : CA3 de `spec-modeles-focus-utilisables.md` amendé.
- Nit · low · second avis 6 · corrigé : section « Report » marquée levée.
- Nit · low · second avis 7 · rejeté : les groupes ne sont pas recréés au repeint, `patchList`
  et `morph` gardent les nœuds de même balise (le `summary` focalisé survit) ; seule la
  bascule de vue change la balise, et le focus est alors sur le bouton.
- Nit · low · second avis 8 · corrigé : enregistrements de la vue mis en série (chaîne de
  promesses), seule l'erreur du dernier clic s'affiche.
- Nit · low · second avis 9 · corrigé : `read_settings` attrape `ValueError` (UTF-8 invalide
  compris) ; test ajouté.
- Nit · low · second avis 10 · vérifié : rendu 1600 x 900 clair et sombre, contraste du texte
  des nouveaux éléments ≥ 5,68:1 (taille et fournisseur de la carte en sombre, le plus bas).
- Nit · low · reviewer · non corrigé : à 1600 px, les noms des cartes cloud sont coupés à 6 à
  10 caractères (pastille « Clé manquante » et étiquette réseau à côté) ; le `title` donne le
  nom entier. À revoir avec C5 (cartes fournisseurs).
- Nit · low · reviewer · non corrigé : un groupe replié garde son `--span` de 2 ou 3 colonnes.
- Pre-existing · low · reviewer : `save_setting` réécrit un `settings.json` illisible (édité à
  la main) avec la seule clé écrite ; seul `first_launch` s'en garde.
- Complexité : 0 constat (`closedGroups` et la recherche du groupe courant par clé, en
  O(groupes) par groupe au repeint, restent négligeables : quelques dizaines de groupes).
