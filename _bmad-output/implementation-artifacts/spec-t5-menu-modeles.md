---
title: 'T5 : menu des modèles avec logos, chargement au clic'
type: 'feature'
created: '2026-12-30'
status: 'review'
---

## Ce qui change

| Point | Choix |
|---|---|
| Composant | `static/model-menu.js` : un bouton et un panneau (`popover="manual"`, couche supérieure), hors de la barre du bas pour ne pas hériter de ses tailles réduites en projection |
| Clavier | le focus reste dans le filtre (`combobox`), `aria-activedescendant` désigne la ligne ; seuls Entrée et un clic choisissent |
| Groupes | « À configurer » = modèle cloud avec `key_set` faux ; les autres modèles inutilisables restent dans leur groupe, grisés, raison écrite |
| Clé manquante | `/diagnostic#cle=<carte>` ouvre la carte du fournisseur, focus sur le champ de la clé |
| Liste ouverte | sous le pointeur, seul l'état des lignes suit ; la liste est redessinée 300 ms après la sortie du pointeur ; un choix est toujours relu dans la dernière liste reçue |
| Blocage | la raison s'écrit au-dessus de la barre : à côté du bouton, elle sortait de la fenêtre et était illisible |
| Entrée sans ligne désignée | rien ne se charge, et le menu dit de choisir avec les flèches |

## Reports

- `legend_text` de `content/models/publishers.yaml` est toujours servi par `/api/diagnostic`, mais plus aucune page ne l'affiche (T10 modifie les modèles en parallèle : non retiré ici).
- Barre du bas à 390 px : elle débordait déjà ; le bouton du menu y est coupé, le menu ouvert est entier.
- Les raisons de « Scénario » et de « Réinitialiser » restent peu lisibles, ou coupées, dans la barre pendant un tour (défaut antérieur).

## Revue

### Passe 1 (2026-12-30, SHA revu 4bd570cc660b6442e2e1b6c1200379aedcd41a33, CI verte)

CI verte sur 76ff4532 ; 4bd570cc y ajoute seulement la fusion locale de `main` (T7), sans conflit, et n'a pas eu de run.

| Étiquette | Sévérité | Source | Constat | Suite |
|---|---|---|---|---|
| Important | medium | revue, navigateur | Un clic sur le message ou une marge du menu faisait tomber le focus sur la page ; Échap ne fermait alors plus rien, ni quand le focus était revenu sur le bouton | corrigé, E2E `model_menu` |
| Important | low | revue, navigateur | « Ajouter d'autres modèles… » disait « Aucun autre modèle trouvé. » quand la liste n'avait pas pu être relue | corrigé, E2E `model_menu` |
| Nit | low | second avis | `choose()` ne relisait pas `blocked` (le serveur refuse déjà hors `idle`, et le menu se ferme au rendu) | corrigé, sans test : fenêtre entre deux rendus |
| Nit | low | revue, navigateur | La liste défilante était un arrêt de Tab où Entrée ne fait rien | corrigé, E2E |
| Nit | low | second avis | L'ordre par éditeur n'était plus vérifié en E2E | corrigé : ordre comparé à celui de la session |
| Nit | low | revue | « Revenez au modèle local depuis le sélecteur de modèle » (fr, en, de) | corrigé : « menu des modèles » |
| Nit | low | second avis | `#cle=` porte aussi un id de modèle | rejeté : la page cherche l'id parmi ses cartes, un id inconnu n'ouvre rien |
| Nit | low | second avis | `aria-selected` sur le modèle actif | rejeté : c'est la valeur choisie de la liste, la ligne désignée est dite par `aria-activedescendant` |
| Nit | low | second avis | Tests de chaînes dans `test_model_menu_ui.py` | rejeté : le comportement est joué par l'E2E |
| Pre-existing | low | revue | À 390 px, l'atelier et sa barre débordent de la page | noté |

« Arrêter » : modèle précédent cloud, rétabli (E2E) ; sans modèle précédent, aucun modèle actif et la raison (`test_stop_without_a_previous_model_leaves_none_with_the_reason`), et le menu s'ouvre sans ligne désignée (essai avec un état simulé). Complexité : 0 constat.
