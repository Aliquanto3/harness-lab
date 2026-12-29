---
title: S5 - Entrée et Sortie, un seul texte et un effet visible
status: review
lot: S
story: S5
date: 2026-12-29
---

# S5 - Entrée et Sortie, un seul texte et un effet visible

Story : entrée `S5` de `stories.yaml`.

## Fait

- L'Entrée et la Sortie calculent avec le modèle témoin (`engine: "witness"`), nommé dans leurs badges ; un découpage d'un autre modèle est ignoré par la page. L'étape 4 reste sur le modèle actif.
- « Découper en tokens » montre tokens et identifiants sans autre clic, annonce « n tokens. Étape 2 prête. » avec un lien vers l'étape 2, sans défilement ; les candidats du token suivant sont lus dans la foulée.
- Texte par défaut unique dans les trois langues, deux exemples cliquables, compteur « n / 2000 » (limite servie par `lab_state().text_limit`, écrite une seule fois).
- Un texte modifié retire l'ancienne distribution. Témoin absent : exemples enregistrés avec le témoin, étiquetés, raison et bouton de téléchargement avec la taille.
- La réponse top-k / top-p / min-p porte un bouton qui passe en « Complet » et y mène le focus.
- Ce que le modèle actif ne sait pas régler est dit à l'étape 4.
- 1366 × 768 : la raison du témoin absent est à côté de son bouton. 390 px : les deux valeurs d'une ligne de la Sortie passent l'une sous l'autre.

## Acceptation

| Critère | Vérification |
|---|---|
| Découper montre les tokens, « Étape 2 prête » | E2E `llm_screen`, `llm_loop` |
| Texte par défaut, exemple qui le remplace | `test_one_default_text_and_the_examples_offered`, E2E `llm_screen` |
| « 23 / 2000 » à chaque frappe | `test_the_field_s_limit_is_written_once_and_served`, E2E `llm_screen` |
| Candidats du texte découpé, modèle cloud actif | E2E `llm_screen` (témoin simulé par `tools/e2e/launch_app.py`) |
| Texte modifié : ancien résultat retiré | E2E `llm_screen` |
| Témoin absent : exemple étiqueté, téléchargement et taille | E2E `llm_screen`, `llm_loop` |

## Hors périmètre

- Étape 4 (Génération) sur le témoin : S6. Les puces de l'étape 4 ne redessinent plus la Sortie.
- Transformation : S10.

## Revue

### Passe 1 (2026-12-29, SHA revu 76c08ccf, CI verte)

Base : `origin/main`, avec S10 (PR 345) fusionnée pendant la revue. Deux conflits textuels (`content/llm_lab.yaml`, `docs/guide.md`) résolus en gardant les deux apports.

- Important, high, second avis 1 : l'Entrée gardait les tokens de l'ancien texte sous le badge « Réel », et une réponse tardive s'y affichait. Corrigé : seule la découpe du texte présent dans le champ est montrée (`currentCut`).
- Important, medium, second avis 2 : une réponse ignorée laissait « Découpage en cours… » et le bouton grisé. Corrigé.
- Important, medium, second avis 3 : cas sensibles sans test. Corrigé : E2E `llm_screen` (texte modifié puis retapé, réponse tardive, deux onglets, témoin retiré).
- Important, medium, revue : deux onglets partageaient les évènements de la séance ; l'un pouvait afficher la découpe ou les candidats demandés par l'autre, ou lancer une seconde lecture refusée. Corrigé : chaque page ne suit que ses demandes (`isOwn`) et relit le témoin si un autre onglet a remplacé la mémoire.
- Important, medium, revue : témoin retiré en cours de séance, la demande refusée ne ramenait ni l'exemple ni le téléchargement (aucun évènement ne le dit). Corrigé : l'état du témoin est relu après un refus.
- Nit, low, second avis 4 : l'introduction disait que les étapes 1 à 3 calculent avec le témoin. Corrigé en fr, en et de.
- Nit, low, second avis 5 : exemple figé dans le contenu. Corrigé : `test_the_recorded_example_is_the_declared_witness_s` échoue si l'identifiant ou le sha256 du témoin change.
- Nit, low, second avis 6 : attentes fixes dans l'E2E. Rejeté : celles qui restent vérifient une absence (rien demandé, barres inchangées) ou laissent finir une transition ; les nouveaux contrôles attendent un état.
- Nit, low, revue : à la limite de 64 ajouts, après une génération, un réglage bougé laissait les barres de l'ancien réglage. Corrigé : l'exemple, avec la raison. Non couvert par un test.
- Nit, low, revue : à 390 px en projection, « Revenir aux valeurs du harnais » sortait de sa carte. Corrigé.
- Nit, low, revue : à 390 px en projection, les curseurs de la Sortie sont réduits à leur poignée (les champs numériques restent utilisables) et les textes de liaison touchent le bord des cartes. Reporté : mise en page étroite de l'étape 3, à reprendre avec S6.
- Vérifié sans défaut : aucun débordement de page à 390 px, projection comprise, témoin prêt ou absent ; rechargement ; changement de langue fr, en, de ; étape 4 sur le modèle actif, avec le texte de l'Entrée et ses réglages non pris en charge dits.
- Reporté : le vrai Granite n'a pas tourné pendant la revue (témoin simulé). À vérifier en recette : télécharger le témoin, découper le texte par défaut, « Paris » en tête à environ 77 %.
- Complexité : 0 constat.
