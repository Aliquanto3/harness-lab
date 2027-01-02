# Story K1 : Fin de tour annoncée, « Ce qui se clique » et Journal vide parlant

Source : `_bmad-output/specs/spec-harness-lab-idees-reserve-2026-12/stories.yaml` (K1), I-29, décision 7 a. Statut : review.

## Attendu

- Fin d'un tour terminé : `#chat-live` dit « Réponse reçue en 0,8 s · 1 blocage (H1). » puis la réponse, en une annonce ; un tour annulé ou en erreur garde `turnNote`, sans durée.
- Aide-mémoire de D3 : section « Ce qui se clique » (6 lignes), la même sur les six pages, en fr, en, de.
- Journal vide : « Les refus, blocages et appels de la séance apparaîtront ici. »

## Revue

### Passe 1 (2026-12-21, SHA revu 15e67f7d, CI absente)

CI de branche : aucune sur ce SHA (branche non poussée). Rebasée sur origin/main 12314c1b (N6, J13), sans conflit, 1 commit conservé.

- Important · medium · second avis 1 · corrigé : « cliquez sur la carte pour la poser » était faux (les cartes-questions de la page Sécurité mènent à leur réponse ; les puces de questions du Harnais remplissent le champ sans envoyer). Ligne réécrite en fr, en, de : la carte de la page Sécurité mène à sa réponse.
- Important · medium · second avis 2 · corrigé : `turnSummary` ne comptait que `turn.steps` ; les hooks d'un sous-agent sont dans `step.sub.steps`. Compte désormais `allSteps(turn)` ; test source dans `tests/test_k1_ui.py`.
- Important · medium · second avis 3 · corrigé : le critère « un hook H1 a bloqué un outil » n'était exécuté nulle part. L'E2E `hooks` vérifie maintenant `#chat-live` : « Réponse reçue en 9,3 s · 1 blocage (H1). » puis la réponse, nombre de blocages égal aux `hook_decided` bloquants du tour. Le dépôt n'a pas de banc node pour app.js ; pas d'E2E de blocage dans un sous-agent (logique couverte par le test source seulement).
- Nit · low · second avis 4 · corrigé : « cliquez encore pour tout revoir » faux (un second clic laisse le filtre) ; remplacé par « la puce « Tout » réaffiche toute la liste » (en “All”, de „Alle“).
- Nit · low · second avis 5 · rejeté : la spec écrit « 1 blocage (H1) » ; l'identifiant reste, et il est aussi celui du titre d'étape « Hook H1 · … » d'Orchestration.
- Nit · low · second avis 6 · corrigé : l'assertion « Journal vide » de `bar_journal` dépendait de l'absence de décisions de sécurité laissées par d'autres scénarios ; l'aperçu de sécurité de `/api/state` est désormais vidé par une route propre au contrôle, retirée ensuite (le `finally` retire toute route de `/api/state`).
- Nit · low · second avis 7 · corrigé : « la raison est écrite à côté ou dans son infobulle » devient « quand sa raison est donnée, elle est écrite… » (fr, en, de).
- Nit · low · second avis 11 · corrigé : les 4 captures `01*-diagnostic-*.jpg` régénérées par le run E2E (sans lien avec K1) sont restaurées depuis origin/main.
- Complexité : 0 constat (`allSteps` parcourt les étapes une fois par fin de tour, pas par événement).

Tests : `test_k1_ui`, `test_d3_keyboard`, `test_ui_texts` et garde-fous de textes (i18n, content_language, no_dev_notes, text_accuracy, backend_messages, text_fields, glossary, docs_links) verts ; contrôle rapide vert ; E2E `hooks`, `clavier_lecteur`, `bar_journal` : 96 vérifications, 0 échec.
