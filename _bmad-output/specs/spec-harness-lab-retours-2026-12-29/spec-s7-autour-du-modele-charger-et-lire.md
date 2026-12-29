---
title: S7 - Autour du modèle, charger puis lire le prompt
status: review
lot: S
story: S7
date: 2026-12-29
---

# S7 - Autour du modèle : charger puis lire le prompt

Story : entrée `S7` de `stories.yaml`.

## Fait

- Partie A : quatre blocs et trois flèches pour un fichier chargé (`kind` « file », statut `ok`) ; détail mesuré replié. Serveur, cloud, échec : pas de blocs, les phrases d'avant.
- Partie B : champ propre (`#reading-prompt`), réponse en texte, texte envoyé, avertissement et coût cloud avant le clic, texte vide ou trop long dit sous le champ.
- La phrase qui relie les deux sous-onglets existait depuis S4 (`llm.tabs.around_intro`) : gardée.
- Reste de S6 : le tableau de l'étape 3 écrit « < 0,1 % » pour un token tiré presque nul (`candidateShare`), contrôlé dans `llm_loop`.

## Choix

- Lire, placer et réserver ne sont pas mesurés un à un (un seul appel de llama.cpp) : chaque bloc dit « durée commune », la durée « Moteur » est donnée pour les trois.
- Le texte de B n'est gardé par le navigateur que s'il diffère de celui de l'Entrée.
- Page rechargée pendant une réponse : B n'en montre rien, plutôt qu'une partie.

## Acceptation

| Critère | Vérification |
|---|---|
| Blocs, flèches, durées ; de haut en bas à 390 px | E2E `llm_screen` (`_lab_around`) |
| B nomme avant tout envoi le bouton placé dans la partie | `test_llm_lab.py` |
| Après l'envoi : texte exact, fenêtre, premier token, débit | E2E `llm_screen`, `llm_live` |

## Contrats pour S8

- `#generate-button` envoie `#reading-prompt` ; la case « Raisonner » de C agit toujours dessus.
- B ne montre que la génération dont la page a vu le début (`store.gen.id`) ; les couloirs de C aussi.
- `lab_state().send_cost_text` et `session.llm_lab.send_cost.*` : modèle pour « deux appels payants ».

## Reports

- Chronométrer lecture, placement et contexte un à un demanderait l'interface bas niveau du moteur.

## Revue

### Passe 1 (2026-12-29, SHA revu 1ec71b12, CI annulée avant la fin, donc sans verdict)

Second avis (Haiku), point par point :

- **Nit**, low, second avis 1 (compteurs de C après un rechargement en pleine réponse) : rejeté. Choix écrit plus haut ; les couloirs de C étant vides, un compteur seul tromperait. L'état d'attente reste affiché et le bouton se libère.
- **Important**, medium, second avis 2 (coût d'un autre modèle) : corrigé. Le coût est gardé avec le modèle pour lequel il a été lu ; pour un autre, la ligne reste vide jusqu'à la lecture, même si celle-ci échoue. La partie « prix changé dans un autre onglet » est rejetée : le texte ne cite aucun prix, seulement le plafond (configuration), et `set_cloud_price` refuse un modèle sans prix déclaré, donc un modèle ne passe pas de « sans prix » à « payant ».
- **Nit**, low, second avis 3 (« Prêt » porte la durée totale) : rejeté. Le bloc dit « en tout », comme la ligne du dessus ; le détail replié donne chaque part.
- **Nit**, low, second avis 4 (métadonnées dans la durée commune) : rejeté. L'étape « Moteur » entoure `_install` : l'appel `Llama(...)`, puis des lectures d'en-tête et l'inscription au budget, sans autre chargement.
- **Important**, medium, second avis 5 (champ B testé seulement en E2E, « 5 » trop large) : corrigé. `tests/test_llm_around.py` exécute dans node le code de `llm.js` ; le plafond attendu est écrit en entier (« 5,00 $ »).
- **Important**, medium, second avis 6 (durées fabriquées) : corrigé. Un chargement de la session, moteur factice créé en 0,4 s, puis ses événements réels rendus par la page : la durée affichée est celle mesurée.
- **Nit**, low, second avis 7 (lecteur d'écran) : rejeté. `#generate-status` est en `role="status"` et annonce le début, la fin, l'arrêt et l'échec ; `#loading-total` annonce le chargement. Lire la réponse token par token gênerait.
- **Nit**, low, second avis 8 (détail replié rouvert à chaque étape) : corrigé, avec test.

Constats de la revue :

- **Important**, low, revue : au retour en attente sans événement de fin, l'attente était effacée après le rendu du bouton, qui restait grisé jusqu'à la lecture suivante, ou plus longtemps si elle échouait. Corrigé, avec test.
- **Nit**, low, revue : « pas mesurée à part » et « à elles trois » étaient obscurs. Remplacés par « durée commune » et « pour les trois ensemble » (en, de alignés).
- **Pre-existing**, low, revue : à 390 px, en allemand et en projection, l'étiquette « Ausgabereserve » du schéma de la fenêtre (`.window-labels span`, `min-width: 2rem`) déborde de 32 px. Noté, pas corrigé.
- **Pre-existing**, low, revue : l'avertissement cloud commun dit que « tout le contexte » part, alors que B n'envoie que son texte. Noté : texte partagé avec les autres pages.
- Complexité : 1 constat, **Pre-existing** : `laneToken` (C) réécrit tout le texte à chaque token ; laissé à S8, qui refait C. La réponse de B ajoute seulement le nouveau morceau.

Vérifié sans constat : `Llama(...)` est un seul appel ; le texte affiché est `rendered.prompt`, celui dont le moteur lit les tokens (ou le corps JSON pour un modèle cloud) ; étape 4 de S6 et case « Raisonner » (E2E). Allemand sombre : contrastes AA, et aucun débordement en projection à 1600, 1280 et 1000 px.
