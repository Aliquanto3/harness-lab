# Jugement des preuves, retours du 2027-01-01

Jugé d'après les messages et les dix captures d'Anaël, puis les captures de preuve, ouvertes une à une. La spec et le code n'ont été consultés qu'après, pour expliquer un doute. Quand une image ne suffisait pas, l'application a été rejouée (modèles simulés) : c'est alors écrit.

**Résultat : 25 lignes confirmées sur 29, 4 rouvertes (R13, R18, R23, R25), aucune preuve insuffisante après rejeu.**

- R18 est le même défaut que celui signalé, déplacé d'un token.
- R13, R23 et R25 ont une seule cause : deux pictogrammes de ces tableaux sont restés noirs.

| N° | Verdict | Ce que l'on voit | Image |
|---|---|---|---|
| R02 | confirmée | Dollar violet, éclair jaune, feuille verte, goutte bleue. L'horloge est grise : choix écrit dans la spec, à signaler à Anaël. | R02 |
| R03 | confirmée | Titres de section, deux colonnes pour le cache, barres d'économies, anneaux, explications repliées, presque plus de gras. Reste lourd quand des prix manquent (voir « Autres défauts »). | R03-a, b, c |
| R04 | confirmée | Le message passe à la ligne dans la boîte ; rien ne dépasse (mesuré aussi). | R04 |
| R05 | confirmée | Onglets en trois groupes, boutons de droite homogènes, rien de coupé à 1600 ni à 1280 px. | R05-a, b, c |
| R06 | confirmée | L'icône de « Modèles » a été retirée : l'onglet est comme les autres. | R06 |
| R07 | confirmée | Couleur limitée au logo, au soulignement de l'onglet actif et aux icônes coût et carbone ; lisible en clair et en sombre. | R07-a, b |
| R08 | confirmée | « Dépense » en gris normal, montants en noir gras avec icône. Ils restent dans le bouton. | R08 |
| R09 | confirmée | Titres « Surprise » et « Résumé », avec majuscule. | R09 |
| R10 | confirmée | « Scénario suivant : Mémoire courte » à l'étape 3 sur 3. Rejoué : le clic ouvre bien « Mémoire courte », étape 1 sur 4. | R10 |
| R11 | confirmée | Une ligne d'étape dans un scénario de chacun des 11 modules. Les images ne montrent que l'étape 1, et la fin du seul module 1. Complété : les 37 scénarios ont des étapes ; 28 ont été menés à leur fin par clics, dans tous les modules (détail plus bas). | R11-m1 à m11, R11-fin |
| R12 | confirmée | Après 700 px de défilement, les boutons sont toujours en haut, sur fond opaque. | R12-a, b |
| R13 | **rouverte, en partie** | Fait : tableau, gras retiré, horloge grise, dollar, éclair et feuille en couleur. **Manque : les icônes de « Lu » et « Écrit » sont noires**, alors qu'Anaël demande des icônes « en couleur au lieu de noir ». | R13 |
| R14 | confirmée | « Essayer avec mon texte », puis « Mon texte », sur fond vert clair. | R14, R14-b |
| R15 | confirmée | Étiquette « Ralenti » et cadre de lecture sur fond jaune clair, bord brun. | R15 |
| R16 | confirmée | Jugé sur les mesures, pas sur l'image : 9 s par geste ralenti. La spec donne 5 s avant ; `resume.md` ne rappelle pas cette valeur de départ. Le confort de lecture reste à sentir par Anaël. | R16 |
| R17 | confirmée | Une, deux et trois flèches devant Lent, Normal et Rapide. | R17 |
| R18 | **rouverte, en partie** | Le dernier token passe bien entier à la ligne. **Mais, dès qu'il n'est plus le dernier, il est de nouveau coupé** : le fond gris de « ␣Lisbon » laisse son « ␣ » en fin de première ligne et « Lisbon » commence la deuxième. C'est la coupure de la capture 7. La mesure « 0 sur 10 » ne compte que le dernier token. | R18-b |
| R19 | confirmée | Ligne sous le token : mêmes icônes et mêmes couleurs qu'ailleurs. | R19 |
| R20 | confirmée | Réglages et textes de A et B à la même hauteur (422 px des deux côtés). | R20 |
| R21 | confirmée | Icônes en couleur, horloge grise. | R21 |
| R22 | confirmée | Tableau de 321 px au lieu de toute la largeur ; colonnes proches et sans chevauchement. | R22 |
| R23 | **rouverte, en partie** | Les mesures de coût et d'empreinte sont en couleur. **Manque : « Débit de lecture » et « Débit de sortie » ont encore leurs icônes noires**, celles de la capture 9. | R23 |
| R24 | confirmée | Colonnes proches, tableau de 237 px. | R24 |
| R25 | **rouverte, en partie** | Colonnes rapprochées : fait. Couleurs : **« Tokens de réflexion » et « Tokens de réponse » ont encore leurs icônes noires**, celles de la capture 10. | R25 |
| R26 | confirmée | Icônes en couleur, colonnes rapprochées. La seconde est plus large à cause de son titre long. | R26 |
| R27 | confirmée | Texte gris court, au bon endroit : le protocole a évolué, choisir, puis se connecter. Rejoué : la différence se voit bien dans « Les échanges » (`server/discover` contre `initialize`). | R27 |
| R28 | confirmée | « Stateless (2026-07-28) » et « Handshake (avant) », comme validé par Anaël. | R28-a, b |
| R29 | confirmée | Question en titre, phrase d'explication, encadré « Par où commencer ? » avec trois gestes et un bouton. À faire valider par Anaël : lui seul peut dire s'il comprend. | R29 |
| R30 | confirmée | Trois réponses côte à côte, mises en forme puis brutes. L'image coupe les boutons « Mis en forme » et « Texte brut » et ne montre qu'un cas fabriqué. Rejoué sur un cas fourni : boutons visibles, demande d'outil, résultat et réponse lisibles pour chaque essai. Capture à reprendre plus large. | R30-a, b |

