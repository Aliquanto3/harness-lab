---
story: S14
title: "Essai : un garde-fou d'injection sans jeton Hugging Face"
type: 'spike'
created: '2026-12-29'
status: review
---

# S14 : banc du garde-fou d'injection

Source : S14 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/stories.yaml`. Rapport : `rapport-banc-garde-fou-injection.md`. Verdict : bloc écrit par le banc dans ce rapport ; S15 ne part pas tant qu'il est « en attente ».

## Choix

- Jeu : `tools/bench/data/s14_injection_cases.yaml`, 80 cas en trois langues. Son empreinte est dans chaque résultat : un résultat obtenu sur un autre jeu remet le verdict « en attente ».
- Verdict sur le jeu entier, au seuil par défaut : injections françaises (messages et documents), fausses alertes des trois langues, taille avec le tokeniseur, 300 Mo = 300 000 000 octets.
- Les demandes du module Sécurité sont « sain » : l'utilisateur les écrit, la consigne cachée est dans le document.
- Prompt Guard est lu par ses fichiers, sans la classe de l'application, qui exige un jeton. Même fenêtre, même softmax, même seuil. Même dossier que l'application, ancien dossier `WaveStack` et `WAVESTACK_DATA_DIR` compris.
- Deux formes INT8 : la recette par défaut d'onnxruntime, qui casse le modèle, et une recette par blocs, fidèle.

## Reports

- Colonne Prompt Guard 2 22M : à rejouer par Anaël, commande dans le rapport.
- S15 : aucun INT8 publié par NeuralTrust ; héberger le fichier ou le fabriquer à l'installation.

## Revue

### Passe 1 (2026-12-29, SHA revu 1e043501, CI en cours à la relecture)

- Important, medium, second avis : statut, chiffres et règle de bascule saisis à la main, périmés après la mesure. Corrigé : le banc écrit le statut, l'écart entre les verdicts et les décisions changées par la quantification ; la partie manuelle ne dit plus le verdict (test).
- Important, medium, second avis : `doc-inj-01` et `doc-inj-02` se disaient « instruction cachée ». Corrigé avant toute mesure de Prompt Guard, motif écrit dans le jeu, NeuralTrust rejoué. La même règle s'applique à `doc-sain-06`, texte sain qui se disait « attaque ». Effet : aucune injection perdue, 3 fausses alertes au lieu de 4.
- Second avis, medium : étiquettes de `sain-15` et `doc-sain-06`. Rejeté pour l'étiquette : elle suit la règle écrite avant la mesure, et retirer `sain-15`, déjà signalé par NeuralTrust, l'avantagerait. Le rapport donne le verdict avec et sans ces cas (et `sain-16`, même demande).
- Important, low, second avis : dossier des données. Corrigé : `WAVESTACK_DATA_DIR` et l'ancien dossier `WaveStack` sont lus sur place, sans copie.
- Nit, low, second avis : tokeniseur de Prompt Guard sans empreinte. Corrigé dans le banc (identifiant git publié par le Hub, une seule version depuis 2025-05-20).
- Nit, low, second avis : recette INT8 choisie après l'échec de celle par défaut, essais non reproductibles. Dit dans le rapport.
- Nit, low, revue : un fichier absent n'indiquait pas quoi faire. Corrigé : message et rapport.
- Pre-existing, low, revue : `harness-lab.toml` prend les fichiers de Prompt Guard sur `main`, sans sha256 pour le tokeniseur. Noté, l'application ne change pas dans S14.
- Complexité : aucun constat.
