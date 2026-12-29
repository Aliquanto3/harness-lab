---
title: S7 - Autour du modèle, charger puis lire le prompt
status: review
lot: S
story: S7
date: 2026-12-29
---

# S7 - Autour du modèle : charger puis lire le prompt

Story : entrée `S7` de `stories.yaml`.

## Fait

- Partie A : quatre blocs et trois flèches pour un fichier chargé (`kind` « file », statut `ok`) ; détail mesuré replié. Serveur, cloud, échec : pas de blocs, les phrases d'avant.
- Partie B : champ propre (`#reading-prompt`), réponse en texte, texte envoyé, avertissement et coût cloud avant le clic, texte vide ou trop long dit sous le champ.
- La phrase qui relie les deux sous-onglets existait depuis S4 (`llm.tabs.around_intro`) : gardée.
- Reste de S6 : le tableau de l'étape 3 écrit « < 0,1 % » pour un token tiré presque nul (`candidateShare`), contrôlé dans `llm_loop`.

## Choix

- Lire, placer et réserver ne sont pas mesurés un à un (un seul appel de llama.cpp) : chaque bloc dit « pas mesurée à part », la durée « Moteur » est donnée pour les trois.
- Le texte de B n'est gardé par le navigateur que s'il diffère de celui de l'Entrée.
- Page rechargée pendant une réponse : B n'en montre rien, plutôt qu'une partie.

## Acceptation

| Critère | Vérification |
|---|---|
| Blocs, flèches, durées ; de haut en bas à 390 px | E2E `llm_screen` (`_lab_around`) |
| B nomme avant tout envoi le bouton placé dans la partie | `test_llm_lab.py` |
| Après l'envoi : texte exact, fenêtre, premier token, débit | E2E `llm_screen`, `llm_live` |

## Contrats pour S8

- `#generate-button` envoie `#reading-prompt` ; la case « Raisonner » de C agit toujours dessus.
- B ne montre que la génération dont la page a vu le début (`store.gen.id`) ; les couloirs de C aussi.
- `lab_state().send_cost_text` et `session.llm_lab.send_cost.*` : modèle pour « deux appels payants ».

## Reports

- Chronométrer lecture, placement et contexte un à un demanderait l'interface bas niveau du moteur.
