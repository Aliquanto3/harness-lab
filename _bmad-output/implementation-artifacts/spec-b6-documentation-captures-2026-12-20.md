---
title: 'B6 : documentation à jour (partie texte)'
type: 'chore'
created: '2026-12-20'
status: 'review'
---

# B6 : documentation à jour (D-01, K-15)

## Périmètre
Partie documentation seulement. Les captures de `tools/e2e/screenshots/` sont régénérées par l'orchestrateur après la dernière story du lot B.

## Corrections
- `docs/guide.md` : onglets de l'Atelier RAG (Construire, Comparer les exécutions, Attaquer, Évaluer, Référence, fiches livrées) ; « Atelier recherche documentaire » → « Atelier RAG » ; « Comparer » nu → « Comparer les réglages » (Atelier LLM) et « Comparer deux tours » (Harnais).
- `docs/modeles.md` : cache d'Anthropic réglable (désactivé par défaut, 5 minutes, 1 heure) ; « Comparer deux tours ».
- `docs/guide-testeur.md` : page « Modèles » au lieu de « Diagnostic ».
- `README.md` : « Atelier RAG » et noms d'onglets.

## Faits vérifiés
- `harness-lab.toml` `[cloud] claude_cache` : off, 5m, 1h ; `config.py` `claude_cache` ; libellés `content/ui.yaml` (« Cache de prompt de Claude »).
- Onglets : `content/rag_lab.yaml` `tabs` (l'onglet des fiches s'appelle « Référence »).

## Reports
Captures d'écran (orchestrateur). `docs/audit-externe/prompt-audit.md` laissé tel quel (entrée historique de l'audit).

## Revue

### Passe 1 (2026-12-20, SHA revu cd241829, CI absente : branche non poussée)
- Important, medium, second avis : docs/guide.md, bouton « Journal » alors que l'interface affiche « Activité » (ui.yaml:158) ; corrigé.
- Important, medium, second avis : docs/installation.md, page Modèles appelée « diagnostic » (6 occurrences) ; corrigé, l'URL `/diagnostic` reste citée comme adresse.
- Nit, low, second avis : docs/modeles.md, « case » au lieu d'un groupe de trois boutons, panneau « Fenêtre de contexte » ; corrigé, ainsi que le même libellé de panneau dans guide.md et cache-de-prompt.md.
- Nit, low, second avis : ligne trop longue de docs/modeles.md ; recoupée.
- Grep des noms bannis du lexique dans docs/ et README.md (hors audit-externe) : aucun résultat.

### Passe 2 (2026-12-20, SHA revu 128e3ea2, CI absente)
- Aucun constat. Libellés « Activité », « Fenêtre de contexte », « Cache de prompt de Claude » (trois choix : Désactivé, 5 minutes, 1 heure), « Modèles » vérifiés contre content/ui.yaml et window-picker.js ; liens et ancres valides (tests_docs_links, test_recette_docs : 15 passés).
