# Corrections après la 2.10.0

Fiche du 2026-12-31. Petit lot à faire avant la reprise des lots J à Q. Mesures : Edge, application de test, version 2.10.0.

## Décision d'Anaël

**D1. Barre du bas étroite** : variante A (mieux répartir la place, recommandée), B (menu « Plus ») ou C (deux lignes). Captures : [barre-etroite.html](barre-etroite.html). **Choix : A (Anaël, 2026-12-31).**

## Vérifié, rien à corriger

Le récapitulatif du lot T disait qu'un prompt système enregistré pendant « Évaluer l'agent » était écrasé. C'est faux : pendant une évaluation, toute modification est refusée (409, `_agent_eval_guard` dans `agent_eval_api.py`), le tiroir affiche « Évaluation de l'agent en cours : attendez sa fin ou arrêtez-la. » et garde le texte tapé. La mémoire globale, les briques et les outils sont protégés de même.

## C1. Dire que le texte par défaut est remis (retouche)

`savePrompt` (`brick-editors.js`) ne reconnaît que `text === null` ; un texte vide ou fait d'espaces suit le même chemin côté serveur, mais la page annonce un enregistrement.

- **Given** un prompt personnalisé, **When** on vide le champ et qu'on enregistre, **Then** le champ montre le texte par défaut, le message est celui de « Rétablir le texte par défaut » (`main.drawer.default_restored`) et « Annuler » rend le texte personnalisé.
- **Given** un texte fait seulement d'espaces, **When** on enregistre, **Then** même résultat.
- **Given** un texte non vide, **When** on enregistre, **Then** le message reste « Prompt système enregistré. »

Contraintes : se fier à la réponse du serveur (`is_default`) ou au texte vide, pas à une comparaison de textes ; aucun changement de l'API ; aucun nouveau texte. « Annuler » remet aujourd'hui le brouillon remplacé : après un champ vidé, il ne doit pas rendre un brouillon vide.
Tests : E2E du tiroir du prompt système.

## C2. Barre du bas lisible de 840 à 911 px (variante A)

Aujourd'hui, à 840 px : scénario 48 px (32 en projection), modèle 32 px (24 en projection), jauge 239 px (305 en projection).

- **Given** une fenêtre de 840, 853 ou 911 px, en français, anglais et allemand, mode normal et projection, **When** un scénario et un modèle sont actifs, **Then** le scénario et l'indicateur du modèle ont chacun au moins 120 px, et les chiffres de la jauge se lisent jusqu'au « % ».
- **Given** les mêmes largeurs, avec un volet masqué puis lié, **Then** « Réinitialiser » (mot ou symbole) reste entier dans la fenêtre et le panneau « Fenêtre » s'ouvre entier.
- **Given** l'allemand à 840 et 853 px, **Then** la page ne défile plus en largeur. Cause distincte : le menu d'affichage (`display-menu`) de la barre du haut dépasse de 18 et 5 px.
- **Given** une fenêtre de 1280 px ou plus, **Then** la barre ne change pas.

Contraintes : barre sur une ligne ; tout nom coupé ou réduit à un symbole reste donné en entier au survol et au lecteur d'écran ; « hors du poste » jamais signalé par la seule couleur.
À vérifier au passage : projection en allemand à 1440 px (27 px de défilement relevés au lot T, non remesurés).
Réglages de l'essai, à reprendre comme point de départ : jauge 118 px, chiffres dessous sans le mot « tokens », jauge du cache et légende masquées, « Changer… » à 104 px. Résultat : scénario 143 à 154 px, modèle 141 à 154 px, avec tous les volets affichés. Volet masqué : 132 à 150 px, mesurés avec une jauge de 108 px.
Tests : E2E `h5`, `linked_view`, `barre_du_bas`, `ui_language` ; ajouter la largeur minimale du scénario et du modèle.

## C3. Retours de la recette du lot T

À remplir par Anaël après la recette (23 cas, plus la barre du bas avec un volet lié et au vidéoprojecteur).

## Hors de ce lot

Les autres défauts connus sont dans `deferred-work.md` (entrées du 2026-12-31) : téléphone à 390 px, cause brute du fournisseur, deux onglets, horloge du futur déploiement cloud, aléas des E2E, GIF et vidéo du README.
