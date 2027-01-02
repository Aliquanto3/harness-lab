---
title: 'Q2 : Mes documents dans l''Atelier RAG'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

Fiche : Q2 de `_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/stories.yaml` (le « realignment » l'emporte). Socle : Q1. Décisions d'Anaël du 2027-01-02, points 5 et 6.

## Choix

| Sujet | Choix |
|---|---|
| Corpus | `Pipeline.corpus` (`shipped` par défaut, `user`) ; gardé avec la chaîne, rendu à Exemplia quand il ne reste aucun document |
| Rien vers le cloud | la garde de la copie de travail, `corpus_changed`, vraie pour tout `corpus: user` ; elle a ses propres raisons. Pas de seconde garde |
| Sorties gardées | génération et toutes les étapes qui appellent un modèle (`LabDeps.corpus_stays_here`), compresseur, décision cloud, reconstructions, juge, serveur MCP ; en plus l'export OTLP, qui part sans les textes même si leur capture est réglée |
| Juge | refusé pour toute exécution sur « Mes documents », local compris : il faut une question préparée |
| Mise à jour, reconstruction | refusées : la copie de travail et les structures rangées sont celles d'Exemplia (Q9) |
| Intro du prompt | propre à « Mes documents » (celle d'Exemplia serait fausse) |
| Mention « document de l'apprenant, non fiable » | `untrusted` sur chaque extrait, retenu ou écarté, et chaque découpe (`rag_lab_stage_ended`) |
| Vecteurs et index | `user_docs_dir(owner)/rag_lab`, effacés avec les documents, y compris pour un seul document retiré |
| Effacer pendant une exécution | l'exécution est arrêtée, ses fichiers fermés, puis on efface (attente bornée à 30 s). Ce qui serait écrit après est balayé à la fin de l'exécution |
| Rechargement de la page | une exécution sur des documents effacés depuis n'est pas réaffichée |
| Épingler | une exécution sur « Mes documents » reste en mémoire de la page : son texte n'entre jamais dans le stockage du navigateur |
| Graphe, RAPTOR, wiki | exécutables, avec un avertissement : leurs entités, résumés et concepts livrés viennent d'Exemplia |
| Import | fichiers lus l'un après l'autre, bouton grisé avec sa raison pendant ce temps ; un fichier trop gros n'est envoyé que jusqu'à la borne plus un octet, et la raison vient du serveur |

## Reports

- Q8 (embedding et reranking cloud dans l'atelier, aujourd'hui grisés par J9) : ils devront passer par la même garde. J9 fusionnée et vérifiée : avec un embedding cloud sur la brique, l'atelier vectorise « Mes documents » sur le poste (`test_cloud_embedding.py`).
- L'export OTLP avec capture des textes envoie encore ceux de la copie de travail (antérieur à Q2).
- Reconstruire graphe, RAPTOR et wiki avec un modèle local sur « Mes documents » : Q9.
- Passages suspects : Q5. Questions de l'apprenant : Q4. PDF : Q18.

## Revue

### Passe 1 (2027-01-02, SHA revu 5c789978, CI en cours au moment de la revue)

La CI de ce SHA n'était pas finie : elle est à juger par l'orchestrateur sur le SHA poussé.

- Important, medium, second avis, corrigé : la confirmation promettait un effacement complet alors que le Journal en mémoire garde noms, extraits, prompts et réponses. Elle le dit maintenant, avec la façon de finir (redémarrer), en fr, en et de. Le Journal n'est pas caviardé : la fiche ne le demande pas, il n'est jamais réécrit (AD-2), il porte aussi les coûts des appels, et chaque onglet ouvert en a déjà reçu une copie.
- Important, medium, revue, corrigé : le balayage ne couvrait pas chaque option de chaque étape avec toutes les sorties ouvertes. Nouveau test, avec Exemplia en témoin ; il échoue quand on retire la garde de la génération, du compresseur ou de la décision cloud. Même balayage pour l'export OTLP de chaque architecture.
- Nit, low, second avis, corrigé : sans son exécution, une chaîne sur « Mes documents » est refusée. Elle n'aurait pas lu Exemplia (la liste des documents serait restée vide), mais se serait servie du dossier partagé de l'atelier.
- Nit, low, second avis, corrigé : si le fil de travail refuse l'exécution, aucun effacement ne l'attend.
- Nit, low, revue, corrigé : effacer « Mes documents » jetait aussi le cache CAG d'Exemplia. Seul celui qui contient les documents part.
- Nit, low, revue, corrigé : les messages d'import montraient le nom brut du fichier, marques de sens de lecture comprises. Ils montrent le nom nettoyé, et un nom très long se coupe.
- Vérifié sans défaut : changement de modèle refusé pendant une exécution, et garde relue à chaque appel ; conversation principale ; serveur MCP ; épinglage ; fichiers sqlite-vec effacés sous Windows ; attente d'effacement hors boucle web et hors verrou de séance.
- Complexité : 0 constat.

Non vérifié ici : effacement des index FAISS et LanceDB, modules absents du poste (test écrit, sauté sans eux).
