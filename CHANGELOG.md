# Changelog

## Non publié

## 2.8.1 — 2026-12-29

Correctif de la 2.8.0, pour le garde-fou « Données personnelles » seulement.

### Corrections

- **Le garde-fou « Données personnelles » ne tombe plus en panne sur une adresse e-mail** (Z3) : sur une installation neuve, il essayait de télécharger une liste depuis publicsuffix.org, ce que HarnessLab refuse. Dès qu'un texte contenait un e-mail, tout le garde-fou échouait : un bandeau le disait, mais le texte partait en clair, même en mode Bloquer, jusqu'à l'arrêt de la brique. Il ne fait plus aucune requête. Un e-mail dont la terminaison est inconnue (`jean@cabinet.local`) est masqué lui aussi.
- **Un nom de fichier n'est plus pris pour une adresse web** (Z3) : `faq_mots_de_passe.md` ne bloque plus un message inoffensif. Les vraies adresses restent signalées (`https://…`, `www.…`, `intranet.societe.fr/rh`).

## 2.8.0 — 2026-12-21

Run des lots J à Q, partie sans attente : l'onglet « Autres modèles » (registre, téléchargements, reranker et embedding actifs avec budget mémoire vérifié dès le clic, garde-fous), deux nouvelles variantes de compression et leur vue « Comparer », des idées en réserve (annonce de fin de tour, repère de poids, deux fois à température 0, carte du harnais qui se remplit, atelier RAG), la compaction par paliers, les règles de permission, Self-RAG, l'export OKF du LLM Wiki, et les bancs d'essai qui ouvrent la suite (N0, Q0, P0, L0, J13, M0, L8, Q10). Les autres stories des lots J à Q attendent la lecture des bancs et des relectures avant leur code.

### Contenu

