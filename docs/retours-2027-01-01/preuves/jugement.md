# Jugement des preuves, retours du 2027-01-01

Jugé d'après les messages et les dix captures d'Anaël, puis les captures de preuve, ouvertes une à une. La spec et le code n'ont été consultés qu'après, pour lever un doute. Quand une image ne suffisait pas, l'application a été rejouée (modèles simulés) : c'est alors écrit.

**Résultat en vigueur : 30 lignes confirmées (R02 à R30, et R32). R31 et R33 sont rouvertes, chacune pour un seul texte à corriger. R01 : la liste est complète, elle se ferme avec ces deux corrections.**

- **Premier passage (2027-01-01)** : 25 lignes confirmées, 4 rouvertes (R13, R18, R23, R25).
- **Second passage (2027-01-02, code `8c445fb3`)** : nouvelles captures de R03, R11, R13, R18 à R27 et R30, toutes rouvertes et rejugées. Les 4 lignes rouvertes sont corrigées. Les autres lignes gardent leur verdict du premier passage et n'ont pas été recapturées.
- **Troisième passage (2027-01-02)** : R31, R32, R33, puis R01. Pour R31, 44 images du GIF ont été regardées en taille réelle, sur 732, et 9 images de la vidéo.

| N° | Verdict | Ce que l'on voit | Image |
|---|---|---|---|
| R01 | **rouverte, en attente de R31 et R33** (3e passage) | Toutes les phrases ont maintenant une ligne, et chaque ligne a une capture. Deux captures montrent encore un défaut. Détail plus bas. | retours.md |
| R02 | confirmée | Dollar violet, éclair jaune, feuille verte, goutte bleue. L'horloge est grise : choix écrit dans la spec, à signaler à Anaël. | R02 |
| R03 | confirmée (2e passage) | Titres de section, deux colonnes pour le cache, barres, anneaux, explications repliées, presque plus de gras. `*` (prix inconnu) et `†` (empreinte non mesurée) ont chacun leur note juste dessous. Seul « Partiel : 2 appels sur 3 » reste elliptique (voir « Autres défauts »). | R03-a, b, c |
| R04 | confirmée | Le message passe à la ligne dans la boîte ; rien ne dépasse (mesuré aussi). | R04 |
| R05 | confirmée | Onglets en trois groupes, boutons de droite homogènes, rien de coupé à 1600 ni à 1280 px. | R05-a, b, c |
| R06 | confirmée | L'icône de « Modèles » a été retirée : l'onglet est comme les autres. | R06 |
| R07 | confirmée | Couleur limitée au logo, au soulignement de l'onglet actif et aux icônes coût et carbone ; lisible en clair et en sombre. | R07-a, b |
| R08 | confirmée | « Dépense » en gris normal, montants en noir gras avec icône. Ils restent dans le bouton. | R08 |
| R09 | confirmée | Titres « Surprise » et « Résumé », avec majuscule. | R09 |
| R10 | confirmée | « Scénario suivant : Mémoire courte » à l'étape 3 sur 3. Rejoué : le clic ouvre bien « Mémoire courte », étape 1 sur 4. | R10 |
| R11 | confirmée (2e passage) | Une ligne d'étape dans un scénario de chacun des 11 modules. RAG non installé : une seule consigne (télécharger, puis construire l'index) et un bouton « Passer cette étape ». Au premier passage : les 37 scénarios ont des étapes, 28 menés à leur fin par clics. | R11-m1 à m11, R11-fin |
| R12 | confirmée | Après 700 px de défilement, les boutons sont toujours en haut, sur fond opaque. | R12-a, b |
| R13 | confirmée (2e passage) | Tableau, gras retiré. Lu et Écrit en rouge brique, Coût violet, Électricité jaune, Carbone vert, Durée gris. Plus aucune icône de mesure noire. | R13 |
| R14 | confirmée | « Essayer avec mon texte », puis « Mon texte », sur fond vert clair. | R14, R14-b |
| R15 | confirmée | Étiquette « Ralenti » et cadre de lecture sur fond jaune clair, bord brun. | R15 |
| R16 | confirmée | Jugé sur les mesures, pas sur l'image : 9 s par geste ralenti. La spec donne 5 s avant ; `resume.md` ne rappelle pas cette valeur de départ. Le confort de lecture reste à sentir par Anaël. | R16 |
| R17 | confirmée | Une, deux et trois flèches devant Lent, Normal et Rapide. | R17 |
| R18 | confirmée (2e passage) | Tous les tokens ajoutés sont entiers, pas seulement le dernier : « ␣Lisbon » tient en fin de ligne 1, « ␣une » et « ␣pour » commencent les lignes suivantes avec leur « ␣ ». Mesuré sur 15 tirages : aucun bloc coupé. | R18-a, b |
| R19 | confirmée (2e passage) | Ligne sous le token : mêmes icônes et mêmes couleurs qu'ailleurs. | R19 |
| R20 | confirmée (2e passage) | Réglages et textes de A et B à la même hauteur (422 px des deux côtés). La température s'affiche bien « 1,5 ». | R20 |
| R21 | confirmée (2e passage) | Quatre icônes en couleur, horloge grise. | R21 |
| R22 | confirmée (2e passage) | Tableau de 321 px au lieu de toute la largeur ; colonnes proches et sans chevauchement. | R22 |
| R23 | confirmée (2e passage) | Les deux débits en rouge brique, Coût violet, Électricité jaune, Carbone vert, Eau bleue, Durée grise : les mêmes couleurs qu'ailleurs. | R23 |
| R24 | confirmée (2e passage) | Colonnes proches, tableau de 243 px. | R24 |
| R25 | confirmée (2e passage) | Tokens de réflexion et de réponse en rouge brique, les autres comme ailleurs. Colonnes rapprochées. | R25 |
| R26 | confirmée (2e passage) | Icônes en couleur, colonnes rapprochées. La seconde est plus large à cause de son titre long. | R26 |
| R27 | confirmée (2e passage) | La phrase dit que MCP a changé, de choisir la version avant de se connecter, et où voir la différence. Vrai pour les quatre serveurs : le choix vaut pour le glossaire, les trois autres se connectent toujours en handshake (vérifié dans le code). | R27 |
| R28 | confirmée | « Stateless (2026-07-28) » et « Handshake (avant) », comme validé par Anaël. | R28-a, b |
| R29 | confirmée | Question en titre, phrase d'explication, encadré « Par où commencer ? » avec trois gestes et un bouton. À faire valider par Anaël : lui seul peut dire s'il comprend. | R29 |
| R30 | confirmée (2e passage) | Trois réponses côte à côte, boutons « Mis en forme » et « Texte brut » visibles. Une ombre en bas signale que le texte continue ; rejoué : il défile bien. | R30-a, b |
| R31 | **rouverte, en partie** (3e passage) | Le GIF est bien refait, avec la nouvelle interface partout. Mais une légende est fausse : « Le poids des outils en tokens » (Atelier MCP, 2 secondes) encadre un volet où aucun nombre de tokens ne paraît. Détail plus bas. | R31-a, b, c |
| R32 | confirmée (3e passage) | Coûts de l'Atelier RAG : dollar violet, éclair jaune, feuille verte, horloge grise, comme ailleurs. « Détail par appel » : vu en couleur en rejouant au 2e passage. R32-b ne le montre pas, contrairement à ce qu'annonce `resume.md` : on y voit la page Harnais. | R32-a, R13 |
| R33 | **rouverte, en partie** (3e passage) | « Lazy loading (chargement à la demande) » est corrigé, deux fois sur la carte MCP et partout dans les textes français. Il reste un libellé en français d'abord : « Avec contexte (contextual retrieval) », dans les fiches de l'Atelier RAG (visible dans le GIF). | R33-a |

