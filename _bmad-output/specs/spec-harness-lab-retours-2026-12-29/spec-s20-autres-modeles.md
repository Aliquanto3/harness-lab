---
title: S20 - Autres modèles, tiroir, « Tout télécharger » et clé
status: review
lot: S
story: S20
date: 2026-12-29
---

# S20 - Autres modèles : tiroir, « Tout télécharger » et clé

Story : entrée `S20` de `stories.yaml`.

## Fait

- Carte compacte (nom, taille, hébergement, état, actions, clé) ; le nom ouvre le tiroir commun (rôle, usages, mémoire, licence, mêmes actions). `?cible=` ouvre le détail de la carte visée.
- `download_all` : un thread, un seul jeton d'arrêt, l'état `download` pendant toute la file ; chaque modèle passe par `_fetch`, le même que `download_model`. Place vérifiée pour le total avant de partir.
- Non compris, listés avec leur raison : Prompt Guard (licence), extra manquant, classifieur de décision local quand une clé OpenRouter est enregistrée (lecture retenue de « rôle remplacé par un choix cloud »).
- Clé : `set_provider_key` (fournisseur `openrouter`) ; le champ est vidé avant l'envoi, repris (masqué) si l'envoi est refusé, et survit aux redessins ; l'onglet LLM se relit.

## Acceptation

| Critère | Vérification |
|---|---|
| Total annoncé, « 2 sur 4 », échec nommé sans bloquer | `tests/test_download_all.py` |
| « Arrêter » : fichier en cours arrêté, suivants non partis, finis gardés | `tests/test_download_all.py` |
| Clé saisie sur la carte Décision, valable dans l'onglet LLM, jamais réaffichée | `tests/test_download_all.py`, E2E `other_models` |

## Reports

- Le modèle témoin (`llm_witness`, S3) ne figure pas dans « Autres modèles » et n'est pas pris par la file.
- E2E : la file réelle n'est pas jouée (le catalogue livré pointe de vraies adresses) ; `download_all` y est simulé.

## Revue

### Passe 1 (2026-12-29, SHA revu 0503c6c3, CI de 2ffb2ee4 rouge, corrigée ici)

Fusion d'`origin/main` seulement, sans conflit. La CI du correctif reste à lire par l'orchestrateur.

- Important, medium, CI : `docs/modeles.md` citait « 2 sur 4 » comme un libellé. Corrigé, sans toucher au test.
- Important, medium, second avis 1 : garde-fou déclaré, extra installé, brique absente de la séance : `KeyError`, tout l'onglet en erreur. Corrigé (`resolve`), test qui échoue sur l'ancien code. Non atteint avec les briques livrées, toutes présentes.
- Rejeté, second avis 2 : progression figée. Page réelle et Hub simulé lent : 0, 17, 52, 87 % dans le bandeau et sur la carte, puis le modèle suivant. `updateProgress` réécrit les textes sans redessiner.
- Nit, low, second avis 3 : un modèle dont les fichiers ne se lisent pas était omis. Corrigé : listé avec sa raison, testé.
- Nit, low, second avis 4 : clé perdue si l'envoi est refusé. Corrigé : elle revient dans le champ masqué (sa valeur seulement, jamais le DOM écrit ni un message) si rien d'autre n'y a été saisi ; enregistrée, elle disparaît. E2E `other_models`.
- Rejeté, second avis 5 : `?cible=` n'est lu qu'une fois, au premier dessin, quand les filtres sont encore vides.
- Important, medium, second avis 6 : modules internes simulés dans `test_download_all.py`. Corrigé : paquets par `sys.modules`, clé par l'environnement, disque par `shutil.disk_usage`.
- Rejeté, second avis 7 : le focus est vérifié sur le nom après Échap (le tiroir le prend à l'ouverture, SPEC), et la valeur du champ est lue (`input_value`). Contrôle du refus ajouté.
- Nit, low, revue : un refus d'« Arrêter » n'était pas écrit dans le bandeau ; le focus sautait de « Non compris » au bouton à chaque modèle. Corrigés.
- Nit, low, revue : la raison dit « clé enregistrée » même si la clé vient de la variable d'environnement. Reporté, texte seulement.
- Pre-existing, low : l'E2E `rag` échoue après `other_models`, qui télécharge déjà le modèle d'embedding (J4) alors que `rag` suppose une installation neuve. Ordre des scénarios, pas un défaut : le lancer à part.
- Pre-existing, low : dans l'E2E `rag`, le contrôle J6 lisait l'index dès que « Reconstruire l'index » disparaissait, donc parfois avant la fin de la construction (vu une fois, poste chargé). Attente du fichier ajoutée, contrôle inchangé.

Vérifié sans défaut : rôle écrit une seule fois dans le tiroir ; liste « Non compris » repliée, ouverte à travers les redessins ; « Arrêter » puis relance (reprend les modèles restants) ; clé absente des réponses, du journal et du HTML. « Rôle remplacé par un choix cloud » : seule la décision a un équivalent cloud, et aucun choix n'est enregistré côté séance ; la présence de la clé est une lecture acceptable, à confirmer en recette. Complexité : 0 constat.
