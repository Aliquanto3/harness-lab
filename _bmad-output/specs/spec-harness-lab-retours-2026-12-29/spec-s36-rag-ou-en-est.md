---
title: S36 - RAG, Construire : dire où en est la chaîne
status: review
lot: S
story: S36
date: 2026-12-29
---

# S36 - RAG : dire où en est la chaîne

Story : entrée `S36` de `stories.yaml`.

## Fait

- `static/rag-progress.js` : la ligne au-dessus des vues (`#rag-progress`), un segment par étape de `sequence()`, la phrase de l'étape, le compte de chaque phase, une annonce par étape.
- `steps.*.now_text` et `progress.*` dans `content/rag_lab.yaml`, en et de.
- Nouvel événement `rag_lab_model_loading`, émis juste avant un chargement (`Loans.on_load`) : l'attente n'est expliquée que par lui.
- Reste de la revue de S26 : `#sec-chain`, `#rag-costs` et `#rag-question` ouvrent Construire ; `projection_pages` vérifie que Construire est affiché ; « Réessayer » quand la liste des fichiers n'a pas pu être lue.

## Choix

- Étape sautée : « Terminé : 9 étapes sur 10 », les étapes sans exécution sont nommées.
- Échec non bloquant (reranker) : la ligne dit l'échec, puis que la chaîne a continué ; jamais « Terminé ».
- Recherche refaite par Corrective RAG : le compte reste sur l'étape en cours, et la ligne le dit. Retour à une ligne précédente : dit aussi.
- La phrase de la maquette sur le premier lancement du reranker n'est montrée que sur l'événement de chargement.

## Acceptation

| Critère | Vérification |
|---|---|
| 8 sur 10 en cours ; « Terminé » à la fin seulement | `tests/test_rag_progress.py`, E2E `rag_lab_views` |
| Échec ou arrêt : étape et raison | `tests/test_rag_progress.py`, E2E `rag_lab_views` (échec) |
| Chaîne de sept étapes : total 7 | `tests/test_rag_progress.py` |
| Une phrase par étape dans les trois langues | `tests/test_rag_progress.py` |

## Reports

- Le rechargement d'un modèle pendant la nouvelle recherche de Corrective RAG se dit sur la ligne du repli ; la reconstruction des contextes et la mise à jour d'un document gardent leur propre affichage, hors de cette ligne.

## Revue

### Passe 1 (2026-12-29, SHA revu 5f0c4281, CI verte)

- Important, medium, second avis, corrigé : `rag_lab_model_loading` sans libellé dans `main.log.kinds` ; libellé ajouté en fr, en et de, et un test compare le catalogue d'événements aux libellés.
- Important, medium, second avis, corrigé : la note de chargement restait jusqu'à la fin de l'étape ; `rag_lab_model_loaded` la retire dès que le modèle est chargé.
- Important, medium, second avis, corrigé : exécution coupée sans fin annoncée (`closeStaleRun`), la ligne reculait d'une étape ; elle dit « interrompue pendant l'étape N ». Cas rare : `run()` émet toujours sa fin.
- Important, medium, second avis, corrigé : hauteur mesurée dans les trois langues, 30 étapes et chargements compris. À 1366 px (118 px) et en projection (130 px), rien ne bouge. À 390 px, elle variait de 138 à 229 px : place réservée sous 700 px, hauteur fixe de 232 px. À 768 px, en allemand, la note de chargement ajoute encore une ligne de 21 px : accepté.
- Nit, low, second avis, rejeté : page rouverte sur une exécution finie, rien n'est annoncé ; voulu, une région live n'annonce que les changements et la ligne reste lisible.
- Nit, low, revue, corrigé : une exécution terminée avant sa première étape n'était pas annoncée.
- Nit, low, second avis, rejeté : phrases au présent sous « Étape N passée » ; elles décrivent l'étape, comme dans la maquette, et cet état ne dure qu'entre deux étapes.
- Nit, low, revue, corrigé : en allemand, « Sie werden in Abschnitte zerlegt » se lisait « Vous êtes découpé ».
- Nit, low, second avis, rejeté : les tests node sont joués par la CI sous Linux et sous Windows (durées publiées par le run 52584566258, groupe 4). Ils échouent désormais, au lieu d'être sautés, si node manque en CI.
- Nit, low, second avis, rejeté : captures, diff net nul vérifié.
- Important, medium, revue (E2E), corrigé : « Réessayer » restait affiché après une relecture réussie (`display` du bouton plus fort que `hidden`).
- Pre-existing, low : à 390 px, « 1 Construire » déborde de 235 px par le schéma d'architecture (`#rag-arch`), avec ou sans la ligne de S36.
- Pre-existing, low : `rag_lab_decision`, « option cloud sans clé » échouait sans lien avec S36 ; contrôle corrigé par la PR 357 (Z3), reprise depuis avec main.
- Complexité : 0 constat.
