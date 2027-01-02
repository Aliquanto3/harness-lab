# Lot U : retours d'Anaël du 2026-12-31

Retours faits sur la 2.10.0 avant la recette du lot T : barre commune, Harnais, LLM, MCP (fenêtre 1 seulement). Constats lus dans le code de `main` 08fc4e43, sans lancer l'application. `static/` = `src/harness_lab/web/static/`.

## Décisions d'Anaël (2026-12-31)

Les six recommandations sont retenues.

| N° | Question | Choix |
|---|---|---|
| D1 | Évaluer l'agent : onglet à part, ou amélioré sur place | Onglet à part, maquette d'abord |
| D2 | Tout installer dès le début | Écran unique au premier lancement |
| D3 | Eau, et coût d'un modèle local | Eau si la bibliothèque la donne ; local à « 0 $ d'API ». Carbone toujours affiché à côté du coût (demande ajoutée) |
| D4 | Carte du harnais | Refaite, maquette d'abord |
| D5 | Emprunts à l'article de J. Huang | Deux ajouts courts |
| D6 | Ordre : lot U, recette du lot T, lots J à Q | Lot U, puis une seule recette T + U |

## Décisions de travail (appliquées sauf avis contraire)

- **Titres bilingues** : terme anglais, puis traduction entre parenthèses. Seulement si les deux noms sont utiles ; « Fenêtre de contexte » reste seul. Sigles (LLM, SLM, RAG, MCP) : développé anglais entre parenthèses, traduction dans la définition.
- **Vocabulaire de l'Atelier LLM** : « vecteur » remplace « fiche », « attention » remplace « regarder » dans les titres. Cela annule la règle « Vocabulaire à l'écran » du lot S (SPEC du 2026-12-29).
- **Modèles incompatibles** absents du menu : annule le choix de T5.
- **Pictogrammes** par le jeu existant, jamais un emoji (`test_pictograms`). Un modèle distant garde le mot « Réseau » : c'est une information de confidentialité.

## Stories

### U1. Glossaire (S)
`content/glossary.yaml` et surcouches en, de. Les clés ne changent pas.
- **Given** le glossaire en trois langues, **Then** « Guide », « Capteur calculé » et « Capteur déduit » ont une majuscule.
- **Then** les titres français sont : Lazy loading (chargement paresseux) ; Embedding (vectorisation) ; LLM-as-a-judge (juge LLM) ; Chunk (extrait) ; RAG (Retrieval-Augmented Generation) ; LLM (Large Language Model) ; SLM (Small Language Model). En allemand, même ordre (« Replay (Wiedergabe) »).
- **Then** « Démo » n'a plus d'entrée ni de citation ; sa phrase utile passe dans « Banc d'essai ».
- **Then** « Top-p » et « Min-p » ont une entrée, et « Top-k » distingue tirage et recherche. 71 entrées : relever le plafond de `tests/test_glossary.py`.
- Aligner `docs/modeles.md` (« plongement ») et l'E2E de la carte du harnais.

### U2. Harnais : petits défauts (S)
- **Given** le thème clair, **When** « Volets » s'ouvre, **Then** sa liste se lit. Cause : `.pane-menu-list` hérite du texte blanc de `.top-bar` (`app.css` 158 et 199).
- **Given** une brique éteinte, **Then** son panneau n'a plus de bouton « Activer… » dans le corps (ajout de T1) ; une phrase renvoie à l'interrupteur de l'en-tête. Les réglages propres (outil par outil, serveur par serveur…) restent.
- **Given** la brique Compression, **Then** les trois variantes ont chacune, en permanence, un titre avec majuscule puis leur description ; une variante indisponible ajoute sa raison sans remplacer la description.
- **Given** le bandeau « Annuler » du bas (`#d2-undo`), **Then** une croix le ferme, au clavier aussi, sans annuler ; il ne recouvre plus les commandes de la barre.
- **Given** le menu de la fenêtre de contexte, **Then** « Cache de contexte » devient « Cache KV », avec une phrase : mémoire réservée pour la fenêtre pleine, proportionnelle à sa taille.

### U3. Passer au scénario suivant depuis la fin d'un scénario (S)
Aujourd'hui, « Faire cette étape » disparaît et le halo se pose sur la flèche de la barre du bas.
- **Given** la dernière étape finie, **Then** le bouton reste à sa place, avec un autre style et le libellé « Scénario suivant : {titre} ».
- **When** on clique, **Then** même effet que la flèche (`stepScenario(1)`) ; le bouton prévient que la conversation sera vidée.
- **Given** le dernier scénario du parcours, **Then** message de fin, sans bouton mort.

