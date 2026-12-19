# Story D2 : Effacements annulables et choix sûrs par défaut

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (D2), constats H-13, H-14, Mo-04. Statut : review.

## Attendu

- « Vider la conversation », « Réinitialiser » et « Rétablir le prompt par défaut » restent immédiats, en un clic, sans fenêtre de confirmation (FR-39). Un bandeau « Annuler » (`#d2-undo`, région `role="status"` `aria-live="polite"`, bouton focalisable) s'affiche 10 s dans la page ; il disparaît à 10 s ou à la prochaine intention envoyée au serveur (`postIntention`).
- L'annulation rétablit l'état de la séance, pas seulement l'affichage.
- Carte de validation humaine : « Refuser » est le bouton principal et reçoit le focus à l'apparition de la carte en attente ; « Autoriser et ne plus demander » vient en dernier (ordre de tabulation) et est écarté (pointillé, à droite).
- Avertissement cloud (`cloud-warning-confirm` dans `app.js`) : focus initial sur « Annuler ».

## Contrat d'annulation

- État : `AppSession._undo` (un instantané à la fois, `session/undo.py`), jamais global. Horloge de la fenêtre : `AppSession._undo_clock` (`time.monotonic`, remplaçable en test).
- Avant l'effacement, la séance copie les attributs listés dans `undo.ATTRS` (historique, documents et skills chargés, dernier tour, mémoire courte et son instantané, cause du cache, débordement, briques voulues, prompt perso, sous-options d'outils, MCP, RAG, skills, hooks, scénario actif, ateliers RAG et MCP, mémoire globale) et la colonne « Cette conversation » des dépenses cloud ; après l'effacement elle garde l'état obtenu (`after`).
- Réponses des routes d'effacement : `clear_conversation` → `{cleared, undo}`, `reset` → `{reset, undo}`, `system_prompt` → champ `undo` (vrai seulement après « Rétablir le prompt par défaut » qui change quelque chose).
- `POST /api/intentions/undo` : 200 `{undone: <kind>}` (`clear_conversation`, `reset`, `default_prompt`). 409 avec raison en français : `Rien à annuler.` (pas d'instantané ou déjà utilisé) ; `Trop tard : l'annulation n'est possible que pendant 10 secondes.` (fenêtre de 10 s + 1 s de marge serveur dépassée) ; `Annulation impossible : une autre action a changé l'état depuis.` (l'état n'est plus celui d'après l'effacement : nouveau tour, brique changée…) ; refus habituel hors `idle`. Dans les cas expiré et changé l'instantané est jeté.
- Effets : l'événement `clear_undone {kind}` est émis ; la page rétablit alors ses compteurs d'affichage (`chatFrom`, `clearedSeq`, `resetSeq`) pris avant l'effacement ; la mémoire globale est réécrite sur disque si elle avait changé ; connexions MCP, RAG, compression, aperçu et schéma suivent par `_reconfigured`. Le cache du modèle n'est pas touché (le prochain tour le recalcule).
- Limite connue : après « Réinitialiser » puis « Annuler », le journal d'événements affiché garde sa coupure et la carte d'accueil reste rouverte (affichage seulement).

## Textes

Préfixe `d2_` : `main.d2_undo.*` (`ui.yaml`), `web.d2_undo_*` (`messages.yaml`), `main.log.…clear_undone`, avec surcouches `en` et `de`. Aucune ligne existante modifiée. Le bandeau est créé par `app.js` (pas de changement d'`index.html`) ; style dans `app.css`.

## Tests

- `tests/test_undo.py` : deux tours rétablis après « Vider » (et contexte du tour suivant), briques et conversation après « Réinitialiser », prompt par défaut, refus expiré (borne 10 s acceptée, 11,1 s refusée), refus « changé », un seul instantané, routes (409 français, 200), état propre à chaque séance. `tests/test_bricks.py` réaligné (champ `undo` de la réponse du prompt).
- E2E `effacement_annulable` (non lancé ici) : Vider puis Annuler au clavier ; Réinitialiser puis Annuler ; bandeau parti à 10 s et route 409 ; focus sur « Refuser » et « Autoriser et ne plus demander » en dernier ; focus sur « Annuler » de l'avertissement cloud. Les E2E existants lisent les boutons par leur nom : aucun réalignement nécessaire.

## Reports

- Effacer une conversation déjà vide offre quand même l'annulation (la cause de cache change).
- Restauration de l'affichage du journal d'événements après « Réinitialiser » annulé.

## Revue

### Passe 1 (2026-12-19, SHA revu a7b53dbb, CI absente : pas de run pour ce SHA ; E2E et tests ciblés lancés sur le poste)

Base : main 83d94387, inchangée (pas de rebase nécessaire).

- Important · high · E2E A (orchestrateur) · corrigé : « Annuler » après « Réinitialiser » marchait côté séance et page (reproduit : la conversation revient). Le test comparait le texte des briques, pris juste après le tour, avant que l'aperçu mette à jour « Mémoire courte : ≈ 10 tokens » (« 0 token » avant, « ≈ 10 tokens » après) ; il compare désormais l'état des interrupteurs de briques. Test séance ajouté (scénario lancé, tour, reset, annulation).
- Important · high · E2E B (orchestrateur) · corrigé : « Réinitialiser » arme bien l'instantané ; le 200 `clear_conversation` venait du « Vider » de l'étape 3 elle-même, interrogé juste après la disparition du bandeau, donc dans la marge serveur d'1 s (contrat : 10 s + 1 s). Le test attend la marge (1,5 s) avant d'appeler la route. Test séance ajouté (reset qui remplace un « Vider », expiration, instantané jeté).
- Nit · medium→low · second avis 1 · rejeté : un seul instantané, remplacé au prochain effacement, jeté à l'expiration constatée ou au changement d'état ; il ne grossit pas et ne peut plus servir passé 11 s.
- Important · medium · second avis 2 · corrigé : mémoire illisible au moment du reset : l'annulation ne réécrit plus `[]` par-dessus la démonstration écrite par le reset (`_memory` exclu de l'instantané quand `_memory_error`). Les octets d'origine étaient déjà perdus par le reset (comportement FR-39 antérieur, Pre-existing). Test ajouté.
- Important · medium · second avis 3 · corrigé : après « Annuler » au clavier, le focus va au champ du composeur.
- Important · medium · second avis 4 · corrigé : `clear_undone` rétablit `chatFrom`/`clearedSeq`/`resetSeq` dans tous les onglets et au rechargement (valeurs gardées par la page à chaque `conversation_cleared`/`harness_reset`, `store.beforeErase`), plus seulement dans l'onglet qui a cliqué ; avant, un rechargement après annulation cachait de nouveau la conversation.
- Important · medium · second avis 5 · corrigé : la région `role=status` est posée vide au chargement et reste dans la page ; seul son contenu change (boîte intérieure `.d2-undo-box`).
- Important · medium · second avis 6 · corrigé : l'instantané est pris sous le même verrou que l'effacement (`clear_conversation`, `save_system_prompt`, `_reconfigure(undo_kind=…)`).
- Important · medium · second avis 7 · corrigé : changement de modèle, de fenêtre ou de langue jette l'instantané. Test ajouté (langue).
- Nit · low · second avis 8 · corrigé : double clic ignoré pendant la requête d'annulation.
- Nit · low · second avis 9 · corrigé : tests ajoutés (hors `idle`, langue, reset après scénario, expiration après reset, mémoire illisible).
- Complexité : 0 constat (un instantané à la fois, copie superficielle des conteneurs à chaque effacement seulement).
- Vérifications : `tests/test_undo.py` (18, dont 5 neufs ; 2 échouent sans les correctifs), test_bricks et test_web_app (91), les 37 fichiers de tests qui appellent reset, vider, prompt, fenêtre, langue ou modèle (1648 réussis, 8 ignorés). E2E `effacement_annulable reload_and_reset system_prompt h5` : 98/99, un échec de temps à l'étape 1 (texte du fil comparé trop tôt), vert à la relance seule puis en relance des quatre (99/99).

### Passe 2 (2026-12-19, SHA revu 0ed16bf8, CI verte après correctif)

CI du SHA revu rouge (run 50549865084, quart 4 sur Ubuntu et Windows) : `test_web_tokens::test_static_files_write_no_color_outside_the_tokens`, ombre du bandeau écrite en `rgb(0 0 0 / 20%)` dans `app.css` (introduite par 9aaf8eaf, passe 1 sans CI). Corrigé avant de juger : `color-mix(in srgb, var(--color-ink) 20%, transparent)`, comme les autres ombres.

- Aucun constat Important sur les correctifs de la passe 1.
- Vérifié, sans constat : ordre des verrous inchangé (`_memory_lock` puis `_lock` dans `undo_erase` et `_reconfigure` ; `_undo_capture` ne prend plus le verrou et n'est appelé que sous lui, `_undo_arm` le reprend après sa libération, `_lock` non réentrant donc pas de double prise) ; `store.beforeErase` réécrit à chaque `conversation_cleared` ou `harness_reset` et consommé par `clear_undone` (le store est propre à la page, pas de fuite entre séances) ; lancement de scénario, sous-options, mémoire, compaction et `restore_case_config` changent un attribut de `undo.ATTRS`, donc l'annulation est refusée (« changed ») : prouvé sur vider puis relancer le même scénario ; région `role=status` vide sans taille, donc `to_be_hidden` de l'E2E reste juste ; l'E2E compare aussi le texte du fil (`chat_before`), la restauration de la conversation est donc prouvée en plus des interrupteurs.
- Complexité : 0 constat.
- Tests : contrôle rapide, `ruff format --check`, test_undo, test_bricks, test_web_app (91 réussis), test_web_tokens (28 réussis).
