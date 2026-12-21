---
title: K7 - Carte du harnais qui se dévoile
status: review
lot: K
story: K7
date: 2026-12-21
---

# K7 - Carte du harnais qui se dévoile

Story : entrée `K7` de `stories.yaml`. La carte nomme une brique quand le premier module du parcours affiché qui l'allume est fait (ou quand elle est allumée) ; sinon, place vide « À découvrir · module n ». Une brique qu'aucun module du parcours n'allume est nommée et dite « Hors de ce parcours ». Les briques du cœur restent nommées ; « Tout afficher » rend toute la carte.

## Revue

### Passe 1 (2026-12-21, SHA revu 3196dfb3, CI absente)
- Important · medium · revue · corrigé : sur un parcours court (Éclair, Découverte), `first_module` se calculait sur tout le programme : des briques qu'aucun module du parcours n'allume restaient « à découvrir » pour toujours. Il se calcule désormais sur le parcours affiché, `set_journey` et `restore_progress` réémettent les briques, et une telle brique est nommée avec « Hors de ce parcours » (fr, en, de).
- Nit · low · revue · corrigé : le test par sous-chaînes de `app.js` remplacé par des tests sur la charge utile (`bricks_changed`) : Éclair, Découverte, retour au programme complet, parcours repris.
- Nit · low · revue · corrigé : cas du module 2 fait testé (briques des modules 1 et 2 seulement révélées).
- Nit · low · revue · corrigé : « Tout afficher » à libellé fixe, l'état porté par `aria-pressed`.
- Nit · low · revue · corrigé : les briques des sous-systèmes du cœur (reasoning, subagent) restent toujours nommées.
- Nit · low · revue · corrigé : l'E2E `harness_map` ne dépend plus de l'état de la séance.

### Passe 2 (2026-12-21, SHA revu ac9931c9, CI absente)
- Vérifiés, rien à corriger : `first_module` calculé sur le parcours affiché (`_path_modules`) ; `set_journey` réémet les briques ; `restore_progress` les réémet quand le parcours change (les modules faits passent par `scenario_changed`) ; brique hors parcours : `first_module=None`, nommée, texte « Hors de ce parcours » / « Not part of this journey » / « Nicht Teil dieses Pfads » ; cœur (`HARNESS_CORE`) toujours nommé ; bascule à libellé fixe avec `aria-pressed` ; E2E : départ fixé (`full`, rien de fait, deux briques éteintes) et progression remise à `full`/vide à la fin ; tests de payload : ensembles exacts (`None` sur Éclair et Découverte, révélées du module 2).
- Nit · low · revue · reporté : l'E2E ne remet la progression à zéro qu'en fin de scénario réussi (un échec en cours laisse l'état) ; chaque scénario suivant fixe son propre départ via `r.launch`, sans effet constaté.
- Tests : 370 passés (harness_map, journeys, bricks, program, i18n, ui_texts, docs_links). E2E navigateur non rejoué (service réel).
