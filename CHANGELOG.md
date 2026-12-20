# Changelog

## Non publié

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
