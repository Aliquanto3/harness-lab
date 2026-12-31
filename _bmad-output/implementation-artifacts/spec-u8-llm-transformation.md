---
title: 'U8 : Atelier LLM, Transformation'
type: 'feature'
created: '2026-12-31'
status: 'review'
---

Source : section U8 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md`.

## Sort de chaque critère

| Critère | Sort |
|---|---|
| « vecteur » remplace « fiche » | fait en fr, en, de ; défini dans l'introduction de la page et au pas 1 ; « Invente la fiche d'un chat » inchangé |
| Titres | « 2. L'attention », « 4. Répétition (28 couches) » ; le nombre vient du modèle affiché (40 avec un modèle plus grand) |
| « Le test » | « Expérience : cacher un mot », sans numéro, bord tireté, à la même place ; le film devient le pas 5 |
| « Ralenti » | au-dessus des arcs, sur la ligne de la traduction ; flèche vers le texte, encadré ; sous 900 px, juste au-dessus du texte |
| Flèches | `i-arrow-left` et `i-arrow-right` ajoutés à `icons.svg` |

## Choix

- Le message ne s'affiche que pendant la lecture sur une couche clé : en pause ou geste par geste, le film n'est pas ralenti.
- Lecteur d'écran : le message visible est `aria-hidden` ; l'état le dit une fois par couche clé, avec le texte désigné. Le film reste muet ailleurs.
- « Pour aller plus loin » perd ses lignes « La fiche » et « Regarder » : ces noms sont maintenant ceux des pas.
- À 1366 × 768, les noms plus longs prennent une seconde ligne : les deux notes du haut se suivent en un paragraphe pour que le film tienne toujours dans l'écran.

## Reports

- `glossary.yaml` (U1) n'a d'entrée ni pour « vecteur » ni pour « attention ».
- Les cahiers de recette déjà datés (lot S) gardent « six pas », « 28 fois » et « Le test ».

## Revue

### Passe 1 (2026-12-31, SHA revu 7a0b2f32069cce4849df458214d729b3a69ecbe0, CI verte)

Interrompue par un redémarrage du poste. À rejouer sur ce correctif : E2E `llm_transfo_film` et `llm_loop`.

- **Important** (medium, second avis) : film lancé sur une couche clé atteinte à la main, « Ralenti » jamais dit au lecteur d'écran. Corrigé, avec un E2E (curseur, Suivant, Précédent, détour) et un contrôle dans `test_d3_keyboard`.
- **Nit** (low, second avis) : `guide-testeur.md`, « L'attention » et « Calculer » écrits comme les titres. Corrigé.
- **Nit** (low, second avis) : `more.names` de 4 à 2. Rejeté : « vecteur » et « attention » sont nommés et expliqués dans les pas ; rien d'utile n'est perdu.
- **Nit** (low, relecture) : deux tournures anglaises maladroites. Corrigé. Allemand relu : rien à corriger.
- Projection vue à l'œil : film (fr, 1600 et 390 px), pas 2 (fr, 1366 px), expérience (en, 1366 px) : rien à signaler. Reste l'allemand.
- Complexité : 0 constat.
