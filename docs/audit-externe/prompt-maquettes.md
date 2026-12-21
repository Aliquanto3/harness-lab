# Maquettes du parcours corrigé : prompt pour les agents auditeurs

Ce fichier se donne tel quel aux agents qui ont audité HarnessLab le 2026-12-19 (Antigravity, Codex, Mistral Vibe, Claude Code), dans une **nouvelle session** de chaque agent, avec le même modèle que pour l'audit. Il a été préparé avec Claude Code le 2026-12-19.

Chaque agent dessine une maquette HTML du parcours qu'il imagine une fois les corrections appliquées. Il part de la consolidation commune, pas de son seul rapport, et dessine les mêmes écrans que les autres. Claude Code réunit ensuite les maquettes dans une page de comparaison. Anaël s'en sert pour trancher les décisions 1 à 3 de la consolidation.

---

## Le prompt (à copier à partir d'ici)

**HarnessLab** est un démonstrateur pédagogique local qui montre, brique par brique, ce qu'un harnais ajoute à un LLM. Il a été audité le 2026-12-19 par quatre agents de code, dont le tien avec le même modèle. Les quatre audits ont été consolidés dans `docs/audit-externe/consolidation-2026-12-19.md`.

Ta mission : dessiner une **maquette HTML statique** du parcours de l'apprenant tel que tu l'imagines une fois les corrections appliquées. Le responsable du projet, Anaël, doit pouvoir s'y projeter et comparer ta vision à celle des autres auditeurs, écran par écran.

### Règles
- **Lecture seule.** Ne modifie aucun fichier du dépôt. Tu crées un seul fichier, ta maquette. Ni commit, ni branche, ni PR.
- **Rien vers l'extérieur.** Pas de police ni de bibliothèque chargée depuis Internet, pas d'image distante, pas d'appel réseau dans la maquette. Pas de téléchargement de modèle.
- **Un seul agent pour dessiner.** Des sous-agents peuvent lire et chercher pour toi, mais un seul agent dessine tous les écrans : la maquette doit avoir un style cohérent.
- **Base commune.** Pars de la consolidation, pas de ton rapport. Tu peux t'écarter de la consolidation au plus une fois par écran. Chaque écart est signalé comme tel, avec sa raison (voir « Annotations »). C'est là que ton regard indépendant compte.

### Ce qu'il faut lire, et seulement cela
Pour limiter le temps et le coût, lis dans cet ordre et n'ouvre pas le reste du dépôt sans raison :

