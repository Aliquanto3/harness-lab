---
title: 'U4 : un seul bouton pour le modèle, menu sans incompatibles, recherche sur la page Modèles'
type: 'feature'
created: '2026-12-31'
status: 'review'
---

## Ce qui change

| Point | Choix |
|---|---|
| Bouton | `#model-picker` remplace `#model-indicator` : écran (local) ou globe et « Réseau » (distant), nom, « ▾ ». Seul le nom s'abrège, après une dizaine de caractères ; « Réseau » reste en toutes lettres à toutes les largeurs |
| Survol, lecteur d'écran | infobulle : nom entier, puis hébergement (avertissement cloud, ou serveur local), puis l'effet du clic ; elle reste pendant un tour. Nom accessible : « Changer de modèle. Modèle actif, Réseau : X (fournisseur) » |
| Fournisseur | il n'est plus écrit dans la barre (il l'était au-delà de 1700 px) : infobulle et nom accessible |
| Sans modèle actif | « Choisir un modèle » |
| Menu | les modèles locaux inutilisables n'y sont plus. Restent : un modèle cloud sans clé (« Ajouter la clé ») ou indisponible, avec sa raison. Une ligne qui le devient sous le pointeur reste jusqu'à ce que le pointeur sorte (T5) |
| Actif devenu incompatible | absent du menu, toujours nommé dans la barre : son nom vient de la session, pas de la liste |
| Menu vide | une phrase et « Gérer les modèles », qui prend le focus ; ni filtre ni liste |
| `search_more` | page Modèles, onglet LLM, à côté du titre des modèles locaux (les cartes ne descendent pas) : en cours, trouvé, rien trouvé, refus, liste illisible. Route inchangée, un seul appelant |
| CSS | les minimums successifs de l'indicateur et du bouton (stories 11 à T12) sont retirés pour un seul jeu de règles |

## Reports

- `search_more` qui échoue côté serveur (exception inattendue) répond 200 avec une liste vide : la page dit « Aucun autre modèle trouvé. » et l'erreur s'affiche dans ses contrôles. Comportement antérieur, dans la session.
- À 390 px, la barre du bas débordait déjà : inchangé. « Réseau » et « ▾ » y restent entiers, le nom cède.

## Vérifications

- E2E, 0 échec : `diagnostic linked_view h5 ui_language barre_du_bas` (236 vérifications), puis `diagnostic model_switch model_search model_menu local_server model_catalog cache_module` (236). Les échecs du 2026-12-31 (« Test réussi » absent, « Envoyer » désactivé) ne se reproduisent pas sur le même code, poste moins chargé.
