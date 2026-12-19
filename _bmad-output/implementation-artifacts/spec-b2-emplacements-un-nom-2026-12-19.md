# Story B2 : Emplacements justes et un seul nom par objet

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (B2), constats H-15, K-11, K-16. Statut : review.

## Attendu

- Les commandes de la barre du bas (Évaluer l'agent, sélecteur de modèle, Fenêtre) ne sont plus situées « dans la barre du haut / haute » (fr, en, de). « Dépense » reste dans la barre du haut.
- Un nom par objet : lexique dans `lexique.md` (dossier de la spec d'audit), vérifié par `tests/test_lexique.py`.
- Lien « Modèles » : infobulle `common.b2_ui.diagnostic_title` (HTML des six pages, `data-i18n-title`) ; `site-nav.js` n'a pas eu à changer.
- Chaque page porte `<meta name="description">` propre, traduite via `data-i18n-content` (nouvel attribut géré par `i18n.js`), clés `common.b2_ui.meta.<page>`.
- Barre du bas de `index.html` : `role="toolbar"` et nom accessible `common.b2_ui.toolbar_label` (balise `<header class="top-bar">` gardée).

## Réalignements

- E2E (sans les lancer) : `run_e2e.py` titre et h1 de `/rag` (« Atelier RAG »), onglets « 2 Comparer les exécutions », deux messages « barre du bas ».
- Tests : `test_rag_lab_views`, `test_web_app` et `test_agent_eval_ui` (balise de la barre), `test_model_servers`, `test_model_switch`, `test_cloud_provider_cards` (libellés).

## Reports

- `docs/guide.md` (lignes 383-384) cite encore « Atelier recherche documentaire » ; `tools/demo/compose.py:292` aussi (texte de démo).
- Le renvoi de langue depuis RAG (K-16, dernier point) n'est pas traité (non revu par l'audit).
- « Atelier Harnais » (titre complet) est conservé à côté du lien « Harnais ».

## Revue

### Passe 1 (2026-12-19, SHA revu ed9711e2, CI de PR rouge au premier push sur un test non réaligné, corrigé dans la passe ; verte ensuite)

Rebasée sur `origin/main` (fabbfbb8, version seulement). Second avis Haiku repris point par point.

- Important · high · second avis 1 · corrigé : section `b2_ui` hors de `SECTIONS` (5 échecs de `test_ui_texts`). Les clés passent sous `common.b2_ui.*` (textes partagés des six pages, aucun nouveau contrat de section) ; `test_ui_texts` vérifie aussi `data-i18n-content` contre le français.
- Important · high · revue · corrigé : repli HTML du bouton `#compare-turns` resté « Comparer » (échec de `test_ui_texts[index.html]`, « Comparer » nu visible avant chargement). Idem `llm.html` (bouton et titre), `rag.html` (onglet et titre du panneau).
- Important · medium · second avis 2 · corrigé : titres « Comparer deux exécutions » / « Comparer deux réglages » (en, de idem) alignés sur l'onglet et le bouton : « Comparer les exécutions », « Comparer les réglages ». Renvoi nu « dans Comparer » de la fiche « agentic » (fr, en, de) devenu « l'onglet Comparer les exécutions ».
- Important · medium · second avis 3 · corrigé : « Plafond de la session atteint » (fr), « Sitzungslimit » (de) et « plafond de la session » / « session's cap » / « Obergrenze der Sitzung » des fiches cloud de `rag_lab.yaml` passent à « plafond de dépense » / « spending cap » / « Ausgabenobergrenze » ; motifs ajoutés au test.
- Important · medium · second avis 4 · corrigé (décision de l'orchestrateur) : `role="toolbar"` sans navigation aux flèches remplacé par `role="region"`, nom accessible « Barre du bas : … » (fr, en, de). L'ancien rôle implicite `banner` du `<header>` (une barre du bas n'est pas une bannière) est remplacé par une région nommée, qui reste un repère. Le vrai `role="toolbar"` avec flèches est laissé à D3 (accessibilité au clavier, il demande `app.js`).
- Important · medium · revue · corrigé : `tests/test_rag_lab_no_index.py` attendait encore « page Conversation » dans le motif d'indisponibilité du contexte long (2 échecs, hors des tests listés par la story) : réaligné sur « barre du bas du Harnais ».
- Important · medium · CI · corrigé : `tests/test_agent_case_api.py` attendait « Le plafond doit être au moins 1. » (devenu « plafond d'appels ») : réaligné (échec de la CI de PR, quart 1).
- Nit · low · second avis 5 · corrigé : `test_lexique` lit désormais tous les `content/**/*.yaml` (hors `corpus`, `demo_files`, `mcp_snapshots`), `TOP_BAR_OK` est par langue et exige « Dépense »/« Journal » cités, le HTML est scanné pour un bouton « Comparer » nu.
- Nit · low · second avis 6 · corrigé : `de/rag_access.yaml` « Vergleichen » nu → « Läufe vergleichen ».
- Nit · low · second avis 7 · corrigé : `tools/demo/compose.py` (« Atelier RAG », onglet « 2 Comparer les exécutions »).
- Nit · low · revue · reporté à B6 : `docs/guide.md:364` cite « « Comparer » » nu (bouton de l'Atelier LLM) et l.383-384 « Atelier recherche documentaire » ; la doc n'est pas lue par le test.

Complexité : 0 constat (textes et tests statiques).

E2E à rejouer (non lancés ici) : scénarios de `/rag` (titre, h1, onglets dont « 2 Comparer les exécutions », panneau Comparer), de l'Atelier LLM (section 6, bouton et titre « Comparer les réglages »), de la barre du bas de l'écran Harnais (balise et nom, `.top-bar`), du bouton « Comparer deux tours », du plafond de dépense en évaluation RAG.

### Passe 2 (2026-12-19, SHA revu eb4f8115, CI verte)

Relu : `git diff HEAD~2..HEAD` (correctifs de la passe 1). Aucune clé `b2_ui.*` encore lue sous l'ancien nom (HTML, JS, Python, tests) ; `common.b2_ui` présent en fr, en et de avec les six `meta` ; `i18n.js` applique bien `data-i18n-content` ; replis HTML des trois « Comparer » égaux aux clés fr (vérifié par `test_ui_texts`) ; `test_lexique` lit 16 088 / 15 463 / 14 870 textes (fr / en / de), garde `> 1000` contre un scan vide, exclusions limitées à `corpus`, `demo_files`, `mcp_snapshots` ; lexique.md conforme aux textes.
- Nit · low · revue · corrigé : `content/i18n/{en,de}/messages.yaml` `agent_case.error.max_calls` disait encore « The limit » / « Die Obergrenze » alors que le fr dit « plafond d'appels » ; aligné sur « call limit » / « Aufrufobergrenze » du lexique (aucun test n'épinglait l'ancien texte).
- Nit · low · revue · rejeté : `test_i18n::test_the_real_local_server_answers_in_english_after_the_change` a échoué une fois en local, passe seul et en CI ; contention du poste (E2E de l'orchestrateur en parallèle), pas la story.

Complexité : 0 constat.
