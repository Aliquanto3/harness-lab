---
title: 'V1 : « Scénario suivant » toujours atteignable'
type: 'bugfix'
created: '2027-01-01'
status: 'review'
---

## Règle du bouton du parcours

Fondée sur la place et le type de l'étape, jamais sur le scénario (`renderGuideButton`).

| Étape courante | Bouton |
|---|---|
| avec `action` | « Faire cette étape » |
| à lire (`done_when: manual`, sans `action`), pas la dernière | « C'est lu, étape suivante » : la coche |
| à lire, la dernière, ou parcours fini | « Scénario suivant : {titre} » et son avertissement : coche, puis la flèche |
| observée par la séance, sans `action` | aucun : `learner_decides: true` obligatoire (test sur `scenarios.yaml`, trois langues) |

Au dernier scénario du parcours choisi, la dernière étape à lire garde « C'est lu, étape suivante ».

## Choix

- `learner_decides` n'est pas envoyé à la page : elle n'en a pas besoin (aucune étape ne l'emploie avant V8).
- À 750 px de haut ou moins, sur la dernière étape à lire, les prompts suggérés laissent leur rangée à la conversation (138 px à 1280 x 720). La liste qu'ouvre le compteur les ramène ; un prompt qui a le focus reste affiché.
- La ligne du parcours dépasse alors deux rangées : seuil de `entete_vue_humain` réaligné pour cet état.
- Faux serveur : le prompt du scénario Raisonnement rend une réflexion, pour le parcourir par clics.

## Reports

- Avec un modèle qui ne raisonne pas, « Dépliez le raisonnement » refuse ; l'étape se coche dans la liste du compteur (V7 : « la raison est écrite et l'étape reste cochable »).

## Revue

### Passe 1 (2027-01-01, SHA revu ecc23578, CI verte)

Quatre stories fusionnées entre-temps (V12, V2, V10, V11) : `main` reprise avant le push, E2E rejoués. « LLM nu » joué par clics, aucun appel à l'API : étape 3 sur 3, consigne, « Scénario suivant : Mémoire courte » et avertissement visibles (1280 à 1920 px, fr et de).

- **Important**, medium, second avis 4, corrigé : prompts suggérés masqués sous 800 px de haut, sans moyen de les retrouver. À 1366 x 768 ils tiennent (conversation 157 px) : limite ramenée à 750 px. En dessous, le compteur les ramène et un prompt qui a le focus ne disparaît plus. E2E `entete_vue_humain`.
- **Nit**, second avis 1, corrigé : seuil de 90 px. Le motif de l'avis est faux : la dernière étape à lire est bien atteinte dans toutes les mesures (fr et de, sept tailles, clics et saisie). Ligne : 82 px ici, 38 px sur `main` (sans bouton). Le test exige maintenant cet état.
- **Nit**, second avis 2, rejeté : un clic pendant un tour n'arrive pas au bouton (`reasons.js` l'arrête), l'étape ne se coche pas. L'E2E le vérifie maintenant.
- **Nit**, second avis 3, rejeté : l'étape à lire ne devient courante qu'à la fin du tour qui écrit la réponse ; la cocher pendant un tour suivant ne perd rien.
- **Nit**, second avis 5, rejeté : si `guide_mark` échoue, le lancement du scénario suivant remet le parcours à zéro ; la case n'a plus d'effet.
- **Nit**, second avis 6, rejeté : les contenus sont livrés avec l'application, le test sur `scenarios.yaml` en trois langues suffit.
- **Nit**, low, noté : sous 700 px de haut environ (1366 x 650, navigateur avec ses barres), la conversation passe sous 138 px : 107 px sur `main` déjà, 91 px ici (la ligne du bouton). Hors du critère (1440, 390, projection) et de la règle C1 (1280 x 720).
- **Nit**, revue, corrigé : 21 captures sans rapport avec la story (diagnostic, projection) remises dans l'état de `main`.
- **Nit**, revue, corrigé : la flèche de la maquette (partie 4) manquait après le titre du scénario suivant.
- Complexité : 0 constat.
