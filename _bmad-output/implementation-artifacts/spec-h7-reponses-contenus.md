# Story H7 : Réponses tirées des contenus du dépôt (étape 1 : périmètre et déroulé)

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (H7), décision 4 b, règle commune H1/H7 de `SPEC.md` (aucun modèle, ni cache, ni journal du tour, ni compteurs). Après H1 (fusionné, #257). Statut : review (étape 1, sans code ; périmètre à valider par Anaël, point de contrôle).

## Principe

L'apprenant tape une question (« comment éteindre la mémoire courte ? ») ; HarnessLab lui rend au plus trois extraits **recopiés mot pour mot** du guide, du glossaire et des fiches de brique, chacun avec sa source. Aucun texte rédigé, aucun modèle : la recherche est le BM25 de l'atelier RAG (`rag/lab.py` : `bm25_terms`, `lexical_index`, `bm25_scores` ; mots en minuscules, accents repliés, mots vides fr/en/de, pas de racinisation). La ligne d'en-tête le dit : « Trouvé par recherche de mots (BM25), sans modèle. »

## Périmètre indexé proposé (liste fermée, écrite dans le code)

Inclus :
- `docs/guide.md` (guide d'utilisation, 10 500 mots, français seulement) : l'interface, le programme, chaque atelier.
- `content/glossary.yaml` (62 termes, fr) et ses surcouches `content/i18n/{en,de}/glossary.yaml` : un passage par terme.
- `content/bricks/*.yaml` (12 fiches de brique, `explanation_text`) et leurs surcouches en/de.

Exclus, avec raison :
- `content/corpus/**` et ses traductions : corpus fictif de l'entreprise, hors sujet, et il contient **le document piégé** `faq_mots_de_passe.md` (atelier Attaquer, module Sécurité E1, PR #258). Jamais lu.
- `content/demo_files/**` (dont `confidentiel/`, journaux, `guide_harnais.md`) : données que les outils font lire au modèle pendant les démos.
- `content/rag_attack.yaml` et les autres `rag_*.yaml`, `mcp_local/`, `mcp_snapshots/`, `skills/`, `prompts/`, `memory/`, `models/`, `labels/` : données d'ateliers (charges d'injection comprises), prompts et contenus que lit le modèle.
- `content/ui.yaml`, `messages.yaml`, `scenarios.yaml` : textes d'interface et consignes (la ligne « À faire » les montre déjà).
- `docs/audit-externe/**`, `docs/essais/**`, `docs/recette/**`, `docs/guide-testeur.md`, `docs/logos-atelier-mcp.md`, `docs/media/`, `docs/assets/` : documents internes, de développement ou de recette.
- En option (question 1) : `docs/securite.md`, `docs/modeles.md`, `docs/installation.md`, `docs/cache-de-prompt.md`, `content/rag_sheets.yaml` (fiches d'architecture RAG, niveaux « proposition, à relire »).

Garde : une **liste d'autorisation** (jamais une liste d'exclusion) ; un test vérifie qu'aucune source n'est sous `content/corpus`, `content/demo_files` ni `docs/audit-externe`, et qu'aucun passage ne contient une phrase du document piégé.

## Passages, langue, classement (décisions techniques)

- **Découpage** : Markdown par section (`##`, `###`), paragraphes regroupés jusqu'à 120 mots sans franchir un titre ; blocs de code, images et HTML retirés ; liens rendus en texte ; lignes de tableau gardées. Glossaire : « Terme : définition ». Fiche de brique : un passage par paragraphe ou puce d'`explanation_text`, marqueurs `[[g:…]]` rendus en texte.
- **Source affichée** : « Guide d'utilisation › Atelier RAG › Reranking », « Glossaire : Token » (lien qui ouvre le glossaire existant sur le terme), « Fiche de la brique Mémoire courte ».
- **Langue** : un index par langue de séance, construit à la première question puis gardé en mémoire du processus (mémoïsation locale, sans lien avec le cache de prompt). En en/de : glossaire et fiches dans la langue, guide en français marqué « (en français) » si la question 2 retient l'option (a).
- **Classement** : BM25 (k1 = 1,5, b = 0,75), trois extraits au plus, seuls ceux qui atteignent 30 % du meilleur score. Si la question contient le nom exact d'un terme du glossaire, sa définition passe en tête (mesure : « qu'est-ce qu'un token » rangeait le glossaire derrière deux passages du guide).
- **Extrait** : une fenêtre de 60 mots autour des mots trouvés, mots surlignés (`<mark>`), « Lire tout le passage » déplie le passage entier. Texte jamais reformulé.

## Séparation du canal

Route en lecture seule `GET /api/guide/search?q=…` (comme `GET /api/glossary`) : ne touche ni `AppSession`, ni le journal d'événements, ni le journal du tour, ni le cache de prompt, ni la dépense, ni les compteurs (Activité, GreenOps, FinOps) ; n'appelle aucun moteur. Question vide ou de plus de 200 caractères : 422. Rien n'est écrit au Journal (une question peut être personnelle).

## Coût mesuré (ce poste, 2026-12-20, script jetable hors dépôt)

| Périmètre | Passages | Mots | Construction | Mémoire de l'index | Requête |
|---|---|---|---|---|---|
| Proposé, fr | 264 | 15 600 | 38 ms | 0,64 Mo (pic 0,80) | 0,1 ms |
| Proposé, en | 128 | 4 300 | 29 ms | 0,20 Mo | 0,1 ms |
| Élargi (option 1 b), fr | 632 | 33 000 | 79 ms | 1,40 Mo (pic 1,78) | 0,2 ms |

Le module `rag/lab.py` est déjà chargé au démarrage du serveur (2,9 s à froid, non ajoutés). Coût négligeable sur un PC de 16 Go.

## Tests et E2E prévus

Unitaires (`tests/test_guide_search.py`, fichiers réels et `tmp_path`) : découpage (titres, borne de 120 mots, code retiré, `[[g:…]]` rendu), liste d'autorisation et absence du document piégé, classement exact sur un petit jeu (scores, seuil de 30 %, terme du glossaire en tête), aucun résultat, langue en/de et repli, 422. Canal : après une question, enveloppes du journal, dépense, compteurs et état du cache identiques, moteur factice jamais appelé. `tests/test_i18n.py` : nouvelles clés fr/en/de. E2E `guide_question` (moteur factice) : question, extraits, sources et surlignage, aucun résultat, Journal inchangé, place à 1280 × 720, thème sombre, `forced-colors`.

## Risques

Recherche par mots : « éteindre » ne trouve pas « éteignez » (pas de racinisation, voulu : c'est le BM25 de l'atelier) ; le message sans résultat invite à essayer un autre mot. Guide en français seulement. Un passage du guide qui décrirait un jour le contenu du piège : couvert par le test de phrases. Place de la ligne « À faire » (40 px, C1) : la question n'y ajoute qu'un bouton.

## Découpage en commits

1. `guide_search.py` : sources, passages, index, classement, tests. 2. Route en lecture seule et tests de canal. 3. Front (champ, extraits, sources, message vide) et textes fr/en/de. 4. E2E, `docs/guide.md` (section « Poser une question »), CHANGELOG.

## Questions pour Anaël

1. **Que fouille la recherche ?** (a) Guide d'utilisation, glossaire et fiches de brique (proposé) : tout parle de la démo, 15 600 mots. (b) En plus, les pages Sécurité, Modèles, Installation et Cache de prompt, et les fiches d'architecture RAG : plus de réponses (33 000 mots), mais des extraits techniques ou de configuration pour un débutant, et des niveaux d'exposition marqués « à relire ». (c) Glossaire et fiches seulement : court et traduit, mais rien sur l'interface. **Recommandation : (a).** Dans tous les cas, le corpus de l'entreprise fictive, le document piégé, les fichiers de démonstration et les documents internes restent exclus.
2. **En anglais et en allemand, le guide n'existe qu'en français.** (a) Montrer aussi ses extraits, marqués « (en français) » : la réponse sur l'interface reste disponible. (b) Ne chercher que dans le glossaire et les fiches traduits : tout est dans la langue, mais les questions sur l'interface restent sans réponse. **Recommandation : (a).**
3. **Où l'apprenant pose-t-il sa question ?** (a) Un bouton « Une question ? » sur la ligne du parcours, qui ouvre le panneau du glossaire existant sur une case de recherche : la ligne garde sa hauteur, pas de nouvelle fenêtre. (b) Une case de saisie directement dans la ligne « À faire » : plus visible, mais la ligne grandit et réduit la conversation à 1280 × 720. (c) Dans le champ de discussion avec un préfixe « ? » : rapide, mais l'apprenant confond avec une question au modèle. **Recommandation : (a).**
4. **Sur quels modules ?** (a) Partout : la case du panneau du glossaire, ouvert depuis la navigation de chaque page, et le bouton sur la ligne du parcours là où il existe (module 1 aujourd'hui). (b) Module 1 seulement, dans le parcours. **Recommandation : (a)** : même coût, et le formateur s'en sert aussi dans les ateliers.
5. **Quand rien ne correspond ?** (a) « Rien trouvé dans le guide pour ces mots. Essayez un autre mot, ou parcourez le glossaire. » avec un lien vers le glossaire. (b) Proposer d'envoyer la question au modèle : utile, mais mélange les deux canaux et consomme un tour. (c) Montrer quand même les trois extraits les moins mauvais : il y a toujours quelque chose, souvent hors sujet. **Recommandation : (a).**

## Décisions d'Anaël (2026-12-20)
Toutes les recommandations validées : 1 a (guide, glossaire, fiches de brique) ; 2 a (extraits du guide marqués « (en français) » en en/de) ; 3 a (bouton « Une question ? » sur la ligne du parcours, qui ouvre le panneau du glossaire sur une case de recherche) ; 4 a (partout, depuis le panneau du glossaire) ; 5 a (message « Rien trouvé… » avec lien vers le glossaire).
