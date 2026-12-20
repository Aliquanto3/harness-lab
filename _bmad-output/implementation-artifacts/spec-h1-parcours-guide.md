# Story H1 : Parcours guidé scripté (étape 1 : déroulé et conception)

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (H1), rapport I-01, décisions 2 c et 4 a. Statut : review (étape 2, code écrit le 2026-12-20 ; déroulé validé par Anaël, voir la fin).

## Principe

Un parcours sans modèle, désactivable. Il transforme le bloc « À faire » du scénario en étapes à cocher (« 2 sur 3 »), désigne par une surbrillance l'élément à utiliser, et coche une étape quand l'état de la séance change (événements existants). Il ne clique jamais à la place de l'apprenant, sauf le bouton explicite « Faire cette étape », écrit au Journal. Aucune fenêtre par-dessus la démo, aucun appel au modèle de sa part, aucune incidence sur le cache, le journal du tour ni les compteurs.

## Déroulé du module 1 (texte exact des étapes, `do_steps_text`)

Conditions de cochage : `turn_completed:n` = n tours terminés depuis le lancement du scénario (`turn_ended`, statut `completed`) ; `brick_off:x` = la brique x éteinte (`bricks_changed`) ; `prompt_changed` = prompt système personnalisé (`bricks_changed.system_prompt.is_default` faux) ; `compare_opened` et `manual` : état du front, signalé par l'apprenant ou le front (voir plus bas). Une étape peut aussi être cochée à la main (case) : toute étape reste cochable même sans signal.

**1. LLM nu** (`bare_llm`, aucune brique)
1. « Choisissez le prompt suggéré. » Élément : première puce de prompt. Coche : champ de saisie égal au prompt (front, `prompt_filled:0`). Faire : remplit le champ.
2. « Envoyez le message. » Élément : bouton Envoyer. Coche : `turn_completed:1`. Faire : envoie le message.
3. « Lisez la réponse : le modèle a-t-il inventé l'heure ? » Élément : dernière réponse de la Vue humain. Coche : `manual` (case). Pas de « Faire ».

**2. Mémoire courte** (`short_memory`)
1. « Envoyez le premier prompt (votre prénom et métier). » Puce 1, puis Envoyer. Coche : `turn_completed:1`. Faire : remplit et envoie.
2. « Envoyez le second prompt. » Puce 2, puis Envoyer. Coche : `turn_completed:2`. Faire : remplit et envoie.
3. « Éteignez la mémoire courte sur sa carte. » Interrupteur de la brique. Coche : `brick_off:short_memory`. Faire : éteint la brique.
4. « Renvoyez le second prompt. » Puce 2, puis Envoyer. Coche : `turn_completed:3` après l'étape 3. Faire : remplit et envoie.

