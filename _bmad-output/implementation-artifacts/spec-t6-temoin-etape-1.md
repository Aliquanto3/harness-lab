---
title: 'T6 : télécharger le modèle témoin dès l''étape 1'
type: 'feature'
created: '2026-12-30'
status: 'review'
---

## Fait

- `llm.html` : la boîte de l'étape 3 (`witness-*`) est aussi sous « Découper en tokens » (`input-witness-*`).
- `llm.js` : `drawWitness` dessine les deux ; le focus suit « Télécharger » et « Arrêter », puis le bouton de l'étape quand la boîte s'en va.
- Seule la boîte de l'étape 1 est une zone `aria-live` ; sa raison se tait pendant le téléchargement, que la ligne `llm-busy` dit déjà.
- `witness_missing_text` et `compare.missing_text` ne renvoient plus à l'étape 3 (fr, en, de).
- Défaut corrigé au passage, nécessaire au critère d'échec : l'erreur du téléchargement était comparée à `witness.download.target`, `null` pendant le téléchargement ; elle ne s'affichait pas.
- E2E : `_lab_witness_download` dans `llm_screen`, avec un téléchargement simulé par `launch_app.py` (aucun réseau).

## Reports

- Témoin absent et mémoire insuffisante à la fois : la session dit d'abord `absent` et propose le téléchargement, comme avant (le refus mémoire n'est dit que fichier présent).
