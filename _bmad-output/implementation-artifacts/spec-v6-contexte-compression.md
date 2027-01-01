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

## Revue

### Passe 1 (2027-01-01, SHA revu 5f217708, CI verte)

Branche à jour avec `origin/main` (1439c8d0), pas de rebase.

| Constat | Étiquette | Sévérité | Source | Suite |
|---|---|---|---|---|
| Coût annoncé d'un résumé cloud : réponse supposée de moitié, alors que la limite envoyée est la taille du texte ; le ratio de tokens appris du fournisseur était aussi oublié | Important | medium | second avis 2 | Corrigé : maximum (réponse aussi longue que le texte, ratio compris), « jusqu'à environ ». Test sur le corps réellement envoyé |
| « Cette variante a échoué. format inattendu. » : minuscule après un point, figée par les tests | Important | medium | second avis 4 | Corrigé : `messages.sentence` met la majuscule, sauf à un identifiant, un chemin ou une URL |
| `harness_error.cause` gardait la classe d'une exception sans clé (`ValueError: …`) | Important | medium | second avis 1 | Corrigé : même phrase que le texte de l'étape. Test |
| Plancher `min(bound, 64)` | Nit | low | second avis 3 | Rejeté : un texte de 64 tokens ou moins ne déborde que si la place est inférieure à sa taille ; les deux écritures refusent alors |
| Taille de fenêtre de l'E2E non rendue | Nit | low | second avis 5 | Corrigé |
| Clavier, vue liée, « Corps JSON » à 390 px, échec du résumé en trois langues : sans E2E | Nit | low | revue | Ajoutés (`subagent`, `compression`) ; le faux serveur sait couper un résumé (`/_e2e/summary_cut`) |
| « Cause : {cause}. » double le point si la cause en a un (notices RAG et garde-fous, `main.bricks.notice_cause`) | Pre-existing | low | revue | Reporté : hors Compression |

Complexité : 0 constat.