### U4. Choix du modèle (M)
- **Given** la barre du bas, **Then** « Local » et « Changer de modèle » forment un seul bouton : pictogramme, nom du modèle, chevron. Modèle distant : autre pictogramme et mot « Réseau ». Tout est donné au survol et au lecteur d'écran.
- **Given** le menu, **Then** les modèles incompatibles n'y sont plus, et un seul lien « Gérer les modèles » mène à l'onglet Modèles.
- **Given** l'onglet Modèles, **Then** il offre « Chercher d'autres modèles sur ce PC ». Cette recherche (`search_more`) n'existe aujourd'hui que dans le menu : la déplacer, pas la supprimer.
- E2E : `h5`, `linked_view`, `barre_du_bas`, après la fusion de C4.

### U5. Dépense et empreinte (M)
- **Given** la barre, **Then** le bouton donne le coût et le carbone de la séance, en toutes lettres : « 0,02 $ · 0,3 g CO₂e ». Aujourd'hui il ne montre que des dollars.
- **Then** partout où l'empreinte s'affiche, le carbone (g CO₂e) a sa propre ligne et son pictogramme, distincts de l'électricité (Wh).
- **Then** une phrase dit ce que le carbone couvre : cloud, cycle de vie estimé en fourchette (EcoLogits) ; local, électricité seule (CodeCarbon, facteur de `harness-lab.toml`). Un total qui mêle les deux le signale.
- **Given** un appel sans mesure, **Then** « non mesuré », jamais 0.
- **Given** aucun appel mesurable, **Then** la fenêtre dit pourquoi et propose d'installer CodeCarbon ; aujourd'hui la ligne disparaît sans explication, comme dans l'Atelier LLM.
- **Then** coût, électricité, CO₂ (et eau selon D3) sont dans un tableau à pictogrammes. Ce composant sert aussi à U7, U9 et U10.
- À vérifier en premier : ce qu'EcoLogits 0.12 donne pour l'eau, avec quel périmètre.

### U6. Tout installer dès le début (M, à risque)
Existant : l'installateur pose tous les extras ; « Tout télécharger » (onglet Modèles) prend les modèles. Rien ne réunit les deux, et `uv run harness-lab` depuis un clone n'installe aucun extra.
- **Given** un composant ou un modèle manquant au premier lancement, **Then** un écran liste ce qui manque, avec les tailles, et propose « Tout installer » ou « Plus tard ».
- **When** on accepte, **Then** extras puis modèles s'installent à la suite, avec progression ; un échec n'arrête pas les autres.
- **Then** jamais de téléchargement sans clic ; modèles à licence à accepter exclus et signalés. L'écran reste accessible depuis Modèles.
- `run_install` ne prend qu'un extra à la fois : l'étendre à une liste. Faire relire la spec avant le code.

### U7. Onglet Évaluation (L)
Maquette : [maquette-u7-evaluation.html](maquette-u7-evaluation.html) (validée par Anaël le 2026-12-31). Cas, demandes et règles réels ; résultats inventés.
- **Given** la barre du haut, **Then** un septième onglet « Évaluation » précède « Modèles » ; le bouton « Évaluer l'agent » quitte l'onglet Harnais. « En faire un cas » y reste et mène à l'onglet.
- **Given** l'ouverture, **Then** la page dit à quoi elle sert, puis trois étapes : lancer les cas, lire les échecs, changer une chose et comparer.
- **Given** un cas, **Then** on voit avant de lancer : la demande, les 12 briques (allumées ou éteintes), les outils permis, les règles, l'attendu et le défaut recherché. L'API `/cases` ne donne pas la liste des briques : l'ajouter.
- **Given** trois essais, **Then** ils s'affichent côte à côte, étape par étape ; les cases qui s'écartent des autres essais sont repérées, pas par la seule couleur.
- **Given** un résultat, **Then** chaque règle a son verdict par essai, avec la raison de l'échec (`verdict.checks[]` la donne déjà).
- **Then** le prompt système s'ouvre en entier ; « règles fixes sur le journal, sans LLM » est écrit en tête.
- **Then** durée, coût, électricité et carbone des essais sont affichés (tableau de U5).
- **Given** deux exécutions, **Then** la comparaison classe chaque cas : corrigé, régressé, inchangé, non lancé.
- Inchangé : la séance unique (un lancement vide la conversation du Harnais, configuration rétablie à la fin), l'arrêt, les plafonds, pass@k et pass^k (dans un détail replié).
- À réaligner : les scénarios `eval_fail`, `eval_case`, `eval_suite` et `eval_compare`, qui désignent le bouton actuel ; la barre du haut à sept onglets en trois langues dès 840 px.

### U8. Atelier LLM : Transformation (M)
- **Then** « vecteur » remplace « fiche » en trois langues (36 occurrences en français), défini à la première : une liste de nombres. « Fiche d'un chat » (`llm_lab.yaml` 859) ne change pas.
- **Then** les titres sont « 2. L'attention » et « 4. Répétition (28 couches) », le nombre venant du modèle affiché.
- **Then** « Le test » sort de la numérotation et devient « Expérience : cacher un mot », avec la phrase : le modèle ne fait pas cela quand il répond.
- **Given** le film, **When** il ralentit sur une couche clé, **Then** un message posé sur l'animation dit « Ralenti : lisez ce qui se passe ici » et désigne le texte.
- **Then** « Précédent » et « Suivant » ont une flèche.

