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
