---
title: 'T6 : télécharger le modèle témoin dès l''étape 1'
type: 'feature'
created: '2026-12-30'
status: 'review'
---

## Fait

- `llm.html` : la boîte de l'étape 3 (`witness-*`) est aussi sous « Découper en tokens » (`input-witness-*`).
- `llm.js` : `drawWitness` dessine les deux ; le focus suit « Télécharger » et « Arrêter », puis le bouton de l'étape quand la boîte s'en va.
- Seule la boîte de l'étape 1 est une zone `aria-live` (`#tokenize-status` se tait tant qu'elle est là) ; sa raison se tait pendant le téléchargement, que la ligne `llm-busy` dit déjà.
- `witness_missing_text` et `compare.missing_text` ne renvoient plus à l'étape 3 (fr, en, de).
- Défaut corrigé au passage, nécessaire au critère d'échec : l'erreur du téléchargement était comparée à `witness.download.target`, `null` pendant le téléchargement ; elle ne s'affichait pas.
- E2E : `_lab_witness_download` dans `llm_screen`, avec un téléchargement simulé par `launch_app.py` (aucun réseau).

- Témoin absent et mémoire insuffisante : refus dit aux deux étapes, sans « Télécharger » (décision du 2026-12-30). Même contrôle que pour un témoin présent (640 Mo mesurés pour le fichier déclaré, pas sa taille).

## Reports

Aucun.

## Revue

### Passe 1 (2026-12-30, SHA revu 269b8ca4, CI verte)

CI verte sur 935d63ed ; 269b8ca4 y ajoute la seule fusion de `main` (T7, T10), sans CI propre.

- Important, medium, second avis, corrigé : témoin absent et mémoire insuffisante, « Télécharger » restait proposé (critère 3). `Witness.status` contrôle la mémoire avant l'absence, sans faire partir un autre modèle pour un fichier absent ; le bouton revient au prochain état de la session.
- Important, medium, second avis, corrigé : le faux état de `launch_app.py` court-circuitait ce cas ; il ne change plus que le coût, le vrai contrôle refuse.
- Important, medium, second avis, corrigé : deux zones `aria-live` pour la même situation ; `#tokenize-status` se tait en mode exemple.
- Important, low, second avis, corrigé : `docs/guide.md` ne plaçait le téléchargement qu'à la Sortie.
- Important, low, second avis, corrigé : une ancienne erreur revenait quand le témoin repartait ; à l'inverse, une réponse en retard pouvait effacer une erreur neuve (comparaison par `seq`).
- Nit, low, second avis, corrigé : expression régulière du test sensible à la casse.
- Nit, low, second avis, rejeté : doublures internes de `launch_app.py` ; c'est le lanceur E2E, procédé déjà en place depuis S5, et le vrai chemin est couvert par pytest (`MockTransport`).
- Nit, low, revue, corrigé : trois captures E2E sans rapport retirées de la branche.
- Complexité : 0 constat.
