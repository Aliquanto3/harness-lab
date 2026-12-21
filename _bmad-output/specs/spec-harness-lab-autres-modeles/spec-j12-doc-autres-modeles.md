# Story J12 : documentation « Autres modèles » (docs/modeles.md)

Section ajoutée à `docs/modeles.md`, gardée par `tests/test_docs_other_models.py`.

## Revue

### Passe 1 (2026-12-21, SHA revu 15329a0e, CI absente : branche non poussée)

- Nit/medium, second avis, corrigé : le budget n'est vérifié avant le changement que si un reranker est déjà chargé (`select_other_model`) ; sinon le refus vient au premier chargement. Le retour automatique n'existe que si un ancien était chargé (`_sync_reranker`, `_rerank_revert`). La doc dit les deux cas.
- Nit/low, second avis, corrigé : sans `[rag.reranker]`, aucun modèle ne remplace un choix périmé, et pas d'avertissement (`resolve_reranker`, `_declared_rerank_offers`). Doc ajustée.
- Nit/low, second avis, corrigé : pour déclarer un modèle trouvé sans écraser l'existant, `[[rag_lab.rerankers]]` ou `[[rag_lab.embeddings]]`, pas les tables uniques `[rag.*]`.
- Nit/low, second avis, corrigé : seuls les .gguf de rôle embedding, reranking ou encodeur sont listés.
- Nit/low, second avis, corrigé : le test compare à un texte entier de `ui.yaml` / `messages.yaml` (plus de `q in s`) ; vérifié en faisant échouer un libellé inventé. Il couvre aussi `[[rag_lab.rerankers]]`. Trois citations entre « » qui n'étaient que des fragments de textes (ligne de renvoi, titre avec compteur, « routeur », « System One ») ont perdu leurs guillemets.
- Nit/low, second avis, corrigé : System One, routeur, contrôle d'ancrage, encodeur, injection de prompt, RAG, fastembed expliqués en quelques mots, alignés sur `content/glossary.yaml`.
- Suite : à rejouer par Anaël, si voulu : un essai réel du retour arrière avec un fichier reranker corrompu (aucun modèle chargé ici).
