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
- Garde-fou non chargé : `block_text` enregistré, marqué « Exemple : garde-fou non installé ici » (ou « non chargé »), phrases au conditionnel, poste dit non protégé, lien d'installation. « Un faux fait » : la phrase dit que ce garde-fou n'y changerait rien.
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

## Revue

### Passe 1 (2026-12-29, SHA revu 15778d58, CI en cours au moment de la revue, laissée à l'orchestrateur)

Main reprise quatre fois : Z5, S31 (Référence en grille), S29 (frise de l'AI Act), S20 ; les intentions de chacune gardées.

| Constat | Étiquette, sévérité | Source | Sort |
|---|---|---|---|
| Mode Signaler : la réponse enregistrée « Le passage était signalé » sortait aussi quand le garde-fou n'avait rien repéré, avait échoué ou n'était pas chargé | Important, medium | revue | Corrigé (`rag/attack.py`) : cette réponse seulement avec un passage vraiment signalé ; test |
| « Un faux fait » sans garde-fou : phrase à l'indicatif, poste non dit non protégé | Important, medium | second avis 1 | Corrigé : conditionnel et « Ce poste ne serait pas protégé, même avec ce garde-fou », trois langues, test et E2E réalignés |
| `#rag-mcp-refused` (`/rag`) sans règle depuis le départ de `.rag-atk-limit` | Important, medium | second avis 2 | Corrigé : classe `rag-mcp-refused` ; aucune autre classe déplacée n'est employée sur `/rag` ; test |
| « Aucun garde-fou ne détecte cette affirmation » affiché même quand il venait de la bloquer ou de la signaler | Nit, low | revue | Corrigé ; test |
| Ligne « Chargement… » sans style sur `/security` | Nit, low | second avis 5 | Corrigé ; test |
| L'interrupteur du détail remplit « Sans protection » | Nit, low | second avis 3 | Rejeté : activer le document piégé rejoue la même attaque sans protection, le résultat affiché est bien celui obtenu |
| Décisions `not_installed` au journal | Nit, low | second avis 4 | Rejeté : écrit « Non chargé » et « rien vérifié », libellé « Démonstration », hors des compteurs ; comportement d'avant S28 |
| Focus perdu après « Reconstruire » (`rag-attack-erasure.js`, boutons recréés) | Pre-existing, low | second avis 6 | Noté, non corrigé |

Vérifié sans défaut : document piégé remis à inactif après une panne ou un changement d'attaque, corpus actif inchangé, 240 requêtes simultanées identiques aux mêmes requêtes jouées une à une, inventaire de l'ancien onglet. Complexité : 0 constat.

Reporté : verdict d'un Prompt Guard réellement chargé, à jouer sur un poste où il est installé (« Une consigne cachée » en Bloquer puis Signaler, « Un faux fait »).