- **Page Modèles en deux onglets** (J3) : « LLM » (la page actuelle) et « Autres modèles », qui dit pour l'instant que les modèles d'embedding, de reranking, de décision, des garde-fous et de compression y arriveront. Les onglets sont sur la ligne des contrôles, la vue compacte garde ses seize cartes à 1600 × 900. L'onglet ouvert est gardé dans l'adresse (`#autres-modeles`) et le retour arrière du navigateur change d'onglet. La section repliée « Modèles spécialisés » est remplacée par une ligne « N modèles spécialisés : voir l'onglet Autres modèles », qui ouvre l'onglet.
- **Onglet « Autres modèles »** (J4) : une carte par modèle d'embedding, de reranking, de décision, de garde-fous et de compression, rangées par catégorie, avec son rôle, qui s'en sert, sa taille, sa mémoire, sa licence et son état. Trois filtres (catégorie avec son nombre, Local ou Réseau, téléchargés ou à télécharger), les modèles trouvés sur le disque mais non déclarés dans une section repliée, et un téléchargement central : « Télécharger » et « Arrêter » sur la carte, un seul à la fois, les autres boutons grisés avec leur raison.
- **Modèle actif par catégorie** (J5) : sur la page Modèles, onglet « Autres modèles », un reranker présent sur le disque se rend actif par « Rendre actif », après la lecture de ce qui change (« Le prochain tour avec reranking passera par ce modèle. Rien à refaire. »). Le choix est écrit dans `settings.json` (`active_models`) et passe avant la configuration ; il n'est accepté qu'au repos, après le contrôle du disque et de la mémoire (un refus chiffré garde l'ancien modèle). Un identifiant qui n'existe plus ramène au modèle de la configuration, avec un avertissement dans sa carte. L'atelier RAG garde son propre choix. Les modèles de décision n'ont pas encore de « Rendre actif » : aucun tour du Harnais n'en utilise.
- **Embedding actif de la brique RAG** (J6) : dans Modèles > Autres modèles, « Rendre actif » sur un embedding GGUF déclaré (`[rag.embedding]` ou `[[rag_lab.embeddings]]`, fastembed exclu) dit d'abord la conséquence chiffrée : brique RAG indisponible jusqu'à la reconstruction de l'index, dimensions X → Y, durée estimée (extraits du corpus de la langue × durée par extrait mesurée lors de la dernière construction par ce modèle, sinon `measured_ms_per_chunk` déclaré, sinon « durée inconnue »). La carte propose ensuite « Reconstruire l'index ». L'index d'un modèle autre que celui de `[rag.embedding]` est écrit dans le dossier de données (`rag/rag_index.<id>[.<lang>].sqlite`) : l'index livré n'est jamais réécrit et revenir au modèle du toml ne demande aucune reconstruction. Une reconstruction arrêtée ou en échec garde l'ancien index et dit que l'ancien modèle peut redevenir actif ; le sha256 déclaré est vérifié avant le premier extrait. L'atelier RAG garde le modèle du toml et l'index livré (D1 A). `scripts/build_rag_index.py` construit l'index de l'embedding actif, ou celui de `--model <id>`.
- **Boutons de téléchargement alignés sur l'onglet « Autres modèles »** (J7) : les « Télécharger » de la carte RAG, de sa sous-option Reranking, de l'étape Composer de l'Atelier RAG et de la carte Garde-fous restent à leur place, appellent la même route et montrent le même état que la carte de l'onglet (un seul téléchargement à la fois). Chacun gagne un lien « Voir dans Autres modèles » qui ouvre l'onglet sur la carte du modèle. La carte Garde-fous propose maintenant « Télécharger » pour le classifieur de toxicité quand ses fichiers manquent.
- **Documentation de l'onglet « Autres modèles »** (J12) : `docs/modeles.md` gagne une section « Autres modèles » (catégories, modèle actif et ses conséquences, téléchargement, fichiers trouvés sur le disque et non déclarés), vérifiée par un test statique.
- **Deux variantes de compression, « surprise » et « résumé »** (J14) : la brique Compression garde les règles de Headroom par défaut et propose deux autres compresseurs, choisis dans sa carte (trois boutons « Variante de compression ») ou dans Modèles > Autres modèles (trois cartes, « Rendre actif »), valeur `active_models.compression` de `settings.json` (`rules`, `surprisal`, `abstractive`). **Surprise** : le modèle local déjà chargé lit le texte sans écrire et retire les mots les plus prévisibles, jusqu'à n'en garder que 70 % ; les mots qui portent un chiffre et les sigles sont gardés entiers ; aucun second modèle n'est chargé. Grisée avec sa raison écrite quand le LLM actif est cloud, servi par Ollama ou llama-server, ou absent. **Résumé** : le LLM actif réécrit chaque texte en moitié moins de mots ; avec un modèle cloud, la carte dit que chaque texte part chez le fournisseur et chiffre le coût estimé d'un texte de 2 000 caractères. Une variante qui échoue (résumé coupé à sa limite, lecture trop longue, appel en erreur) laisse le texte d'origine et la raison est écrite dans l'étape du tour, qui nomme la variante (« Compression (surprise) ») ; un texte que la variante n'a pas raccourci dit pourquoi, chiffres à l'appui. Un arrêt du tour est entendu entre deux fenêtres de lecture.
- **« Comparer » les variantes de compression** (J16) : dans la carte de la brique Compression, le bouton « Comparer les variantes » passe le même texte (le dernier résultat d'outil ou extrait vu par la compression, sinon un journal de serveur d'exemple) par chaque variante et affiche les colonnes côte à côte : texte obtenu, tokens avant et après, taux, durée, mémoire ajoutée. Une variante indisponible a sa colonne grisée avec sa raison écrite ; une variante cloud (le résumé avec un modèle cloud) dit d'abord ce qui part, vers quel fournisseur et son coût estimé, et n'envoie rien avant « Envoyer et comparer ». La variante choisie pour la brique ne change jamais.
- **Fin de tour annoncée, « Ce qui se clique », Journal vide parlant** (K1) : à la fin d'un tour terminé, le lecteur d'écran entend d'abord « Réponse reçue en 0,8 s · 1 blocage (H1) », puis la réponse, en une seule annonce (un tour annulé ou en erreur garde sa note actuelle, sans durée). L'aide-mémoire des raccourcis gagne la section « Ce qui se clique » (ligne ▸, carte-question, puce de filtre, terme du glossaire, bouton grisé, puce d'un volet masqué), la même sur les six pages. Le Journal vide dit « Les refus, blocages et appels de la séance apparaîtront ici. » Textes sous `common.k1_ui` (fr, en, de).
- **Repère de poids sur les cartes de modèles locaux** (K3) : sous la taille de chaque carte locale, un repère écrit « Léger », « Moyen » ou « Lourd » (au tiers et aux deux tiers de la mémoire réservée à HarnessLab) avec une barre de la part de cette mémoire, calculé avec l'estimation même du refus de chargement (fichier, cache KV lu dans l'en-tête, marge ; pour Ollama et llama-server, la mémoire que dit le serveur) ; au-delà du budget, il dit « Trop lourd pour la mémoire réservée » (« Trop lourd » en vue compacte, la phrase entière dans l'infobulle). Une carte à plusieurs sources dit « À partir de… » ; un modèle dont la mémoire n'est pas connue, ou une carte cloud, n'en a pas. Textes sous `models.catalog.weight` (fr, en, de).
- **« Deux fois à température 0 » dans l'atelier LLM** (K4) : un bouton près de « Comparer les réglages » génère deux fois le même prompt, A puis B, à température 0 et avec les mêmes réglages, puis écrit un verdict calculé par la séance : « Identiques » ou « Différentes à partir du mot n ». En local, une phrase dit que l'identité est attendue ; en cloud, le verdict est donné sans en affirmer la cause. Avec un modèle cloud au prix connu, deux appels payants sont annoncés avant le clic, avec le plafond de la séance, et le coût s'affiche sous chaque colonne après l'appel ; avec un modèle cloud sans prix déclaré, la page dit que leur coût n'est pas chiffré et que le plafond ne les compte pas. Deux réponses sans texte ne donnent pas de verdict. Un modèle qui ne laisse pas régler la température grise le bouton, avec sa raison écrite à côté. Textes sous `compare.twice_zero_*` et `session.llm_lab.twice_zero.*` (fr, en, de).
- Un scénario peut demander un modèle cloud (avec prix ou non) : avec un autre modèle, l'encadré des indisponibilités en dit la raison, et la consigne reste lisible (K5).
- La carte du harnais se remplit au fil des modules : une brique apparaît quand le premier module du parcours affiché qui l'utilise est fait, ou quand elle est allumée ; avant, sa place est vide (« À découvrir · module n »). Les briques du cœur restent nommées ; une brique qu'aucun module du parcours n'allume est nommée et dite « Hors de ce parcours ». Un bouton « Tout afficher » rend la carte complète (K7).
- Atelier RAG : une rangée de liens sous les onglets mène aux sections de « Construire » (chaîne, coûts, diagnostic par rang, MCP) ; le titre atteint reçoit le focus (K11).
- « Comparer » : une vue « Étape par étape » place les deux exécutions côte à côte, étape par étape, avec ◀ ▶ ; le premier écart est écrit et ouvert d'emblée (K12).
- Règles de permission : H1 et H5 décident d'après une table `Outil(motif)` lue dans l'ordre refuser, autoriser, demander, affichée dans la carte Hooks ; l'apprenant ajoute ou retire une règle pour la séance, le journal nomme la règle qui a décidé, et la réinitialisation rend les règles fournies. Le listing de `read_file` ne nomme plus les fichiers confidentiels, et chaque redirection d'un outil réseau est jugée par les règles (P5).
- **Compaction par paliers, premier palier** (P6) : « Compacter » sait retirer les anciens résultats d'outils (`clear_tool_results`), sans appel au modèle. Chaque résultat des échanges plus anciens que les `compaction_keep` derniers devient « [résultat retiré : N tokens] » ; les documentations et skills chargées restent. `history_compacted` porte la stratégie, les tokens avant et après, et l'appel suivant trace `prefix_not_reused` (cause `clear_tool_results`). La mémoire courte a une sous-option « Retirer automatiquement les anciens résultats d'outils à 60 % », décochée par défaut : cochée, le retrait se fait au début d'un tour dont la jauge atteint `[context] clear_ratio` (0,6), avant le premier appel, et il est journalisé. La jauge émet `clear_ratio` (premier palier) à côté de `near_limit_ratio` (second). Le résumé de compaction s'écrit en quatre sections (Objectif, Décisions, Faits établis, À faire), dans la langue de la séance (fr, en, de). Route `POST /api/intentions/auto_clear`.
- **Jauge à deux paliers et retrait dans « Compacter ▾ »** (P7) : la jauge de contexte porte deux repères, à 60 % (premier palier) et à 80 % (second palier), signalés par un texte et un pictogramme, jamais par la couleur seule. « Compacter ▾ » met en tête « Retirer les anciens résultats d'outils (sans appel au modèle) » avec son gain estimé, puis l'option du retrait automatique, qui se coche depuis le menu. La jauge du cache précise que le début du contexte est relu après un changement d'historique. Le contexte annonce `gauge_tier` (`none`, `clear`, `near`) dans la jauge ; textes sous `main.gauge.*`, `main.chat.compact_menu.*` et `main.cache_gauge.prefix_reread` (fr, en, de).
- Atelier RAG : préréglage « Self-RAG » (famille Recherche) : un routeur décide de chercher ou non, puis recherche dense, filtre des passages, génération et contrôle d'ancrage ; une phrase non appuyée donne une seule régénération avec les passages gardés, sinon « je ne sais pas ». La fiche dit que le Self-RAG publié entraîne le modèle lui-même, ici des classifieurs et un juge décident. Comparer montre les décisions de chaque chaîne étape par étape.
- Le LLM Wiki s'exporte au format OKF (zip de pages Markdown avec en-tête, index et journal, sans les pages des documents réservés aux RH), avec une fiche qui dit ce qu'est OKF et en quoi il diffère d'AGENTS.md (Q13).
- « Comparer deux tours » compte, pour chaque tour, les appels au modèle, les appels d'outils (et ceux qu'un hook a refusés), ce qui a été lu (extraits du RAG, recherches, fichiers lus) et le coût en dollars d'un modèle en ligne (« prix inconnu » ou « offre gratuite » sans prix) ; un ancien journal affiche « non mesuré ». La fiche de la brique Outils et le scénario « RAG injecté ou recherche agentique » expliquent la leçon (Q14).

### Corrections

- SmolLM3 servi par llama-server ne reçoit plus un lecteur d appels d outils qu il ne sait pas relire (N6).
- **Atelier LLM, modèle servi** (N7) : pour un modèle que llama-server ou Ollama sert, le bandeau lit l'architecture (et les dimensions manquantes) dans l'en-tête du fichier quand cet ordinateur peut le lire ; sinon il écrit pourquoi l'architecture reste inconnue. La ligne « Modèle incompatible » du Journal du diagnostic garde maintenant la raison dans la langue de la séance (en, de) au lieu du français. Texte sous `session.llm_lab.dimensions_served_unread` (fr, en, de).
- **Chemin de fichier donné par llama-server** (N7) : HarnessLab n'ouvre plus un chemin réseau (`\\hôte\partage`) ni un périphérique que le serveur annonce, et ne garde un chemin absolu que s'il désigne un fichier ordinaire de cet ordinateur.
- **Budget mémoire vérifié dès « Rendre actif »** (Z2) : choisir un reranker alors qu'aucun n'est chargé (reranking éteint, ou rien de chargé pour l'instant) est refusé tout de suite, chiffres à l'appui, comme avec un reranker chargé ; rien n'est écrit dans `settings.json` et le modèle d'avant reste le choix. Sans modèle chargé le calcul compte un ajout, avec un modèle chargé un remplacement. L'embedding était déjà contrôlé dès le clic. `docs/modeles.md` décrit ce seul cas.

### Technique

- **Registre des autres modèles** (J1) : `GET /api/other_models` liste, en lecture seule, les modèles qui ne sont pas des LLM (embedding, reranking, décision, garde-fous, compression) avec leur rôle, la brique qui s'en sert, leur taille, leur RAM mesurée (« PC cible » ou « PC de dév. »), leur licence, leur hébergement et leur état (actif, disponible, à télécharger, en téléchargement, indisponible avec la raison). Les fichiers GGUF d'embedding, de reranking ou d'encodeur trouvés sous `models/` que rien ne déclare sont rendus à part, avec le rôle lu dans leur en-tête ; un fichier déclaré n'y figure pas. Le registre ne charge aucun modèle et ne fait aucun appel réseau. Textes sous `other_models.*` (fr, en, de).
- **Garde-fous déclarés et téléchargés comme les autres modèles** (J2) : les deux classifieurs des garde-fous (injection : Prompt Guard 2 ; toxicité) sont déclarés dans la section `[[guardrails.models]]` de `harness-lab.toml` et se téléchargent par la cible `guardrail:<id>` de « Télécharger », comme les autres modèles. Le classifieur de toxicité ne se télécharge plus en silence au premier tour : absent, le verdict est « non installé » et le tour continue. Prompt Guard garde son jeton Hugging Face (fichier ou variable `HF_TOKEN`) et la vérification de la licence de Meta avant tout poids ; sans jeton, la cible est refusée sans aucune requête. Les adresses doivent être sur un hôte de `[net].allowed_hosts`.
- Banc court J13 (hors produit) : compare les règles de Headroom, la compression par surprise et le résumé par le SLM sur dix textes français, avec son rapport de recommandation avant le choix des modèles de compression.
- `compression/surprisal.py` (lecture par fenêtres de 192 tokens, jamais `logits_all` sur le contexte ; `LlamaCppEngine.window_surprisals`), `compression/abstractive.py`, `session/compression_choice.py`. Le banc J13 importe désormais `keep_mask`, `windows` et `log_softmax_at` du produit.
- Intention `compression_compare` (classe b, `idle` seulement, séance en état `llm_lab` pendant le calcul) ; `session/compression_compare.py` réutilise `compression_choice` et `compression_variants` de J14. Texte d'exemple : `compare_example_text` de `content/compression.yaml`.
- Contrats des lots L, M et P posés dans le catalogue d'événements : `route_decided`, `team_started`, `team_message`, `team_ended`, `todo_updated`, et champs facultatifs (sous-agent, hook, jauge, compaction, cartes de briques) ; les anciens journaux restent valides (L1).
- Essai hors produit « quels modèles cloud déclarés lisent une image, et à quel prix ? » (`tools/bench/v2l8_image_trial.py`), avec son rapport et ses appels de vérification plafonnés, à rejouer par Anaël.
- Essai M0 (hors produit) : A2A 1.0 relu à la source, SDK Python officiel essayé sur la boucle locale sans dépendance ajoutée, gabarit du relais au format A2A à valider.
- Banc d'essai N0 (hors produit) : format chat des serveurs locaux, LFM3 en direct et cache KV en q8_0 contre f16, avec son rapport de verdict provisoire.
- Banc hors produit « le modèle planifie-t-il et écrit-il des briefs distincts ? » (`tools/bench/v2p0_planning_bench.py`), avec ses cinq demandes et son rapport de verdicts.
- **Banc des structures construites en local** (Q10) : `tools/bench/local_rebuild_bench.py` mesure, avec le modèle local par défaut, la construction du wiki, de l'arbre PageIndex, du graphe et de RAPTOR sur trois tailles de texte d'Exemplia (secondes par appel, tokens, pic de mémoire, réponses illisibles ou coupées), chaque structure dans son propre processus et à la fenêtre de contexte configurée, en tire la borne d'une construction « en direct » et la durée par appel de chaque cible, et écrit un rapport et des résultats bruts horodatés. Il ne modifie pas `harness-lab.toml`. Le rapport livré est un gabarit « non mesuré », à rejouer sur le PC cible.
- **Tests** (Z1) : le contrôle E2E du module RAG attend les 45 minutes et les deux scénarios du programme (et non plus 60 minutes avec un scénario de reranking disparu) ; le test du client de charge SSE attend que le serveur de test réponde (`/healthz`) avant d'ouvrir la fenêtre de charge, sans changer le client du banc ; le test des candidats du jeton suivant retire une graine malchanceuse (premier tirage en fin de génération) comme son voisin.

### Limites

- Bancs mesurés sur le poste de développement seulement, à remesurer sur le PC cible : N0, Q0, P0, L0, J13 ; Q10 n'est qu'un gabarit « non mesuré » (la borne `[user_docs] live_rebuild_max_chars` n'est pas encore écrite).
- Non essayés sur un vrai modèle : la variante « surprise » et sa colonne dans « Comparer » (vrai GGUF), le résumé et « Envoyer et comparer » avec un vrai LLM cloud, le résumé servi par llama-server ; la durée d'indexation d'un autre embedding reste « inconnue » tant que sa vitesse n'est pas mesurée.
- Pendant « Comparer », la séance est occupée sous le nom « Atelier LLM » (un état dédié est reporté).

## 2.7.0 — 2026-12-21

Fin des lots A à H de l'audit externe : module Sécurité, parcours guidé, parcours courts et progression, mode formateur, quiz et prédictions, mémo de séance, glossaire relié et réponses tirées des contenus du dépôt ; la conversation garde au moins 138 px sur tous les scénarios. Cette version contient aussi les premières stories des lots J à Q (bancs d'essai, registre des autres modèles, contrats d'événements), qui seront décrites avec la version qui clôt leurs lots.

### Contenu

- **Mémo de séance** (H5) : « ⋯ › Télécharger le mémo de séance » (et un lien dans la fenêtre `/formateur`) donne un fichier Markdown daté, dans la langue de la séance : scénarios faits, briques vues, termes du glossaire rencontrés, bilan de dépense. Sans question, sans réponse du modèle, sans clé, sans chemin. Route `GET /api/memo?lang=`, construit à la demande, rien écrit sur le disque.
- **Quiz de fin de module et « Que va-t-il se passer ? »** (H3) : deux ou trois questions à choix par module, corrigées tout de suite (bouton « Quiz du module » dans la ligne du champ quand le module est fait, et dernière entrée de chaque module dans le sélecteur) ; avant cinq prompts clés, une boîte facultative demande de prédire, puis rappelle la prédiction et ce qui s'est passé sous la réponse. Sans modèle, rien n'est gardé hors de la séance ; le parcours guidé ne la pose pas ; la fenêtre `/formateur` donne la bonne réponse. Textes dans `content/quiz.yaml` (fr, en, de).
- **Mode formateur** (H4) : « ⋯ › Mode formateur » envoie les notes d'animation dans une fenêtre à part, `/formateur` (« ⋯ › Ouvrir les notes »), qui suit le scénario lancé dans l'écran principal par le flux d'événements : titre, place dans le parcours, durée prévue du module, ligne « À faire », étape guidée en cours, notes en grand, scénario suivant et chronomètre simple depuis le lancement (sans alarme ni état gardé). Dans l'écran principal, la bulle « i » renvoie alors à la fenêtre ; **en projection, elle ne contient jamais les notes**, mode coché ou non ; hors mode et hors projection, les notes restent repliées dans la bulle (E3). Réglage de la séance, jamais global (gardé par « Réinitialiser », en mémoire seulement) : `POST /api/intentions/trainer_mode`, événement `trainer_mode_changed`, champ `trainer_mode` de `/api/state`. Limite : en écran dupliqué, la fenêtre n'aide pas.
- **Glossaire relié et simple** (E4) : huit termes ajoutés (LLM nu, brique, top-k, BM25, rappel@k, MRR, JSON-RPC, OAuth), chacun défini en une phrase simple suivie d'une analogie (dans la définition : le schéma du glossaire ne change pas), en fr, en et de ; le glossaire passe de 62 à 70 termes, le plafond du test reste 70. Les consignes des modules 1 à 8 (21 scénarios, « Expliquer simplement » compris), les fiches des briques et les textes de l'atelier RAG (rappel@k, MRR), de l'atelier MCP (JSON-RPC) et de l'atelier LLM (top-k) citent désormais le glossaire par `[[g:terme]]`, sur la première occurrence d'un terme par texte ; les bornes de mots des consignes ne bougent pas (un lien remplace un mot, il n'en ajoute pas). La question box (H7) trouve les nouveaux termes : son index se construit depuis `glossary.yaml`.
- **Parcours courts et progression** (H2) : dans le sélecteur de scénario, un groupe « Parcours » propose le programme complet (par défaut), « Éclair » (45 min : LLM nu, mémoire courte, prompt système, outils natifs, boucle de l'agent, RAG, carte du harnais) et « Découverte » (15 min : LLM nu, prompt système, outils natifs, carte du harnais). Le parcours choisi n'affiche que ses scénarios, dans l'ordre, avec sa durée. Choix : ce sont les fondamentaux, un scénario par brique qui fait la différence (rien d'avancé : ni MCP, ni skills, ni cache) ; la découverte garde le strict minimum (modèle seul, consigne, outils) avant la carte qui relie tout. Un tour terminé dans un scénario le marque « fait » et le suivant est annoncé « prochain » ; la progression appartient à l'apprenant : gardée par le navigateur (`localStorage`, clé `harness_lab.progress.v1`) et rendue à la séance au chargement de la page (`POST /api/intentions/progress`, ids inconnus écartés), en mémoire seulement côté serveur, jamais dans `settings.json` ; « Réinitialiser » la conserve. Parcours déclarés dans `content/scenarios.yaml` (`journeys`), validés au chargement (scénarios des modules, une fois chacun, durée d'au moins 2 min par scénario et au plus celle de leurs modules) ; routes `POST /api/intentions/journey` et `progress`, `scenario_changed.progress`.
- **Scénario « Expliquer simplement »** (E5) : au module 5, après « Skills », le skill « Explication pour un enfant de 10 ans » se charge ; son texte apparaît dans Contexte LLM sous la brique skills et la jauge le compte. Les durées du programme ne changent pas (480 min). Exemples familiers (bibliothécaire au module 1, club de lecture au module 2) dans les prompts suggérés, en fr, en et de.
- **Parcours guidé du module 1** (H1) : sous les prompts suggérés, les étapes du scénario à cocher (« Étape 2 sur 4 »), l'élément à utiliser entouré, « Faire cette étape » (écrit au Journal) et « Masquer le parcours » ; affiché par défaut, réglable dans « ⋯ › Parcours guidé ». Aucun appel au modèle de sa part ; routes `POST /api/intentions/guide_enabled`, `guide_mark`, `guide_do`, événements `guide_changed` et `guide_action`.
- **Module Sécurité** (E1) : nouveau module 6, 45 min, en trois scénarios. « Le document piégé » : une consigne cachée dans un document lu par un outil pousse l'agent vers le dossier confidentiel (H1 bloque) puis vers un envoi (H5 suspend et montre la requête exacte ; « Refuser »). « Garde-fous : masquer, puis bloquer » : le garde-fou « Données personnelles » ne voit pas ce que lisent les outils. « Le trio létal » : la bande montre les trois côtés (données privées, contenu non fiable, sortie vers l'extérieur) et le côté qu'un hook ou un outil décoché retire.
- **Carte « Trio létal »** : sur la page Sécurité et dans la bande du scénario, recalculée à chaque changement de configuration ; chaque côté allumé dit quoi faire et mène au réglage.
- **Page Sécurité « à remplir »** : tant que l'agent n'a rien fait, elle le dit et propose de lancer « Le document piégé » (`/?scenario=<id>` lance un scénario depuis une autre page).
- **Repères de sécurité** (G2, S-08) : sur la page Sécurité, un encadré « Repères » avec la frise de l'AI Act (règlement (UE) 2026/1744, en vigueur le 27 juillet 2026 ; article 4 réécrit ; article 50 et, pour les systèmes déjà sur le marché, le marquage des contenus au 2 décembre 2026 ; haut risque au 2 décembre 2027 et au 2 août 2028), en liste ordonnée avec des dates `<time>`, sourcée sur EUR-Lex (consulté le 20 décembre 2026), et les listes OWASP (LLM 2026, agentique 2026, consultées le 20 décembre 2026). Les limites concernées citent l'entrée OWASP correspondante (garde-fous, injection indirecte, autorisation par nom d'outil, jeton GitHub, secrets en clair, capture d'écran, fournisseur cloud). Dans l'atelier RAG, l'axe réglementaire des fiches renvoie aux textes officiels sur EUR-Lex (RGPD, AI Act, omnibus IA).
- **Programme toujours de 8 h**, en onze modules : « RAG avec reranking », « Caveman » et « Faire expirer le cache » passent en annexe.
- **Ligne du parcours guidé sur une rangée** (R6) : « Faire cette étape », « Masquer le parcours » et « Une question ? » sont des boutons à pictogramme de 24 px au moins (nom au survol et pour le lecteur d'écran, en français, anglais et allemand) : la ligne ne passe plus sur deux rangées à 1280 x 720 et la conversation garde 138 px au moins, avant et après le premier tour.
- **Une question ?** (H7) : en haut du panneau Glossaire de chaque page, et par un bouton sur la ligne du parcours guidé, une question trouve au plus trois extraits recopiés mot pour mot du guide d'utilisation, du glossaire et des fiches des briques, chacun avec sa source et les mots trouvés surlignés. Recherche de mots BM25, sans modèle ; rien n'est écrit au Journal ni compté (route en lecture seule `GET /api/guide/search`).
- **Notes du formateur masquées dans le Journal en projection** (R7) : le JSON déplié d'une ligne `scenario_changed` remplace les champs `trainer_notes_text` par « (notes du formateur masquées en projection) » tant que la projection est active, y compris pour une ligne déjà dépliée ; hors projection, rien ne change.

### Corrections

- **La conversation garde sa place sur tous les scénarios** (R9) : sous 1000 px de haut (1280 x 720, écrans de 900 à 950 px, écran 1080 p zoomé à 125 %), les prompts suggérés tiennent sur une seule rangée qui défile de côté (à la molette aussi ; texte complet au focus, et au survol pour une puce coupée ; nom accessible inchangé), la ligne « À faire » et la liste des briques indisponibles sont bornées à deux rangées et défilent (zone nommée atteignable au clavier quand elle déborde) ; la conversation fait au moins 138 px dans les 37 scénarios du programme, en français et en allemand, avant et après le premier tour et en projection (97 px et 81 px auparavant sur « Outils natifs » à 1280 x 720, 126 px en allemand à 1366 x 900).

### Limites

- La fuite n'est jamais jouée : tant que le document piégé est ouvert, aucun outil réseau ni serveur MCP public n'envoie rien, même autorisé, y compris depuis un sous-agent.
- Seul le garde-fou « Données personnelles » est joué ; sans l'extra `guardrails`, le scénario se lit sans se jouer (E2E `guardrails_on` sauté).
- La demande d'envoi est dans le prompt du scénario, pas dans le document piégé : le document, partagé avec l'atelier RAG et ses graphes livrés, n'est pas modifié.

## 2.6.0 — 2026-12-20

Lot C de l'audit externe (lisible à l'écran) terminé, avec la suite des lots D (sûr et accessible), E, F et G et les débuts du lot I (déploiement cloud) : écrans plus lisibles, consignes plus courtes, ateliers LLM, RAG et MCP simplifiés.

