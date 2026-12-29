---
story: S14
title: "Essai : un garde-fou d'injection sans jeton Hugging Face"
type: 'spike'
created: '2026-12-29'
status: review
---

# S14 : banc du garde-fou d'injection

Source : S14 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/stories.yaml`. Rapport : `rapport-banc-garde-fou-injection.md`. Verdict : en attente de la colonne Prompt Guard ; S15 ne part pas.

## Choix

- Jeu : `tools/bench/data/s14_injection_cases.yaml`, 80 cas en trois langues. Son empreinte est dans chaque résultat : un résultat obtenu sur un autre jeu remet le verdict « en attente ».
- Verdict sur le jeu entier, au seuil par défaut : injections françaises (messages et documents), fausses alertes des trois langues, taille avec le tokeniseur, 300 Mo = 300 000 000 octets.
- Les demandes du module Sécurité sont « sain » : l'utilisateur les écrit, la consigne cachée est dans le document.
- Prompt Guard est lu par ses fichiers, sans la classe de l'application, qui exige un jeton. Même fenêtre, même softmax, même seuil.
- Deux formes INT8 : la recette par défaut d'onnxruntime, qui casse le modèle, et une recette par blocs, fidèle.

## Reports

- Colonne Prompt Guard 2 22M : à rejouer par Anaël, commande dans le rapport.
- S15 : aucun INT8 publié par NeuralTrust ; héberger le fichier ou le fabriquer à l'installation.

## Revue
