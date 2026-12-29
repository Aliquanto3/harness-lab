---
title: S6 - Génération, deux réglages côte à côte
status: review
lot: S
story: S6
date: 2026-12-29
---

# S6 - Génération, deux réglages côte à côte

Story : entrée `S6` de `stories.yaml`.

## Fait

- Étape 4 sur le modèle témoin (`llm_compare`, `engine: "witness"`) : le texte de l'Entrée affiché en tête, deux colonnes A et B, un bouton « Générer », « Arrêter ». A = réglages de l'étape 3 (dit à l'écran) ; départ 0,2 et 1,5.
- Candidats de chaque token au survol, au focus, au clic et au toucher ; case à cocher et option de raisonnement retirées de l'étape 4.
- Mêmes réglages dans A et B : signalé. « Deux fois à température 0 » gardé, verdict de la séance.
- La page ne suit que la demande dont son POST a reçu l'identifiant ; les colonnes d'un autre texte sont retirées.
- Témoin absent : `content/llm_generation_example.json`, enregistré avec Granite 4.0 350M Q8_0, marqué « Exemple ».
- Restes de S5 : Entrée et Sortie disent la même chose quand le témoin part ; lecture relancée à son retour ; curseurs de l'étape 3 à 390 px en projection.

## Choix

- 40 tokens au plus par colonne du témoin (`llm_lab.COMPARE_TOKENS`).
- Température 0,2 au départ à l'étape 3 quand rien n'est mémorisé ; « Revenir aux valeurs du harnais » donne toujours 0,7.
- La génération du modèle actif, qui nourrit les sections B et C, garde un bouton « Envoyer ce prompt » en B et la case « Raisonner » en C : sans cela ces deux sections n'avaient plus de déclencheur avant S7 et S8.

## Acceptation

| Critère | Vérification |
|---|---|
| Les deux colonnes continuent le texte, A puis B, sous leurs réglages | E2E `llm_screen` |
| Candidats au survol et au clavier, sans case | E2E `llm_screen` |
| « Arrêter » arrête les deux, textes gardés | E2E `llm_screen` |
| 390 px sans débordement | E2E `llm_screen` |

## Reports

- S7 : champ propre à la partie B, réponse en texte, mise en page de A et B.
- S8 : comparaison sans et avec raisonnement ; la case de la partie C disparaît alors. Les textes de coût de K4 (`session.llm_lab.twice_zero.cost*`) sont retirés : les reprendre dans l'historique si S8 en a besoin.
- `peek()` et `store.dist.lost` gardés : une génération, du témoin ou du modèle actif, remplace toujours la mémoire de la séance.

## Revue

### Passe 1 (2026-12-29, SHA revu 0d0ded1e, CI non lue : l'orchestrateur la surveille)

0d0ded1e est 3def6896 après fusion de `origin/main`. Second avis = SA, revue = R.

- Important, medium, SA 1 : exemple choisi parmi 8 essais sans le dire. Corrigé : étiquette dans les trois langues, champ `takes` du JSON.
- Important, medium, SA 2 : les candidats du modèle actif disparaissent sans être consignés. Perte voulue : S6 retire la case et met les candidats à l'étape 4, sur le témoin ; S7 liste ce que B affiche, sans eux. Consigné dans `changes/S6.md`. L'API (`llm_generate`, `candidates`) reste en place, la page ne s'en sert plus.
- Important, medium, R : l'exemple ne disait pas pourquoi A s'arrête à « Paris. » ni pourquoi B est coupé, et rien n'aidait à comparer. Corrigé : fin de chaque texte écrite (token de fin, ou 40 tokens), phrase « À comparer », aussi pour les textes réels.
- Important, medium, SA 4 : au toucher, les candidats ne se fermaient pas par un appui ailleurs ; un second token touché laissait le premier surligné. Corrigé.
- Nit, low, SA 3 : libellés disparus dans `lexique.md` et `tools/e2e/README.md`. Corrigé.
- Nit, low, SA 6 : la page attendait l'exemple avant de brancher ses boutons. Corrigé : lecture jamais attendue.
- Nit, low, SA 5 : la Sortie se relit après une génération. Rejeté : même texte et même modèle, donc mêmes probabilités, et la relecture affiche « Le moteur lit les probabilités du token suivant… ». Commentaire du code corrigé.
- Nit, low, R : « mêmes réglages » pouvait s'afficher sous l'exemple, que les curseurs ne changent pas. Corrigé.
- Nit, low, R : un token tiré pouvait être dit à « 0 % ». Corrigé : « < 0,1 % ».
- Nit, low, R : à 390 px en projection, la dernière ligne d'un texte était coupée par son cadre à défilement. Corrigé.
- Nit, low, R : « witness model » et « reference model » mêlés dans les textes anglais ajoutés. Corrigé.
- Pre-existing, low, R : à 390 px en projection, la pastille du numéro d'étape est écrasée par le titre. Non corrigé.
- Vérifié sans défaut : pas de décalage entre texte et candidats (le témoin n'a ni séquence d'arrêt ni balise de raisonnement ; un caractère en plusieurs tokens s'affiche sur le dernier) ; valeurs envoyées égales aux curseurs ; « Revenir aux valeurs du harnais » change A et l'étape 3, pas B ; « Arrêter » entre A et B (test ajouté) ; second onglet.
- Complexité : 0 constat (chaque token s'ajoute sans relire les précédents, 40 au plus).