## Correction proposée pour les rouvertes

- **R13, R23, R25** : donner une couleur à ces icônes (lu, écrit, débits, réflexion, réponse), ou demander à Anaël s'il les accepte neutres. La spec ne fixait que cinq couleurs et ne dit rien de celles-ci.
- **R18** : garder chaque token ajouté entier, pas seulement le dernier, et mesurer tous les blocs gris.

## R11 : ce qui a été parcouru

- **Menés à la fin par clics (28)** : les scénarios des modules 1, 2, 3, 4, 5, 6, 7, 9 et 11, « Compression » (module 8), « Faire échouer l'agent » (module 10), et trois scénarios hors programme.
- **Arrêtés avant la fin (4), sans défaut établi** : « Compaction » laisse le choix à l'apprenant ; le reranking demande un modèle absent du banc et propose « Passer cette étape » ; deux scénarios d'évaluation envoient vers la page Évaluation, où mon script s'arrêtait.
- **Non joués (5)** : la comparaison d'évaluations et quatre scénarios hors programme. Leurs étapes existent dans le contenu.

## Demandes oubliées (R01)

Aucune demande entière ne manque dans la liste. Trois sont affaiblies :

1. **Icônes en couleur « partout ailleurs dans l'application »** (sections 4 et B). La liste n'a que des lignes par écran ; aucune ne couvre le reste (RAG, Activité, « Détail par appel »). Le rejeu montre le tableau d'Évaluation en couleur ; les autres écrans n'ont pas de preuve.
2. **MCP** : Anaël parle de « se connecter sur un des serveurs au-dessus ». Le texte ne cite que le glossaire et ne dit pas ce que le choix change pour les trois autres.
3. **Modules sans étapes** : la question « Comment ça se fait ? » n'est pas reprise dans la liste.

## Questions sans réponse

Les réponses existent, mais dans la spec : ni à l'écran, ni dans la liste des retours. À dire à Anaël :

- **Icône de « Modèles » pertinente ?** Non : la clé à molette se lisait comme un crayon, et c'était le seul onglet à icône. Retirée.
- **Faut-il de la couleur ?** Un peu : seulement les icônes coût et carbone.
- **Montants hors du bloc ?** Non, ils restent dans le bouton qui ouvre le bilan. La raison n'est pas expliquée.
- **Pourquoi pas d'étapes dans les autres modules ?** Le travail de décembre n'avait fait que le module 1 et reporté le reste ; personne ne l'avait repris.

« Pourquoi pas de bouton Scénario suivant ? » et « comment s'assurer que tout est pris en compte ? » ont leur réponse dans la liste des retours.

## Autres défauts vus (non demandés)

**Moyens**
- Bilan, prix inconnu : « (partiel : 2 appels sur 3) » est répété jusqu'à huit fois et double la hauteur du tableau (R03-a).
- Bilan : deux notes différentes portent le même « * » ; on ne sait pas laquelle concerne quel chiffre (R03-a).
- Orchestration : le cadre pointillé du guidage recouvre l'étiquette « modèle » au-dessus et le haut de « Réinjecte le résultat » au-dessous (R13).
- RAG non installé : l'étape dit « Éteignez la brique RAG. Indisponible : index absent », deux consignes contradictoires (R11-m3).

**Mineurs**
- Faute : « 1 appels sur 3 » (R03-a).
- Évaluation : deux listes numérotées 1-2-3 l'une sous l'autre, avec des mots différents, et deux boutons « Lancer 3 fois » (R29). Après l'exécution, les réponses apparaissent deux fois : en colonnes, puis dans « Ce que l'agent a fait » (rejeu).
- Texte brut des essais coupé au milieu d'une ligne, sans barre de défilement visible (R30-b).
- Prompts suggérés sur plusieurs lignes : le texte touche le bord de la bulle (R11-m3, m5, m7).
- Icônes du guidage rejetées seules à la ligne suivante (R11-m2, m4, m7) ; pas d'espace avant le point de « Étape 1 sur 3· ».
- Guillemet ouvrant seul en fin de ligne (R04, R11-m3).
- Température du réglage B affichée « 1.5 » à côté de « 0,2 » (R20) : peut venir de la saisie du script, à vérifier à la main.
