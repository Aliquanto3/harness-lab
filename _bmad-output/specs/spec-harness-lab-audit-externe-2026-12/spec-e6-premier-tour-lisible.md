---
title: E6 - Premier tour lisible
status: review
lot: E
story: E6
date: 2026-12-20
---

# E6 - Premier tour lisible (H-17)

Story de `stories.yaml` (E6). Fichiers : `app.js` (panneau Contexte LLM, légende de la jauge), `app.css`, `ui.yaml` `main.ctx` et surcouches en/de, `tools/e2e/run_e2e.py`.

## Décisions
- Une quatrième vue « Lecture simple » rejoint « Lecture groupée », « Texte exact » et « Corps JSON », dans le même groupe de boutons à bascule (`aria-pressed`). Elle montre le prompt système, l'historique et vos messages comme texte brut (décodé en mode chat), puis ce que le modèle a produit, comme les autres vues.
- Quand elle s'applique : tant que l'utilisateur n'a choisi aucune vue, au module 1 seulement (scénario actif du module 1), et seulement si le contexte ne contient que prompt système, historique, messages et gabarit. Avec une mémoire globale, un outil ou un extrait, la lecture groupée reste la valeur par défaut (rien d'utile ne serait caché sans le dire). Le premier clic sur une vue est mémorisé par le navigateur et vaut pour tous les modules (comme avant).
- Rien n'est caché : une ligne sous les blocs nomme ce que la vue ne montre pas (sections et « la mise en forme du gabarit ») et un bouton « Voir le texte exact » mène à la vue exacte en un clic.
- « Hors brique » : une ligne écrite visible sous le total de Contexte LLM (toutes vues), qui dit ce que le mot recouvre. L'élément de légende de la jauge porte la même phrase en infobulle (la légende est masquée sous certaines largeurs, la ligne écrite est donc dans Contexte LLM).

## Reports
- Pas de ligne d'explication visible dans la légende de la jauge (place, arbitrage de la barre en cours).

## Revue

### Passe 1 (2026-12-20, SHA revu b871297c, CI absente)
CI de branche absente au SHA revu (branche jamais poussée) ; poussée avec les correctifs, la CI du PR fait foi.
- Important · medium · second avis 1 · corrigé : `assistant_turn` dans `SIMPLE_KINDS` ouvrait la lecture simple sur un tour où le modèle a déjà produit (raisonnement compris), qu'elle ne fait que nommer ; retiré, la lecture groupée reste le défaut dans ce cas.
- Nit · low · second avis 2 · corrigé : le résumé de compaction, dans « Historique », garde son libellé propre (`ctx-simple-label`).
- Nit · low · second avis 3 · corrigé : « Voir le texte exact » remet le focus sur « Texte exact » (clé de focus `ctxmode:exact`) ; contrôle E2E au clavier (`to_be_focused`).
- Nit · low · second avis 4 · corrigé : la ligne « Hors brique » suit la règle de la jauge (`discipline` neutre, comme `discipline_of`). Phrase gardée : « votre message » vaut pour le message courant (l'historique est à `short_memory`), la réponse du modèle dans le tour est bien sans brique.
- Nit · low · second avis 5 · corrigé : `_simple_view_checks` compare au texte décodé en mode chat (`_decoded`).
- Nit · low · second avis 6 · corrigé : ce que la lecture simple ne montre pas est déduit des segments du premier appel (le contrôle attrape désormais « Mémoire globale », oubliée de la liste codée en dur).
- Pre-existing · low · revue · noté : à 1366 × 768, le panneau des briques coupe ses textes lettre à lettre (H-18, lot C).
- Rendu vérifié (captures non commitées) : 1366 × 768 clair et sombre, projection avec Contexte LLM sur scène au module 1, clair et sombre ; bascule à quatre boutons sur deux lignes, ligne « Hors brique » lisible. Les blocs simples sont sous la ligne de flottaison du volet (défilement), contrôlés par E2E.
