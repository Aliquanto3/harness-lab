# Story B1 : Plus de notes internes dans les textes visibles

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (B1), constat K-01.

## Attendu

- Plus de « story n », « AD-n », « CAP-n », « NFR-n », « voir la story suivante », ni de commandes ou chemins d'outils internes dans les textes visibles fr, en, de.
- Test `tests/test_content_no_dev_notes.py` qui les refuse dans `content/` et ses surcouches (valeurs de texte, pas les clés ni les commentaires).
- `messages.yaml` : sections `session`, `tools`, `context` seulement ; `ui.yaml` et `app.js` intouchés (A2, B5).

## Revue

### Passe 1 (2026-12-19, SHA revu 5faa2248, CI absente)

Base : origin/main 2d63eb98, à jour (pas de rebase). Pas de CI de branche (consigne : ne pas pousser) ; tests ciblés locaux.

- Important, high, second avis 1 : `tests/test_rag_attack.py` vérifiait encore « CAP-6 » et « story 13 ». Corrigé : les tests vérifient le fond (« ancrage », « GraphRAG réel »).
- Important, medium, second avis 2 : la retouche du corpus (`projet_talvane.md`, `faq_mots_de_passe.md`, fr/en/de) changeait le classement de `test_rag_erasure`. Corrigé : corpus rendu à l'état d'origin/main, `content/corpus/` exclu du test avec son motif (documents fictifs dont le texte exact règle les classements et les attaques).
- Important, medium, second avis 3 : `scenarios.yaml` (fr, en, de) annonçait que les cas fournis avaient été joués trois fois, alors que la mesure des plafonds n'est pas faite. Corrigé : le texte dit comment se mesure un plafond et que ceux des cas fournis restent à mesurer ; phrase allemande allégée (point 9).
- Important, medium, relecture : `bricks/guardrails.yaml` (fr, en, de) réécrit en « pas encore installé dans cette version », faux : Prompt Guard 2 est livré et s'installe depuis la brique. Corrigé : la ligne décrit Prompt Guard 2 (facultatif, jeton Hugging Face, licence Llama 4 Community).
- Nit, low, second avis 4 : « quand elles seront livrées » sans antécédent dans `rag_erasure.yaml` (fr, en, de). Corrigé : « quand les architectures correspondantes seront livrées ».
- Nit, low, second avis 5 : chemins `content/…` dans des messages. Rejeté : ce sont des fichiers de contenu que le formateur doit corriger (message « corrigez le fichier »), pas des outils internes ; le motif donnerait des dizaines de faux positifs, dont `ui.yaml`, hors périmètre. Exception documentée dans le test.
- Nit, low, second avis 6 : le test ne lisait que .yaml et .md. Corrigé : .json (instantanés MCP) et .txt (fichiers de démo) ajoutés, sans constat.
- Nit, low, second avis 7 : motif `stor(y|ies)` large pour un futur texte anglais. Rejeté : aucun usage légitime aujourd'hui ; documenté dans le test (ajouter une exception, ne pas desserrer le motif).
- Nit, low, second avis 8 : `index_absent` ne cite plus le script de reconstruction. Accepté : le bouton « Construire l'index » suffit à l'apprenant.
- Complexité : 0 constat (pas de structure qui grossit à l'exécution).

E2E à lancer (textes touchés) : `s_rag_lab_attack`, `s_rag_lab_sheets`, `s_rag_lab_evaluate`, `s_rag_lab_no_index`, `s_agent_case`.