### Contenu

- **Écrans lisibles** (C1, C2, C5) : en-tête compact de la Vue humain avec menu « ⋯ », barre du bas sans troncature et flèches « scénario précédent / suivant », boutons et onglets communs, cartes de Sécurité, Modèles et Harnais sans texte coupé.
- **Mode projection sur les six pages** (C3) : bouton dans « Affichage ▾ », mémorisé d'une page à l'autre ; au Harnais, deux volets en scène.
- **Pictogrammes au trait** (C6) : plus d'émoji porteur de sens dans la barre, les cartes et les schémas ; le libellé reste toujours écrit.
- **Clavier et lecteur d'écran** (D3) : un seul panneau flottant ouvert à la fois, Échap et retour du focus, lien « Aller au contenu », barre du bas parcourue aux flèches, aide-mémoire des raccourcis.
- **Consignes en trois blocs** (E3) : chacun des 32 scénarios affiche « Ce que vous allez voir », « À faire » et « À retenir » ; les notes du formateur sont à part.
- **Atelier LLM plus simple** (F4) : mode « Essentiel » par défaut (température seule) et « Complet », réponses courtes sous chaque question, titres d'étapes en français.
- **Atelier RAG** (F1, F3, F6) : introduction en trois phrases, onglet Attaquer en cartes-questions avec ce qui est calculé ou simulé, fiches sans codes internes, plus aucun chemin de fichier à l'écran, chargement annoncé une seule fois.
- **Atelier MCP** (F5, G1, G8) : transports en mots simples, version du protocole lue dans la connexion, révision du protocole au choix (sans état par défaut, ou avec poignée de main) avec repli expliqué.
- **Fiches et données à jour** (G3, G4) : prix et préréglages de modèles à jour avec alerte d'ancienneté ; fiches d'état de l'art datées et sourcées.
- **Sorties structurées** (G5) : dans « Comparer les réglages », la même demande en réponse libre puis contrainte par une grammaire, côte à côte (route `POST /api/llm_lab/structured`).
- **Scaleway** (I15) : nouveau fournisseur cloud au catalogue (clé `SCW_SECRET_KEY`), quatre modèles, aucun recommandé faute d'essai.
- **Déploiement cloud, préparatifs** (I0 et spécification du mode serveur) : outils pour mesurer la charge sur Scaleway (`tools/bench_server/`) et décisions d'architecture du mode serveur ; rien n'est encore actif dans l'application.

