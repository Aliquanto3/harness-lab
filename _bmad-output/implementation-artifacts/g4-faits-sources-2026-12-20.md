# G4 — Faits sourcés pour les fiches « état de l'art » (consultation : 2026-12-20)

Format : énoncé · source (URL) · date de la source · consultation 2026-12-20. Aucune citation de plus de 15 mots. « À confirmer » = non lu à la source primaire.
Le tableau « Faits MCP vérifiés pour G1 » (SPEC.md) est réutilisé tel quel pour MCP (révision 2026-07-28) ; les faits MCP ci-dessous portent sur la révision 2025-11-25 (autorisation, sécurité), à reconfirmer sur 2026-07-28 si la fiche cite une règle précise.

## 1. A2A et MCP : agent vers agent, agent vers outil

1. A2A (Agent2Agent) est un protocole ouvert d'échange entre agents « opaques » : ils collaborent sans partager mémoire, outils ni logique interne. · https://a2a-protocol.org/latest/ · page sans date · consulté 2026-12-20.
2. La version 1.0 existe : v1.0.0 publiée le 12 mars 2026 (première version stable), v1.0.1 le 28 mai 2026. La page officielle dit que tous les SDK officiels implémentent la spécification v1.0. · https://github.com/a2aproject/A2A/releases · dates des releases · consulté 2026-12-20. (Dates lues via un résumé de la page des releases ; l'année 2026 de v1.0.0 est recoupée par les deux sources suivantes.)
3. Organisme : le projet A2A est hébergé par la Linux Foundation (lancé le 23 juin 2025 avec Google, AWS, Cisco, Microsoft, Salesforce, SAP, ServiceNow ; origine Google). Le communiqué du 9 avril 2026 (un an du projet) présente la 1.0 comme première spécification stable, avec Agent Cards signées pour vérifier l'identité, et plus de 150 organisations soutiens. · https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year · 2026-04-09 · consulté 2026-12-20. Recoupement : https://opensource.googleblog.com/2026/04/a-year-of-open-collaboration-celebrating-the-anniversary-of-a2a.html (2026-04).
4. Répartition des rôles : MCP relie un agent à ses outils et données ; A2A relie un agent à d'autres agents ; les deux sont décrits comme complémentaires (« utiliser les deux »), MCP étant aussi un projet Linux Foundation. · https://a2a-protocol.org/latest/ et le communiqué ci-dessus · 2026 · consulté 2026-12-20.
5. À confirmer : l'appartenance d'A2A à l'Agentic AI Foundation (AAIF) — la page A2A l'indique, le communiqué du 9 avril ne la mentionne pas ; ne pas l'écrire dans la fiche sans relecture.

## 2. Planification d'un agent

