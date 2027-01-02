---
title: 'Q5 : passages suspects signalés à l''import de « Mes documents »'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

Fiche : Q5 de `_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/stories.yaml` (realignment compris). Suit Q2 (PR 457).

## Choix

| Sujet | Choix |
|---|---|
| Passage | les extraits du texte à la taille de la chaîne livrée (paragraphes, coupés à la fin d'une phrase), repérés par leurs positions |
| Classifieur | le garde-fou injection actif, local, par le gestionnaire des garde-fous (créneau mémoire « guardrails ») ; aucun modèle cloud possible |
| Exécution | sur le fil de travail, par tranches de 0,2 s entre lesquelles un tour passe ; ni boucle web ni verrou de séance ; l'effacement l'arrête entre deux passages |
| Écrit | dans le JSON du document : positions, compte, id du modèle. Jamais le texte du passage. L'échec n'est qu'en mémoire |
| Classifieur chargé pour l'analyse | déchargé après, sauf si la brique Garde-fous le demande ; un modèle de l'Atelier LLM déchargé pour lui est dit à l'écran |
| Modèle changé | « à refaire », avec le bouton ; les positions connues restent écartables et l'étape le dit |
| `exclude_suspect` | champ de la chaîne : les passages sont retirés du texte lu, avant tout découpage. L'identité de l'index porte sur les extraits : aucun index périmé |
| Badge | tout extrait qui recouvre un passage suspect, dans le focus |
| Extra ou modèle absent | option grisée, raison écrite, « Installer » ou « Télécharger » ; l'import réussit |

## Reports

- Documents importés avant l'installation du classifieur : « Analyser » document par document, pas d'analyse automatique.
- Structures écrites pour Exemplia (graphe, RAPTOR, wiki) : inchangées, leurs textes ne viennent pas des documents de l'apprenant.
- Le titre d'un document n'est pas analysé.
