---
title: K6 - Scénario « La facture »
status: review
lot: K
story: K6
date: 2027-01-02
---

# K6 - Scénario « La facture »

Story : entrée `K6` de `stories.yaml` ; textes français validés par Anaël le 2027-01-02 (décisions 7 et 8).

## Fait

- Scénario `invoice`, module « Cache » avant `cache_claude`, `model_need: cloud_priced`, mémoire courte et prompt système seuls ; surcouches en et de ; parcours guidé de huit étapes, toutes facultatives.

## À savoir

- Phrases corrigées par Anaël le 2027-01-02 (« Oui, corrige ») : la consigne envoie à Orchestration, premier tour déplié, ligne « Lu », puis à « Dépense » pour le total. Elle remplace le critère « Détail par appel » de la fiche (ce lien ne fait que recharger l'écran Harnais) ; l'exception de lexique n'a plus lieu d'être.
- L'E2E `facture` lit la ligne « Lu » après dépliage par clics, coût estimé (« ≈ ») et usage renvoyé par le fournisseur. Déplier le tour ne suffit pas : la ligne « Lu » demande un clic de plus sur « Appelle le modèle », dont la ligne repliée dit déjà « N lus ».
