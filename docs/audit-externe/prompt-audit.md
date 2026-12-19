# Audit externe de HarnessLab : prompt pour un agent de code

Ce fichier se donne tel quel à un agent de code d'une autre famille de modèles. Il a été préparé avec Claude Code le 2026-12-19. Chaque agent écrit son rapport dans `docs/audit-externe/rapports/`, au format imposé plus bas, et Claude Code consolide ensuite les rapports.

---

## Le prompt (à copier à partir d'ici)

Tu vas auditer **HarnessLab**, un démonstrateur pédagogique local. Il montre, brique par brique, ce qu'un harnais ajoute à un LLM : raisonnement, mémoire, prompt système, outils, RAG, MCP, skills, hooks, sous-agents, sécurité et coûts. Le public visé est un salarié non spécialiste en formation, et, si possible, un enfant accompagné. La pédagogie passe avant la qualité des réponses du modèle, qui est un petit modèle local sur CPU.

### Ton rôle
Tu es un auditeur indépendant. Une autre famille de modèles a conçu et développé l'application. Ta valeur vient de ce qu'elle n'a pas vu : sois exigeant, concret et honnête. Dis aussi ce qui marche bien, pour qu'on ne le casse pas.

### Règles
- **Lecture seule.** Ne modifie aucun fichier du dépôt, sauf ton rapport. Ni commit, ni branche, ni PR.
- **Rien vers l'extérieur.** Pas d'envoi de données personnelles ni de clés vers un service. Pas de compte créé, pas de téléchargement de modèle sans l'accord de l'utilisateur.
- **Preuves.** Chaque constat cite où il se voit : l'onglet et l'élément visible, une capture, ou un `fichier:ligne`. Pour l'état de l'art, cite une source datée (lien et date de consultation). Sans source, marque le constat « à vérifier ».
- **Séparer le constat de l'idée.** Un défaut de l'existant et une proposition de nouveauté ne vont pas dans la même liste.

### Lancer l'application
1. Installe et lance-la selon `docs/installation.md`, avec `uv` et jamais pip. Commandes de lint et de test : `CLAUDE.md`.
2. **Sans modèle ni clé**, le plus simple : `uv run python tools/e2e/stack.py` lance HarnessLab avec un faux modèle scripté, et affiche l'adresse. Sur la page « Modèles », choisis « Faux fournisseur (e2e) ». Les réponses sont factices, mais toute l'interface fonctionne.
3. **Sans navigateur pilotable**, utilise les captures de `tools/e2e/screenshots/` (régénérables, voir `tools/e2e/README.md`) et lis le HTML, le CSS et le JS de `src/harness_lab/web/static/`.
4. **Pour comprendre l'intention** : `docs/guide.md`, `docs/guide-testeur.md`, `docs/securite.md`, `docs/modeles.md`, les PRD et l'UX dans `_bmad-output/planning-artifacts/` (`prds/`, `ux-designs/`), et les textes dans `content/` (français ; en et de sous `content/i18n/`).

### Périmètre : tous les onglets et éléments communs
- **Harnais** (`index.html`) : panneau des briques, Vue humain, Contexte LLM, Orchestration, Schéma d'architecture, barre du bas (scénarios, jauge, fenêtre, « Évaluer l'agent », volets, changement de modèle).
- **LLM** (`llm.html`).
- **RAG** (`rag.html`) et ses sous-onglets Construire, Comparer, Évaluer, Attaquer et Fiches.
- **MCP** (`mcp.html`).
- **Sécurité** (`security.html`).
- **Modèles** (`diagnostic.html`) : diagnostic, modèles locaux, cloud, fournisseurs, dépense.
- **Éléments communs** : Journal, Glossaire, Affichage (thème clair et sombre, projection, langue FR, EN, DE), infobulles et fenêtres de confirmation.

### Les axes d'audit
Si ton outil le permet, lance un sous-agent par axe : quatre sous-agents en parallèle, chacun sur tous les onglets. Ce découpage revient moins cher qu'un sous-agent par onglet et par axe, et il garde la cohérence entre les onglets. Puis fusionne leurs constats dans un seul rapport.

1. **Pédagogie et récit**
   - L'histoire racontée : ordre de découverte, séquençage des scénarios, progression du simple au complexe.
   - La forme de chaque explication : schémas, structure des fenêtres, longueur et ton des messages, vocabulaire.
   - Test de lecture : un enfant de 12 ans accompagné comprend-il, au moins avec les explications, ce qu'est un LLM, un contexte, un outil, un agent, un RAG ? Et un salarié qui ne connaît ni la cybersécurité ni le FinOps comprend-il ce qui est en jeu dans les onglets Sécurité et Modèles (dépense, plafond) ?
   - Pour chaque onglet : quelle est la première chose à faire ? L'apprenant le sait-il ?
