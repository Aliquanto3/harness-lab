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