**3. Prompt système** (`system_prompt`)
1. « Envoyez le prompt. » Puce 1, puis Envoyer. Coche : `turn_completed:1`. Faire : remplit et envoie.
2. « Modifiez le prompt système depuis sa carte. » Bouton « Modifier » de la carte. Coche : `prompt_changed`. Faire : enregistre l'exemple du scénario (« Réponds toujours en une phrase, comme un pirate. », champ `guide_system_prompt_text`), écrit au Journal.
3. « Rejouez le prompt. » Entrée « Rejouer le dernier prompt » du menu « ⋯ » (le menu fermé, c'est le bouton « ⋯ » qui est désigné). Coche : `turn_completed:2`. Faire : rejoue.

**4. Raisonnement (facultatif)** (`reasoning`)
1. « Envoyez le prompt. » Puce 1, puis Envoyer. Coche : `turn_completed:1`. Faire : remplit et envoie.
2. « Dépliez le raisonnement. » Premier raisonnement de la Vue humain. Coche : `manual`. Faire : le déplie.
3. « Éteignez la brique Raisonnement. » Interrupteur de la brique. Coche : `brick_off:reasoning`. Faire : l'éteint.
4. « Rejouez le prompt. » Menu « ⋯ » comme ci-dessus. Coche : `turn_completed:2` après l'étape 3. Faire : rejoue.
5. « Ouvrez « Comparer deux tours ». » Bouton de Contexte LLM. Coche : `compare_opened` (front). Faire : l'ouvre.

Fin d'un parcours : la ligne devient « Parcours terminé. Passez au scénario suivant. » et la flèche « suivant » (C2) est désignée. Rien ne change de scénario tout seul.

## Forme de l'interface (décisions techniques)

- **Place** : dans la ligne « À faire » de A1, sous les prompts suggérés, pas dans une nouvelle fenêtre. Parcours actif, la ligne devient « Étape 2 sur 3 : <texte> » avec les boutons « Faire cette étape » et « Masquer le parcours », et un `<details>` « Voir les 3 étapes » (liste de cases : `<ol>` avec `<input type="checkbox">` natives, coche manuelle possible). La bulle « i » (E3) garde `do_text` intact et ajoute « Les étapes sont sous les prompts ». En projection, le bandeau de C3 reprend « Étape 2 sur 3 : … » ; les boutons restent sur la ligne.
- **Activation** : case « Parcours guidé » dans le menu « ⋯ » (C1) et bouton « Masquer le parcours » sur la ligne ; réactivation par la même case. Réglage porté par la séance (AppSession), conservé par « Réinitialiser » ; l'avancement des étapes est remis à zéro à chaque lancement de scénario et à la réinitialisation. Valeur par défaut : question 1.
- **Surbrillance** : classe `guide-target` + `aria-current="step"` sur l'élément visé : contour de 3 px (4 px en projection) en couleur d'accent des jetons du thème, décalé, avec un second trait pointillé pour ne pas dépendre de la couleur ; en `forced-colors` : contour `Highlight`. Pas d'animation sauf lueur unique, supprimée en `prefers-reduced-motion`. Le guide ne déplace jamais le focus. Lecteur d'écran : une région `aria-live="polite"` annonce « Étape 2 sur 3 : … » à chaque changement ; D3 (clavier) inchangé. Élément invisible (menu « ⋯ » fermé, volet masqué en projection) : repli sur son ouvreur (« ⋯ », menu des volets), puis rien ; le texte de l'étape nomme toujours l'endroit. Le guide n'ouvre jamais un menu ni un volet.
- **Journal** : « Faire cette étape » appelle d'abord l'intention existante (envoi, interrupteur de brique, enregistrement du prompt, rejouer), refus compris (modèle occupé : message de raison existant, étape non cochée), puis `POST /api/intentions/guide_do` qui écrit un événement `guide_action` sans `turn_id` : « Étape faite à votre place : 3 sur 4, Éteignez la mémoire courte. » Libellé ajouté au journal d'événements (`logLabel`).

## Format de données et état

- `content/scenarios.yaml` : `do_steps_text: [..]` (existe, E3, traduit en en/de) + nouveau `guide_steps: [{target, done_when, action}]` de **même longueur** (techniques, jamais traduits). Cibles : `chip:<i>`, `send`, `brick:<id>`, `system_prompt_edit`, `replay`, `answer`, `reasoning`, `compare`. Conditions : `turn_completed:<n>`, `brick_off:<id>`, `prompt_filled:<i>`, `prompt_changed`, `compare_opened`, `manual`. Actions : `fill:<i>`, `send:<i>`, `brick_off:<id>`, `set_system_prompt`, `replay`, `open_reasoning`, `open_compare`, absente. Champ facultatif `guide_system_prompt_text`. Vocabulaire fermé, validé au chargement (longueurs égales, id de brique et indice de prompt existants, sinon `ScenarioError`) ; contrat identique pour les autres modules (H2 les déclarera).
- `session/guide.py` (fonction pure `evaluate(steps, events)`) ; `AppSession` porte `guide_enabled` et `guide_done`. Événement `guide_changed {enabled, scenario, steps:[{done}], current}` (catalogue, sans `turn_id`) émis au lancement, à `bricks_changed`, `turn_ended`, par la coche manuelle (`POST /api/intentions/guide_mark`) et par la case du menu (`guide_enabled`). Le front ne calcule rien : il affiche le dernier `guide_changed` vivant, donc un rechargement de page garde l'état.
- Conditions de front (`prompt_filled`, `compare_opened`) : signalées par `guide_mark`, comme la coche manuelle.

## Ce qui manque dans le code

Aucun champ `guide_steps`, aucun module `guide`, aucun événement `guide_*`, aucune surbrillance (seule la lueur de la bulle « i » existe), aucune case dans « ⋯ ». `do_steps_text` est lu mais jamais renseigné. À réaligner : `tests/test_scenarios.py` (charge utile du programme), `tests/test_i18n.py` (clés de surcouche), tests du catalogue d'événements, E2E de la ligne « À faire » (A1) et du menu « ⋯ ».

## Découpage en commits

1. Données : `guide_steps`, validation, charge utile du programme, tests de chargement. 2. Séance : `guide.py`, état, événements, intentions, libellé du Journal, tests. 3. Front : ligne d'étapes, surbrillance, case de menu, région live, styles (thème sombre, projection, `forced-colors`). 4. Contenu : étapes du module 1 (fr, en, de), textes d'interface. 5. E2E, README E2E, CHANGELOG, documentation.

## Risques

Un petit modèle qui n'appelle pas l'outil ou qui répond mal ne bloque pas : les étapes de lecture se cochent à la main. Refus d'une intention pendant un tour : l'étape reste ouverte avec la raison. Interrupteur dans un volet absent de la scène (projection) : repli sur le menu des volets. Vocabulaire de cibles recopié entre Python et JS : un test lit les deux. Aucune étape ne dépend d'un contenu généré par le modèle.

## Tests prévus

Unitaires : chaque condition de `evaluate` (valeurs exactes, bornes `n`, ordre « après l'étape k »), refus de validation (longueur, brique inconnue), `guide_do` (événement écrit, `turn_id` absent, cache, dépense et compteurs inchangés, 404 sur étape inconnue), état conservé à « Réinitialiser » et remis à zéro au lancement. E2E (moteur factice) : le module 1 en entier (4 scénarios) avec cochage automatique, « Faire cette étape » à chaque type d'action et ligne au Journal, désactivation et réactivation, surbrillance présente puis déplacée sur « ⋯ » menu fermé, annonce live, projection, thème sombre, `forced-colors` en capture, rechargement de page.

## Questions pour Anaël

1. **Activé par défaut ?** (a) Activé dès qu'un scénario déclare des étapes (module 1 seulement au départ) : l'apprenant isolé sait par où commencer, mais un formateur doit penser à le masquer. (b) Désactivé, à cocher dans « ⋯ » : rien ne change pour les habitués, mais le novice ne le découvre pas (c'est le blocage que I-01 veut lever). (c) Activé le premier jour, puis mémorisé par navigateur. **Recommandation : (a)**, avec « Masquer le parcours » visible sur la ligne.
2. **Où vivent les étapes ?** (a) Dans la ligne « À faire » sous les prompts, liste dépliable (retenu ci-dessus) : toujours visible, une ligne de plus. (b) Dans la bulle « i » : plus discret mais caché, donc inutile pour qui ne l'ouvre pas. (c) Un volet dédié : plus de place, mais une fenêtre de plus à gérer. **Recommandation : (a).**
3. **Que fait « Faire cette étape » quand l'étape est d'envoyer un prompt ?** (a) Elle remplit et envoie le message (un tour modèle réel, écrit au Journal) : l'apprenant bloqué avance. (b) Elle remplit seulement le champ : l'apprenant clique lui-même sur Envoyer, plus fidèle à « ne clique jamais à ma place », mais le bouton sert moins. **Recommandation : (a)** : le bouton est explicite et journalisé ; pour la modification du prompt système, il enregistre l'exemple du scénario.
4. **Ton des étapes et fin de parcours.** (a) Impératif court, sans félicitations, fin neutre « Parcours terminé. Passez au scénario suivant. » (retenu). (b) Messages d'encouragement à chaque étape (« Bravo »). **Recommandation : (a)**, plus sobre en projection et cohérent avec les consignes E3.
5. **Périmètre : module 1 seulement ?** (a) Oui : seuls les 4 scénarios ci-dessus ont des étapes, les autres gardent la ligne « À faire » ; le format est prêt pour la suite (H2, H4). (b) Tous les modules maintenant : trois à quatre fois plus de contenu à valider et à traduire. **Recommandation : (a)**, puis étendre module par module.

## Décisions d'Anaël (2026-12-20)
Toutes les recommandations validées : 1 a (activé par défaut dès qu'un scénario déclare des étapes, « Masquer le parcours » visible) ; 2 a (étapes dans la ligne « À faire », liste dépliable) ; 3 a (« Faire cette étape » remplit et envoie, journalisé ; pour le prompt système, enregistre l'exemple du scénario) ; 4 a (impératif court, fin neutre) ; 5 a (module 1 seulement).

## Réalisation (étape 2, 2026-12-20) et écarts

Cinq commits : données et contenu du module 1 ; séance (`session/guide.py`, état, événements, routes) ; front et textes fr, en, de ; E2E `parcours_guide` et ligne compacte ; documentation.

Écarts à la conception ci-dessus, et pourquoi :

- **Liste des étapes** : un bouton de dépliage (le compteur « Étape 2 sur 3 », `aria-expanded`, `aria-controls`) au lieu d'un `<details>`, et une ligne qui coule (compteur · étape, puis « Faire cette étape » et « Masquer le parcours » en boutons dans la phrase). La première forme (ligne, boutons et résumé sur trois rangs) prenait 77 px à 1280 × 720 et ramenait la conversation à 110 px, sous les 138 px de C1 (`entete_vue_humain`). La ligne compacte prend 40 px, comme la ligne « À faire ».
- **Texte allemand** de l'étape 3 de « LLM nu » raccourci (« Lesen Sie: Hat das Modell die Uhrzeit erfunden? ») pour tenir sur deux rangs à 1280 px.
- **Ordre d'évaluation** (précisé, pas changé) : une étape qui attend la séance (`turn_completed`, `brick_off`, `prompt_changed`) arrête l'évaluation des suivantes ; `manual`, `prompt_filled` et `compare_opened` ne bloquent pas ; une étape faite coche les précédentes. `turn_completed:n` compte depuis le lancement, le dernier tour après l'étape précédente.
- **Erreur de chargement** : `ValueError` (dont `ValidationError`) comme le reste du chargeur, pas de `ScenarioError` dédiée.
- **Contenu** des étapes (fr, en, de) livré au commit 1 avec les données (les tests de chargement le lisent) ; le commit 4 porte l'E2E.
- `EXPERIENCE.md` non modifié : la spec ne le prévoit pas.

Reports : étapes des autres modules (H2). Décocher une étape que la séance voit faite (tour, brique) la recoche aussitôt, la condition tenant toujours (la case revient cochée à l'écran depuis la revue).

## Revue

### Passe 1 (2026-12-20, SHA revu a7b58542, CI absente)

Base à jour (origin/main = 54b6d681, aucun rebase) ; branche non poussée au moment de la revue, CI de branche jouée après le push.

- Important · medium · second avis 1 · corrigé : case décochée d'une étape que la séance voit faite, recochée par la séance sans `guide_changed` (état identique), restait décochée à l'écran. `guide_mark` émet toujours ; le front resynchronise les cases à chaque rendu. Test `test_an_untick_the_session_overrides_is_emitted_again`, E2E `parcours_guide`.
- Important · medium · second avis 2 · corrigé : « Effacer la conversation » ne remettait pas le parcours au début. Il repart de l'étape 1 (dernier état des briques gardé : `brick_off` les voit, `prompt_changed` compte depuis l'effacement). Test `test_clearing_the_conversation_restarts_the_tour_and_undo_puts_it_back`.
- Important · medium · revue · corrigé : suite du point 2, « Annuler » (D2) après un effacement ou « Réinitialiser » rendait la conversation mais pas l'avancement (déjà en report). L'instantané D2 garde les faits du parcours à part (`UndoSnapshot.guide_facts`), restaurés sans être comparés : une coche ou une puce après l'effacement ne retire pas l'offre « Annuler ». Tests `…undo_puts_it_back`, `test_undo_of_a_reset_puts_the_tour_back`.
- Important · low · second avis 3 · corrigé : « Faire cette étape » sans garde en vol. Le bouton est désactivé pendant l'envoi, un second clic n'envoie rien. Écrasement : `fill` remplace le champ (le geste demandé) ; `send` envoie le prompt sans toucher au champ, qui n'est vidé que s'il contenait ce prompt (un brouillon différent reste).
- Rejeté · low · second avis 4 : cocher l'étape 3 coche 1 et 2, conforme à la règle de la section Réalisation.
- Nit · low · second avis 5 · corrigé : « Modifier le prompt système » grisé (brique indisponible) n'est plus désigné, sa carte l'est.
- Important · low · revue · corrigé : cibles 24 px. L'exception « dans une phrase » (WCAG 2.5.8) vise les liens d'un texte, pas des commandes accolées à une phrase. Une zone de clic transparente de 24 px de haut (`::before`) sans changer la hauteur de ligne (place C1 inchangée) ; E2E `parcours_guide` vérifie la zone.
- Nit · low · revue · noté : « Masquer le parcours » cliqué au clavier, le bouton disparaît et le focus retombe sur la page (pas de déplacement voulu par le guide). À revoir avec D3 si besoin.
- Complexité : 0 constat. `evaluate` rejoue les faits depuis le lancement à chaque événement (O(faits × étapes²), étapes ≤ 5) ; les faits `bricks` identiques sont dédoublonnés, `guideSignal` n'envoie que pour une étape en attente.

Vérifications : contrôle rapide (code 0) ; 15 fichiers de tests ciblés (guide, contenu, scénarios, textes, i18n, undo, bricks, replay, mémoire, cache) : 996 passés ; E2E `parcours_guide bare_llm short_memory system_prompt scenario_todo` verts (place à 1280 × 720 comprise).

### Passe 2 (2026-12-20, SHA revu e99d2359, CI absente)
- Aucun constat Important. Points 1 à 5 relus et conformes : `guide_mark` forcé sans boucle (le rendu ne poste rien, la région live n'est écrite que sur un rendu « frais »), `guide_facts` capturé hors de `before`/`after` (seule construction de `UndoSnapshot` : `_undo_capture`, couvre effacement et réinitialisation), `guideBusy` réarmé en `finally`, `send` sans écraser un brouillon différent, carte du prompt système désignée si « Modifier » est grisé.
- Nit (low, non corrigé) : le `::before` de 24 px déborde d'environ 2 px au-dessus et au-dessous de la ligne ; sans conséquence tant que les boutons restent sur des lignes distinctes de tout autre contrôle. Aucun effet en forced-colors (pseudo-élément transparent).
