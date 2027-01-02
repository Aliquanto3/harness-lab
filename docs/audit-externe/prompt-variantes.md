# Variantes des options à trancher : prompts pour les agents auditeurs

Préparé avec Claude Code le 2026-12-19, après la comparaison des maquettes (`docs/audit-externe/maquettes/comparaison-2026-12-19.html`).

**Pourquoi.** Dans la première série, les quatre agents ont dessiné l'option recommandée par la consolidation pour les décisions 1, 2 et 3. Leur accord ne dit donc rien des autres options. Cette fois, chaque agent dessine **toutes les options** de chaque décision visible à l'écran, sur le même écran et dans son propre style. Tu peux alors comparer les options entre elles chez un même agent, puis d'un agent à l'autre.

**Comment.** Donne à chaque agent **son prompt** de la section suivante, dans une **nouvelle session**, avec le même modèle que pour l'audit. Le prompt est court : il renvoie à la « Consigne commune » plus bas, que l'agent lit lui-même dans le dépôt. Chaque agent dessine 10 écrans communs, plus 2 ou 3 sur une décision qui lui est propre, pour couvrir les décisions 4, 6, 7 et 8 sans les faire dessiner quatre fois.

---

## Prompts à copier, un par agent

### Antigravity (Gemini Helium, même réglage que pour l'audit)

```
Tu es Antigravity. Ton agent a dessiné la maquette docs/audit-externe/maquettes/antigravity-gemini-helium-xhigh-2026-12-19.html : pars de ce fichier pour garder le même style.
Lis docs/audit-externe/prompt-variantes.md, section « Consigne commune », et suis-la.
Ta part propre :
- Décision en plus : la 4 (le tuteur IA), options a, b et c, adresses #d4-a, #d4-b, #d4-c (détail dans la consigne commune).
- Rien à corriger de ta première maquette.
Ton fichier : docs/audit-externe/maquettes/variantes/antigravity-gemini-helium-xhigh-<AAAA-MM-JJ>.html
```

### Codex (GPT-6)

```
Tu es Codex. Ton agent a dessiné la maquette docs/audit-externe/maquettes/codex-gpt-6-2026-12-19.html : pars de ce fichier pour garder le même style.
Lis docs/audit-externe/prompt-variantes.md, section « Consigne commune », et suis-la.
Ta part propre :
- Décision en plus : la 8 (mode formateur et export de séance), options a et b, adresses #d8-a, #d8-b. L'option c (« rien ») est ta maquette actuelle : pas d'écran.
- Trois corrections par rapport à ta première maquette :
  1. Remets les volets Orchestration et Schéma d'architecture dans le Harnais. L'UX les veut masquables mais présents (_bmad-output/planning-artifacts/ux-designs/ux-agentic-harness-training-demo-2026-09-22/EXPERIENCE.md, lignes 41 à 67).
  2. Ouvre la maquette en thème sombre quel que soit le réglage du système ; seul ?theme=clair ouvre le thème clair.
  3. Les garde-fous ne lisent pas le contenu d'un document lu par un outil (constat S-02) : c'est le hook H1 qui bloque la lecture du fichier confidentiel.
Ton fichier : docs/audit-externe/maquettes/variantes/codex-gpt-6-<AAAA-MM-JJ>.html
```

### Mistral Vibe (Mistral Large 4.0)

```
Tu es Mistral Vibe. Ton agent a dessiné la maquette docs/audit-externe/maquettes/mistral-vibe-mistral-large-4-0-2026-12-19.html : pars de ce fichier pour garder le même style.
Lis docs/audit-externe/prompt-variantes.md, section « Consigne commune », et suis-la.
Ta part propre :
- Décision en plus : la 6 (l'ordre du programme), options a et b, adresses #d6-a, #d6-b. Pour l'ordre actuel des modules, lis seulement les titres et modules de content/scenarios.yaml et les durées de docs/guide.md.
- Deux corrections par rapport à ta première maquette :
  1. En projection, l'étiquette « Prompt système » est coupée (« Prompt systè… ») : rien ne doit être tronqué.
  2. L'Omnibus de l'AI Act n'est plus « en discussion » : il est en vigueur depuis le 27 juillet 2026 (faits vérifiés dans la consigne commune).
Ton fichier : docs/audit-externe/maquettes/variantes/mistral-vibe-mistral-large-4-0-<AAAA-MM-JJ>.html
```

