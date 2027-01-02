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
| Détail du coût (entrée, sortie) | écrit sous le total, en encre douce (revue) |
| Méthode de l'empreinte | infobulle des lignes électricité, carbone, eau |
| Sans mesure | « non mesuré » dans le tableau, puis la ligne « Empreinte estimée : non mesurée » avec « Installer » |
| Sous-agent | même tableau pour la délégation (hébergement, « ≈ » et prix inconnu lus sur ses appels) ; « N appels · statut » et l'économie restent en texte |
| Autres compteurs | texte normal |
| En-tête de tour | police de texte, icônes de durée et de coût par `measureIcon` ; la phrase passe à la ligne seulement quand elle est plus large que l'en-tête (elle était coupée à droite en projection) |

## Choix à connaître

- La maquette ne montre qu'un appel local, sans répartition du coût. Avec un modèle payant, « entrée … $ · sortie … $ » reste écrit sous le total : en infobulle seule, il manquait au clavier, au tactile et en projection.
- La ligne repliable « Sous-agent : N tokens · … » est remplacée par le tableau.
- Largeur des chiffres d'en-tête (Edge, 12 px), avant et après : durée, appels et coût 399 à 401 px (97 à 107 sans coût), électricité et carbone 365 à 323 px.

## Vérifications

- E2E : `gemini_shape` (tableau, gras, en-tête à 390 px et en projection), `local_server`, `priced_estimate` (« ≈ »), `subagent`.

## Revue

### Passe 1 (2027-01-01, SHA revu 411a6c25, CI en cours, suivie par l'orchestrateur)

- Important, medium (second avis 1) : la répartition entrée et sortie du coût (appel, sous-agent) n'était plus qu'en infobulle. Corrigé : écrite sous le total ; `gemini_shape` et `priced_estimate` la lisent à l'écran.
- Important, medium (second avis 2) : « ≈ » des deux montants vérifié dans une infobulle. Corrigé avec le point précédent.
- Important, low (captures) : en-tête de tour sans coût (modèle local ou gratuit), l'horloge touchait la durée (`.ico:only-child` retirait la marge). Corrigé, vérifié par `subagent`.
- Nit, low (relecture) : 17 captures E2E commitées hors demande de la story. Corrigé : rendues à celles de `main`.
- Nit, low (relecture) : appel local en erreur avant toute sortie, coût « non mesuré » au lieu de « 0 $ d'API ». Corrigé : hébergement repris du modèle du tour (sans E2E).
- Second avis 3, rejeté : `cost_in_usd` et `cost_out_usd` sont toujours écrits ensemble (`cloud_base.py`, `_turn_cost`).
- Second avis 4, rejeté : `prompt_tokens` et `output_tokens` sont des entiers obligatoires de `model_call_ended`.
- Second avis 5, rejeté : hébergement absent des appels, celui du modèle du tour est pris.
- Second avis 6, rejeté : en-tête vu à 390 px et en projection, rien de coupé.
- Pre-existing, low : la méthode de l'empreinte n'est qu'en infobulle (déjà avant la story).
- Non attribué, low : `priced_estimate`, « Z4 : le titre n'affiche pas (0) » (page Modèles, hors du diff) a échoué une fois sur deux sur la branche, zéro fois sur une sur `main`. Reporté : à surveiller.
- Complexité : 0 constat.
