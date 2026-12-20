---
title: 'H4 : mode formateur'
type: 'feature'
created: '2026-12-20'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/SPEC.md', '_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml']
---

## Intent

I-06, décision 8 b, effort M. Les notes d'animation (`trainer_notes_text`, champ séparé depuis E3) sont aujourd'hui dans la bulle « i », repliées. Quand l'écran est projeté, ouvrir la bulle les montre à la salle. H4 les sépare de la consigne projetée : le formateur les voit, la salle non. Étape 1 : déroulé à valider, sans code de production.

## Existant (lu dans le code, base e6e480a8)

- `app.js` (~l. 3786) : `details.scenario-info-trainer` dans la bulle, fermé par défaut.
- Projection C3 : `site-nav.js`, classe `:root.projection`, mémorisée par le navigateur (`harness_lab.projection`), pas dans la séance.
- Flux `/api/stream` (SSE, rejoue le journal puis suit) : tout onglet de la séance reçoit `scenario_changed` (programme avec `brief`, `todo_text`, `trainer_notes_text`), `guide_changed` (étape H1 en cours) et la progression H2. Un second onglet peut donc suivre le scénario en direct sans nouvelle route d'événements. Pas de `BroadcastChannel`.
- Minutage : `duration_min` par module dans `content/scenarios.yaml`, rien par scénario.
- Menu « ⋯ » (C1) : déjà la bascule « Parcours guidé » (`guide_enabled`, état de séance, gardé par une remise à zéro) : même modèle pour H4.

## Options d'affichage des notes en projection

| Option | Principe | Écrans | Risque de montrer les notes | Coût |
|---|---|---|---|---|
| **A** fenêtre « Notes du formateur » | Page `/formateur` ouverte depuis « ⋯ », qui suit le scénario en direct ; posée sur l'écran du portable, l'onglet principal sur le projecteur. | Deux (écran étendu). | Nul en écran étendu. En écran dupliqué, la salle la voit dès qu'on bascule dessus. | M (une page, un module JS, textes). |
| **B** masquage en projection | Notes visibles dans la bulle hors projection, retirées dès que la projection est active. | Un. | Nul, mais le formateur ne les a plus pendant la projection. | S. |
| **C** panneau par raccourci | Panneau escamotable (ex. Alt+N), sur le même écran. | Un. | Réel : ouvert, il est projeté. | S à M (panneau flottant D3). |

**Retenu (sous réserve de la question 1) : A + B.** A sert le cas visé (portable et projecteur en écran étendu). B est un filet de sécurité : en projection, la bulle ne montre jamais les notes, qu'il y ait une fenêtre ou non. C est écarté : un raccourci oublié projette les notes, et il faudrait un panneau flottant de plus (D3).

## Contenu de la fenêtre « Notes du formateur »

Titre du module et sa durée prévue (`duration_min`) ; scénario en cours et sa place dans le parcours H2 (« 3 sur 12 ») ; ligne « À faire » (ce que voit la salle) ; étape H1 en cours si le guide est actif ; **notes d'animation** en grand ; titre du scénario suivant. Minuteur : voir question 3. Rien d'autre (ni conversation, ni clés, ni coût : H5 s'en charge).

## Activation et état

- Entrée « Mode formateur » dans « ⋯ » (case à cocher, comme « Parcours guidé »), et lien « Ouvrir les notes » qui ouvre `/formateur` dans une fenêtre nommée (`window.open(url, "harness_lab_trainer", "popup")`, rouverte au même endroit). Fenêtre bloquée : lien ordinaire affiché à la place.
- État dans la séance (décision 9) : `AppSession._trainer_mode` (booléen, défaut faux), intention `POST /api/intentions/trainer_mode {enabled}`, événement `trainer_mode_changed {enabled}` et champ dans `/api/state` ; gardé par une remise à zéro, comme le guide. Rien dans `settings.json` (lot I : une séance par personne, la fenêtre partage le cookie de séance et suit donc la même).
- Mode actif : la bulle du poste principal ne contient plus les notes (renvoi « Notes dans la fenêtre du formateur »). Mode inactif : comportement d'E3 (bulle repliée), sauf en projection (B).

## Accessibilité

Page `/formateur` : `h1`, lien d'évitement, thème et langue de la séance, texte à la taille normale (la classe projection ne s'y applique pas), zone `aria-live="polite"` qui annonce le changement de scénario, aucun contenu au seul survol. Entrée de menu : case à cocher étiquetée, focus rendu au menu.

## Choix techniques tranchés