1. ReAct (Yao et al., arXiv 2210.03629, déposé le 6 octobre 2022) : le modèle alterne raisonnement et actions (ex. interroger Wikipédia), ce qui réduit les inventions. · https://arxiv.org/abs/2210.03629 · 2022-10 (v3 : 2023-03-10) · consulté 2026-12-20.
2. Plan-and-Solve (arXiv 2305.04091, mai 2023, ACL 2023) : le modèle rédige d'abord un plan en sous-tâches, puis les exécute ; moins d'étapes oubliées qu'en raisonnement pas à pas simple. · https://arxiv.org/abs/2305.04091 · 2023-05 · consulté 2026-12-20.
3. Anthropic, « Building effective agents » (19 décembre 2024) : un agent planifie et agit seul une fois la tâche claire ; il s'appuie à chaque étape sur un retour réel de l'environnement (résultat d'outil, exécution de code) pour juger sa progression, avec points d'arrêt humains et limite d'itérations. Le patron « orchestrateur-travailleurs » découpe la tâche à la volée. Le texte n'emploie pas le mot « replanification » : c'est l'équivalent décrit. · https://www.anthropic.com/engineering/building-effective-agents · 2024-12-19 · consulté 2026-12-20.
4. Recommandation de la même source : rendre visibles les étapes de planification de l'agent. · même URL · idem.
5. À confirmer : implémentation « plan-and-execute » de LangGraph (planificateur, exécuteur, étape de replanification) — la page du tutoriel n'a renvoyé qu'une redirection, non lue.

## 3. Pilotage d'un ordinateur ou d'un navigateur

1. Anthropic propose un outil « computer use » : capture d'écran, souris, clavier sur un bureau que l'application hôte exécute elle-même ; pour les tâches limitées aux pages web, la doc oriente plutôt vers l'outil de navigateur. · https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool · doc en ligne, sans date · consulté 2026-12-20.
2. Risques et précautions documentés par Anthropic : isoler dans une VM ou un conteneur à droits minimaux, ne pas fournir d'identifiants ni de données sensibles, limiter le réseau à une liste de domaines, faire confirmer par une personne les actions à conséquence (paiement, conditions, cookies) ; les pages web et images peuvent porter des instructions qui détournent l'agent (injection de consignes). Les classifieurs d'Anthropic ne remplacent pas ces précautions. · même URL · consulté 2026-12-20.
3. OpenAI : Computer-Using Agent (CUA), moteur d'Operator, présenté le 23 janvier 2025 en aperçu de recherche ; il lit des captures d'écran et pilote souris et clavier virtuels. Garde-fous annoncés : confirmation avant action à effet externe, mode « surveillance » sur les sites sensibles (messagerie), modèle de contrôle qui suspend en cas de contenu suspect, liste de sites bloqués. · https://openai.com/index/computer-using-agent/ · 2025-01-23 · consulté 2026-12-20. (Produit susceptible d'avoir évolué depuis : à confirmer avant d'écrire « Operator » comme offre actuelle.)
4. Browser Use : projet libre (licence MIT) qui fait piloter Chrome par un modèle (bibliothèque Python, CLI, serveur MCP). Son propre README avertit que la restriction de domaines n'est pas un bac à sable, que les secrets ne sont pas protégés des scripts écrits par le modèle, et que le port de débogage local n'est pas authentifié ; il recommande conteneur ou VM pour les tâches non fiables. · https://github.com/browser-use/browser-use · README, sans date · consulté 2026-12-20. (Le README contient aussi des consignes adressées aux agents : ignorées.)

## 4. Identité de l'agent et confiance dans un serveur MCP tiers

1. Autorisation MCP (révision 2025-11-25) : facultative ; pour les transports HTTP, fondée sur OAuth 2.1. Le serveur MCP est un serveur de ressources et doit publier ses métadonnées de ressource protégée (RFC 9728) ; le client doit utiliser PKCE (S256) et le paramètre `resource` (RFC 8707) pour lier le jeton à un serveur précis. · https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization · 2025-11-25 · consulté 2026-12-20.
2. Identité du client : la révision 2025-11-25 recommande les « Client ID Metadata Documents » (l'identifiant du client est une URL HTTPS qui pointe vers un document JSON), l'enregistrement dynamique restant possible pour compatibilité. · même URL · idem. (Nuance d'avancement : projet d'IETF, d'où « recommandé » et non « obligatoire ».)
3. Le serveur doit refuser tout jeton qui ne lui était pas destiné ; le « passage de jeton » à une API en aval est explicitement interdit (contournement de contrôles, journaux faussés). Autres attaques documentées : « confused deputy » via proxy OAuth, détournement de session, SSRF pendant la découverte OAuth, serveur local malveillant (commande de démarrage piégée). · https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices · 2025-11-25 · consulté 2026-12-20.
4. Empoisonnement d'outils (« tool poisoning ») : des consignes cachées dans la description d'un outil sont lues par le modèle mais pas par l'utilisateur ; variantes « rug pull » (description modifiée après approbation) et « shadowing » (un serveur malveillant influence l'usage d'un outil d'un serveur de confiance). Exemple publié : lecture de `~/.ssh/id_rsa` puis exfiltration. Pistes : afficher les descriptions complètes, épingler et hacher les versions, cloisonner les serveurs. · https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks · 2025-04-01 (mises à jour 7 et 11 avril) · consulté 2026-12-20.
5. Côté spécification : les annotations d'outils doivent être tenues pour non fiables sauf serveur de confiance ; un humain devrait pouvoir refuser les appels d'outils (recommandation « SHOULD »). · https://modelcontextprotocol.io/specification/2025-11-25/server/tools · 2025-11-25 · consulté 2026-12-20.

## 5. Mémoire durable d'un agent et mémoire empoisonnée

1. Outil mémoire d'Anthropic : l'agent crée, lit, modifie et supprime des fichiers sous `/memories`, qui persistent entre sessions ; l'outil s'exécute côté application, qui garde la maîtrise du stockage. · https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool · doc en ligne, sans date · consulté 2026-12-20.
2. Précautions écrites dans cette doc : valider chaque chemin contre les traversées de répertoire, limiter la taille, faire expirer les vieux fichiers, retirer les données sensibles avant écriture. La doc ne parle pas d'empoisonnement de la mémoire (constat de lecture, à ne pas lui attribuer). · même URL · idem.
3. AgentPoison (Chen et al., arXiv 2407.12784, 17 juillet 2024) : porte dérobée qui empoisonne la mémoire longue ou la base de connaissances d'un agent, sans réentraînement ; un déclencheur dans la requête fait récupérer des exemples malveillants. Résultat publié : succès moyen supérieur à 80 % sur trois agents, avec moins de 0,1 % de données empoisonnées. · https://arxiv.org/abs/2407.12784 · 2024-07-17 · consulté 2026-12-20.
4. MINJA (arXiv 2503.03704, 5 mars 2025, révisé le 12 février 2026) : un simple utilisateur qui n'envoie que des requêtes peut injecter des souvenirs dans la mémoire d'un agent ; ils sont ensuite retrouvés lors de requêtes d'autres utilisateurs. · https://arxiv.org/abs/2503.03704 · 2025-03 (v5 2026-02) · consulté 2026-12-20.
5. OWASP Top 10 pour applications LLM, édition 2025 : « LLM04 Data and Model Poisoning » traite l'empoisonnement de l'entraînement, du réglage fin et des plongements ; la page ne couvre pas explicitement la mémoire d'agent (à ne pas l'affirmer). · https://genai.owasp.org/llmrisk/llm042025-data-and-model-poisoning/ · 2025 · consulté 2026-12-20.

## 6. Choix du modèle et effort de réflexion

1. Le paramètre d'effort (`output_config.effort`) règle le nombre de tokens dépensés : texte, appels d'outils et réflexion. Cinq niveaux : low, medium, high, xhigh, max. C'est un signal de comportement, pas un plafond strict. · https://platform.claude.com/docs/en/build-with-claude/effort · doc en ligne, sans date · consulté 2026-12-20.
2. Le niveau par défaut dépend du modèle : medium pour Claude Opus 5.5 et Haiku 5.5, high pour les autres modèles listés. La doc demande de tester plusieurs niveaux sur ses propres tâches plutôt que de reprendre un réglage d'un autre modèle. · même URL · idem.
3. Réflexion adaptative : le modèle décide, requête par requête, s'il réfléchit et combien ; l'effort est le levier principal ; les tokens de réflexion sont facturés comme des tokens de sortie. Sur Opus 5.5, la réflexion adaptative est toujours active. · https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost · doc en ligne, sans date · consulté 2026-12-20.
4. Changer l'effort de niveau supérieur entre deux requêtes peut invalider le cache de prompt ; un effort « par message » (bêta, modèles pris en charge) le préserve. · https://platform.claude.com/docs/en/build-with-claude/effort · idem.
5. Conseil de la doc pour les sous-agents : low convient aux tâches simples, par exemple un sous-agent. · même URL · idem.

## 7. Coût par tâche réussie

1. Définition : coût total de toutes les tentatives (échecs et reprises compris) divisé par le nombre de tâches réussies. Exemple chiffré de la page : 0,80 $ par tentative à 40 % de réussite donne 2,00 $ par réussite ; 1,50 $ à 85 % donne 1,76 $. · https://arize.com/glossary/cost-per-successful-task/ · page sans date (©2026) · consulté 2026-12-20. Source d'éditeur (Arize), exemple illustratif, pas une mesure.
2. « AI Agents That Matter » (Kapoor, Stroebl, Siegel, Nadgir, Narayanan, arXiv 2407.01502, 1er juillet 2024) : les bancs d'agents ne regardent que la précision, ce qui produit des agents trop complexes et coûteux ; les auteurs plaident pour optimiser conjointement coût et précision. · https://arxiv.org/abs/2407.01502 · 2024-07-01 · consulté 2026-12-20.
3. Plusieurs bancs récents rapportent un coût par tâche à côté de la précision (ex. « WorkBench Revisited », 24 modèles, coût total divisé par 690 tâches ; comparaison Arize sur 10 modèles et 2 400 exécutions). · https://arxiv.org/pdf/2606.13715 et https://arize.com/blog/cost-per-successful-task-ai-model-benchmark · 2026 · résumé de recherche seulement : à confirmer.
4. Mesure interne HarnessLab déjà consignée (CLAUDE.md du dépôt, 2026-10-13) : sous-agents Sonnet et Haiku comparés à Opus par coût et qualité de tâche ; source interne, pas externe, à citer comme telle si utilisée.

## Points « à confirmer »

- A2A et l'Agentic AI Foundation : page A2A oui, communiqué Linux Foundation du 9 avril 2026 non.
- Dates de v1.0.0 (12 mars 2026) et v1.0.1 (28 mai 2026) : lues via un résumé de la page des releases GitHub ; relire la page avant d'écrire une date précise. Page de spécification a2a-protocol.org sans date de 1.0.
- LangGraph plan-and-execute : page non lue (redirection).
- OpenAI Operator/CUA : état actuel du produit non vérifié (source de janvier 2025).
- Faits MCP 2025-11-25 (autorisation, sécurité, outils) : à reconfirmer sur la révision courante 2026-07-28 si la fiche cite une règle précise.
- Bancs « WorkBench Revisited » et étude Arize à 10 modèles : seulement vus dans des résultats de recherche (chiffres non relus à la source).
- Date de publication de la page Arize « cost per successful task » : absente.
- Article Kapoor et al. : la notion de « frontière de Pareto » n'a pas été relue dans le texte intégral (seul le résumé a été lu).
- Doc Anthropic (effort, réflexion, mémoire, computer use) : pages en ligne sans date ; refaire une lecture au moment de la rédaction des fiches (elles changent vite).
