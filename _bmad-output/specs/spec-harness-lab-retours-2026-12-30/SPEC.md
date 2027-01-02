---
id: SPEC-harness-lab-retours-2026-12-30
status: 'prête ; 11 stories ; maquette et décisions validées par Anaël le 2026-12-30'
created: '2026-12-30'
companions:
  - stories.yaml
sources:
  - docs/retours-2026-12-30/retours.md
  - docs/retours-2026-12-30/maquettes.html
---

> Ce SPEC et `stories.yaml` disent quoi construire et vérifier pour le **lot T**. La maquette fait foi pour la disposition, `retours.md` pour les causes. Points de départ relevés sur `main` 2f435800 (v2.9.0) : chaque story les relit avant de coder.

# Lot T : retours d'Anaël du 30 décembre 2026

## Why

Le panneau des briques est lisible, mais sa légende ne sert à rien tant que rien n'est allumé. Le tiroir de droite a trois listes illisibles, des textes sans relief, et renvoie à gauche pour écrire. Choisir un modèle demande un second clic que rien n'annonce. Trois ateliers montrent une erreur sans remède, des fiches sans hiérarchie, ou un résultat avant l'étape qui le produit.

## Décisions

| Source | Décision | Effet |
|---|---|---|
| Anaël, 2026-12-30 | Bandeau du tiroir dans la couleur de la légende, avec l'interrupteur, synchronisé avec le panneau. | T2 |
| Anaël, 2026-12-30 | Prompt système et mémoire globale s'éditent dans le tiroir de droite. | T3 |
| Anaël, 2026-12-30 | Titres et gras dans les textes du tiroir. | T4 |
| Anaël, 2026-12-30 | Téléchargement du modèle témoin proposé aussi à l'étape 1. | T6 |
| Anaël, 2026-12-30 | Fiches de Référence : flèches précédent et suivant. | T7 |
| Anaël, 2026-12-30 | Colonnes MCP vides, puis « ? », puis remplies, selon l'étape affichée. | T9 |
| Anaël, 2026-12-30 (maquette validée) | Variante A des briques : contour toujours en couleur, fond teinté seulement si la brique est allumée, contour épais au survol. | T2 |
| Anaël, 2026-12-30 (maquette validée) | Un clic charge un modèle local. Un modèle cloud ouvre son avertissement, comme aujourd'hui. | T5 |
| Anaël, 2026-12-30 (maquette validée) | Référence : une phrase par fiche dans la grille, une couleur par famille, conformité repliée. | T7, T8 |
| Choix technique | Pictogrammes dessinés de l'application plutôt que des emojis, dont le dessin change d'un système à l'autre. Logos déjà présents dans `static/logos/`, initiale à défaut. | T5 |
| Choix technique | Menu des modèles : bouton et liste (`listbox`) maison. Les flèches parcourent, Entrée ou un clic choisit. | T5 |
| Choix technique | Le motif « brique éteinte » est écrit une fois en tête de liste, avec un bouton pour l'activer. | T1 |
| Choix technique | Un brouillon non enregistré est gardé quand on change de brique ou qu'on ferme le tiroir, et signalé. Rien n'est perdu ni enregistré en silence. | T3 |

## Contrats partagés

**Bandeau du tiroir** (T2 crée, T3 emploie). Un élément de `openDetail` accepte `tone` (la discipline, posée en `data-discipline` sur le bandeau) et `control: () => Node`. Sans eux, le bandeau reste celui d'aujourd'hui (page Modèles). Le contrôle garde son focus au nouveau rendu, comme le contenu.

**Interrupteur d'une brique** (T2). Une seule fonction construit celui de la ligne et celui du tiroir : même état, mêmes blocages, même intention `setBrick`. Un seul état, celui de la séance ; aucune copie dans la page.

**Texte structuré** (T4). `explanation_text` accepte un troisième type de bloc : `{title_text, blocks, fold}`, où `blocks` contient des paragraphes et des listes, et `fold: true` replie la section. `**gras**` est rendu par nœuds DOM, jamais par `innerHTML`. Les lecteurs existants (`guide_search.py`, `app_session.py`, `trace/catalog.py`) lisent aussi l'intérieur des sections.

**Couleurs.** `--color-discipline-harness-soft` redevient un rose pâle, distinct du neutre, en clair et en sombre ; contrastes dans `tests/test_web_tokens.py`, `DESIGN.md` mis à jour. L'état allumé ou éteint se lit aussi sans la couleur (interrupteur et fond).

## Constraints

- Textes fr, en et de dans la même story.
- Clair, sombre, projection, 390 px, clavier et mouvement réduit vérifiés pour chaque écran modifié.
- Les 12 briques tiennent toujours sans défilement à 1600 × 900.
- Pas de dépendance nouvelle. `REVIEW.md` s'applique.
- Chaque story déplace les tests et E2E qu'elle touche sans supprimer de vérification, et écrit `changes/<ID>.md`.

## Ordre

| Vague | Stories | Après |
|---|---|---|
| V0 | T1 · T6 · T7 · T9 · T10 | — |
| V1 | T2 ★ · T5 ★ · T8 | T2 ← T1 ; T8 ← T7 |
| V2 | T3 ★ | T3 ← T2 |
| V3 | T4 | T4 ← T3 |
| V4 | T11 | toutes |

★ : à risque ou multi-couches, sur Opus. Fichiers partagés : `app.js` et `app.css` (T1, T2, T3, T4 à la suite ; T5 dans une autre région), `rag-sheets.js` et `rag.css` (T7 puis T8), `content/ui.yaml` (sections distinctes, rebase avant revue). Trois stories au plus en développement à la fois.

Le lot T passe avant la reprise du run J à Q, qui modifie aussi `app.js`.

## Non-goals

- Faire marcher un modèle de musique, d'image ou de robotique : HarnessLab montre un harnais autour d'un modèle de texte.
- Ralentir la connexion MCP en direct. Un serveur local répond en moins d'une seconde ; on revoit les étapes avec ◀ ▶.
- Refaire les autres onglets du RAG.
- Les 17 défauts connus du lot S.

## Success signal

- À l'ouverture, on dit la famille de chaque brique sans cliquer.
- On active, règle et rédige une brique sans quitter le tiroir de droite.
- Un clic sur un modèle local lance son chargement ; parcourir la liste au clavier ne charge rien.
- Aucun modèle de musique ou d'image de la liste Google n'est proposé comme LLM.