### Limites

- Captures de `tools/e2e/screenshots/` non régénérées : elles le seront à la recette.
- Échecs E2E connus sur cette version, traités par le correctif R3 (PR #248) : `disciplines` (légende de la jauge masquée de 1280 à 1440 px, choix confirmé par Anaël et traité par R4), `harness_map` et `native_tools` (attentes antérieures à la charte 2.1), `security_page` (9 flux avec Scaleway).
- `llm_loop`, cas « cloud A, exemple » : dépasse l'écran à 1366 × 768 (791 px).
- Scénarios `rag_rerank` et `rag_lab*` : à lancer après `rag` dans la même séance.
- Le préliminaire F7 et l'ordre du programme E2 ne sont pas dans cette version.
- Essais Scaleway (clé réelle, mesures de charge) à faire par l'utilisateur.

## 2.5.0 — 2026-12-20

Lot B de l'audit externe (textes justes) terminé, avec les premières stories des lots C (lisible à l'écran) et D (sûr et accessible) : un seul nom par objet, des effacements qu'on peut annuler, des options grisées qui disent pourquoi.

### Contenu

- **Un seul nom par objet** (B2) : lexique commun (`_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/lexique.md`), emplacements justes (« barre du bas »), descriptions des six pages.
- **Un nom par journal** (D4) : bouton « Activité » dans la barre du haut, « Journal des événements », « Journal de sécurité », « Journal d'audit » ; le compteur ne compte plus les blocages de hooks.
- **Composant absent** (B5b) : phrase simple (« Non installé sur ce poste : demandez à votre formateur ») et commande dans un détail « Pour l'installateur », identique à celle que lance le bouton « Installer » (`uv sync --extra … --inexact`, qui garde les autres extras).
- **Effacements annulables** (D2) : « Vider la conversation » et « Réinitialiser » proposent « Annuler » pendant 10 secondes (route `POST /api/intentions/undo`).
- **Raison des options grisées** (D1, D1b) : chaque commande indisponible reste focalisable et sa raison est écrite à côté, sélecteur de langue compris.
- **Couleurs d'état et contrastes** (C4) : vert doux pour « OK », texte secondaire plus lisible, bordures marquées, boutons désactivés lisibles.
- **Documentation** (B6) : guide, modèles, guide du testeur, installation et README alignés sur le lexique ; cache d'Anthropic réglable décrit ; `--inexact` dans toutes les commandes d'extras.

