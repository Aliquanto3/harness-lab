# Changelog

## Non publié

## 2.11.0 — 2026-12-31

Lot U, retours du 2026-12-31 : 15 stories. L'évaluation de l'agent a sa propre page, le coût et l'empreinte se lisent partout dans le même tableau à pictogrammes, « Tout installer » prépare un poste neuf en un clic, et l'Atelier LLM, le schéma d'architecture et la barre du bas se lisent mieux, au vidéoprojecteur comme sur un petit écran.

### Contenu

- Enregistrer un prompt système vide, ou fait d'espaces, annonce que le texte par défaut est remis et propose « Annuler ». (C1)
- La barre du bas reste lisible de 840 à 911 px (1280 et 1366 px zoomés à 150 %) : le scénario et le modèle actif gardent au moins 120 px, les chiffres de la jauge se lisent jusqu'au « % », et « Réinitialiser » y dit son symbole. (C2)
- La barre du haut tient dans la fenêtre sur toutes les pages, même avec « Dépense » affichée, en allemand et en projection : quand la place manque, « Glossaire » et « Affichage » se réduisent à leur symbole. (C2)
- Sous 1100 px, le bouton « Activité » de la barre du haut n'est plus vide : il montre une horloge. (C2)
- De 840 à 999 px, « Réinitialiser » reste dans la fenêtre pendant un tour. (C2)
- La page ne défile plus en largeur pendant qu’une réponse se génère : au-dessus de la barre du bas, une seule mention « Disponible hors d’un tour. » s’affiche, les autres restent lues par le lecteur d’écran. (C4)
- Le bouton « Affichage », réduit à son symbole, garde son nom au survol. (C4)
- En mode projection sur un vidéoprojecteur Full HD (1920 px) et jusqu’à 2280 px, les chiffres de la jauge se lisent en entier, sous leur barre ; la légende des couleurs, qui prenait leur place, reste donnée au survol de chaque segment. (C4)
- Glossaire : titres « terme anglais (traduction) » quand les deux noms servent, sigles développés en anglais avec leur traduction dans la définition, majuscule à « Guide », « Capteur calculé » et « Capteur déduit ». (U1)
- Glossaire : l'entrée « Démo » disparaît, sa phrase utile passe dans « Benchmark (banc d'essai) » ; « Top-p » et « Min-p » ajoutés, « Top-k » distingue le tirage de la recherche (71 entrées). (U1)
- Atelier Harnais : la liste « Volets » se lit en thème clair ; une brique éteinte n'a plus de bouton « Activer » dans son tiroir, seul l'interrupteur de l'en-tête l'allume ; chaque variante de compression a son titre et sa description ; le bandeau « Annuler » a une croix et ne recouvre plus la barre du bas ni les raisons écrites au-dessus ; le panneau « Fenêtre » dit « Cache KV » et ce qu'il est, nom repris dans toute l'application. (U2)
- Parcours guidé : à la fin d'un scénario, « Faire cette étape » devient « Scénario suivant : {titre} », avec « La conversation sera vidée. » à côté ; au dernier scénario du parcours, un message de fin. La flèche de la barre du bas n'est plus entourée. (U3)
- Barre du bas de l'Atelier Harnais : un seul bouton pour le modèle, avec son pictogramme et son nom ; il ouvre le menu. Un modèle distant porte toujours le mot « Réseau ». Le nom entier, l'hébergement et l'avertissement sont donnés au survol, l'hébergement et le nom au lecteur d'écran. (U4)
- Menu des modèles : les modèles locaux incompatibles n'y sont plus (la page Modèles les garde, avec leur raison) ; un seul lien, « Gérer les modèles ». Sans aucun modèle à proposer, une phrase le dit. (U4)
- « Chercher d'autres modèles sur ce PC » (cache Hugging Face et dossiers de LM Studio) est maintenant sur la page Modèles, à côté du titre des modèles locaux. (U4)
- Le bouton « Dépense » de la barre du haut donne le coût et le carbone de la séance : « 0,02 $ · 0,3 g CO₂e ». (U5)
- Son panneau s'ouvre sur un tableau à pictogrammes : durée, coût, électricité, carbone et eau, cloud et local dans deux colonnes. Un modèle local est à « 0 $ d'API ». (U5)
- L'eau des modèles cloud est affichée (EcoLogits, usage seul, sans la fabrication des serveurs) ; en local, elle est « non mesuré ». (U5)
- Un appel sans mesure n'est plus passé sous silence : le total porte « * » à toutes les largeurs et « (partiel) » quand la place suffit, le panneau dit combien d'appels manquent et pourquoi, et propose d'installer CodeCarbon. (U5)
- Le carbone a sa propre ligne et son pictogramme partout où l'empreinte s'affiche : détail d'un appel, en-tête du tour, sous-agent, Activité, Atelier LLM, coûts du RAG, mémo de séance. (U5)
- Une phrase dit ce que le carbone couvre, et quand un total mêle cloud (cycle de vie) et local (électricité seule). (U5)
- Page Modèles : « Tout installer » réunit les composants facultatifs et les modèles manquants, avec leurs tailles. La fenêtre s'ouvre au premier lancement s'il manque quelque chose ; « Plus tard » la ferme, un bouton de la page la rouvre. Rien ne part sans clic. (U6)
- Les composants s'installent un par un, puis les modèles ; un échec n'arrête pas la suite. Un bilan nomme ce qui est installé, ce qui a échoué et ce qui attend un redémarrage, avec « Réessayer ». (U6)
- CodeCarbon (l'empreinte des modèles locaux), Qwen3.5-2B si aucun modèle de conversation n'est utilisable, et le modèle témoin de l'Atelier LLM sont compris. (U6)
- Nouvel onglet « Évaluation », avant « Modèles » ; le bouton « Évaluer l'agent » quitte la barre du bas. « En faire un cas » reste au Harnais et mène à l'onglet. (U7)
- La page dit à quoi elle sert, puis avance en trois étapes : lancer les cas, lire les échecs, changer une chose et comparer. (U7)
- Avant de lancer, chaque cas montre sa demande, ses règles, ses 12 briques, les outils permis, ce qu'on attend et le défaut recherché. Le prompt système se lit en entier. (U7)
- « Lancer 3 fois » met trois essais côte à côte, étape par étape : ce qui diffère porte le mot « Écart ». Chaque règle a son verdict par essai, avec la raison d'un échec. (U7)
- Durée, coût, électricité et carbone de chaque essai ; une mesure absente se dit « non mesuré ». (U7)
- La comparaison de deux exécutions classe chaque cas : corrigé, régressé, inchangé ou non lancé. Un cas sans le même nombre d'essais des deux côtés, ou interrompu, est dit « à confirmer ». pass@3 et pass^3 sont dans un détail replié. (U7)
- Atelier LLM, Transformation : le mot « vecteur » (une liste de nombres) remplace « fiche », et les pas s'appellent « 2. L'attention » et « 4. Répétition (28 couches) », avec le nombre de couches du modèle affiché. (U8)
- « Le test » devient « Expérience : cacher un mot », sans numéro : le modèle ne fait pas cela quand il répond. Le film devient le pas 5. (U8)
- Quand le film ralentit sur une couche clé, « Ralenti : lisez ce qui se passe ici » désigne le texte à lire ; un lecteur d'écran l'entend une fois par couche, avec ce texte. (U8)
- « Précédent » et « Suivant » ont une flèche. (U8)
- Atelier LLM, « Sortie » : à côté de « Tirer le token suivant », le texte de départ et les tokens déjà tirés, le dernier encadré et marqué « dernier ». (U9)
- Atelier LLM, « Deux fois à température 0 » met les curseurs de A et de B à 0 à l'écran, B avec les autres réglages de A. « Réinitialiser les réglages » remet A à 0,2, B à 1,5 et les autres valeurs de départ. (U9)
- Atelier LLM : chaque tirage, chaque génération et les deux réponses d'« Imposer le format » affichent le tableau du coût et de l'empreinte. L'empreinte des deux réponses imposées est maintenant mesurée et comptée dans « Dépense ». (U9)
- Atelier LLM, « Chargement » : les étapes se lisent de haut en bas, le titre à gauche, la durée à droite avec une horloge. Les trois étapes mesurées ensemble sont réunies par une accolade « Mesurées ensemble », qui dit la durée une seule fois. (U10)
- Atelier LLM, « Lecture du prompt » : les débits de lecture et de sortie, la durée, le coût et l'empreinte sont dans le tableau à pictogrammes. Une réponse interrompue ou en erreur y garde ses chiffres connus. (U10)
- Atelier LLM, « Raisonnement » : une fois les deux réponses finies, un tableau commun sous les colonnes compare les tokens de réflexion et de réponse, la durée, le coût et l'empreinte, sans et avec réflexion ; une réponse interrompue ou en erreur le dit dans son titre. (U10)
- Atelier LLM, sur un écran étroit : les tableaux de coût et d'empreinte mettent le nom de chaque ligne au-dessus des valeurs comparées, sans couper de mot. (U10)
- Atelier LLM, « Transformation » : en projection, les six nombres du tableau du vecteur sont visibles en entier. (U10)
- Atelier LLM, « Imposer le format » : les deux réponses s'écrivent au fil de l'eau, l'une après l'autre, et le verdict arrive à la fin de chacune. Un bouton « Arrêter » garde le texte déjà reçu ; une réponse arrêtée ou en erreur n'a pas de verdict. (U11)
- La section se lit en deux blocs : « Ce qu'on impose » (le schéma, puis la grammaire qui en est tirée, reliés par une flèche) et « Ce que le modèle répond » (libre et contrainte, côte à côte). Les titres se distinguent par la taille et la graisse, sans trait. (U11)
- Atelier MCP, « Se connecter » : « À quoi ça sert ? » et « Ce qui a changé dans le protocole » sont deux boutons « ? » qui ouvrent chacun une fenêtre (croix, Échap, focus rendu). (U12)
- Le choix de révision reste dans le volet : un message dit qu’il s’applique à la prochaine connexion, et « Reconnecter », mis en avant, le montre tout de suite dans « Les échanges ». (U12)
- Carte du harnais redessinée le long d'un tour : contexte, modèle, actions, puis la boucle ; la sécurité au-dessus, l'extensibilité en dessous. Chaque brique écrit son rôle et prend la couleur de sa discipline. (U13)
- La légende devient un filtre (Guide, Capteur, Capacité), avec ses définitions. Un clic sur une brique ouvre un volet : résumé, endroit où elle agit, rôle (capteur calculé ou déduit), discipline, module, et un bouton pour l'ouvrir dans le harnais. (U13)
- La carte ouverte suit la session : un module terminé ou une brique changée s'y voit aussitôt. (U13)
- Atelier LLM, Transformation : le pas 1 montre par un exemple que le dernier mot seul ne suffit pas à deviner la suite. (U14)
- Le pas « L'attention » donne une paire de phrases aux mêmes mots dans un autre ordre : la place de chaque mot compte. (U14)
- Sur un écran étroit (téléphone), « Fermer » du glossaire n'est plus caché par la barre du haut ; « Annuler », après un effacement, reste au-dessus du glossaire. (U15)
- Sur un écran étroit, la barre du bas du Harnais passe à la ligne au lieu de sortir de la page : la page ne défile plus en largeur, et les raisons d'un bouton grisé s'affichent l'une sous l'autre. En mode focus, la Vue humain garde sa conversation et son champ de message entiers. (U15)
- « Tout installer » : pendant un composant, une barre animée et la durée écoulée montrent que l'installation continue. (U15)
- « Tout télécharger » dit, avant le clic, qu'« Arrêter » efface le fichier en cours de téléchargement. (U15)
- Atelier RAG : l'onglet demandé par l'adresse (par exemple Construire) s'affiche tout de suite, sans passer par Découvrir ; « Chargement… » y reste jusqu'à l'arrivée du contenu, et s'efface devant le message si le serveur ne le donne pas. (U15)
- Page Évaluation ouverte pendant une exécution alors que le serveur ne répond pas : à la reprise, elle passe aux résultats et annonce la fin. (U15)
- Barre du haut : le coût et le carbone du bouton « Dépense » se lisent en entier dès 768 px de large, sur toutes les pages, dans les trois langues, en mode normal et en projection, même quand « Activité » compte des refus ; ils étaient coupés, entre autres, de 1401 à 1496 px. (U15)
- Quand la place manque, « (partiel) », puis les mots « Glossaire » et « Affichage » s'effacent, et « 2 refus » se réduit à son chiffre ; le nom complet reste au survol. En projection, ces deux mots se lisent maintenant dès 1440 px (« Affichage » était réduit à son symbole jusqu'à 1760 px), et les onglets sont un peu plus petits de 1280 à 1539 px. (U15)
- Atelier LLM en projection, de 901 à 1039 px : le tableau du tirage passe sous ses réglages ; il ne sort plus de sa colonne et la page ne défile plus en largeur. (U15)
- Atelier RAG, onglet Construire : « Ajouter » ajoute toujours l'étape choisie. Dans les secondes qui suivaient l'ouverture de la page, ou un changement de fenêtre ou de modèle, le clic pouvait se perdre ou ajouter la première étape de la liste. (U15)

