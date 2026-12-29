---
title: S28 - Les attaques du RAG passent dans Sécurité
status: review
lot: S
story: S28
date: 2026-12-29
---

# S28 - Sécurité : onglet « 2 Piéger le RAG »

Story : entrée `S28` de `stories.yaml`.

## Fait

- `security-rag.js` : quatre attaques, une à la fois, « Sans protection » puis « Avec protection », les deux résultats côte à côte. « À retenir » est celui de l'attaque choisie. `/security?attack=<id>#rag` en ouvre une.
- Les cartes de l'ancien onglet Attaquer (`rag-attack.js`, `rag-attack-erasure.js`, `rag-attack-access.js`) sont dans le détail replié : une seule réponse du serveur remplit le résultat et le détail.
- `dom.js` : `$` et `el` sans effet. Aucun chemin d'imports de `security.html` ne mène à `rag.js`.
- Garde-fou non chargé : `block_text` enregistré, marqué « Exemple : garde-fou non installé ici » (ou « non chargé »), phrases au conditionnel, poste dit non protégé, lien d'installation.
- Requêtes : aucune à l'ouverture de `/security` ; à celle de l'onglet, le `GET` des textes de l'attaque affichée. Aucun modèle chargé.
- Le document piégé part avec chaque requête (serveur sans état) : le corpus actif ne change pas. Changer d'attaque ou une panne le rend inactif ; une réponse en retard est ignorée.
- `/rag#attack` mène à `/security#rag`, au chargement comme par lien interne. Atelier RAG : Évaluer devient « 3 », une ligne pointe vers Sécurité.
- Règles CSS déplacées de `rag.css` à `security.css`.

## Inventaire de l'ancien onglet

- Gardé, dans le détail : bandeau, questions, badges d'origine, document piégé, passages, rangs, verdicts, Bloquer ou Signaler, graphe empoisonné, note du journal, aides, limites ; carte Effacement entière ; carte Droits entière.
- Remplacé : interrupteur du garde-fou par « Avec protection », onglets de scénario par le choix de l'attaque, « Relancer » par les boutons de lancement, ligne « À faire ici » par l'encadré.

## Écarts à la maquette

- « Un accès mal contrôlé » : la question porte sur les processus RH, pas sur les salaires (c'est celle du jeu de données).
- Un résultat obtenu avec un garde-fou réel a sa propre phrase s'il ne repère rien, signale ou échoue.
- « Voir les passages lus et les limites » déplie toute la carte, pas seulement les passages.

## Acceptation

| Critère | Vérification |
|---|---|
| Consigne cachée, sans puis avec : côte à côte, « À retenir » de l'attaque | E2E `rag_lab_attack` |
| Garde-fou non installé : exemple enregistré, poste dit non protégé | E2E `rag_lab_attack`, `test_security_page.py` |
| Faux fait : le garde-fou ne voit rien, réponse fausse | E2E `rag_lab_attack` |
| `/security` ouvert : rien ne part vers l'atelier RAG | E2E `rag_lab_attack`, `test_rag_lab_views.py` |
| `/rag#attack` mène à « Piéger le RAG » | E2E `rag_lab_attack` |

Le verdict d'un Prompt Guard réellement chargé n'est pas joué par l'E2E (il n'est pas installé sur la pile de test).
