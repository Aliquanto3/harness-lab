# Fiche V7 : étapes guidées, moteur et modules 2 à 4

Complète la section V7 de `SPEC.md` (vocabulaire, tableau des scénarios, critères). Part de V1 fusionnée.

## But
Anaël : « les scénarios du module 1 disposent de ce système d'étapes. Aucun autre module ne semble en disposer. C'est vraiment un système top pour la pédagogie. » V7 étend le moteur et équipe huit scénarios ; V8 et V9 n'auront plus qu'à écrire des données.

## Ce qui existe
- `session/guide.py` : vocabulaire fermé, `evaluate(conditions, facts)` pure ; `app_session.py` : `_guide_observe`, `_guide_restart`, `guide_signal`, `guide_do` ; `scenarios.py` : une phrase de `do_steps_text` par étape, arguments vérifiés au chargement.
- `app.js`, zone « lot H (H1) » : `GUIDE_TARGETS`, `GUIDE_ACTIONS`, `GUIDE_FRONT_CONDITIONS`, `guideTargetElement`, `guideDo`, `renderGuideButton` (revu par V1). Un test compare les deux vocabulaires.

## Moteur
- Nouveaux faits, tirés des événements que la session émet déjà (outil terminé, confirmation résolue, débordement résolu, conversation vidée, exécution d'évaluation finie) : pas de nouvel événement si un existant suffit.
- `tool_called:x` : un appel de x **depuis la fin de l'étape précédente**, réussi ou non ; un appel bloqué ou refusé ne compte que si la donnée du scénario le dit (`hooks` : l'appel est bloqué, l'étape est faite).
- Tour fini sans l'outil : l'état de l'étape porte `missed: true` (champ de `guide_changed`), remis à faux au tour suivant. L'écran dit « Le modèle n'a pas appelé {outil} » et le bouton devient « Rejouer le prompt ». Un petit modèle local échoue souvent : ce cas est courant, pas une erreur.
- `conversation_cleared` : si cette étape est l'étape en cours, vider ajoute le fait et garde le parcours ; sinon vider relance, comme aujourd'hui. « Annuler » après un vidage rend l'état d'avant (`guide_facts` du cliché).
- Ordre : une condition de session bloque les suivantes, une condition de page ne bloque pas (règle actuelle). `brick_on` est un état, comme `brick_off`.
- `evaluate` reste pure et testée par table ; les arguments (brique, outil, type d'étape, page) sont vérifiés au chargement contre les registres, avec un message clair.

## Écran
- Le bouton fait un vrai geste de l'application (même chemin que le clic de l'apprenant), sans déplacer le focus hors du bouton, sauf ouverture d'un volet ou d'une page.
- `open_page` change de page : le parcours est intact au retour.
- Brique à installer, réseau absent, extra manquant : la raison existante (`reasons.js`) s'affiche dans la ligne, l'étape reste cochable et le scénario suivant reste atteignable.
- Étape facultative : le mot est écrit, et elle ne retient jamais « Scénario suivant ».
- La ligne d'étape garde sa hauteur : 138 px de conversation à 390 px et en projection (critère de V1).

## Contenu
- Tableau de la spec, une action par étape, 12 mots au plus, fidèle au « À faire » (`do_steps_text` et `do_text` : lire les deux, ne rien perdre de ce que dit le second).
- Les noms d'outils du tableau sont à vérifier dans le registre et dans les scénarios.
- Avant d'écrire, vérifier aussi que les étapes des modules 5 à 9 (tableaux V8 et V9) s'expriment avec ce vocabulaire ; un manque se comble ici et se dit dans le rapport.

## Tests
- Table de cas pour `evaluate` : chaque condition nouvelle, outil absent, outil appelé trop tôt, vidage attendu ou non, annulation, décochage.
- Contenu : chaque scénario équipé, trois langues, 12 mots, bouton ou décision déclarée à chaque étape.
- E2E, par clics seulement : les huit scénarios de bout en bout jusqu'à « Scénario suivant » ; un tour sans l'outil attendu ; l'extra absent ; 390 px et projection.

## Ajout après V1 (obligatoire)
Une action refusée ne laisse jamais l'apprenant sans bouton. Exemple trouvé par V1 : avec un modèle qui ne raisonne pas, « Dépliez le raisonnement » refuse, et seule la case cachée derrière « Étape 3 sur 3 » débloque la suite. C'est le défaut d'origine (R10) sous une autre forme. Après un refus, la ligne dit pourquoi et le bouton devient « Passer cette étape » (ou « Scénario suivant » à la dernière). E2E par clics, avec le faux modèle sans réflexion.