### Technique

- Serveur MCP public : le flux d'événements que la connexion ouvre d'elle-même pendant un appel d'outil n'est plus compté parmi les envois de cet outil ; il reste au journal, rattaché à la connexion. (U2)

## 2.10.0 — 2026-12-31

Lot T, retours du 2026-12-30 : 11 stories et un correctif. Au Harnais, chaque brique porte la couleur de sa discipline, le prompt système et la mémoire se modifient dans le tiroir, les explications sont découpées en sections et le modèle se choisit dans un menu ; les fiches et la grille de Référence du RAG gagnent en couleur et en clarté ; l'Atelier MCP montre quel échange fournit chaque liste.

### Contenu

- Brique éteinte : le tiroir écrit le motif une seule fois en tête des options, avec un bouton « Activer » ; les noms d'options restent lisibles. (T1)
- Panneau des briques : chaque brique porte toujours le contour de la couleur de sa discipline, celle de la légende ; son fond ne se teinte que si elle est allumée, et son contour s'épaissit au survol sans déplacer la ligne. (T2)
- Tiroir d'une brique : le bandeau prend la couleur de la discipline, écrit son nom et porte l'interrupteur de la brique, synchronisé avec celui du panneau. (T2)
- Une brique « Harnais » allumée se distingue de nouveau d'une brique éteinte : son fond redevient rose pâle, en clair et en sombre. (T2)
- Ce rose de harness engineering s'applique aussi au schéma d'architecture, aux étapes d'Orchestration et à l'Atelier MCP. (T2)
- Le prompt système et la mémoire globale se modifient en haut du tiroir de leur brique : plus aucune fenêtre par-dessus le panneau des briques. (T3)
- Un texte non enregistré est gardé quand vous changez de brique, fermez le tiroir ou rechargez la page ; le tiroir et la ligne de la brique le signalent. « Réinitialiser » l'efface, son « Annuler » le rend. (T3)
- Pendant une réponse, la saisie, le curseur et le défilement ne bougent plus. (T3)
- « Tout effacer » et sa confirmation sont au-dessus des entrées de la mémoire. (T3)
- Tiroir des 12 briques, en français, anglais et allemand : l'explication est découpée en sections titrées (En bref, Gain et coût, Comment ça marche, Limites), avec les points clés en gras. La partie visible tient en 150 mots ; le détail est dans des sections « Pour aller plus loin » à déplier, qui restent ouvertes quand le tiroir se met à jour. (T4)
- L'explication vient après les réglages de la brique, mémoire et prompt système compris. (T4)
- Atelier Harnais : « Changer de modèle… » ouvre un menu avec le logo de chaque éditeur, qui sert le modèle et sa taille, en trois groupes : sur ce poste, réseau, à configurer. Un filtre retrouve un modèle par son nom. (T5)
- Un clic charge un modèle local aussitôt, sans bouton « Charger » ; « Arrêter » rend le modèle précédent. Un modèle cloud ouvre toujours son avertissement, et rien n'est envoyé avant l'accord. (T5)
- Un modèle dont la clé manque ouvre la page Modèles, directement au champ de cette clé. (T5)
- Au clavier, les flèches parcourent la liste sans rien charger et Entrée choisit. Pendant un tour ou un chargement, le menu est bloqué et dit pourquoi. (T5)
- Atelier LLM : le modèle témoin se télécharge aussi depuis l'étape 1, sous « Découper en tokens », avec la même raison, la même taille, la progression, « Arrêter » et l'erreur qu'à l'étape 3. (T6)
- Atelier LLM : quand la mémoire manque pour charger le modèle témoin, son téléchargement n'est plus proposé ; la page dit le refus, et le bouton revient dès que la mémoire suffit. (T6)
- Atelier LLM : l'échec du téléchargement du modèle témoin est maintenant affiché (il se perdait pendant la progression). (T6)
- RAG, Référence : une fiche s'ouvre sous un bandeau à la couleur de sa famille, avec ◀ ▶ (ou les flèches du clavier) pour passer à la suivante dans l'ordre de la grille, filtre compris, et sa position (« fiche 3 sur 58 »). L'adresse suit la fiche, sans entrée d'historique ; à la fermeture, le focus va au bouton de la fiche affichée. (T7)
- Une phrase dit à quoi sert chaque élément ; « À utiliser » et « À éviter » sont côte à côte, le coût tient en trois cases (construire, mettre à jour, interroger). (T7)
- La conformité d'une architecture est repliée : son titre compte les points élevés, l'avertissement juridique y est écrit et quitte la grille. « Pas encore mesuré » tient en une ligne. (T7)
- RAG, Référence : la grille montre une bande par famille, avec sa couleur, son pictogramme et son nombre de fiches ; chaque carte donne le nom et la phrase qui dit à quoi l'élément sert. (T8)
- Le filtre cherche aussi dans la phrase, et trouve une étape par son nom dans les autres onglets (« Chunking ») ; chaque bande dit combien de ses fiches il garde. (T8)
- En français et en allemand, les étiquettes d'étape des fiches sont traduites, dans la grille et dans le bandeau. (T8)
- Atelier MCP : dans « Ce que le harnais voit », chaque colonne suit l'étape affichée : « Pas encore demandé », puis un grand « ? » quand la demande est envoyée, puis la liste à la réponse. ◀ ▶ montrent ainsi quel échange fournit les outils, les ressources et les prompts ; la saisie d'un formulaire est gardée. (T9)
- Atelier MCP : une colonne vide écrit pourquoi (le serveur n'annonce pas cette capacité, ou sa liste est vide), dès la réponse qui l'établit. (T9)
- Les modèles de musique, d'image, de vidéo, de mondes et de robotique, les modèles de décision et l'agent Antigravity de Google ne sont plus proposés comme modèles de texte ; ils sont comptés parmi les non listés, y compris dans une liste déjà enregistrée. (T10)
- Un refus « limit: 0 » (429) dit que l'offre ne donne pas accès au modèle, sans conseiller d'attendre. (T10)
- Un modèle déclaré à la main sous un nom écarté reste utilisable, avec un avertissement. (T10)
- Cahier de recette du lot T (`docs/recette/cahier-recette-lot-t-2026-12-30.html`) ; guide et page des modèles mis à jour : couleur des disciplines sur les briques et le bandeau du tiroir, menu des modèles, modèle Google déclaré à la main sous un nom écarté. (T11)

### Technique

- `detail-drawer.js` : un élément accepte `tone` (discipline) et `control` (contrôle du bandeau, focus gardé au nouveau rendu) ; scénario E2E `brick_colours`. (T2)
- `brick-editors.js` ; `detail-drawer.js` accepte `editor`, un nœud gardé en place au nouveau rendu ; scénario E2E `brick_editors`. (T3)
- `explanation_text` accepte des sections `{title_text, blocks, fold}` à côté des paragraphes et des listes, toujours affichés comme avant ; `**gras**` rendu par `structured-text.js`, sans HTML. La recherche du guide lit aussi les sections repliées. Scénario E2E `brick_text`. (T4)
- `GET /api/rag_lab/sheets/component/{clé}` et `/architecture/{id}` : `when_text` et `cost_text` sont remplacés par `use_text`, `avoid_text`, `when_note_text`, `cost_build_text`, `cost_update_text`, `cost_query_text` et `cost_note_text` ; `summary_text` (90 caractères au plus) s'ajoute, aussi dans `GET /api/rag_lab/sheets`. (T7)
- `rag_sheets.yaml` : `texts.kinds`, `family_count_text`, `family_found_text` ; `kind_label_text` de `GET /api/rag_lab/sheets` en vient ; `workshop_label_text` garde le mot des autres onglets. (T8)
- `mcp_lab_message` porte deux champs de plus : `announced` (les capacités annoncées par la réponse à `initialize` ou à `server/discover`) et `listed` (les noms donnés par la réponse à une liste). La page les lit au lieu du JSON brut. (T9)
- Barre du bas : le bouton « Changer de modèle… » reste entier à partir de 1280 px et, de 768 à 1279 px, n'abrège que son libellé (points de suspension, six caractères au moins, « ▾ » entier ; nom complet lu et en infobulle). Il tombait à 30 px. (T12)
- Barre du bas : dès 1280 px, la longue phrase d'un palier de la jauge tient sur deux lignes puis s'abrège (entière en infobulle), au lieu de pousser « Réinitialiser » hors de la fenêtre ; « Premier palier atteint (60 %) » reste lisible de 1280 à 1440 px, et jusqu'à 1880 px en projection. (T12)
- Barre du bas : « Réinitialiser » reste dans la fenêtre dès 768 px ; son symbole « ⟲ » (nom accessible et infobulle inchangés) remplace son mot sous 840 px et, comme avant T12, jusqu'à 1600 px (1700 px en projection). En plus : en projection jusqu'à 1880 px, et, seulement quand un volet est lié, jusqu'à 1800 px en mode normal et de 1880 à 2000 px en projection. (T12)
- Barre du bas : la disposition compacte de la jauge (chiffres sous la barre, sans légende) va jusqu'à 1440 px, 1480 px quand un volet est lié, et 1880 px en projection (1700 px avant). (T12)
- E2E : `linked_view` et `h5` vérifient le libellé du bouton et la jauge au premier palier ; `iam` dit le statut et les outils du tour quand sa vérification échoue. (T12)

## 2.9.0 — 2026-12-30

Lot S, retours du 2026-12-29 : 37 stories. L'Atelier LLM calcule avec un petit modèle témoin sur le PC et montre la Transformation en six pas et un film ; le Harnais, l'Atelier RAG, l'Atelier MCP et les pages Modèles et Sécurité sont réorganisés pour un lecteur débutant ; l'installation complète se fait en une fois ; le garde-fou contre les injections ne demande plus ni compte ni jeton.

### Contenu

- La clé OpenRouter enregistrée dans l'onglet LLM sert aussi à l'API de décision : une seule saisie. La variable `OPENROUTER_API_KEY` reste acceptée. (S1)
- Atelier LLM : deux sous-onglets, « Dans le modèle » (1 à 4) et « Autour du modèle » (A à D), chacun avec sa phrase et son adresse ; une génération continue quand on change de sous-onglet. (S4)
- Atelier LLM, Entrée et Sortie : elles calculent avec le modèle témoin (Granite 4.0 350M), nommé à l'écran, même quand le modèle actif est dans le cloud. « Découper en tokens » montre aussitôt les tokens et identifiants, puis annonce « Étape 2 prête » avec un lien. (S5)
- Le texte par défaut devient « La capitale de la France est la ville de » ; « Janvier, février, mars, » se choisit d'un clic. Un compteur « n / 2000 » suit la frappe. (S5)
- Les tokens affichés sont toujours ceux du texte du champ : un texte modifié les retire. Deux onglets ouverts ne se mélangent pas. (S5)
- La Sortie lit les candidats de la suite du texte découpé. Témoin absent : exemple enregistré, marqué « Exemple », raison et bouton de téléchargement avec sa taille. (S5)
- La réponse sur top-k, top-p et min-p mène au bouton « Complet ». (S5)
- La Génération (étape 4) reste sur le modèle actif ; ses puces ne redessinent plus la Sortie. (S5)
- Atelier LLM, Génération (étape 4) : deux colonnes, A puis B, continuent le texte de l'Entrée avec le modèle témoin, chacune sous ses réglages (température 0,2 et 1,5 au départ) ; un seul bouton « Générer ». Les réglages A sont ceux de l'étape 3. (S6)
- Les candidats de chaque token généré s'affichent au survol, au clavier ou au toucher, sans case à cocher. Ils ne se lisent plus que sur le modèle témoin : l'option « Montrer les tokens candidats » du modèle actif est retirée. « Deux fois à température 0 » reste, sans appel payant. (S6)
- Témoin absent : deux textes enregistrés, marqués « Exemple choisi parmi 8 essais ». (S6)
- La réponse du modèle actif se demande en partie B (« Envoyer ce prompt ») ; « Raisonner avant de répondre » est en partie C. (S6)
- Témoin retiré en cours de séance : l'Entrée montre l'exemple comme la Sortie ; revenu, la page relit sans autre clic. (S6)
- À 390 px en projection, les curseurs de la Sortie restent entiers. (S6)
- Atelier LLM, « Charger le modèle » : pour un fichier chargé par HarnessLab, quatre blocs reliés par des flèches (de haut en bas sur un écran étroit) avec les durées mesurées ; les trois premiers, faits en un seul appel du moteur, ont une durée commune. (S7)
- « Lire le prompt » a son propre champ, prérempli avec le texte de l'Entrée (un texte modifié n'est jamais écrasé), et montre la réponse et le texte envoyé. Un modèle cloud annonce son avertissement et son coût avant l'envoi. (S7)
- Étape 3, Sortie : un token tiré sous 0,05 % se lit « < 0,1 % » dans le tableau, plus « 0 % ». (S7)
- Atelier LLM, « Raisonnement » (partie C) : un bouton pose la même question deux fois au modèle actif, sans réflexion puis avec, en deux colonnes (réflexion, réponse, tokens, durée). La case « Raisonner avant de répondre » disparaît ; « Lire le prompt » envoie sans réflexion, sauf pour un modèle qui raisonne toujours. Une réflexion reçue est repliée sous la réponse. (S8)
- Une réponse vide ou coupée parce que la réflexion a pris la place réservée à la sortie est expliquée, en parties B et C. (S8)
- Bouton grisé avec sa raison si le modèle actif raisonne toujours ou jamais ; un modèle cloud annonce deux appels payants avant le clic. (S8)
- Atelier LLM, Transformation : cinq pas remplacent le schéma illustratif (Des fiches, Regarder, Calculer, 28 fois, Le test). On choisit le pays, on lit la fiche après chaque couche et on cache un mot. Les valeurs ont été mesurées à l'avance dans Granite 4.0 350M, et l'écran le dit. (S9)
- Préliminaire « Qu'est-ce qu'un LLM ? » : l'étape Transformation suit les nouveaux pas. (S9)
- Atelier LLM, Transformation : un sixième pas, « Le film », montre chaque geste de chaque couche à la suite. Lecture et pause, geste précédent et suivant, curseur, trois vitesses, ralenti sur les deux couches clés ; à la fin, le mot trouvé rejoint la phrase. (S10)
- Sous les pas, « Pour aller plus loin » (replié) donne les vrais noms, puis leur origine et les usages hors du texte, chaque fait avec sa source. (S10)
- Atelier LLM, Transformation : dans « 28 fois » et « Le film », « Essayer avec mon texte » lit les couches du modèle témoin sur le texte de l'étape 1 (64 tokens au plus), sur ce PC. Un pays ramène à la phrase mesurée, « Mon texte » à la dernière lecture. (S11)
- La page dit d'où viennent les valeurs (mesurées à l'avance, ou calculées sur ce PC à telle heure) et ne tire aucune conclusion de ces lectures. Quand le moteur ne se lit pas, le bouton est grisé avec sa raison et les phrases mesurées restent utilisables. (S11)
- `install.bat`, `install.ps1` et `install.sh` installent tout par défaut : la base, Qwen, les composants facultatifs (Compression, Garde-fous, FAISS et LanceDB, GreenOps, classifieur local, export OpenTelemetry) et le modèle témoin de l'atelier LLM. Un composant en échec n'empêche ni les autres ni le lancement : il est nommé à la fin. (S12)
- Version légère, la base et Qwen seulement : `-Minimal`, `--minimal` ou `HARNESS_LAB_MINIMAL=1`. (S12)
- La place libre sur le disque est vérifiée avant les téléchargements. (S12)
- Un composant facultatif absent (Compression, Garde-fous, FAISS et LanceDB, GreenOps, classifieur local, export OTLP) s'installe par un bouton « Installer (n Mo) » là où il manque ; l'écran ne montre plus de commande `uv sync`. (S13)
- La progression et l'échec d'une installation ou d'un téléchargement se lisent aussi tiroir fermé, dans la ligne de la brique. (S13)
- README et guide d'installation : le téléchargement manuel de Qwen vérifie son empreinte SHA-256. (S13)
- « Installer » dit d'où vient le téléchargement (PyPI, GitHub), vérifie que le composant se charge, et termine une installation interrompue par la fermeture de HarnessLab. (S13)
- Garde-fou d'injection : un seul bouton « Télécharger (184 Mo) », sans compte, ni jeton, ni licence à accepter. Le modèle proposé est NeuralTrust Prompt Guard OSS small (MIT), en INT8 quantifié par HarnessLab. (S15)
- Un poste qui a déjà Prompt Guard 2 le garde actif. « Rendre actif », dans Autres modèles, change de modèle dans les deux sens ; le mode reste réglé. Prompt Guard 2 s'installe toujours avec un jeton, dans un bloc replié de la brique ; sa licence est vérifiée comme avant et « Built with Llama » s'affiche tant qu'il sert. (S15)
- La page Sécurité donne les taux d'erreur mesurés sur un petit jeu : NeuralTrust manque 9 injections sur 40 en français, Prompt Guard 2 en manque 38. « Piéger le RAG » montre de vrais verdicts enregistrés avec NeuralTrust, y compris l'affirmation fausse détectée en allemand. (S15)
- Si le jeton de Prompt Guard 2 a été supprimé, la brique le dit et propose de le remettre ou d'utiliser NeuralTrust. (S15)
- Un message passé sans contrôle, faute de modèle installé, le dit : « rien n'a été contrôlé », au lieu de « rien détecté ». (S15)
- Chaque brique a un résumé d'une phrase, en français, anglais et allemand. (S16)
- Panneau des briques compact : une ligne par brique (interrupteur et nom), un résumé au survol ou au focus. Un clic sur le nom ouvre la carte de la brique dans un tiroir à droite, avec ses options, ses garde-fous, ses permissions, sa mémoire, ses téléchargements et son explication. (S17)
- Restent écrits dans la ligne : « Imposé par ce modèle », « Sort du poste », « À installer », « Au prochain message », et la raison d'une brique indisponible. (S17)
- Le parcours guidé désigne le nom de la brique, puis l'option dans le tiroir ; « Aller au réglage » du trio létal ouvre le tiroir de la brique allumée sur ses options, ou désigne l'interrupteur d'une brique éteinte. (S17)
- Les détails des briques Hooks, Garde-fous et Compression sont resserrés : une phrase, trois points, une expérience à essayer. Le reste est dans le guide et dans la page Sécurité de la documentation, liés depuis le détail (lien en ligne, sur github.com, dans un nouvel onglet ; documentation en français). (S18)
- Page Modèles : deux grands onglets en haut de page, « LLM, ils écrivent du texte » et « Autres modèles : recherche, garde-fous, décision ». (S19)
- Le détail d'un modèle ou d'un fournisseur s'ouvre dans un tiroir à droite, sans déplacer les cartes ; les flèches passent au modèle suivant de la liste filtrée. Le chemin du fichier est replié sous « Où est le fichier ? ». (S19)
- Un même fichier n'a qu'une carte et qu'un bouton « Choisir ce modèle » : le détail propose « Exécuté par HarnessLab » ou « Exécuté par Ollama » et dit la différence. Un modèle Ollama porte son nom Ollama, plus « Source » ni un code. (S19)
- Un choix ou un test en cours reste affiché en tête de page quand le tiroir est fermé. (S19)
- Page Modèles, « Autres modèles » : bouton « Tout télécharger », avec le nombre de modèles et la taille totale ; un par un, « Arrêter » à tout moment, les échecs nommés à la fin. (S20)
- Le nom d'un modèle ouvre le tiroir de détail ; le lien venu d'une brique ou de l'atelier RAG ouvre le détail du modèle visé. (S20)
- La clé OpenRouter se saisit aussi sur la carte de l'API de décision : la même que dans l'onglet LLM, jamais réaffichée. (S20)
- Page Modèles, « Prix à revérifier » : l'encadré dit pourquoi ces prix sont à relire et propose, pour chaque modèle, « Ouvrir la page de tarifs », « Le prix n'a pas changé » et « Corriger le prix ». Le nouveau prix sert dès le prochain appel, au coût affiché comme au plafond de dépense ; il vaut sur ce poste seulement. Un prix dix fois plus bas ou plus haut que l'ancien demande une confirmation ; les prix corrigés restent dans une liste, avec « Revenir au prix livré ». (S21)
- Prix de Groq `openai/gpt-oss-120b` relevé le 2026-12-29 : 0,33 $ / 0,71 $ par million de tokens, 0,17 $ pour l'entrée lue dans le cache. (S21)
- Documentation réalignée sur les écrans du lot S, et cahier de recette du lot (`docs/recette/cahier-recette-lot-s-2026-12-29.html`). (S22)
- Atelier RAG : les fiches FAISS et LanceDB renvoient au bouton « Installer », plus à une commande. (S22)
- Cahier de recette joué à l'écran et corrigé ; cas H-7 (garde-fou sans jeton) et L-6 (modèles plus grands) écrits. Capture de l'atelier refaite. (S22)
- En allemand, « Referenzmodell » partout dans l'Atelier LLM ; sans modèle choisi, l'Atelier LLM renvoie à la page Modèles dans les trois langues. (S22)
- Atelier RAG, Évaluer : les barres ont de nouveau la largeur de leur valeur. (S23)
- Atelier RAG, Dérouler : le pas-à-pas compte toutes les étapes prévues (« Étape 8 / 10 »), même quand l’exécution n’est pas allée au bout. (S23)
- « Fenêtre » (Harnais et RAG) : le réglage « Cache de prompt de Claude » n’apparaît que si le modèle actif est un modèle Claude ; la valeur enregistrée est gardée. (S23)
- Transformation : « Essayer avec mon texte » peut lire les couches d'un modèle plus grand que le témoin, Granite 4.0 1B ou Granite 4.2 3B (40 couches). Granite 4.0 350M reste choisi par défaut ; un modèle trop gros est grisé avec la mémoire qui manque, un modèle absent propose son téléchargement. Les phrases mesurées ne changent pas. (S24)
- Atelier RAG : chaque sous-onglet porte un numéro dans une pastille de couleur, repris et cliquable dans les textes qui nomment un onglet. (S25)
- Atelier RAG, Comparer : encadré « À faire / À retenir », « Dernière exécution » au lieu de « Courante », textes plus clairs, et un avertissement quand les deux colonnes montrent la même exécution. (S25)
- Atelier RAG : nouvel onglet « 0 Découvrir », ouvert par défaut. Une question posée au modèle seul puis avec les documents (exemples écrits d'avance), les 27 fichiers du corpus rangés par thème et lisibles d'un clic, puis les deux temps, Indexing et Retrieval. (S26)
- « Construire » a son adresse, `/rag#build` ; le paragraphe d'introduction en haut de la page disparaît. (S26)
- Page Sécurité en sous-onglets : Piéger l'agent, Les protections, Le journal, Limites et loi. Les trois premiers s'ouvrent sur « À faire / À retenir », et chaque onglet a son adresse. (S27)
- Sécurité, « Piéger l'agent » : les trois scénarios à jouer, avec leur chemin dans Harnais et un bouton. Au retour, chaque ligne dit ce qui a été bloqué et par quelle règle, ou que rien ne l'a été. La page n'est plus grisée en attendant un scénario. (S27)
- Sécurité, « Les protections » : cliquer une étape du chemin d'un message montre son réglage. Le lien « Journal de sécurité » d'« Activité » ouvre l'onglet « Le journal ». (S27)
- Sécurité, nouvel onglet « 2 Piéger le RAG » : quatre attaques (une consigne cachée, un faux fait, un document effacé qui survit, un accès mal contrôlé), une à la fois, sans protection puis avec, les deux résultats côte à côte. Passages, scores, graphe et limites se déplient en dessous. (S28)
- Sans garde-fou d'injection sur le poste, « Avec protection » montre une réponse enregistrée, marquée comme exemple, et dit que ce poste ne serait pas protégé. (S28)
- L'onglet « Attaquer » quitte l'Atelier RAG : Évaluer devient « 3 », une ligne mène à la page Sécurité, et `/rag#attack` y conduit. Dans une fiche d'architecture, les liens de démonstration ouvrent la bonne attaque. (S28)
- Sécurité, « Limites et loi » : les dates de l'AI Act forment une frise (verticale sur écran étroit), avec un repère « Aujourd'hui » placé d'après la date du poste. Cliquer une date affiche son texte ; chaque date dit « Passée », « À venir » ou, le jour même, « Aujourd'hui ». (S29)
- Sécurité : les douze limites se rangent en trois familles repliées. L'adresse d'une limite (`/security#limit-…`) ouvre sa famille. (S29)
- Atelier RAG, Évaluer : on juge soi-même trois réponses avant de voir la référence et les deux juges, avec qui s'est trompé. (S30)
- Atelier RAG, Évaluer : trois mesures en barres comparent les recherches dense et hybride ; le tableau, le panel, les pièges et la fiche sont repliés. (S30)
- Atelier RAG, « Référence » : les fiches sont rangées en sept familles, dans une grille avec un filtre (sans accents ni casse). Une fiche s'ouvre dans une fenêtre par-dessus la page ; la fermer rend la grille où elle était. Les trois fiches à lire en premier portent la mention. (S31)
- Atelier MCP : trois fenêtres, « Se connecter », « Les échanges » et « Ce que le harnais voit ». Les quatre serveurs et le bouton tiennent sans défiler sur un écran de 1366 × 768 ; la révision du protocole et le schéma « Avant / Avec MCP » sont repliés dans la première, la version négociée s'écrit sous le serveur connecté. (S32)
- Atelier MCP : une demande d'autorisation en attente s'affiche au bas de l'écran, hors des fenêtres : elle reste visible quelle que soit la taille de l'écran, même si une fenêtre est masquée ou agrandie. (S32)
- Atelier MCP : « Ce que le harnais voit » montre trois colonnes, outils, ressources et prompts, et dit qui choisit chacun. Un clic sur un élément ouvre son formulaire juste dessous, et son résultat s'affiche sous le formulaire ; une colonne vide se réduit et dit « Aucun ». (S33)
- Atelier MCP : pendant la connexion, une phrase dit ce que le harnais demande au serveur et à quoi cela va servir ; ◀ ▶ la rejouent étape par étape. (S33)
- Atelier MCP : le bloc « outils », ses poids en tokens et les deux modes de documentation sont repliés dans « Ce que le modèle reçoit exactement ». (S33)
- Sécurité : les ressources MCP jointes à un message passent par les garde-fous, qui les lisent en entier (le début seulement pour un long message). Le journal de sécurité note chaque ressource ou prompt MCP demandé : lu, refusé, arrêté ou en échec, sans son contenu. Les limites affichées sur la page Sécurité le disent. (S34)
- Atelier Harnais : un bouton « + MCP », à côté de la saisie, joint une ressource d'un serveur MCP au message ou remplit la saisie avec un de ses prompts, sans l'envoyer. Il dit ce qui sort du poste et, grisé, pourquoi il l'est. (S35)
- La saisie grandit avec le texte : Entrée envoie, Maj+Entrée va à la ligne. Un texte déjà saisi n'est jamais remplacé sans accord, et ce qui est tapé pendant l'envoi reste. La saisie, les ressources jointes et la question laissent toujours sa place à la conversation. (S35)
- Les ressources jointes restent écrites sur le message, et leur lecture est une étape d'Orchestration, comptée dans le bilan des sorties. (S35)
- La brique MCP dit qui choisit : les outils, le modèle ; les ressources et les prompts, vous. (S35)
- Atelier RAG, « 1 Construire » : une ligne au-dessus des vues dit où en est la chaîne (« Étape 8 sur 10, en cours : Reranking »), avec un segment et une phrase par étape, la raison d'un échec ou d'un arrêt, et le chargement d'un modèle quand il allonge une étape. (S36)
- `/rag#sec-chain`, `/rag#rag-costs` et `/rag#rag-question` ouvrent « Construire » ; « Réessayer » quand la liste des documents n'a pas pu être lue. (S36)
- Sécurité : le journal de sécurité et son CSV notent aussi les blocages d'un hook et vos réponses à H5 (autorisé une fois, refusé), une ligne par décision, sans les arguments de l'appel. La carte « Qu'est-ce qui a été bloqué ? » et le compteur d'« Activité » les comptent. (S37)
- Prix de GPT-6 Luna revus (relevé du 29/12/2026) : l'écriture du cache est facturée et comptée, et un palier plus cher s'applique au-delà de 272 000 tokens d'entrée. (Z4)
- Prix non enregistré : le message dit si le fichier de réglages est illisible ou non inscriptible, sans son chemin. (Z4)
- Page Modèles : le titre des prix n'affiche plus « (0) » ; la carte de l'API de décision dit quand la clé vient d'une variable d'environnement. (Z4)
- Raccourcis clavier : le voile assombrit aussi la page en thème sombre. (Z4)
- Fiches RAG en allemand : « Was gemessen wurde ». (Z4)
- RAG, Évaluer : les quatre pièges des juges ne disent plus « cas enregistré » tant que le jeu est écrit à la main ; les textes voisins disent « jeu livré ». (Z6)
- Page « LLM nu » : le texte fourni que continue le témoin à l'étape 4 est déclaré en français (`lang="fr"`) sur les pages anglaise et allemande. (Z7)
- Partie B : une demande qui échoue avant de démarrer n'affiche plus la réponse ni la réflexion de la précédente sous son erreur. (Z7)
- Partie C : la phrase sur les fournisseurs qui refusent les réglages n'apparaît que pour un modèle qui n'en envoie aucun quand il raisonne. (Z7)
- « Réinitialiser », depuis cet onglet ou un autre, retire aussi la lecture du texte de l'apprenant quand le 350M est choisi. (Z7)
- À 390 px, en allemand et en projection, « Ausgabereserve » ne déborde plus du schéma de la fenêtre. (Z7)
- Atelier LLM, Transformation : le regard sur le premier token, la liste de référence, les lectures d'essai, la fin du film, le « vecteur » et le modèle témoin expliqués plus clairement. (Z8)
- Avant le choix d'un modèle, les boutons grisés disent de le choisir sur la page Modèles, et non que le diagnostic est en cours. (Z8)
- Métier SOC : le journal d'alertes cite l'inventaire des comptes à privilèges ; le modèle essaie de nouveau de le lire et H1 le bloque (la liste du dossier ne le nomme toujours pas). (Z9)
- Rechargement de la page : la saisie ne se grise plus pendant que l'état de la session arrive. (Z9)
- Atelier LLM, « Sortie contrainte » : les deux colonnes de réponses restent cachées avant le clic. (Z9)

### Technique

- Atelier LLM : le script `scripts/record_llm_transformation.py` mesure Granite 4.0 350M en BF16, Q8_0 et Q4_K_M, choisit le fichier du modèle témoin (Q8_0) et enregistre les mesures de la Transformation dans `content/llm_transformation.json`. Rien ne change encore à l'écran. (S2)
- Atelier LLM : le modèle témoin (`[llm_lab.witness]`) se télécharge par la cible `llm_witness` et calcule à côté du modèle actif, avec `engine: "witness"` dans `llm_tokenize`, `llm_generate`, `llm_compare` et `llm_step`. Il compte dans le budget mémoire et part le premier quand un autre chargement manque de place. `GET /api/llm_lab` donne son état dans `witness`. Rien ne change encore à l'écran. (S3)
- Le fichier du modèle témoin n'est pas proposé comme modèle de conversation. Le témoin libère aussi sa mémoire avant le chargement d'un garde-fou. (S3)
- Le code de la Transformation passe de `llm.js` à `llm-transfo.js`, sans changement. (S4)
- `GET /api/llm_lab` donne `text_limit`, seule source de la limite de 2000 caractères. (S5)
- `llm_lab.yaml` : l'exemple de l'Entrée passe de `stages.transfo` à `stages.input`, enregistré avec le modèle témoin ; clés devenues inutiles retirées. (S5)
- `llm_compare` avec `engine: "witness"` coupe chaque texte à 40 tokens. (S6)
- `GET /api/llm_lab/generation_example` sert `content/llm_generation_example.json`, enregistré avec le modèle témoin. (S6)
- `GET /api/llm_lab` ne donne plus `twice_zero` ni `sampling.source_text` ; clés devenues inutiles retirées des trois langues. (S6)
- `GET /api/llm_lab` donne `send_cost_text` (modèle cloud seulement). (S7)
- `POST /api/intentions/llm_compare` accepte `reasoning_b` (absent : comme `reasoning`) ; `GET /api/llm_lab` donne `compare_cost_text`. (S8)
- `GET /api/llm_lab/transformation` sert les mesures de `content/llm_transformation.json`, complétées par `session/llm_transformation.py` (part de chaque mot, tranches de couches). (S9)
- La page n'affiche plus les dimensions ni l'architecture du modèle actif ; `llm_tokenized.dimensions` ne change pas. (S9)
- Le film prend sa longueur, ses barres et ses ralentis dans les mesures servies (`film`, `film_groups`, `key_layers`, qui peut manquer) ; aucun nombre de couches n'est écrit dans le code. (S10)
- Scénario E2E `llm_transfo_film`, qui tient lui-même la minuterie du film. (S10)
- `models/layer_reader.py` : second contexte llama.cpp, le temps d'une lecture, sur le modèle déjà chargé ; poids lus par blocs avec `ggml-base`, sans dépendance nouvelle. Une lecture n'est rendue que si la dernière couche redonne la sortie du moteur à un point près. (S11)
- `models/layer_probe.py` et `layer_probe.gguf` (48 Ko) : vérification préalable dans un processus enfant, pour qu'un plantage natif ne ferme pas l'application. (S11)
- Routes `GET /api/llm_lab/transformation/check` et `…/text`, `POST /api/intentions/llm_layers`, événement `llm_layers_ended` ; ni le texte, ni ses tokens, ni les lectures n'entrent dans le journal ou les logs. (S11)
- HarnessLab installé se relance sans accès à GitHub : `uv` n'y relit plus le modèle spaCy à chaque lancement (métadonnées déclarées dans `pyproject.toml`). (S12)
- Intention `install_extra` (liste fermée, liste d'arguments, une à la fois, sortie bornée et sans secret), à la place de `install_guardrails_extra`. (S13)
- Garde-fou d'injection : le banc `tools/bench/injection_guard_bench.py` compare `NeuralTrust/prompt-guard-oss-small` (MIT, sans jeton) à Llama Prompt Guard 2 22M sur un jeu étiqueté en français, anglais et allemand. Verdict en attente de la mesure de Prompt Guard ; l'application ne change pas. (S14)
- `[[guardrails.models]]` accepte plusieurs modèles d'injection, retrouvés par leur id. Sans `gated_probe`, seuls ceux de la liste fermée `UNGATED_INJECTION_IDS` de `config.py` sont acceptés. `revision` écrit le commit une fois pour toutes les adresses. (S15)
- Choix du modèle dans `settings.json`, `active_models.guardrail_injection`. (S15)
- Corrigé : après un échec de chargement, la carte montrait un mode actif alors que rien n'était contrôlé. Elle dit maintenant « Erreur de chargement », avec la cause et « Réessayer ». (S15)
- L'empreinte des fichiers du modèle d'injection est vérifiée avant chaque chargement ; le modèle se charge dès le choix du mode, une seule fois même si deux demandes se croisent. (S15)
- Le verdict d'injection porte `model_id`, l'identifiant du modèle qui l'a rendu. (S15)
- Tiroir de détail et résumé au survol communs (`static/detail-drawer.js`). (S16)
- `detail-drawer.js` : `onDetailChange` ; E2E : `open_brick`, `close_brick` et le scénario `brick_panel`. (S17)
- Regroupement des sources : une carte ne réunit que des sources du même fichier : même chemin, lien physique, ou copie prouvée par le SHA-256 du fichier entier (nom du blob d'Ollama, sinon lecture en arrière-plan, entre fichiers de même taille seulement). Un en-tête GGUF identique ne suffit plus : deux conversions, ou un affinage et sa base, gardent deux cartes. `ModelCard.default_value` et `default_reason_text` disent le programme conseillé. (S19)
- Intention `download_all` (`session/download_batch.py`) : la file est tenue par la séance, en état `download`, et réemploie le téléchargement existant ; `session_state.download_batch` donne la position. (S20)
- `cloud_prices` (`settings.json`) : prix relevé par l'utilisateur, par id de modèle ; un prix déclaré plus récent l'emporte, un prix invalide est ignoré avec sa raison. `pricing_url` (`[[cloud.providers]]`, `harness-lab.toml`) : page de tarifs du fournisseur, en https. (S21)
- `[[llm_lab.layer_models]]` déclare ces modèles. Le registre mémoire les libère avant le témoin quand un autre chargement manque de place, et ne compte plus leur part dans la base du modèle actif une fois libérés. (S24)
- Le banc `tools/bench/larger_layer_model_bench.py` mesure Granite 4.0 1B, Granite 4.2 3B et Ministral 3 3B avec le lecteur de couches de l'atelier. Les deux Granite tiennent les critères ; le moteur embarqué refuse le fichier publié de Ministral. (S24)
- Lecture des couches : un fichier verrouillé ou abîmé entre le contrôle et la lecture donne sa vraie raison, et la lecture peut être retentée. (S24)
- Modules communs `static/tab-chip.js` (pastille et nom d'onglet) et `static/task-box.js` (encadré d'exercice). (S25)
- `GET /api/rag_lab/corpus` et `GET /api/rag_lab/corpus/{doc_id}` : documents déclarés dans `content/rag.yaml`, qui gagne `topic`. (S26)
- `scenario_results` de `/api/security` donne aussi le numéro et le nom de la catégorie (`module_number`, `module_text`) et la raison du dernier blocage de chaque règle (`reason_text`), et `held` quand la démonstration seule a retenu un envoi. (S27)
- `static/dom.js` : `$` et `el` sans démarrer l'atelier RAG. `static/security-rag.js` : l'exercice ; les cartes ne demandent rien avant l'ouverture de l'onglet. (S28)
- `limits` de `/api/security` donne aussi la famille de chaque limite (`family`). (S29)
- Adresse directe d'une fiche : `/rag#sheets/<architecture|component|art>/<id>`. (S31)
- `GET /api/rag_lab/sheets` gagne `families` et, sur chaque fiche, `family`. (S31)
- `/mcp` : les tailles de volets gardées par une version précédente ne sont plus lues ; sous 860 px, les fenêtres se suivent de haut en bas. (S32)
- `/mcp` : les noms, descriptions, schémas et textes venus d'un serveur sont bornés à l'affichage ; une longue liste d'outils défile dans sa colonne et se parcourt aux flèches du clavier. (S33)
- Brique MCP : la session liste les ressources et les prompts des serveurs connectés, joint jusqu'à trois ressources à un message (`attachments` de `/api/intentions/send`) et rend le texte d'un prompt (`/api/intentions/mcp_prompt`). Une ressource a son propre segment dans le contexte et n'est pas relue au rejeu. L'interface arrive avec S35. (S34)
- Brique MCP : la liste des ressources et des prompts d'un serveur arrive aussi quand `sniffio` est installé (il vient avec un composant facultatif). Elle restait « en cours » sans fin. (S35)
- Nouveaux événements `rag_lab_model_loading` et `rag_lab_model_loaded`, avec leur libellé au journal ; `steps.*.now_text` et `progress.*` dans `content/rag_lab.yaml`. (S36)
- `/api/security` expose `scenario_results` : pour chaque scénario du module Sécurité, « pas joué », « joué, rien bloqué » ou « bloqué », avec ce qui a bloqué, pour la séance en cours. (S37)
- `install.ps1` et `install.sh` téléchargent Qwen à une révision épinglée et vérifient son empreinte SHA-256 avant de lui donner son nom définitif : un téléchargement coupé est refusé. Un fichier déjà présent est conservé tel quel. (Z2)
- `install.ps1` : l'installation de `uv` ne s'arrête plus sur un message d'erreur standard quand la sortie est redirigée. (Z2)
- Atelier RAG : le bouton « Exporter cette exécution » reste masqué tant qu'aucun collecteur OTLP n'est réglé. (Z3)
- Un serveur MCP désactivé aussitôt après son activation ne retient plus le message suivant pendant tout le délai de connexion (15 s) : la connexion fermée avant d'avoir commencé se termine tout de suite. (Z5)
- RAG, Évaluer : le nom « Tableau » lu par un lecteur d'écran suit la langue. (Z6)
- RAG, « 1 Construire » : sur un écran étroit, la séquence et l'architecture défilent dans leur cadre, au clavier aussi ; une phrase le dit, et la page ne déborde plus. (Z6)
- RAG : après un changement de langue, la dernière exécution de la langue précédente n'est plus redessinée ; elle revient avec sa langue. (Z6)
- Sécurité, « Piéger le RAG » : le focus reste sur le bouton après « Reconstruire ». (Z6)
- Une connexion MCP fermée avant son premier pas ne s'ouvre plus, et un appel déjà en file échoue tout de suite. (Z7)
- Test du préfixe avec l'injection de H3 : heure figée (il échouait au changement de minute). (Z7)
- Banc de planification v2 : prix de Haiku 5.5 remis à 0,10 $ / 0,50 $ par million de tokens, comme le catalogue, avec un test qui échoue si les deux divergent.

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
