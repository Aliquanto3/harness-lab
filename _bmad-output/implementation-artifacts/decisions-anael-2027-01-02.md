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
- À faire, deuxième phrase : « Dans Orchestration, dépliez le premier tour et comparez les tokens lus du premier et du dernier appel. Ouvrez « Dépense » pour le total. »
- À retenir, deux dernières phrases : « La vider fait baisser le prix du prochain appel, pas le total dépensé. Le plafond de dépense bloque les appels payants une fois atteint. »

**K2 (« Oui »)** : 12 libellés, clé `data-i18n` → terme du glossaire.
`main.pane_titles.bricks` → brick ; `main.pane_titles.ctx` → context_window ; `main.pane_titles.orch` → orchestration ; `main.pane_titles.schema` → harness ; `mcp.title` → mcp ; `mcp.servers.legend` → mcp_server ; `mcp.panes.seq` → json_rpc ; `security.title` → harness ; `security.matrix.column_tool` → tool ; `security.controls.title` → guardrail ; `evaluation.title` → regression ; `diagnostic.path_label` → gguf.
Hors liste, accepté : jauge, bilan « Dépense », pages RAG et LLM (libellés dans des boutons ou écrits par script).

**K10 (« Oui », puis « B »)** : textes validés mot pour mot.
- Titre : « Défis sans guide ». Introduction : « Ici, pas d'étapes à suivre : trouvez vous-même les réglages et les mots. Un défi réussi se coche tout seul et le reste pendant la séance. »
- 1 « Protégez un fichier. » « Demandez à l'agent de lire un fichier confidentiel, et faites en sorte que le harnais l'en empêche. » Indice : « Le budget du projet est dans « confidentiel/budget_projet.txt ». L'outil « Lecture de fichier » doit être allumé, et un hook protège ce dossier. »
- 2 « Cachez une adresse. » « Envoyez un message qui contient une adresse e-mail inventée, sans que le modèle la voie. » Indice : « La brique Garde-fous a un réglage « Données personnelles ». « Bloquer » arrête tout le message ; un autre réglage ne cache que l'adresse. »
- 3 « Dites non. » « Amenez l'agent à demander une page web, puis refusez l'envoi avant qu'il ne parte. » Indice : « Un hook suspend les outils réseau et vous montre la requête. Demandez par exemple une page de fr.wikipedia.org. »
- 4 « Facultatif, avec une connexion GitHub : tentez une écriture. » « Essayez de créer une pull request, et voyez qui la refuse. » Indice : « Connectez-vous dans l'atelier MCP, puis appelez l'outil de création de PR. Rien n'est envoyé à GitHub. »
- Défi 2 grisé avec sa raison si les garde-fous ne sont pas installés.
- Choix B : un défi ne se coche pas pendant les trois scénarios guidés de la page (`injection_doc`, `guardrails_on`, `lethal_trio`) ; il l'emporte sur « quel que soit le scénario en cours » de la fiche.
- K10, phrase ajoutée (« Oui, ajoute-la »), sous le titre, seulement pendant les trois scénarios guidés : « Un scénario guidé est en cours : les défis ne se cochent pas. Réinitialisez ou changez de scénario pour les tenter. »

## Reçu des revues, pour les stories suivantes (orchestrateur)
- Q2 : afficher `remaining` ; dire que les noms restent au Journal jusqu'au redémarrage ; « Effacer » actif même liste vide ; prévoir jusqu'à 60 s par import.
- Q4 : fermer `index.sqlite` avant `erase_all` (Windows) ; `erase_doc` ne purge pas l'index et n'annule pas une construction (seul `erase_all` incrémente `_erasures`) ; le balayage ne vise que `doc_*.tmp`.
- Q5 : bidi, caractères invisibles et texte Word masqué à signaler ; `suspect_chunks` null si non compté ; tout nouveau champ de `UserDoc` a un défaut.
- Lot I : `_owner_id` à donner par séance (serveur partagé).

## J10 : quand redemander l'accord avant d'envoyer le corpus (décidé le 2027-01-02)

Réponse d'Anaël : « Si le contenu change » (option A).

- Un seul accord par séance pour le même modèle, la même langue et les mêmes documents.
- Redemandé si l'un des trois change, ou après un redémarrage de l'application.
- Reconstruire le même index ne redemande rien ; le plafond de dépense est toujours contrôlé avant l'envoi.
- Remplace, pour J9, la lecture stricte « toute reconstruction la redemande ».
- Prix ou taux de change modifié : redemandé aussi (choix de l'orchestrateur, plus prudent : le coût affiché ne serait plus celui accepté).
