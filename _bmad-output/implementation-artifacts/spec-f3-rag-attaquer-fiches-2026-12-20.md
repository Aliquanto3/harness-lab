# Story F3 : RAG / Attaquer en cartes-questions, Fiches sans codes internes

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (F3), constats R-04 et R-05. Story lancée en dev-story direct (sans fiche de cadrage). Statut : review.

## Attendu

- Onglet Attaquer : trois cartes-questions (Document piégé, Effacement, Droits), chacune avec un badge « calculé ici » ou « exemple simulé » et une ligne visible qui dit ce qui est calculé ici et ce qui est un exemple préparé (fr, en, de).
- Contrôles bruts du navigateur (case, bouton radio, liste) remplacés par les boutons communs : interrupteurs `role="switch"`, choix en boutons `aria-pressed`.
- Onglet Fiches : aucun code d'hypothèse (H1, H12…) affiché ; trois fiches « à lire en premier » en tête (dense, hybride, contexte long), chacune avec sa raison (`first_read_text`, validé par `SheetsContent`).

## Revue

### Passe 1 (2026-12-20, SHA revu 0369b335, CI absente)

CI de branche : aucune sur ce SHA (branche non poussée) ; elle tourne sur la PR. Base à jour (origin/main d196d3ea, pas de rebase nécessaire).

- Important · medium · second avis 1 · corrigé : les boutons de choix de la carte Droits étaient reconstruits à chaque clic, le focus clavier tombait sur `body`. Construits une fois, seul leur état change ; E2E `rag_lab_rights` vérifie au clavier (Espace) que le focus reste sur le bouton choisi.
- Important · medium · second avis 2 · corrigé : `role="radiogroup"`/`role="radio"` sans flèches ni tabstop unique (motif radio incomplet). Passage à des boutons-bascule `aria-pressed` dans un `role="group"` étiqueté (motif déjà employé par `.rag-modes` et `.rag-preset`) ; tests de garde : plus de `role="radio"` dans le panneau ni les scripts.
- Important · medium · second avis 3 et 4 · corrigé : la nuance d'origine n'était que dans l'infobulle `title` du badge (invisible au clavier, au tactile, souvent au lecteur d'écran). Ligne visible sous chaque badge (`*-origin-note`, textes raccourcis en fr, en, de, ≤ 100 caractères), `title` supprimé ; vérifié en test et en E2E.
- Nit · low · second avis · corrigé : « ✓ » en pseudo-élément lu dans le nom accessible ; `content: "✓\00a0" / ""`.
- Nit · low · second avis · corrigé : jeton inexistant `--color-success-line` remplacé par `--color-state-ok` ; `font-weight: 600` remplacé par `--typography-label-font-weight`. `outline-offset: 2px` laissé (pas de jeton, même valeur que `.tabs`).
- Nit · low · second avis · corrigé : `drawOrigin`, `setChecked`, `isChecked` déplacés de `rag-attack.js` vers un module commun `rag-attack-common.js` (les deux autres cartes n'importent plus l'onglet piégé).
- Nit · low · reviewer · reporté : les scénarios de la carte piégée sont un `tablist` sans `tabpanel` relié (`aria-controls`) ; navigation aux flèches et tabstop unique corrects. À traiter si l'audit d'accessibilité le relève.
- Complexité : 0 constat.

Tests : `controle_rapide` propre ; `test_rag_sheets`, `test_rag_attack`, `test_rag_lab_views`, garde-fous (`test_ui_texts`, `test_content_no_dev_notes`, `test_content_language`, `test_i18n`, `test_text_accuracy`), `test_rag_evaluation`, `test_rag_lab_paths` : 721 réussis, 1 sauté. E2E `rag rag_rerank rag_lab rag_lab_attack rag_lab_rights rag_lab_sheets rag_lab_agentic rag_lab_wiki` : 228 vérifications, 0 échec.
