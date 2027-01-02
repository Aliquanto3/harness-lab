---
title: 'V11 : Atelier LLM, cadre du token tiré et réglages A et B alignés'
type: 'fix'
created: '2027-01-01'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, V11. Branche empilée sur `feat/v2-icones-couleur`.

## Ce qui change

| Point | Choix |
|---|---|
| Cadre du token tiré | `.llm-sofar-token.is-last` en `inline-block`, `max-width: 100%`, `line-height: 1.4` |
| Réglages A et B | la phrase `compare.shared_text` sort de la colonne A, au-dessus de `#compare-lanes` ; texte inchangé |

## Écart à la spec

- La spec dit `white-space: pre`. Le cadre garde `pre-wrap` (hérité) : avec `pre`, un token plus long que la ligne déborderait de la boîte. Un `inline-block` passe déjà entier à la ligne avec `pre-wrap`.

## Choix à connaître

- Un token « retour à la ligne » se dessine « ↵ » dans un cadre d'une ligne : tant qu'il est le dernier, « dernier » reste à côté ; le saut de ligne apparaît quand un token le suit.
- Retouche R18 : le cadre et la mention « dernier » forment un seul bloc (`.llm-sofar-last`, `inline-flex`), qui passe à la ligne entier. Un token plus long que la ligne se replie dans son cadre, la mention à côté. E2E `_lab_sofar_mark` (fr, en, de ; 1600, 1280, 390 px). Remplace le point 3 de la revue ci-dessous (mention sous le cadre).

## Vérifications

- E2E `llm_screen` : `_lab_sofar_frame` (bout de ligne, token plus long que la ligne, retour à la ligne, espace seule, 390 px, projection) et `_lab_lanes_aligned` (fr, en, de ; 1280, 1440, 1920 px ; vues essentielle et complète ; empilement à 390 px). Les deux défauts reproduits avant correctif : cadre coupé en deux lignes, écart de 29 px entre les colonnes.
- Faux témoin (`tools/e2e/launch_app.py`) : le fichier `e2e-witness-token` donne le token entier du prochain tirage.

## Revue

### Passe 1 (2027-01-01, SHA revu e7051803, CI verte)

- **Important** (medium, second avis 1), corrigé : « Arrêter » pendant A, ou B en attente de A : B n'a pas de ligne « T … », son texte remontait de 30 px. Côte à côte (plus de 900 px), la ligne vide garde sa hauteur ; empilé, rien n'est réservé. E2E `llm_screen` avec de vrais clics : rouge sans le correctif, vert avec.
- **Nit** (low, second avis 2), corrigé en partie : l'arrêt pendant A est mesuré (pendant l'attente, puis arrêté à 1280 et 1600 px). L'erreur d'un calcul n'est pas jouée : aucun clic ne la provoque avec le faux témoin ; la même règle CSS s'y applique.
- **Nit** (low, second avis 3), rejeté après lecture à l'écran : sous un cadre pleine largeur, « dernier » s'écrit juste dessous, à gauche, et se lit bien (1600 et 390 px ; captures `v11-token-long-*`).
- **Nit** (low, second avis 4), rejeté : « \n\n » est deux retours à la ligne, un cadre de deux lignes le montre fidèlement ; `changes/V11.md` ne parle pas de ce cas.
- **Nit** (low, second avis 5), rejeté : « ici » désigne l'étape 4, opposée à l'étape 3 (« là-haut », « up there », « oben »). La phrase nomme « les réglages A » et reste vraie dans les trois langues ; l'E2E vérifie que A et l'étape 3 bougent ensemble.
- Écart `pre-wrap` au lieu de `pre` : accepté, le token long ne déborde pas (mesuré).
- Complexité : 0 constat.