- Page statique `trainer.html` + `trainer.js` (lecteur `/api/stream` comme `llm.js`, sans écrire d'intention) ; `site-nav.js` non chargé (pas de barre commune : la fenêtre est un outil, pas une septième page).
- Textes : `content/ui.yaml` section `trainer` et surcouches `en`, `de` ; aucun texte en dur.
- Pas de `BroadcastChannel` : le flux SSE suffit et marchera aussi en mode serveur.
- La charge `scenario_changed` porte déjà les notes : pas de changement de schéma d'événement existant.

## Tests et E2E prévus

- `tests/test_trainer_mode.py` : intention et valeur exacte de l'état, événement émis une fois par changement (pas pour une valeur identique), remise à zéro qui garde le mode, `/formateur` servie (200, `h1`), `/api/state` porte `trainer_mode`.
- `test_i18n` (parité de la section `trainer`).
- E2E `trainer_mode` : activer dans « ⋯ » ; ouvrir `/formateur` dans un second onglet ; lancer un scénario dans le principal → notes exactes du scénario dans la fenêtre, bulle principale sans `.scenario-info-trainer` ; projection active, mode inactif → bulle sans notes ; tout désactivé → bulle d'E3. À réaligner : les vérifications E2E qui lisent les notes dans la bulle (`run_e2e.py` ~l. 9886 et 9924) restent valables hors mode et hors projection, à contrôler.

## Risques

- Écran dupliqué (un seul écran projeté) : A n'aide pas ; B protège seulement. À dire dans l'aide de la fenêtre et dans `docs/`.
- Fenêtre surgissante bloquée par le navigateur du PC pro : repli sur le lien.
- Une fenêtre `/formateur` restée ouverte après une relance : le flux renvoie l'identifiant d'instance, la page se recharge (même logique que les autres lecteurs).

## Découpage en commits

1. `feat(formateur): mode formateur dans la séance` : état, intention, événement, `/api/state`, tests.
2. `feat(formateur): fenêtre des notes du formateur` : `trainer.html`, `trainer.js`, CSS, textes fr/en/de.
3. `feat(formateur): notes retirées de la bulle projetée` : entrée « ⋯ », masquage A et B, E2E, doc d'animation.

## Questions pour Anaël

1. **Où voir les notes quand l'écran est projeté ?** A : une fenêtre à part qui suit le scénario, posée sur l'écran du portable (il faut un écran étendu ; en écran dupliqué la salle la voit si on bascule dessus). B : un seul écran, notes simplement cachées pendant la projection (aucun risque, mais plus de notes sous les yeux). C : panneau qu'on ouvre par raccourci sur le même écran (pratique, mais projeté dès qu'il est ouvert). **Recommandation : A, avec B en filet de sécurité.**
2. **Hors mode formateur, l'apprenant seul garde-t-il les notes dans la bulle ?** Oui (comme aujourd'hui, repliées : il y trouve les secours de rejeu et les limites du petit modèle) ou non (les notes deviennent réservées au mode formateur, la bulle s'allège). **Recommandation : oui**, elles l'aident quand il est seul.
3. **Un minuteur dans la fenêtre du formateur ?** Aucun ; ou un chronomètre simple depuis le lancement du scénario, à côté de la durée prévue du module (sans alarme, sans état gardé) ; ou un compte à rebours par module avec alerte (il faut alors une durée par scénario, à écrire dans le contenu). **Recommandation : le chronomètre simple**, utile sans contenu nouveau.

## Décisions d'Anaël (2026-12-20)
Toutes les recommandations validées : 1 A avec B (fenêtre /formateur qui suit le scénario ; notes jamais dans la bulle en projection) ; 2 oui (hors mode formateur, les notes restent repliées dans la bulle) ; 3 chronomètre simple depuis le lancement du scénario, à côté de la durée prévue du module, sans alarme ni état gardé.

## Revue

### Passe 1 (2026-12-20, SHA revu 074991d8, CI verte)
Rebasée sur origin/main 8f1a0af2 (H7, R6, E5), 5 commits gardés. CI de branche jouée sur le SHA final (pas de run avant la première poussée).
- Important · medium · reviewer · corrigé : l'E2E `entete_vue_humain` (navigation clavier du menu « ⋯ ») attendait « Parcours guidé » en dernier ; « Mode formateur » l'est désormais (3 échecs). Attentes réalignées, « Ouvrir les notes » caché sauté.
- Important · medium · CI · corrigé : `test_web_tokens::test_every_page_loads_the_tokens_and_the_theme_script_first` exigeait un sélecteur de thème sur chaque page, `trainer.html` compris ; la fenêtre est un outil sans barre commune (spec), elle prend le thème gardé : exemptée dans le test.
- Nit · low · second avis 1 · corrigé : « Ouvrir les notes » restait visible hors mode (`.more-menu-panel .more-menu-item { display:flex }` l'emportait sur `hidden`). Règle `[hidden]` ciblée ; l'E2E `trainer_mode` le contrôle désormais menu ouvert (avant, le menu fermé masquait le défaut).
- Nit · low · second avis 2 · corrigé : `initTrainerMode()` appelé deux fois (double POST, double `window.open`) ; commentaire « lot H (H1) » remis.
- Nit · low · second avis 3 · corrigé : test `test_the_notes_travel_in_the_launch_payload_only` (seul `scenario_changed` porte les notes, ni les autres événements d'un lancement ni les autres champs de `/api/state`).
- Rejeté · second avis 4 : `test_i18n` rejoué, vert ; non touché.
- Pre-existing · low · reviewer · noté : la ligne `scenario_changed` du Journal, dépliée, montre le JSON brut avec les notes de tout le programme ; en projection, un clic du formateur les affiche. Hors de la bulle visée par la décision 1 ; à trancher plus tard (masquer `trainer_notes_text` du JSON brut en projection).
- Nit · low · reviewer · noté : chronomètre calculé sur l'heure du navigateur contre le `ts` du serveur ; en mode serveur (lot I), un décalage d'horloge le fausse (borné à 0 si négatif).
- Pre-existing · reviewer · noté : `projection_pages` échoue aussi sur origin/main 8f1a0af2 (Tab vers le bandeau de scène, puis « Entrée sur Orchestration » qui en découle) : pas de cette story.
- Vérifié : règle C1 (`parcours_guide`) à 1280×720, conversation 140,6 px, menu « ⋯ » fermé. Complexité : 0 constat.
