# Registre des retours du 2027-01-01 (version 2.11.0)

Une ligne par demande, dans l'ordre du message. Une phrase qui demande deux choses fait deux lignes.
**Une ligne ne passe à « fait » que sur une preuve vue à l'écran, obtenue en cliquant comme l'utilisateur.**
Specs : `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`.

## Retours du 2026-12-31 perdus

Les six messages de retours du 2026-12-29 au 2026-12-31 ont été comparés au code de la 2.11.0 (lecture du code, sans lancer l'application pour chaque point). Quatre demandes ne sont faites qu'en partie, toutes du 2026-12-31 :

| Demande | Ce qui s'est passé | Story |
|---|---|---|
| Bouton « Scénario suivant » en fin de scénario | Codé (U3), mais inatteignable au scénario « LLM nu » : sa dernière étape attend une case cachée derrière « Étape 3 sur 3 ». L'E2E cochait cette étape par l'API, pas à l'écran | V1 |
| Majuscules de « surprise » et « résumé » | Corrigées dans la liste (U2), pas dans « Comparer les variantes », qui lit une autre table de textes | V6 |
| « des pictogrammes, un tableau, **des couleurs** » | La spec du lot U a gardé le tableau et les pictogrammes, et oublié les couleurs | V2 |
| Terme anglais d'abord, « partout » | Fait dans le glossaire ; « Chargement à la demande (lazy loading) » reste à trois endroits | V12 |

À part : le choix de révision MCP est resté dans le volet au lieu de passer en fenêtre. Ce choix de la story U12 n'avait pas été signalé à Anaël.

## Demandes

| N° | Où | Demande | Story | État | Preuve |
|---|---|---|---|---|---|
| R01 | Général | S'assurer que tous les retours sont pris en compte | V14, ce registre | à faire | |
| R02 | Dépense | Icônes en couleur dans le tableau | V2 | codé (PR 424) | à prendre |
| R03 | Dépense | Audit, puis remise en forme du reste du bilan | V3 | codé (PR 430) | à prendre |
| R04 | Affichage | Le texte « Videz d'abord la conversation » sort de la boîte | V4 | codé (PR 434) | à prendre |
| R05 | Barre du haut | Audit de la mise en forme | V4 | codé (PR 434) | à prendre |
| R06 | Barre du haut | Icône de « Modèles » : pertinente ? la bonne ? | V4 | codé (PR 434) | à prendre |
| R07 | Barre du haut | Faut-il de la couleur ? | V4 | codé (PR 434) | à prendre |
| R08 | Barre du haut | Montants de « Dépense » distincts du titre, ou hors du bloc | V4 | codé (PR 434) | à prendre |
| R09 | Compression | Majuscules des titres « Surprise » et « Résumé » | V6 | codé (PR 428) | à prendre |
| R10 | Vue humain | Bouton « Scénario suivant » visible en fin de scénario | V1 | codé (PR 431) | à prendre |
| R11 | Vue humain | Étapes guidées dans tous les modules | V7, V8, V9 | codé (PR 437) | à prendre |
| R12 | Contexte LLM | Boutons de lecture figés en haut au défilement | V6 | codé (PR 428) | à prendre |
| R13 | Orchestration | « Répond » : mise en forme des chiffres, icônes en couleur, moins de gras | V5 | codé (PR 432) | à prendre |
| R14 | LLM, Transformation | « Mon texte » sur fond vert clair | V10 | codé (PR 427) | à prendre |
| R15 | LLM, Transformation | « Ralenti… » sur fond orange ou jaune clair | V10 | codé (PR 427) | à prendre |
| R16 | LLM, Transformation | Ralentir encore un peu plus | V10 | codé (PR 427) | à prendre |
| R17 | LLM, Transformation | Une, deux et trois flèches sur Lent, Normal, Rapide | V10 | codé (PR 427) | à prendre |
| R18 | LLM, Sortie | Le token encadré ne se coupe plus en deux lignes | V11 | codé (PR 429) | à prendre |
| R19 | LLM, Sortie | Icônes en couleur | V2 | codé (PR 424) | à prendre |
| R20 | LLM, Génération | Résultats A et B alignés | V11 | codé (PR 429) | à prendre |
| R21 | LLM, Génération | Icônes en couleur | V2 | codé (PR 424) | à prendre |
| R22 | LLM, Génération | Colonnes du tableau rapprochées | V2 | codé (PR 424) | à prendre |
| R23 | LLM, Lecture | Icônes en couleur, les mêmes qu'ailleurs | V2 | codé (PR 424) | à prendre |
| R24 | LLM, Lecture | Colonnes rapprochées | V2 | codé (PR 424) | à prendre |
| R25 | LLM, Raisonnement | Icônes en couleur et colonnes rapprochées | V2 | codé (PR 424) | à prendre |
| R26 | LLM, Format | Icônes en couleur et colonnes rapprochées | V2 | codé (PR 424) | à prendre |
| R27 | MCP | Petit texte gris : pourquoi choisir la version du protocole | V12 | codé (PR 426) | à prendre |
| R28 | MCP | Termes anglais pour les deux versions | V12 | codé (PR 426) | à prendre |
| R29 | Évaluation | Comprendre ce qu'on est censé y faire | V13 | codé (PR 425) | à prendre |
| R30 | Évaluation | Lire le texte de chaque essai, mis en forme, pour comparer | V13 | codé (PR 425) | à prendre |

Trouvés en plus : le message d'échec de « Résumé » montre un nom interne (`KeyedError`), et sa limite de 256 tokens peut le faire échouer sur le texte d'exemple (V6).
