---
title: U10 - Atelier LLM, Chargement, Lecture, Raisonnement
status: review
lot: U
story: U10
date: 2026-12-31
---

# U10 - Atelier LLM, Chargement, Lecture, Raisonnement

Story : section U10 de `SPEC.md`.

## Choix

- Chargement : les quatre étapes passent de la ligne à la colonne (titre à gauche, durée à droite), flèches comprises. L'accolade est un crochet dessiné et sa phrase (« Mesurées ensemble : {durée} »), placée avant la liste des trois étapes dans le document : lue une fois, avant elles. La note qui dit pourquoi (un seul appel du moteur) vient après les quatre blocs, à l'écran comme au lecteur d'écran. Le détail mesuré (étapes d'un serveur ou d'un modèle cloud) suit la même mise en ligne.
- Lecture : un tableau d'une colonne (débit de lecture, débit de sortie, puis les cinq lignes de `footprintRows`). Une réponse arrêtée ou en erreur garde ses chiffres connus (coût d'un appel cloud surtout), sous le titre « Réponse interrompue » ou « Réponse en erreur » ; le reste est « non mesuré ». Pas de tableau pour un appel refusé avant toute réponse : rien n'en est connu. La phrase « non communiqué par ce moteur » devient « non mesuré ».
- Raisonnement : un tableau sous les colonnes, affiché quand les deux générations ont pris fin, quel que soit leur état, retiré dès qu'on relance (il revient avec les textes si la demande est refusée). Une colonne « (interrompue) », « (en erreur) » ou « (n'a pas eu lieu) » le dit dans son titre et garde ses chiffres connus. Les lignes de tokens et d'empreinte sous chaque colonne disparaissent.
- `footprint-table.js` inchangé ; `footprintBlock` (`llm.js`) reçoit les lignes propres à l'écran.

## Reports

- Le cahier de recette du lot S (L-9) cite encore « durée commune » : document daté, non repris.

## Vérification

- E2E `llm_screen` (U10 : accolade, tableaux de lecture et de raisonnement, en, de, deux thèmes, projection, 390 px, 1366 × 768), `llm_live`, `llm_loop`, `llm_structured`.

## Revue

### Passe 1 (2026-12-31, SHA revu 6a95184d, CI verte)

Décision de l'orchestrateur : aucune mesure connue ne disparaît par rapport à avant.

- Important, medium, second avis 1 : Lecture, un appel arrêté ou en erreur n'affichait plus son coût. Corrigé : tableau gardé, titre « Réponse interrompue » ou « Réponse en erreur ».
- Important, medium, second avis 2 : les débits partaient avec le tableau. Corrigé par le même changement ; `footprintBlock` ne change pas, donc Sortie, Génération et « Imposer le format » non plus.
- Important, medium, second avis 3 : Raisonnement, une réponse en erreur ou arrêtée faisait disparaître les chiffres de l'autre. Corrigé : le tableau attend les deux fins, quel que soit leur état ; une réponse qui n'a pas eu lieu est « non mesuré » partout, jamais « 0 s ».
- Rejeté, low, second avis 4 : « non mesuré » à la place de « non communiqué par ce moteur ». C'est la règle de U5 et la décision ci-dessus.
- Nit, low, second avis 5 : le test recopiait `MEASURED_STATUSES` et remplaçait `iconEl`. Corrigé : vrai module, constante retirée ; coût d'un appel cloud arrêté et coupé testé sur les vrais événements de la session.
- Nit, low, second avis 6 : seule la phrase de l'accolade est avant la liste ; la note du moteur est après, dans le même ordre à l'écran et au lecteur d'écran. Fiche précisée.
- Nit, low, second avis 7 : mots coupés en allemand, 390 px, projection. Corrigé pour les tableaux de Lecture, Raisonnement, Génération et « Imposer le format » : sous 600 px, le nom de la ligne passe au-dessus des valeurs comparées.
- Nit, low, reste de U8 : 6e nombre du tableau du vecteur coupé en projection. Corrigé : le nom de la ligne passe à la ligne, les nombres restent entiers.
- Nit, low, relecteur : au Raisonnement, une demande refusée retirait le tableau des réponses encore affichées. Corrigé : il revient.
- Nit, low, relecteur : le guide disait les blocs côte à côte sur un écran large. Corrigé.
- Pre-existing, low, relecteur : si le moteur lève une exception inattendue pendant l'appel (hors refus du fournisseur ou du serveur), `llm_generation_ended` ne reprend ni coût ni empreinte (`_run_lab`), alors que « Dépense » les compte. Déduit du code, non corrigé.
- Vérifiés sans défaut : accolade sur les trois étapes d'un même appel seulement, absente sans mesure du moteur ; durée dite une fois dans les blocs ; total de « Prêt » égal à la durée du chargement ; tableau d'un ancien essai retiré au clic ; mêmes clés en fr, en et de.
- Complexité : 0 constat.
- Non vérifié : empreinte mesurée par le vrai CodeCarbon et coût d'un vrai fournisseur arrêté en route.
