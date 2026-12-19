# Story B2 : Emplacements justes et un seul nom par objet

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (B2), constats H-15, K-11, K-16. Statut : review.

## Attendu

- Les commandes de la barre du bas (Évaluer l'agent, sélecteur de modèle, Fenêtre) ne sont plus situées « dans la barre du haut / haute » (fr, en, de). « Dépense » reste dans la barre du haut.
- Un nom par objet : lexique dans `lexique.md` (dossier de la spec d'audit), vérifié par `tests/test_lexique.py`.
- Lien « Modèles » : infobulle `b2_ui.diagnostic_title` (HTML des six pages, `data-i18n-title`) ; `site-nav.js` n'a pas eu à changer.
- Chaque page porte `<meta name="description">` propre, traduite via `data-i18n-content` (nouvel attribut géré par `i18n.js`), clés `b2_ui.meta.<page>`.
- Barre du bas de `index.html` : `role="toolbar"` et nom accessible `b2_ui.toolbar_label` (balise `<header class="top-bar">` gardée).

## Réalignements

- E2E (sans les lancer) : `run_e2e.py` titre et h1 de `/rag` (« Atelier RAG »), onglets « 2 Comparer les exécutions », deux messages « barre du bas ».
- Tests : `test_rag_lab_views`, `test_web_app` et `test_agent_eval_ui` (balise de la barre), `test_model_servers`, `test_model_switch`, `test_cloud_provider_cards` (libellés).

## Reports

- `docs/guide.md` (lignes 383-384) cite encore « Atelier recherche documentaire » ; `tools/demo/compose.py:292` aussi (texte de démo).
- Le renvoi de langue depuis RAG (K-16, dernier point) n'est pas traité (non revu par l'audit).
- « Atelier Harnais » (titre complet) est conservé à côté du lien « Harnais ».