1. `docs/audit-externe/consolidation-2026-12-19.md`, en entier : constats retenus (§ 3), écartés (§ 4), réponses aux questions (§ 6), lots (§ 7), décisions (§ 8).
2. `src/harness_lab/web/static/tokens.css` (les couleurs, espacements et tailles de l'application, environ 280 lignes) et `fonts.css`.
3. La structure de quatre pages, sans leur JavaScript : `src/harness_lab/web/static/index.html` (Harnais), `diagnostic.html` (Modèles), `rag.html`, `security.html`.
4. Les textes dont tu as besoin, par recherche ciblée, dans `content/ui.yaml`, `content/scenarios.yaml` (scénarios `bare_llm` et `hooks`), `content/bricks/*.yaml`. Ne lis pas `app.js` en entier (plus de 7 000 lignes).
5. Facultatif : le rapport de ton agent dans `docs/audit-externe/rapports/`, pour retrouver le détail d'un constat dont la consolidation garde l'identifiant d'origine. Pas pour en repartir.
6. Pour voir l'existant, seulement les captures de `tools/e2e/screenshots/` datées du 2026-12-19 (17 fichiers). Les plus anciennes montrent une marque et des couleurs qui n'existent plus.

Facultatif : lancer l'application avec le faux modèle, comme pour l'audit (`uv run python tools/e2e/stack.py`, puis « Faux fournisseur (e2e) » sur la page Modèles). Si une instance de HarnessLab tourne déjà sur le poste, utilise `uv run --no-sync python tools/e2e/stack.py`, et n'arrête aucun processus que tu n'as pas lancé.

### Le cadre fixé pour tous
- **Public** : un salarié non spécialiste qui apprend seul, et un formateur qui projette en salle. C'est l'option B de la décision 1 de la consolidation : l'apprenant autonome s'ajoute au formateur, sans version complète pour enfant. Une petite place pour l'enfant accompagné est bienvenue, par exemple le scénario « Expliquer simplement ».
- **Taille** : chaque écran est dessiné dans un cadre de **1280 × 720 pixels**, la taille où l'application casse aujourd'hui. Tout doit y tenir, sans texte tronqué ni bouton coupé.
- **Langue** : français. Vouvoiement de l'apprenant.
- **Charte** : les couleurs et tailles de `tokens.css`, à recopier dans un bloc `<style>`. Thème sombre par défaut, avec une bascule vers le thème clair. Polices : Sora pour les titres, Atkinson Hyperlegible pour le texte, JetBrains Mono pour le code. Tu peux lier `../../../src/harness_lab/web/static/fonts.css` (polices locales du dépôt) avec une police système de repli.
- **Règles d'interface déjà en vigueur, à respecter** :
  - aucune fenêtre par-dessus la zone de démonstration (Harnais) ; l'avertissement cloud de la page Modèles est la seule fenêtre modale ;
  - une information n'est jamais donnée au seul survol : la raison d'un bouton grisé s'écrit en clair ;
  - pas d'émoji, pas de « ! » ;
  - nommer qui décide : le modèle, le harnais ou l'utilisateur.
- **Décisions déjà prises, à ne pas contredire** (détail au § 4 de la consolidation) :
  - le pointillé marque tout ce qui passe par le réseau ;
  - les prompts suggérés peuvent nommer l'outil attendu ;
  - pas de refonte de la mémoire globale ;
  - pas de démonstration A2A ni de routeur de modèles (prévus en V2) ;
  - pas de tuteur IA qui clique à la place de l'apprenant.
- **Noms réels** : garde les noms des briques, des scénarios, des onglets et des boutons existants. Change un nom seulement si un constat le demande (par exemple K-11), et dis-le dans l'annotation.

### Les écrans à dessiner
Les mêmes pour tous, dans cet ordre. Chaque écran est un **état figé** de l'interface, pas une application qui marche.

| N° | Écran | Ce qu'il doit montrer | Constats concernés |
|---|---|---|---|
| 1 | **Modèles, premier lancement** | La page d'arrivée d'un nouveau poste : une phrase d'accueil, le premier geste, un modèle local marqué « pour débuter », le plafond de dépense expliqué par son sens. Variante 1b : l'avertissement « Ce modèle tourne hors de votre poste », avec le focus sur « Annuler ». | Mo-01, Mo-02, Mo-03, Mo-04 |
| 2 | **Harnais, à l'arrivée** | Le modèle est actif, aucun scénario n'est choisi. Le point d'entrée « Commencez ici », intégré à la page sans fenêtre par-dessus. Les textes vides justes. Les boutons grisés avec leur raison écrite. La barre du bas entière. | H-02, H-03, K-02, H-05, K-06 |
| 3 | **Harnais, scénario « LLM nu » après le premier tour** | La consigne visible (dis quelle option de la décision 2 tu dessines), la question « Quelle heure est-il ? » et la réponse lisibles, le contexte LLM lisible au module 1, un lien vers le glossaire, un pont vers l'atelier LLM, l'en-tête de la Vue humain compact. | H-01, H-04, H-05, H-09, H-17, K-12 |
| 3p | **Le même écran en mode projection**, toujours en 1280 × 720 | Ce que voit la salle au fond de la pièce. | H-06, K-03 |
| 4 | **Harnais, un moment de sécurité vécue** | Un scénario du futur module Sécurité, par exemple un document piégé lu par un outil, ou un garde-fou qui bloque. La carte de validation humaine, avec « Refuser » mis en avant. Le Journal qui compte le blocage. | H-08, H-14, S-09, K-10 |
| 5 | **Atelier RAG, chemin conseillé** | L'onglet « Construire » avec le chemin numéroté des sous-onglets, une introduction courte en français, une ligne « À faire ici ». Dans un coin de l'annotation, comment s'ouvrirait « Évaluer ». | R-01, R-02, R-03 |
| 6 | **Page Sécurité, à remplir** | La page à l'arrivée, qui dit quoi lancer pour la remplir ; la matrice des risques avec des couleurs d'état distinctes (dis quelle option de la décision 3 tu dessines) ; un repère daté de l'AI Act et de l'OWASP ; un ton pour le salarié, pas pour le consultant. | S-01, S-06, S-07, S-08, K-05 |

Tu peux ajouter un écran 7 de ton choix, s'il montre une idée qui te semble manquer au parcours. Il doit être signalé comme ajout.

### Annotations
À côté de chaque écran, hors du cadre de 1280 × 720, une note courte :

- **Ce que l'apprenant fait ici** : une phrase.
- **Ce qui change par rapport à aujourd'hui** : cinq puces au plus.
- **Constats corrigés** : leurs numéros dans la consolidation (H-01, R-01…).
- **Décision illustrée** : le numéro et l'option de la consolidation (« décision 2, option b »), le cas échéant.
- **Écart assumé** : aucun, ou un seul, avec sa raison en une ou deux phrases.

### Format du fichier (obligatoire, pour la comparaison)
- **Chemin** : `docs/audit-externe/maquettes/<agent>-<modèle>-<AAAA-MM-JJ>.html`, avec les mêmes noms que les rapports (par exemple `codex-gpt-6-2026-12-20.html`). Crée le dossier s'il n'existe pas.
- **Un seul fichier HTML autonome**, moins de 300 Ko. SVG en ligne autorisé, pas d'image extérieure. Du JavaScript seulement pour changer d'écran, de thème et de variante.
- **En tête du fichier**, un bloc visible : agent, modèle et version, date, temps passé et coût s'ils sont connus, application lancée ou non, et « Ce que je n'ai pas pu représenter ».
- **Navigation** : boutons « Écran précédent » et « Écran suivant », flèches du clavier, liste des écrans.
- **Adresses directes** : `…html#ecran-3` ouvre directement l'écran 3, et de même pour `#ecran-1`, `#ecran-1b`, `#ecran-2`, `#ecran-3p`, `#ecran-4`, `#ecran-5`, `#ecran-6`, `#ecran-7`.
- **Cadre seul** : avec `?cadre=1` dans l'adresse (par exemple `…html?cadre=1#ecran-3`), la page n'affiche que le cadre de 1280 × 720, sans annotations ni navigation. La page de comparaison en a besoin.
- **Thème** : `?theme=clair` ouvre en thème clair.
- **Accessibilité de base** : `lang="fr"`, de vrais `<button>`, un focus visible.

Écris les textes en français, en langage clair. La maquette sera regardée par le responsable du projet, pas seulement par des développeurs.

---

## Après les maquettes (pour Claude Code)

Réunir les maquettes de `docs/audit-externe/maquettes/` dans une page de comparaison, `docs/audit-externe/maquettes/comparaison-<date>.html` :

- **Vérifier chaque maquette** : écrans demandés présents, adresses `#ecran-N` et `?cadre=1` qui marchent, aucune ressource en ligne, rien de tronqué dans le cadre de 1280 × 720.
- **Une section par écran** : les maquettes côte à côte, en cadre seul, avec leurs annotations résumées.
- **Un tableau des choix** : l'option dessinée par chaque agent pour les décisions 1 à 3, et les écarts assumés, avec leur raison.
- **Ce qui converge et ce qui diverge**, écran par écran, en comptant les familles. Le rapport et la maquette de Claude Code valent contrôle interne : ils n'entrent pas dans le décompte.
- **Mettre à jour les recommandations** des décisions 1 à 3 de la consolidation si les maquettes changent l'analyse, et le dire.

Proposer ensuite de publier la page de comparaison pour qu'Anaël la consulte, sans la publier d'office.