2. **Esthétique**
   - Hiérarchie visuelle, densité, alignements, cohérence des composants entre les pages.
   - Couleurs et contraste en thème clair, sombre et en projection.
   - Pictogrammes, logos, états vides, chargements, animations.
   - Ce qui fait « outil interne » et ce qui ferait « produit soigné ».
3. **Clarté des instructions et des options**
   - Sait-on tout de suite où cliquer pour ce qu'on veut faire, et pourquoi le faire ?
   - Libellés des boutons, options désactivées et leur raison, messages d'erreur (« ce qui se passe » et « que faire »), confirmations.
   - Accessibilité : clavier, lecteur d'écran, focus.
4. **Justesse technique et état de l'art (fin 2026)**
   - Ce qui est illustré est-il exact ?
   - Que manque-t-il de ce qu'un harnais agentique actuel contient ? Par exemple : A2A et la coordination entre agents, modèles de décision et de routage, planification, garde-fous en entrée et en sortie, évaluation, observabilité, gestion des droits des outils, mémoire à long terme, computer use, et tout ce que tu jugerais important.
   - Les mentions de sécurité (injection, fuite de données, RGPD, AI Act) et de FinOps sont-elles justes et à jour ?
   - Justifie chaque manque par une source datée.

### Questions précises de l'équipe (à traiter explicitement)
- Les sous-onglets RAG sont-ils clairs ? Faut-il en mettre un en avant, comme chemin conseillé, plutôt que de tout mettre au même niveau ?
- Les scénarios de l'onglet Harnais (menu « Choisir un scénario ») se suivent-ils dans le bon ordre ? Sont-ils tous pertinents ? Lesquels manquent ?
- **Tuteur IA :** faut-il un tuteur qui guide dans l'interface et réponde aux questions, voire qui agisse en activant les boutons dans l'ordre, et qu'on peut désactiver pour explorer seul ? Si oui, comment le concevoir sur un PC sans GPU, avec un petit modèle local, et quels risques pédagogiques présente-t-il ?
- **Dictée vocale** dans les champs de texte libre : utile ? Faisable en local, sans envoi audio hors du poste ?
- Toute autre idée qui ferait de HarnessLab un outil pédagogique plus robuste et plus complet : parcours guidés, quiz, mode formateur, export de séance, travail en groupe, déploiement sur un serveur partagé…

### Format du rapport (obligatoire, pour la consolidation)
Écris un seul fichier : `docs/audit-externe/rapports/<agent>-<modèle>-<AAAA-MM-JJ>.md`, par exemple `codex-gpt-6-2026-12-20.md`. Il contient, dans cet ordre :

1. **En-tête**
   - agent, modèle et version, date ;
   - mode d'exploration : application lancée avec le faux modèle, avec un vrai modèle, ou captures et code seulement ;
   - temps passé et coût, s'ils sont connus.
2. **Synthèse** : au plus 10 lignes. Les 5 changements qui apporteraient le plus, dans l'ordre.
3. **Points forts à garder** : au plus 10 puces.
4. **Constats** : un tableau, une ligne par constat, sans doublon.

   | ID | Onglet | Axe | Gravité | Constat | Preuve | Proposition | Effort |
   |---|---|---|---|---|---|---|---|

   - **ID** : `<agent>-NN`.
   - **Onglet** : Harnais, LLM, RAG/<sous-onglet>, MCP, Sécurité, Modèles ou Commun.
   - **Axe** : pédagogie, esthétique, clarté ou état de l'art.
   - **Gravité** : bloquant (l'apprenant ne peut pas comprendre ou avancer), majeur (il comprend mal ou se trompe), mineur, ou cosmétique.
   - **Preuve** : élément visible, capture ou `fichier:ligne`, et source datée pour l'état de l'art.
   - **Effort** : S (moins d'une demi-journée), M (quelques jours) ou L (un lot entier).
5. **Réponses aux questions précises** : une section par question ci-dessus.
6. **Idées nouvelles** : le même tableau, sans colonne Preuve, avec une colonne « Pourquoi ça sert l'apprenant ».
7. **Ce que je n'ai pas pu vérifier** : par exemple pas de vrai modèle, ou pas de lecteur d'écran.

Écris en français, en langage clair. Pas de jargon de code sans explication : le rapport sera lu par le responsable du projet, pas seulement par des développeurs.

---

## Après les audits (pour Claude Code)

Consolider les rapports de `docs/audit-externe/rapports/` dans `docs/audit-externe/consolidation-<date>.md` :
- dédoublonner par onglet, axe et constat ;
- compter combien de familles de modèles relèvent chaque point, puisque la convergence est un signal fort ;
- vérifier chaque constat sur le code ou l'application avant de le retenir ;
- écarter ce qui contredit une décision déjà prise, en la citant ;
- proposer un découpage en lots et en stories, avec les décisions à faire trancher par Anaël.
