---
title: S30 - RAG, Évaluer : juger soi-même, puis comparer
status: review
lot: S
story: S30
date: 2026-12-29
---

# S30 - RAG, Évaluer : juger soi-même, puis comparer

Story : entrée `S30` de `stories.yaml`.

## Fait

- Ordre de l'onglet : encadré « À faire / À retenir » (`task-box.js`), bandeau « Démonstration », exercice, barres et encart de provenance, puis deux replis (« Tout le détail », « Quatre pièges des juges »).
- `content/rag_evaluation.yaml` : bloc `exercise` (critère, architecture, questions), refusé si une question n'a pas de référence enregistrée.
- `rag/evaluation.py` : `exercise` (verdicts et accord de chaque juge) et `compare` (les trois mesures par architecture du jeu enregistré, mesure absente comprise).
- Avant la réponse, ni référence ni juges dans la page : encart vide ; dans le tableau, tous les verdicts de la question sont remplacés par une phrase (ligne dense, et ligne hybride quand la réponse est la même) ; le piège qui porte sur la question renvoie à l'exercice ; les moyennes des juges sur l'architecture dense attendent les trois réponses. La réponse JSON de la route contient les verdicts : le critère porte sur la page visible, l'exercice n'est pas un contrôle.
- Liens directs : `#evaluate/detail`, `panel`, `table`, `aggregates`, `sheet`, `traps` ouvrent leur repli.

## Choix

- Les barres portent sur le seul jeu livré : une exécution de la session ne s'y mêle pas à des données écrites à la main. Elle reste dans le tableau, les agrégats et le bandeau.
- L'encadré dit « une référence, qu'une personne doit relire » ; la maquette disait « relue par une personne », ce qui est faux aujourd'hui.
- « Question posée » et les trois termes (rappel@k, MRR, GBNF) passent dans le détail ; le titre « En un coup d'œil » disparaît.

## Acceptation

| Critère | Vérification |
|---|---|
| Badge, « Non » : Vous, Référence, juge local, juge cloud, le local s'est trompé | `tests/test_rag_evaluation.py`, E2E `rag_lab_evaluate` |
| 1366 × 768 sans rien déplier : deux écrans et demi au plus | E2E `rag_lab_evaluate` |
| Détails dépliés : tableau, panel, pièges, fiche, jugement en direct | E2E `rag_lab_evaluate` ; jugement en direct : tests de session, non joué avec un vrai juge |

## Reports

- Les réponses de l'exercice sont perdues au rechargement de la page.

## Revue

### Passe 1 (2026-12-29, SHA revu 2e619ec2, CI verte)

Branche à jour avec `origin/main` au SHA revu. Complexité : 0 constat.

- Important, high, second avis, corrigé : le piège « Deux juges, deux verdicts » dévoilait la question du badge. Il renvoie à la question tant qu'elle attend, et se recache avec « Recommencer ». Les trois autres pièges portent sur d'autres questions ou sur un classement global ; fiche, encadré, bandeau et liens directs ne donnent aucun verdict.
- Important, medium, second avis, corrigé : les cellules « Fidélité », « Pertinence » et « Précision du contexte » des trois questions étaient lisibles avant la réponse. Tous les verdicts de la ligne sont cachés. Les verdicts dans le JSON sont acceptés (voir « Fait »).
- Important, medium, revue, corrigé : la ligne hybride de `q_fact_pwd` porte la même réponse que l'exercice et montrait ses verdicts.
- Nit, low, second avis, corrigé en partie : la moyenne du juge local sur l'exactitude dense vaut 1, donc « oui » partout. Les moyennes et taux d'accord des juges sur l'architecture dense attendent les trois réponses. Les barres et les moyennes de la référence restent : elles ne donnent une réponse qu'en soustrayant les autres lignes du tableau.
- Accepté par l'orchestrateur (Z6) : les moyennes du piège « Le juge change le classement » et la barre d'exactitude comprennent les questions de l'exercice. Aucun verdict n'est affiché, et il faudrait en soustraire une trentaine de lignes pour en retrouver un.
- Nit, low, second avis, corrigé : une question enregistrée deux fois pour la même architecture est refusée au chargement.
- Nit, low, second avis, corrigé : pièges, tableau et moyennes vérifiés avant la réponse, après, et après « Recommencer » (E2E `rag_lab_evaluate`).
- Nit, low, second avis, corrigé : `todo.evaluate_text` retiré des trois langues et de `TodoTexts`.
- Nit, low, second avis, corrigé : `fillTaskBox` n'attend les textes qu'une fois par encadré et garde les derniers corps.
- Pre-existing, low, revue, noté : le badge des pièges dit « Cas enregistré » et l'aide « rejoués depuis leur enregistrement » alors que le jeu est écrit à la main ; le bandeau et l'encart le disent, ces deux textes non.
- Pre-existing, low, revue, noté : l'étiquette « Tableau » du tableau (lecteur d'écran) reste en français dans les trois langues.
- Encadré « À faire / À retenir » en français sur la page allemande : rejeté. Il est traduit en allemand et en anglais ; le changement de langue rend 409 quand la session est occupée, et la page reste alors en français, ce qui explique sans doute l'observation.

Vérifié dans Edge : phrases finales pour sept combinaisons de référence et de juges (verdict absent et illisible compris) et les trois réponses ; 390 px (français, anglais, allemand), sombre et projection sans débordement. E2E `rag rag_rerank rag_lab_evaluate rag_lab_sheets rag_lab_views` : 173 vérifications, 0 échec.