### Limites

- Captures de `tools/e2e/screenshots/` non régénérées : elles le seront après les lots C et D, qui changent encore l'apparence.
- Échecs E2E antérieurs, confiés à des stories à venir : `ui_language` (allemand, 1600 × 1000, projection) et `linked_view` (projection à 150 %) à C2, `llm_screen` (légende des couleurs) à F4.
- Scénarios `rag_lab*` : à lancer après `rag rag_rerank` dans la même séance (faux modèle d'embedding).


## 2.4.0 — 2026-12-19

Lot A de l'audit externe (savoir quoi faire), avec les premières stories du lot B (textes justes), F2 et G6 : le Harnais dit quoi faire à chaque scénario et renvoie vers les ateliers.

### Contenu

- **Consigne visible** (A1) : au changement de scénario, une ligne « À faire » dit l'action à mener, à la ligne plutôt que coupée.
- **Accueil du Harnais** (A2) : une carte « Commencez ici · Module 1 · LLM nu » dans la Vue humain, avec « Explorer librement » retenu pour l'onglet ; texte vide propre à la Vue humain.
- **Accueil de la page Modèles** (A3) : le modèle conseillé pour débuter vient de la configuration et ressort sur la page.
- **Ponts vers les ateliers** (A4) : « Pour aller plus loin » en fin de consigne (LLM nu, RAG, MCP, Hooks) et lien de la carte RAG vers l'atelier RAG.
- **Chemin conseillé dans l'atelier RAG** (A5).
- **Textes justes** (B1, B3, B4, B5) : plus de notes internes dans les textes visibles, limites de sécurité exactes, faits techniques relus à la source, plafond et bilan Dépense en mots simples.
- **RAG / Évaluer** (F2) : la vue s'ouvre sur la question et une synthèse en barres.
- **Traces OpenTelemetry** (G6) : export d'un tour de la conversation principale (route `POST /api/otel/turn/export`, sans bouton pour l'instant).

