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
- À 390 px, la barre du bas débordait déjà (page large de 650 px en français) : 52 px de plus avec un modèle distant (702 px), 4 px avec un local. C'est le prix de « Réseau » en toutes lettres ; « ▾ » y reste entier, le nom cède.

## Vérifications

- E2E, 0 échec : `diagnostic linked_view h5 ui_language barre_du_bas` (236 vérifications), puis `diagnostic model_switch model_search model_menu local_server model_catalog cache_module` (236). Les échecs du 2026-12-31 (« Test réussi » absent, « Envoyer » désactivé) ne se reproduisent pas sur le même code, poste moins chargé.

## Revue

### Passe 1 (2026-12-31, SHA revu c7323c64, CI verte)

Barre mesurée dans Edge, page servie par l'application : 30 largeurs de 768 à 1920 px, fr, en et de, normal et projection, volet lié ou non, au repos et pendant un tour, « Dépense » affichée, modèle distant et modèle servi localement, nom court et nom de 46 caractères. Même mesure sur les fichiers de `main` à 9 largeurs de 390 à 1920 px (fr, de).

| Constat | Étiquette | Gravité | Source | Suite |
|---|---|---|---|---|
| À 768 px (rien à 800 px), volet lié et modèle distant : « Réinitialiser » sortait de la barre et la page défilait de 18 à 22 px, ce que `main` ne fait pas | Important | medium | mesure (point 2 du second avis, hors de la plage citée) | corrigé : minimum de 150 px, de 768 à 839 px, volet lié et modèle distant seulement ; `linked_view` le vérifie à 768 et 800 px |
| Débordement de 1280 à 1480 px, volet lié | Important | medium | second avis, 2 | rejeté : aucun débordement, chevauchement ni puce coupée de 840 à 1920 px dans aucun cas |
| Seuil de 390 px relevé de 48 à 140 px | Nit | low | second avis, 1 | le seuil suit la fusion des deux contrôles (32 + 4 + 40 px sur `main`, 128 px maintenant). Il couvrait un élargissement réel de 52 px, que la fiche disait nul : fiche corrigée. Nom exclu à raison, il cède sous 768 px |
| `button.title` absent pendant un tour | Nit | low | second avis, 3 | rejeté : D1 retire l'infobulle d'une commande bloquée ; celle du libellé reste |
| Focus rendu au filtre quand la liste redevient non vide | Nit | low | second avis, 4 | rejeté : seulement si le focus est sur « Gérer les modèles », où le menu vide l'avait mis ; vérifié par `model_menu` |
| `docs/installation.md` citait « Ajouter d'autres modèles… » | Nit | low | second avis, 5 | corrigé |
| Minimum de 228 px de 840 à 999 px | Nit | low | second avis, 6 | rejeté : il est plus grand que celui du modèle distant (200 px), et la barre tient |
| Test de chaîne dans `test_model_menu_ui.py` | Nit | low | second avis, 7 | rejeté : le comportement est vérifié par `model_menu`, `model_catalog` et `local_server` |
| EXPERIENCE.md et DESIGN.md décrivaient encore l'indicateur et le menu à trois actions | Nit | low | revue | corrigé |
| Sous 840 px, le « % » de la jauge est coupé | Pre-existing | low | mesure | identique sur `main` |

Complexité : 0 constat.

Proposé pour REVIEW.md : « Barre du bas : mesurer aussi 768 px avec un volet lié et un modèle distant, et comparer à `main` avant de relever un seuil E2E. »
