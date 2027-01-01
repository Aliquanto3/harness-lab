---
title: 'V5 : Orchestration, chiffres d''un appel dans le tableau commun'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`, V5. Empilée sur V2.

## Ce qui change

| Point | Choix |
|---|---|
| « Appelle le modèle » et « Répond » | `footprintTable` à une colonne : lu, écrit (avec le débit), durée, coût, électricité, carbone, eau si elle est donnée |
| Détail du coût (entrée, sortie) | infobulle de la ligne « Coût » |
| Méthode de l'empreinte | infobulle des lignes électricité, carbone, eau |
| Sans mesure | « non mesuré » dans le tableau, puis la ligne « Empreinte estimée : non mesurée » avec « Installer » |
| Sous-agent | même tableau pour la délégation (hébergement, « ≈ » et prix inconnu lus sur ses appels) ; « N appels · statut » et l'économie restent en texte |
| Autres compteurs | texte normal |
| En-tête de tour | police de texte, icônes de durée et de coût par `measureIcon` ; la phrase passe à la ligne seulement quand elle est plus large que l'en-tête (elle était coupée à droite en projection) |

## Choix à connaître

- La maquette ne montre qu'un total dans « Coût » : la répartition entrée et sortie passe en infobulle, invisible en projection ; elle reste écrite dans l'en-tête de tour.
- La ligne repliable « Sous-agent : N tokens · … » est remplacée par le tableau.
- Largeur des chiffres d'en-tête (Edge, 12 px), avant et après : durée, appels et coût 399 à 401 px (97 à 107 sans coût), électricité et carbone 365 à 323 px.

## Vérifications

- E2E : `gemini_shape` (tableau, gras, en-tête à 390 px et en projection), `local_server`, `priced_estimate` (« ≈ »), `subagent`.