## R11 : ce qui a été parcouru (premier passage)

- **Menés à la fin par clics (28)** : les scénarios des modules 1, 2, 3, 4, 5, 6, 7, 9 et 11, « Compression » (module 8), « Faire échouer l'agent » (module 10), et trois scénarios hors programme.
- **Arrêtés avant la fin (4), sans défaut établi** : « Compaction » laisse le choix à l'apprenant ; le reranking demande un modèle absent du banc et propose « Passer cette étape » ; deux scénarios d'évaluation envoient vers la page Évaluation, où mon script s'arrêtait.
- **Non joués (5)** : la comparaison d'évaluations et quatre scénarios hors programme. Leurs étapes existent dans le contenu.

## R31 : le GIF du README

**Ce qui est bon**
- Nouvelle interface sur toutes les images regardées : barre en trois groupes, icônes en couleur, étapes guidées, « Stateless / Handshake », page Évaluation refaite. La vidéo montre le même film (73 s).
- Le texte du README dit vrai : chaque scène citée est dans le GIF, dans l'ordre. Les deux liens existent.
- Aucune donnée personnelle vue : ni nom d'utilisateur, ni chemin du PC. On lit seulement la date et l'heure de la prise. « Pascal » est un exemple de l'application.

**À corriger**
- « Le poids des outils en tokens » : déplier « Ce que le modèle reçoit exactement » si le nombre s'y trouve, ou changer la légende, par exemple « Ce que le serveur propose ». À refaire dans le GIF et dans la vidéo.