### Claude Code (Claude Fable 5.2), contrôle interne

```
Tu es Claude Code. Ton agent a dessiné la maquette docs/audit-externe/maquettes/claude-code-fable-5-2-2026-12-19.html : pars de ce fichier pour garder le même style. Ta maquette vaut contrôle interne (même famille que le concepteur).
Lis docs/audit-externe/prompt-variantes.md, section « Consigne commune », et suis-la.
Ta part propre :
- Décision en plus : la 7 (MCP), options a et b, sur l'atelier MCP, adresses #d7-a, #d7-b. Pour la version du protocole montrée aujourd'hui, cherche-la dans content/mcp_lab.yaml et dans la structure de src/harness_lab/web/static/mcp.html ; ne lis pas les fichiers JavaScript en entier.
- Rien à corriger de ta première maquette.
Ton fichier : docs/audit-externe/maquettes/variantes/claude-code-fable-5-2-<AAAA-MM-JJ>.html
```

---

## Consigne commune

### Le but

Anaël, le responsable du projet, doit trancher des décisions de la consolidation (`docs/audit-externe/consolidation-2026-12-19.md`, § 8). Tu dessines **toutes les options** de chacune, sur le même écran, dans ton style. Il doit pouvoir les comparer côte à côte et voir ce que chacune change pour l'apprenant et pour le formateur.

### Règles

- **Lecture seule.** Ne modifie aucun fichier du dépôt. Tu crées un seul fichier, celui que nomme ton prompt ; crée le dossier `variantes/` s'il n'existe pas. Ni commit, ni branche, ni PR.
- **Rien vers l'extérieur.** Pas de police, de bibliothèque ni d'image chargée depuis Internet. Tu peux lier `../../../../src/harness_lab/web/static/fonts.css` (attention : un niveau de dossier de plus que la première fois), avec une police système de repli.
- **Un seul agent pour dessiner.** Des sous-agents peuvent lire pour toi ; un seul dessine tous les écrans.
- **Neutralité.** La consolidation recommande une option pour chaque décision. N'en tiens pas compte en dessinant : dessine chaque option sous son meilleur jour, comme si tu devais la défendre devant Anaël. Ton avis vient à la fin, dans une section à part.
- **Pas d'écart dans une option.** Dessine l'option telle qu'elle est décrite. Si elle te paraît mal posée, ou s'il manque une option, dis-le dans ton avis ; tu peux alors ajouter **une** option de ton cru par décision, signalée comme telle (adresse `#dN-x`).

### Ce qu'il faut lire, et seulement cela

1. Dans la consolidation : le § 8 (les décisions que tu dessines), la sous-section « Ajustements après les maquettes du 2026-12-19 » à la fin du § 7, et, au § 3, les constats que citent ces décisions.
2. Ta première maquette, nommée dans ton prompt : reprends ses composants, ses couleurs et ses textes. Inutile de relire `tokens.css` ou les pages de l'application, sauf pour ta décision en plus si ton prompt le dit.
3. Rien d'autre sans raison. Ne lance pas l'application. Ne lis pas les maquettes des autres agents.

### Le cadre (inchangé depuis la première série)

