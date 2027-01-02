# Décisions d'Anaël du 2027-01-02 (reprise du run J à Q)

Réponse d'Anaël : « Tout ok » aux huit recommandations.

**J9 (et amendement J8, PR #278)**
1. Clé, réseau ou plafond en défaut : la recherche s'arrête avec sa raison, jamais de retour au modèle local. Elle revient sans réindexer.
2. Seuls les documents d'audience `all` partent ; les documents RH ne sont ni envoyés ni indexés, et l'écran le dit.
3. La confirmation « le corpus part hors du poste » vaut pour la séance ; un index déjà construit sert après redémarrage, toute reconstruction la redemande.
4. Q8 (atelier RAG) reste dans le run, après la recette de J9 et J10 par Anaël.
Les points techniques 3, 4, 6 et 7 de l'amendement sont acceptés avec lui.

**Q1**
5. On garde le texte extrait seulement, jamais le fichier d'origine, non chiffré, dans le dossier de données, jusqu'à « Effacer mes documents ». « Réinitialiser » n'y touche pas.
6. Bornes provisoires : 20 fichiers, 5 Mo par fichier, 300 000 caractères en tout, 30 s de lecture par fichier.

**K6**
7. Consigne acceptée mot pour mot :
   - Ce que vous allez voir : « Un modèle ne se souvient de rien : à chaque envoi, le harnais lui renvoie toute la conversation. Vous payez donc à nouveau les anciens messages, à chaque tour. »
   - À faire : « Envoyez les quatre prompts dans l'ordre. Ouvrez « Dépense », puis « Détail par appel », et comparez les tokens d'entrée du premier et du dernier appel. Cliquez « Vider la conversation », puis renvoyez le premier prompt : l'entrée est revenue à son point de départ. »
   - À retenir : « Plus une conversation est longue, plus chaque message coûte cher, même court. La vider fait baisser le prix du prochain appel, pas le total déjà dépensé. Le plafond de la séance bloque les appels payants une fois atteint. »
   - Prompts : « Explique en cinq lignes ce qu'est un token. » ; « Donne un exemple avec la phrase : Le chat dort. » ; « Pourquoi l'entrée et la sortie n'ont-elles pas le même prix ? » ; « Résume tout en une phrase. »
   - Le premier prompt est renvoyé après « Vider la conversation ».
8. Le module « Cache » reste à 30 minutes.

**K6, corrections acceptées par Anaël le 2027-01-02 (« Oui, corrige »), elles remplacent les phrases du point 7**
- Ce que vous allez voir, seconde phrase : « Vous payez donc à nouveau les anciens messages, parfois moins cher grâce au cache. »
- À faire, deuxième phrase : « Dans Orchestration, dépliez le premier tour et comparez la ligne « Lu » du premier et du dernier appel. Ouvrez « Dépense » pour le total. »
- À retenir, deux dernières phrases : « La vider fait baisser le prix du prochain appel, pas le total dépensé. Le plafond de dépense bloque les appels payants une fois atteint. »