**Mineurs, sans bloquer**
- « La conformité de l'architecture » recouvre le bouton de fermeture de la fiche (environ 2 s).
- Cette scène s'intitule « coût, littérature, conformité », mais seule la conformité est montrée.
- Le lien « Captures à la charte v2.1 » ouvre des images de l'ancienne interface (`atelier-clair.png` : icône de « Modèles », ancienne barre). Le lien dit vrai sur la version, mais le visiteur verra deux interfaces différentes.

## R01 : toutes les phrases ont-elles une ligne ?

Oui, depuis l'ajout de R31, R32 et R33. Les trois points du second passage sont réglés : la ligne des icônes « partout ailleurs » existe, les états sont à jour, et le retour perdu du 2026-12-31 a sa ligne.

Pour fermer R01, il reste deux textes à corriger et à recapturer :

1. **R31** : la légende « Le poids des outils en tokens ».
2. **R33** : « Avec contexte (contextual retrieval) » devient « Contextual retrieval (avec contexte) » (`content/rag_lab.yaml`, ligne 190). Capture à prendre : Atelier RAG, onglet « Référence ». Même ordre à revoir pour la bulle « Résumé (compaction) » (`ui.yaml` ligne 539, `messages.yaml` ligne 292, `scenarios.yaml` ligne 1010) : lu dans les textes, pas vu à l'écran.

## Réponses aux questions d'Anaël

- **L'icône de « Modèles » est-elle pertinente ?** Non. La clé à molette se lisait comme un crayon, et c'était le seul onglet à icône. Elle est retirée.
- **Faut-il de la couleur dans la barre ?** Un peu : sur les icônes de coût et de carbone, pour les repérer. Les onglets restent neutres, sauf l'onglet actif, souligné en bleu.
- **Faut-il sortir les montants du bloc « Dépense » ?** Non. Ils restent dans le bouton qui ouvre le bilan, mais en noir gras avec icône, alors que le titre est en gris.
- **Pourquoi n'y avait-il pas de bouton « Scénario suivant » ?** Il existait, mais la dernière étape attendait une case cachée derrière « Étape 3 sur 3 ». Le test la cochait sans passer par l'écran.
- **Pourquoi pas d'étapes dans les autres modules ?** Le travail de décembre n'avait fait que le module 1 et reporté le reste ; personne ne l'avait repris.
- **Que faire dans l'onglet Évaluation ?** Lancer trois fois un même cas, comparer les trois réponses, changer une seule chose (modèle ou prompt), relancer. L'encadré « Par où commencer ? » le dit à l'écran.
- **Comment s'assurer que tous les retours sont pris en compte ?** Une ligne par demande, une capture prise en cliquant comme vous, et un juge qui n'a pas codé. Cette méthode a fait rouvrir quatre lignes.

À savoir : l'icône de durée est grise par choix. Si vous la voulez en couleur, dites-le.

## Autres défauts (non demandés)

**Levés au second passage**
- Les quatre défauts moyens : « (partiel : 2 appels sur 3) » répété, deux notes sous le même `*`, cadre du guidage qui recouvrait ses voisins, consignes contradictoires du RAG.
- Parmi les mineurs : « 1 appels », texte des essais coupé sans le signaler, bulles de prompt trop serrées, espace avant le point de « Étape 1 sur 3 ».
- Le « 1.5 » du réglage B s'affiche maintenant « 1,5 ».

**Restants, mineurs**
- Bilan : « Partiel : 2 appels sur 3 » ne dit pas de quoi. Par exemple : « Le fournisseur n'a donné ce chiffre que pour 2 appels sur 3. » Et « ≥ 0 tokens » n'apprend rien (R03-a).
- Bilan : « Hors anneau, sans prix déclaré » est du jargon (R03-b).
- Évaluation : deux listes 1-2-3 l'une sous l'autre et deux boutons « Lancer 3 fois » (R29). Les réponses apparaissent ensuite deux fois, en colonnes puis dans « Ce que l'agent a fait ».
- Évaluation : l'étape « 2. Lire les échecs » s'allume même quand les trois essais réussissent.
- Icônes du guidage seules à la ligne suivante (R11-m2, m4, m7, m9, m10) ; « ? » seul en fin de bulle (R11-m7).

Aucun nouveau défaut moyen ou grave vu au second passage.
