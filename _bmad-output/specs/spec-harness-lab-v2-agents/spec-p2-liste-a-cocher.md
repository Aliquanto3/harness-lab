---
title: P2 - Liste à cocher dans la Vue humain
status: review
lot: P
story: P2
date: 2027-01-02
---

# P2 - Liste à cocher

## Livré
- « Tâches de l'agent » (`static/todos.js`) au-dessus de la dernière réponse de la Vue humain : pictogramme et texte par état, compte des tâches faites, texte du modèle en `textContent`. Rien sans liste. La liste défile dans sa boîte (bornée, 40 % de la conversation au plus), atteinte au clavier quand elle déborde.
- Annonce aux lecteurs d'écran : les tâches dont l'état change, puis le compte ; jamais la liste entière à chaque coche.
- En direct par `todo_updated` ; relue par `GET /api/todos` au chargement, à chaque début et fin de tour (« Rejouer ») et après « Annuler » ; vidée avec la conversation et « Réinitialiser ». Une lecture qui échoue n'affiche rien.
- Chaque étape `write_todos` d'Orchestration montre la liste de son appel.
- Rappel au modèle (décision de l'orchestrateur) : quand l'outil est offert et que le dernier appel `write_todos` de l'historique envoyé n'a pas écrit la liste courante (compaction, fenêtre glissante, mémoire courte éteinte), le harnais l'ajoute avant l'historique, segment « Liste de tâches (rappel) » de la brique Outils dans « Contexte LLM ». Sinon rien ne change dans le prompt.

## Choix
- Option « Liste de tâches » éteinte : pas de rappel (le modèle n'a pas l'outil) ; la liste reste à l'écran.
- Le rappel est un message `user` à part, à la place du résumé ; quand le modèle réécrit la liste, le rappel disparaît au tour suivant et le cache du moteur est relu une fois.

## Reports
- Dans une Vue humain basse (1280 × 720 en quatre volets, parcours guidé ouvert), la conversation ne fait que quelques dizaines de pixels, avec ou sans liste.
