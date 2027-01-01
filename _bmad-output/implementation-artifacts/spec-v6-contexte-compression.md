---
title: 'V6 : Contexte LLM et Compression'
type: 'bugfix'
created: '2027-01-01'
status: 'review'
---

# V6. Contexte LLM et Compression

Source : section V6 de `spec-harness-lab-retours-2027-01-01/SPEC.md` (R09, R12).

| Point | Correctif |
|---|---|
| Boutons de lecture | Un bandeau `.ctx-sticky` réunit les onglets du sous-agent et les boutons de lecture, collé en haut de `#ctx`, opaque, qui compense la marge intérieure du volet. Il sort du panneau d'onglet. Sa hauteur devient le `scroll-padding-top` du volet |
| Titres de « Comparer les variantes » | Colonnes : `variants.titles` |
| Message d'échec | Plus de nom de classe : « Cette variante a échoué. {cause} Le texte reste tel quel. », la cause fermée par un seul signe (`messages.sentence`). Même règle pour l'échec pendant un tour et pour son `harness_error` |
| Limite du résumé | Les tokens du texte ; s'ils ne tiennent pas, ce que la fenêtre laisse (au moins 64, sinon « ne tient pas dans la fenêtre »). `compaction_max_tokens` reste celle de la compaction |

## Usages de `variants.names`
- Titre de colonne de « Comparer » : passe à `titles`.
- « {model} est déjà le modèle actif. » et « {model} sert pour cette séance… » : passent à `titles`.
- Gardés, au milieu d'une phrase ou d'un titre : « La variante « surprise » sert désormais… », « La variante de la brique reste « résumé »… », titre d'étape « Compression (surprise) ».
- En allemand, noms et titres sont identiques.

## Reports
- Les autres échecs (`harness_error`) gardent « Classe: texte » (`session.cause`).
