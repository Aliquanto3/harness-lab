---
title: S31 - RAG, Référence, grille et fiche superposée
status: review
lot: S
story: S31
date: 2026-12-29
---

# S31 - RAG, Référence : grille et fiche superposée

Story : entrée `S31` de `stories.yaml`.

## Fait

- `rag/sheets.py` : sept familles (`FAMILIES`), celle d'un composant déduite de son étape (`FAMILY_OF_KIND`) ; `families` et `family` dans la liste servie.
- `rag-sheets.js` : grille, filtre (compte en `role="status"`), `dialog` hors des panneaux, adresse `#sheets/<type>/<id>` : le chemin de tout lien venu d'un autre onglet (aucun n'en a aujourd'hui).
- `rag.js` : l'ancre `#sheets/…` ouvre Référence et reste dans l'adresse.
- « À lire en premier » : mention sur les trois boutons, avec la raison en tête de leur fiche.

## Écarts à la maquette

- L'étape est écrite sous les seuls composants de même nom (classifieur local, API de décision) ; les noms sont ceux du contenu, non ceux, raccourcis, de la maquette.
- L'ancien titre « État de l'art » et son chapeau sont repris en tête des sept fiches concernées.

## Acceptation

| Critère | Vérification |
|---|---|
| Toutes les fiches, chacune une fois, chacune avec sa famille | `tests/test_rag_sheets.py`, E2E `rag_lab_sheets` |
| Échap, clic hors de la fiche, Fermer : focus et défilement rendus | E2E `rag_lab_sheets` |
| « memoire » trouve la fiche accentuée ; sans résultat, c'est dit | E2E `rag_lab_sheets` |

## Reports

- Le lien « démonstration » des fiches et les numéros d'onglets : S28.

## Revue

### Passe 1 (2026-12-29, SHA revu 5a9879fe, CI rouge sur 0d811452, échec corrigé dans la passe)

Seul le commit S31 (02490ef7) est relu ; S26 (PR 344) n'est pas encore sur `main`, la PR contient donc toujours ses commits. La CI du correctif n'a pas été attendue (consigne du run).

- **Important**, high, second avis 1 : `test_g4_state_of_art.py` cherchait `entry("art"`, trois échecs (fr, en, de). Corrigé : le test exige que chaque fiche servie devienne une entrée de type `art` et que ce type ait son dessin.
- **Pre-existing** (S26), high, CI : `test_docs_other_models.py` refusait « 1 Construire » dans `modeles.md`. Déjà corrigé sur la branche S26 (d2dac54b), repris ici par fusion.
- **Important**, medium, revue : en thème sombre, le voile était mêlé d'encre claire et éclaircissait la page. Corrigé pour cette seule fenêtre (`light-dark`, sombre dans les deux thèmes), vérifié à l'écran.
- **Pre-existing**, low : même voile sur `.shortcuts-dialog` (`pages.css`). Non touché.
- **Nit**, low, second avis 2 : retour arrière de `#sheets/<type>/<id>` à `#sheets`, fiche restée ouverte. Corrigé : elle se ferme et rend le focus à son bouton ; contrôle ajouté à `rag_lab_sheets`.
- **Nit**, low, second avis 3 : confirmé, aucun autre onglet n'ouvre ni ne cite une fiche de Référence (Construire et Évaluer ont leurs propres textes ; dans Attaquer, le lien va de la fiche vers l'attaque). Export et paramètre `opener` retirés : boutons et adresses passent par la même fonction. L'E2E ouvre par l'adresse, plus par un import du module.
- **Nit**, low, second avis 4 : rejeté. La story demande qu'une fiche sans famille fasse échouer un test ; `test_every_sheet_is_filed_once_in_a_family` lit le vrai contenu dans les trois langues et nomme la fiche.
- **Nit**, low, revue : textes. En allemand, « Blätter » et « Steckbriefe » se côtoyaient sur le même écran : « Steckbriefe » partout. En anglais, « Read these first » était posé sur chaque fiche : « Read first ».
- **Pre-existing**, low : en allemand, « Was die Bank gemessen hat » (le banc de mesure) se lit comme la banque.
- **Pre-existing**, medium, E2E `rag`, J6 : non lié à S31, qui ne touche ni `/diagnostic`, ni l'embedding, ni l'index. Course dans le scénario : pendant la construction, `other-models.js` remplace le bouton par la progression ; l'attente « plus de bouton » finit donc avant l'écriture de l'index (`.sqlite.tmp` encore là à l'échec). À corriger hors story : attendre aussi `own.is_file()`.
- Anglais et allemand regardés à l'écran à 1600 px (grille et fiche) : traduits, rien ne déborde.
- E2E `rag_lab_sheets`, `rag_lab`, `rag_lab_discover`, `rag_rerank` : réussis ; `rag` : le seul échec est J6. « Read first » est postérieur à ce passage.
- Complexité : 0 constat (58 fiches, filtre linéaire à chaque saisie).
