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
- Rappel au modèle (décision de l'orchestrateur) : quand l'outil est offert et que le dernier appel `write_todos` valide de l'historique envoyé n'a pas écrit la liste courante (compaction, fenêtre glissante, mémoire courte éteinte), le harnais l'ajoute en tête du message du tour, segment « Liste de tâches (rappel) » de la brique Outils dans « Contexte LLM ». Sinon rien ne change dans le prompt.

## Choix
- Option « Liste de tâches » éteinte : pas de rappel (le modèle n'a pas l'outil) ; la liste reste à l'écran.
- Le rappel fait partie du message du tour, comme les extraits du RAG : jamais deux messages `user` à la suite, qu'un gabarit de chat strict refuse. Il donne la liste « au début de ce tour » ; une réécriture pendant le tour vient après lui, et le préfixe du tour ne change pas.
- Il se présente comme des notes du modèle, pas comme des consignes de l'utilisateur ; une tâche y tient sur une ligne.

## Reports
- Conversation basse, déjà le cas sur `main` et inchangée par la liste (mesures de la revue) : 175 px à 1280 × 720 en quatre volets avec le parcours guidé, 0 px à 390 px tant que le volet n'est pas agrandi.

## Revue

### Passe 1 (2027-01-02, SHA revu 47a482cb, CI verte)
- Important, high, second avis 1 : un appel `write_todos` refusé reste dans l'historique ; le relire levait après le passage à l'état `turn`, et la séance y restait. Corrigé : seul le dernier appel valide compte. Test : tours complets, la séance repasse à `idle`.
- Important, medium, second avis 2 : liste réécrite pendant le tour, ancienne en tête sans date. Corrigé : rappel daté du début du tour et placé avant les appels du tour. Test à deux écritures, cache compris.
- Important, medium, second avis 3 : deux messages `user` à la suite, refusés par un gabarit strict (le résumé de compaction, lui, est une paire question et réponse). Corrigé pour tous les chemins, local et cloud, à la source (`_messages`). Tests : gabarit qui refuse deux `user` à la suite, corps envoyé à un fournisseur compatible OpenAI ; Anthropic et Gemini reçoivent les mêmes messages.
- Important, medium, second avis 4 : mesures ajoutées à `s_todos` en fr, en et de à 1280 × 720, 1366 × 768 et 390 px (volet agrandi). La hauteur de la conversation est la même avec et sans la liste. Comparé à `main` : mêmes hauteurs en quatre volets (fr, parcours guidé : 175, 184 et 0 px ; sans lui : 189 et 226 px) ; à 390 px sans parcours guidé, 189 px sur `main` et 174 px ici, mais 174 px aussi liste masquée : le volet fait 13 px de large, la barre de défilement vient de la réponse (texte différent de celui joué sur `main`), pas de la liste.
- Nit, low, second avis 5 : formulation et retours à la ligne. Corrigé, trois langues, testé.
- Nit, low, second avis 6 : tests négatifs doublés de leur contraire ; compaction par résumé et tour à plusieurs écritures testés.
- Nit, low, second avis 7 : tâches comparées par rang dans l'annonce. Corrigé, sans test propre.
- Nit, low, reviewer : les choix d'un débordement (« Continuer avec ») ne comptaient pas le rappel que le retrait de l'appel fait apparaître. Corrigé, sans test propre.
- Complexité : 0 constat (12 tâches au plus ; l'historique est lu depuis la fin, une fois par tour).
- Proposé pour REVIEW.md : « Texte ajouté au prompt par le harnais : dans un message existant, jamais un second `user` à la suite ; les arguments relus dans l'historique peuvent être ceux d'un appel refusé. »

### Passe 2 (2027-01-02, SHA revu b34bfe75, CI en file ; celle de 47a482cb verte)
- Aucun constat Important. Delta relu : correctifs de la passe 1 ; fusion de `main` sans conflit ni retouche.
- Vérifié en exécutant : sans rappel, les contextes et corps envoyés sont identiques octet pour octet à ceux de `main` (sans brique, outils sans liste, liste vide, liste encore dans l'historique, appel refusé, corps Groq). Après une fenêtre glissante, trois tours donnent un seul rappel chacun, absent de l'historique et du message du tour ; « Rejouer » renvoie les mêmes octets.
- Vérifié à la lecture : la validité d'un appel a une seule règle (`_todos_problem`), à l'écriture comme à la relecture ; l'affichage lit la liste écrite.
- Ajouté : corps exact envoyé à Claude et à Gemini avec un rappel (un seul message `user`), segment et tokens compris.
- Nit, medium, reviewer : une fois l'appel sorti de l'historique envoyé, le rappel étant dans le message sans être conservé, le moteur local relit à chaque tour depuis le message précédent (`prefix_not_reused`, cause `history`), tout le contexte sur un modèle hybride ; comme les extraits du RAG. Le texte de cette cause ne cite pas le rappel. Reporté : garder le rappel dans l'échange, comme le texte du hook H3, l'éviterait, mais il serait alors enregistré ; décision de l'orchestrateur.
- Complexité : 0 constat.