- Chaque écran est un **état figé** dans un cadre de **1280 × 720** ; tout y tient, sans texte tronqué ni bouton coupé.
- Français, vouvoiement de l'apprenant ; noms réels des briques, scénarios, onglets et boutons.
- **Thème sombre par défaut, quel que soit le réglage du système** ; `?theme=clair` ouvre le thème clair.
- Aucune fenêtre par-dessus la zone de démonstration du Harnais. Seule exception : l'option a de la décision 2, dont c'est le sujet (la bulle « i » ouverte).
- Une information n'est jamais donnée au seul survol ; pas d'émoji ni de « ! » ; chaque action nomme qui décide (le modèle, le harnais ou l'utilisateur).
- Décisions déjà prises (§ 4 de la consolidation) : le pointillé marque le réseau ; les prompts suggérés peuvent nommer l'outil ; pas de refonte de la mémoire globale ; pas de démonstration A2A ni de routeur ; aucun tuteur ne clique à la place de l'apprenant.
- Tout ce qui ne relève pas de la décision dessinée reste comme dans ta première maquette, avec les ajustements du § 7.

### Faits vérifiés sur l'AI Act (pour tout écran qui en parle)

Vérifiés en ligne le 2026-12-19 :
- L'Omnibus numérique sur l'IA est le **règlement (UE) 2026/1744 du 8 juillet 2026**. Il a été publié au Journal officiel le 24 juillet 2026 et il est **en vigueur depuis le 27 juillet 2026**.
- **Article 4 réécrit** : les fournisseurs et les déployeurs « prennent des mesures » pour développer la maîtrise de l'IA de leur personnel, sans devoir garantir un niveau ; la Commission et les États membres les soutiennent.
- **Article 50 (transparence)** : il s'applique depuis le 2 août 2026. Les systèmes qui génèrent du contenu et qui étaient déjà sur le marché avant cette date ont jusqu'au 2 décembre 2026 pour marquer ce contenu (article 50(2)).
- **Haut risque** : obligations reportées au 2 décembre 2027 (annexe III) et au 2 août 2028 (annexe I).

### Les variantes à dessiner

Les mêmes pour tous, dans cet ordre, puis ta décision en plus.

| Décision | Adresses | Écran | Ce que chaque option montre |
|---|---|---|---|
| **1. Le public visé** (options A, B, C de la consolidation) | `#d1-a`, `#d1-b`, `#d1-c` | Le Harnais à l'arrivée, modèle actif, aucun scénario choisi. | **A** : tout est pensé pour le formateur qui projette en salle ; pas de parcours pour l'apprenant seul, ton de séance de formation. **B** : l'apprenant seul trouve son premier geste, avec un scénario « Expliquer simplement » et des exemples familiers. **C** : B, plus un palier « Français simple » choisi dans « Affichage », et **tous** les textes de l'écran réécrits en français simple. |
| **2. La consigne du scénario** | `#d2-a`, `#d2-b`, `#d2-c` | Le Harnais, scénario « LLM nu » **juste choisi**, avant le premier envoi. | **a** : la bulle « i » s'ouvre seule au changement de scénario et couvre la conversation jusqu'au premier clic. **b** : une ligne « À faire » toujours visible au-dessus des prompts suggérés, le « i » pour le détail. **c** : un bandeau repliable, en étapes à cocher (« Ce que vous allez voir », « À faire », « À retenir »). |
| **3. La couleur « OK »** | `#d3-a`, `#d3-c` | La page Sécurité : matrice des risques et contrôles actifs. | **a** : un vert doux propre à HarnessLab pour « OK, réussi, faible », plus des pictogrammes en SVG (coche, triangle, croix). **c** : l'or actuel garde « OK », avec seulement des pictogrammes en plus. L'option **b** (changer la charte générique) n'a pas d'écran : dans HarnessLab elle se voit comme a, mais tous les projets qui partagent la charte changent aussi. Dis-le dans la note de `#d3-a`. |
| **13. Le mode projection** | `#d13-a`, `#d13-b` | Le scénario « LLM nu » après le premier tour, en mode projection. | **a** : les quatre volets agrandis, la bande du schéma adaptée à la hauteur de l'écran. **b** : deux volets « en scène » (Vue humain et Contexte LLM), les autres en bandeau que le formateur ouvre d'un clic. |

**Décisions en plus**, une par agent, selon ton prompt :

| Décision | Adresses | Écran | Ce que chaque option montre |
|---|---|---|---|
| **4. Le tuteur IA** (Antigravity) | `#d4-a`, `#d4-b`, `#d4-c` | Le Harnais, au module des outils, quand l'apprenant ne sait pas quoi faire. | **a** : un parcours guidé scripté, sans modèle ; il montre où cliquer sans cliquer. **b** : a, plus une question libre dont la réponse est un extrait cité des contenus du dépôt (fiche, glossaire), sans texte inventé. **c** : un tuteur fondé sur un modèle, qui répond librement ; montre aussi ce qu'il coûte (temps sur CPU, tokens) et où l'apprenant voit que c'est un modèle qui répond. |
| **6. L'ordre du programme** (Mistral Vibe) | `#d6-a`, `#d6-b` | Le sélecteur de scénarios ouvert (« Choisir un scénario »), avec les modules et leurs durées. | **a** : les retouches (mémoire globale après les outils natifs, raisonnement facultatif, Carte du harnais en conclusion, agent-cost-kit en annexe) et un module Sécurité. **b** : la refonte en 11 modules, avec un module 0 « Qu'est-ce qu'un LLM ? ». |
| **7. MCP** (Claude Code) | `#d7-a`, `#d7-b` | L'atelier MCP, section du protocole. | **a** : la version du protocole montrée est nommée, et un encadré « Depuis juillet 2026 » présente la révision du 2026-07-28 (sans état, `server/discover`, tâches longues, demande à l'utilisateur, schéma de sortie). **b** : l'atelier parle aussi le protocole sans état et montre les deux échanges. |
| **8. Mode formateur et export** (Codex) | `#d8-a`, `#d8-b` | Le Harnais en fin de séance. | **a** : un mode formateur (par exemple notes d'animation, minuteur, réglages de projection). **b** : a, plus un mémo de séance à exporter : scénarios faits, briques allumées, termes vus, coût. Ce n'est pas une relecture de la séance, que le PRD exclut (§ 7.2). |

### Annotation de chaque écran

À côté du cadre, hors des 1280 × 720 :
- **Ce que l'option change pour l'apprenant** : deux ou trois puces.
- **Pour le formateur** : une ou deux puces.
- **Ce qu'elle coûte** : l'effort et les stories touchées, d'après la consolidation (lots du § 7).
- **Ce qu'elle fait perdre** : une ou deux puces, honnêtes.

### Ton avis, à la fin

Une section « Mon avis », écrite après avoir tout dessiné. Pour chaque décision dessinée :
- l'option que tu choisirais, et pourquoi, en deux ou trois phrases ;
- si ton avis a changé depuis ta première maquette, dis-le ;
- l'option de ton cru, si tu en as ajouté une.

### Format du fichier (obligatoire, pour la comparaison)

- **Un seul fichier HTML autonome**, moins de 400 Ko. SVG en ligne autorisé, pas d'image extérieure. Du JavaScript seulement pour changer d'écran et de thème.
- **En tête**, un bloc visible : agent, modèle et version, date, temps passé et coût s'ils sont connus, et « Ce que je n'ai pas pu représenter ».
- **Navigation** : « Écran précédent », « Écran suivant », flèches du clavier, liste des écrans groupés par décision.
- **Adresses directes** : chaque `…html#d2-b` ouvre directement l'écran ; `?cadre=1` n'affiche que le cadre de 1280 × 720, sans annotation ni navigation ; `?theme=clair` ouvre le thème clair.
- **Accessibilité de base** : `lang="fr"`, de vrais `<button>`, un focus visible.

Écris en français, en langage clair : la maquette sera regardée par le responsable du projet, pas seulement par des développeurs.

---

## Après les variantes (pour Claude Code)

1. **Vérifier chaque fichier** de `docs/audit-externe/maquettes/variantes/` : écrans et adresses présents, `?cadre=1` et thème sombre par défaut, aucune ressource en ligne, rien de tronqué à 1280 × 720, faits de l'AI Act conformes à la consigne.
2. **Page de comparaison** `docs/audit-externe/maquettes/variantes/comparaison-variantes-<date>.html` : une section par décision, une ligne par option, une colonne par agent (captures en cadre seul), puis les notes « change, coûte, fait perdre » résumées.
3. **Tableau des avis** : l'option choisie par chaque agent pour chaque décision, avec sa raison, en comptant les familles (Claude Code en contrôle interne). Les options ajoutées par un agent sont listées à part.
4. **Mettre à jour le § 8 de la consolidation** si les avis changent l'analyse, et le dire.
5. **Version en ligne** : comme pour la première comparaison, capturer les cadres en images (Playwright, thème sombre forcé), puis proposer de créer l'artefact.