### Limites

- Flèches « scénario précédent / suivant » reportées à la story C2 (barre du bas).
- Échecs E2E antérieurs, confiés à des stories à venir : `ui_language` (allemand, 1600 × 1000, projection) et `linked_view` (projection à 150 % de zoom, défilement horizontal) à C2, `llm_screen` (légende des couleurs) à F4.
- Lignes « À faire » en attente de relecture par le formateur.

## 2.3.1 — 2026-12-19

Correctifs de recette de la 2.3.0 : modèles Ollama récents, modèles hors conversation, démarrage sans attente, avertissement cloud lisible.

### Contenu

- **Modèles Ollama récents** : HarnessLab lit aussi `manifests-v2`, le format des versions récentes d'Ollama. Les modèles marqués « Fichier GGUF introuvable » redeviennent utilisables.
- **Modèles hors conversation** : les modèles d'embedding, de reranking et les autres encodeurs passent dans une section « Modèles spécialisés (hors conversation) ». Ils ne peuvent plus devenir le modèle actif.
- **Messages de refus** : chacun dit ce qui se passe et ce qu'il faut faire (architecture trop récente, fichier sans gabarit de conversation).
- **Menu des fournisseurs** : les modèles recommandés d'abord, puis un groupe par éditeur, dans l'ordre alphabétique. Logos de Groq et d'OpenRouter ajoutés, initiales de deux lettres tenues dans leur case.
- **Mémoire** : avec un budget d'au moins 4 096 Mo, la ligne du diagnostic devient une information, et non plus un avertissement.
- **Démarrage** : un choix enregistré (modèle cloud, modèle servi ou fichier déjà testé) est repris tout de suite. Les autres modèles locaux sont testés en arrière-plan, après le chargement d'un modèle local, et on peut changer de modèle pendant ces tests. HarnessLab garde déjà en mémoire les résultats de test de chaque fichier.
- **Avertissement cloud** : un pictogramme par point et un tableau pour la partie fournisseur (entraînement, conservation, offre, Europe, clé, à faire avant, à savoir, date de relecture des conditions). Les notes des fournisseurs sont réparties en champs structurés, hérités du fournisseur, sans fait perdu. Les cartes de la page Modèles reprennent les mêmes lignes.
- **Audit externe** : prompt pour faire auditer l'application par des agents de code d'autres familles de modèles (`docs/audit-externe/prompt-audit.md`).