### U9. Atelier LLM : Sortie et Génération (M, après U8)
- **Given** Sortie, **Then** le texte de départ et les tokens déjà tirés sont affichés à côté de « Tirer le token suivant », le dernier token repérable.
- **When** on clique « Deux fois à température 0 », **Then** les deux curseurs passent à 0 et B prend les autres réglages de A, comme le fait déjà le serveur.
- **Then** « Réinitialiser les réglages » remet A à 0,2, B à 1,5 et les autres valeurs de départ.
- **Then** chaque génération, pas seulement « Deux fois », affiche le tableau coût et empreinte de U5.

### U10. Atelier LLM : Chargement, Lecture, Raisonnement (M, après U9)
- **Given** Chargement, **Then** les étapes mesurées ensemble sont réunies par une accolade « Mesurées ensemble : {durée} » au lieu de « durée commune ». Titres en gras à gauche ; durées à droite, plus petites, grises, avec un pictogramme d'horloge.
- **Given** Lecture, **Then** débit et empreinte emploient le tableau à pictogrammes.
- **Given** Raisonnement, **When** les deux réponses sont finies, **Then** un tableau commun sous les colonnes aligne tokens de réflexion, tokens de réponse, durée et empreinte, sans et avec.

### U11. Atelier LLM : Imposer le format (M)
- **Given** le lancement, **Then** les deux réponses s'écrivent au fil de l'eau, l'une après l'autre ; le verdict arrive à la fin. Le moteur rend déjà des fragments, même avec une grammaire ; c'est la session qui les joint.
- **Then** deux blocs l'un sous l'autre : « Ce qu'on impose » (le schéma, puis la grammaire qui en est tirée, reliés par une flèche), puis « Ce que le modèle répond » (libre et contrainte, côte à côte).
- **Then** les titres se distinguent du texte par la taille et la graisse, pas par un soulignement, qui évoque un lien.

### U12. MCP : Se connecter (M)
- Créer un composant de fenêtre commun (croix, Échap, focus rendu) : chaque page réécrit le sien.
- **Then** « À quoi ça sert ? » et « Ce qui a changé dans le protocole » sont deux boutons à pictogramme « ? », qui ouvrent chacun une fenêtre.
- **Then** le choix « Sans état » ou « Avec présentation » reste dans le volet : c'est un réglage.
- **When** on le change, **Then** un message visible dit qu'il s'applique à la prochaine connexion ; déjà connecté, un bouton « Se reconnecter » le montre tout de suite dans « Les échanges ».
- **Given** un serveur public, **Then** la raison du choix bloqué est écrite.
- Les schémas se redessinent à l'ouverture de la fenêtre (aujourd'hui à `toggle` de `#mcp-purpose`).

### U13. Carte du harnais (M)
Maquette : [maquette-u13-carte-du-harnais.html](maquette-u13-carte-du-harnais.html) (validée par Anaël le 2026-12-31).
- **Then** les 7 sous-systèmes sont placés selon le déroulé d'un tour : contexte, modèle, actions, puis la boucle ; la sécurité au-dessus, l'extensibilité en dessous.
- **Then** la légende devient un filtre qui porte ses définitions : Guide, Capteur, Capacité. Chaque brique écrit son rôle ; sa couleur est celle de sa discipline.
- **When** on clique une brique, **Then** un volet donne son résumé, où elle agit, son rôle, sa discipline, son module, et un bouton pour l'ouvrir dans le harnais. Pour un capteur, il précise « calculé » ou « déduit ».
- **Given** une brique non découverte, **Then** « À découvrir, module n » reste affiché ; « Tout afficher », « Hors de ce parcours » et l'état éteint sont conservés (absents de la maquette).
- Le placement validé (`carte-du-harnais.md`) ne change pas.

### U14. Emprunts à l'article (S, après U8)
Source : https://www.jonathanlhuang.com/llms/ (idées seulement, aucun texte repris).
- Transformation, avant l'attention : pourquoi le dernier mot ne suffit pas pour deviner le suivant.
- Attention : une paire de phrases aux mêmes mots dans un autre ordre, pour montrer que la position compte.

## Ordre

1. U1, U2, U12 en parallèle, puis U3 (partage `app.js` avec U2).
2. U4 après la fusion de C4 ; U5, U6, U8.
3. U9, U10, U11, U14 à la suite (mêmes fichiers `llm.*`).
4. U7 (après U5) et U13 (maquettes validées).
5. Suite complète, version, puis une seule recette pour les lots T et U. Les lots J à Q ensuite.

## Contraintes

Celles du lot T et de `REVIEW.md` : trois langues dans la même story, clair, sombre et projection, 390 px, pas de dépendance nouvelle, fragment `changes/<ID>.md`, un E2E par nouvel élément visuel.