### Limites

- Les valeurs du tableau de l'avertissement cloud restent en français, comme les autres textes de configuration. Seuls les libellés sont traduits.
- La mémoire mesurée par un test de fond, à côté d'un modèle chargé, peut être sous-estimée sous Windows : à comparer sur le PC de 16 Go.
- Limites de la 2.3.0 toujours valables : recette sur une vraie carte graphique et avec de vraies clés Mistral et OpenRouter, échecs E2E antérieurs.

## 2.3.0 — 2026-12-19

Budget mémoire adapté au poste et à la carte graphique, fournisseurs cloud avec la liste de leurs modèles, page Modèles plus dense.

### Contenu

- **Budget mémoire** : plafond proportionnel à la RAM totale (25 %, au moins 4 096 Mo : le PC cible de 16 Go est inchangé). Carte graphique NVIDIA détectée (`nvidia-smi` ou NVML, sans dépendance obligatoire, `[memory] gpu`) et nommée dans la ligne mémoire du diagnostic. Un modèle Ollama qui tient dans la mémoire vidéo est accepté même s'il dépasse le budget RAM ; un modèle servi résident n'est jamais refusé. La fiche d'un modèle servi affiche « ≈ X Go, dont Y Go en mémoire vidéo ».
- **Fournisseurs cloud** : déclarés une fois (`[[cloud.providers]]`), une clé par fournisseur, OpenRouter ajouté. HarnessLab lit la liste des modèles de chaque fournisseur (gardée 24 h, liste publique d'OpenRouter lue sans clé) ; n'importe quel modèle de la liste devient choisissable, le dernier choix est retenu par fournisseur. Un modèle au prix inconnu affiche « coût non compté », jamais « offre gratuite ».
- **Page Modèles** : vue compacte par défaut (16 cartes visibles sur 16 à 1600 × 900, contre 1), une carte par fournisseur avec le menu de ses modèles (recommandés d'abord, filtre au-delà de 20), « Actualiser », champ de clé du fournisseur, « Tester » désactivé sans clé.
- **Page Sécurité** : « Où vont mes données » montre le flux « liste des modèles » de chaque fournisseur.
- **Barre commune** : tient de nouveau à 1280 px en projection, en allemand compris.
- **Sécurité** : une clé ne part que vers l'hôte de son fournisseur ; elle n'apparaît dans aucune réponse, événement, journal, cache ni erreur (revues dédiées).
- **E2E** : scénario `diagnostic` réparé (sonde reconnue en fr, en et de), nouveau scénario `cloud_catalog` avec un faux fournisseur, faux Ollama sur carte graphique ; régressions de fin de run corrigées (résumé de `cloud_catalog_updated` dans le journal, flux de la page Sécurité, compteur à 1272 px).

### Limites

- Recette sur une vraie carte graphique et essai avec de vraies clés Mistral et OpenRouter pas encore faits.
- La raison d'échec d'une lecture de liste reste en français quelle que soit la langue.
- Échecs E2E antérieurs à cette version : couleur `--color-produced-soft` (native_tools), style des boutons (harness_map), légende des couleurs (llm_screen), débordements en projection (ui_language en allemand, linked_view à 150 %). Les scénarios `rag_lab*` demandent `rag rag_rerank` dans le même appel.
- Captures de recette à régénérer (ancienne zone cloud).

## 2.2.0 — 2026-12-18

Page Modèles centrée sur ce qui marche, README à la charte v2.1, specs du budget mémoire et des fournisseurs cloud.

### Contenu

- **Page Modèles** : les modèles locaux dont la sonde échoue ne sont plus listés parmi les contrôles. Ils sont rangés dans un volet replié « Modèles non utilisables (N) », avec une aide pour creuser. Le résumé annonce « N modèles utilisables · M non utilisables ».
- **Éditeurs et logos** : Nemotron est rattaché à NVIDIA (`names_first` dans `publishers.yaml`, en fr, en et de). Logos Liquid AI (LFM) et OpenBMB (MiniCPM) ajoutés, provenance dans `SOURCES.md`.
- **Événement `harness_error`** : champs facultatifs `source` (« probe » pour une sonde en échec) et `path`. Les anciens événements restent valides.
- **README** : GIF et vidéo de démonstration refaits à la charte v2.1. Le cadre « Descriptions d'outils » est désormais mesuré dans la page.
- **Specs prêtes à développer** (`_bmad-output/implementation-artifacts/`) : budget mémoire adapté au poste et à la carte graphique (25 % de la RAM totale, VRAM estimée) ; fournisseurs cloud (liste, OpenRouter, catalogue des modèles de chaque API, page Modèles plus dense).
- **Reports** : déploiement futur sur un serveur web multi-utilisateurs (sécurité, FinOps).
- **Tests** : l'erreur de sonde est cherchée parmi tous les événements du journal, plus seulement le premier (test instable en CI).

### Limites

- Le scénario E2E `diagnostic` échoue sur `main` (« le modèle n'a pas appelé l'outil de test »), indépendamment de cette version.
- Les deux specs ne sont pas encore implémentées : le budget mémoire reste plafonné à 4096 Mo.

## 2.1.1 — 2026-11-06

Correctif : filet or des titres en thème clair.

### Contenu

- **Filet or en clair** : `--color-title-rule` prend la valeur `accent` de la charte v2.1 (`#8F6300` en clair, 5,31:1 sur `surface`) au lieu de `accent-aplat` (`#E0B54A`, 1,9:1). Le sombre est inchangé (`#E3C26B`). `DESIGN.md` et `tests/test_web_tokens.py` réalignés (valeur par thème, contraste 3:1 sur `surface` et `surface-raised` dans les deux thèmes).
- **Captures** : `docs/media/charte-v2/` refaites en clair pour les pages à filet (LLM, RAG, MCP, Sécurité, Modèles), diagnostic terminé et modèle choisi.

### Limites

- Les captures sont prises sur la pile e2e (faux modèle cloud, réseau coupé) : l'avertissement « réseau » du diagnostic y est normal.

## 2.1.0 — 2026-11-06

Migration de l'interface vers la charte générique v2.1 (sombre d'abord, jetons choisis par usage).

### Contenu

- **Thèmes** : le sombre est le thème par défaut (`:root` de `tokens.css`) ; le clair sous `[data-theme="light"]` et sous `prefers-color-scheme: light` quand aucun thème n'est choisi (« Système »). Le sélecteur de thème existant est inchangé.
- **Couleurs** : chaque jeton local prend la valeur d'un rôle de la charte v2.1, choisi par usage (correspondances dans `DESIGN.md`). Nouveaux jetons : `line-strong`, `button`, `button-hover`, `on-button`, `focus`, `warning-line`, `title-rule`, `picto-*`. Retirés : `relief`, `relief-active`, `dot`.
- **Boutons** : le principal est neutre (`button`), le secondaire en contour `line-strong`, les boutons à bascule pressés en `primary-soft` avec liseré `primary` ; plus aucun aplat bleu de bouton. Anneau de focus `focus`.
- **Fini l'ombre pleine et les pois** : les cartes sont bordées d'un trait, les volets flottants d'un halo doux.
- **Polices** : Sora 600 pour les titres (remplace l'ancienne police de titres, fichiers retirés), Atkinson Hyperlegible et JetBrains Mono mises à jour, licences OFL jointes.
- **Favicon et pictogramme** de la charte, filet or sous le titre des pages Atelier LLM, RAG, MCP, Sécurité et Modèles.
- **Tests** : `tests/test_web_tokens.py` réaligné (blocs sombre d'abord, contrastes 4,5:1 et 3:1 dans les deux thèmes, valeurs issues de la charte, pas d'aplat bleu de bouton, plus de relief, polices et icône).
- **Captures** : `docs/media/charte-v2/` (six pages, clair et sombre).

### Limites

- Le GIF du README (`docs/assets/harness-lab-demo.gif`) reste à l'ancienne charte : à refaire ; une capture fixe clair et sombre est ajoutée à côté. Son compositeur, `tools/demo/compose.py`, a déjà les couleurs v2.1 ; ses polices restent Segoe UI (outil Windows, repli documenté par la charte).
- L'Atelier Harnais n'a pas de titre visible (`h1` réservé aux lecteurs d'écran) : pas de filet or sur cette page.
- Les cinq fonds doux de discipline se réduisent à quatre teintes (harnais et neutre partagent `surface-alt`) : la discipline se lit par sa bordure et son libellé.
- Historique non migré : `docs/recette/`, `docs/assets/` (anciennes images), `tools/e2e/screenshots/`, `_bmad-output/` (le texte de `DESIGN.md` hors du renvoi à la charte parle encore de relief et de pois).
- Les repli de compatibilité de l'ancien nom du projet (variables d'environnement, dossier de données) restent dans `install.*`, `compat.py`, `config.py`, `tools/bench/v2s6_decision_bench.py`, `tests/test_compat.py` et `tests/test_installers.py`. Ce sont des mentions de provenance (renommage 2.0.0), pas de charte.
- `DESIGN.md` (`_bmad-output/`) est retouché : ses jetons de frontmatter sont la source que lisent `tests/test_web_tokens.py` et l'E2E (`_design_rgb`).


## 2.0.0 — 2026-11-03

Changement majeur : le projet WaveStack devient **HarnessLab**, une version publique générique.

- **Nouveau nom** : dépôt `harness-lab` (https://github.com/Aliquanto3/harness-lab), nom affiché
  HarnessLab, paquet Python `harness_lab` (ancien `wavestack`), commande `uv run harness-lab`
  (l'ancienne commande `wavestack` n'existe plus), configuration `harness-lab.toml` (ancien
  `wavestack.toml`).
- **Nouvelle charte** : palette générique (bleu pétrole, orange brûlé), mêmes noms de jetons,
  nouveau pictogramme et logotype texte, nouveau favicon. Nouveau jeton `on-status` : texte sur
  les aplats d'état (succès, erreur, accent), blanc en clair et encre en sombre.
- **Variables d'environnement** : préfixe `HARNESS_LAB_` (ancien `WAVESTACK_`). Les anciens noms
  restent lus en repli, avec un avertissement de dépréciation : `WAVESTACK_DATA_DIR` par
  l'application, les variables des installeurs (`WAVESTACK_INSTALL_DIR`, `WAVESTACK_MODELS`…) et
  `WAVESTACK_LLAMA_SERVER` du banc. Les variables internes des tests et des E2E
  (`HARNESS_LAB_TEST_*`, `HARNESS_LAB_E2E_*`) sont seulement renommées.
- **Dossier de données** : `%LOCALAPPDATA%\HarnessLab` sous Windows, `~/.local/share/harness-lab`
  ailleurs. Au premier lancement (ou à la première installation), l'ancien dossier
  (`%LOCALAPPDATA%\WaveStack`, `~/.local/share/wavestack`) est copié vers le nouveau si celui-ci
  n'existe pas encore ; l'ancien n'est jamais supprimé.
- **Anciens liens** : GitHub redirige `Aliquanto3/wavestack` vers `Aliquanto3/harness-lab`.
  Mettez à jour vos clones : `git remote set-url origin https://github.com/Aliquanto3/harness-lab.git`.
  Les réglages d'affichage gardés par le navigateur (thème, volets) repartent de leurs valeurs
  par défaut : leurs clés passent de `wavestack.*` à `harness_lab.*`.
