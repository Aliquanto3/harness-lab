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

**Fait** : C1 (PR 394) et C2 (PR 395), fusionnées le 2026-12-31.

## C4. Pas de défilement pendant un tour (accord d'Anaël à donner)

Pendant qu'une réponse se génère, les boutons grisés de la barre du bas ajoutent chacun leur mention (« Disponible hors d'un tour. ») ; la dernière sort de l'écran et la page défile : 145 px à 1280, 71 à 1440, 18 à 1920 en français, davantage en allemand et en projection. C2 l'a réglé de 840 à 999 px seulement, car la barre ne devait pas changer à partir de 1280 px.

- **Given** un tour en cours, de 840 à 1920 px, en trois langues, mode normal et projection, **Then** la page ne défile pas en largeur et « Réinitialiser » reste entier.
- **Given** un bouton grisé, **Then** sa raison reste donnée au lecteur d'écran et visible au moins une fois à l'écran.
- **Given** aucun tour en cours, **Then** la barre ne change pas.
- **Given** une fenêtre de moins de 1200 px, **Then** le bouton « Affichage », réduit à son symbole, garde son nom au survol, en trois langues.

Tests : E2E `raisons_grisees`, `h5`, `linked_view`, `barre_du_bas`, `ui_language`, `clavier_lecteur`.

**C4, `status: review`** : au-dessus de la barre, la raison de « Changer de modèle… » est la seule dessinée ; celles du scénario et de « Réinitialiser » sont masquées à l'œil, à toutes les largeurs, et restent lues (`aria-describedby`).

En projection, de 1881 à 2280 px, les chiffres de la jauge passent sous sa barre, comme en dessous de 1880 px, sans réduire les textes de la barre. À 1920 px au repos, ils passent de 51 px à 309 en français, de 81 à 273 en anglais, de 0 à 323 en allemand ; « % » et « (60 %) » se lisent, avec ou sans volet lié. En échange, la légende de la jauge, exigée par T12 à 1920 px en projection, n'y est plus affichée (au survol de chaque segment) et revient au-delà de 2280 px ; « Réinitialiser » reste en toutes lettres à 1920 px sans volet lié. Le mode normal au repos ne change pas (positions identiques de 1280 à 2560 px).

## C3. Retours de la recette du lot T

À remplir par Anaël après la recette (23 cas, plus la barre du bas avec un volet lié et au vidéoprojecteur).

## Hors de ce lot

Les autres défauts connus sont dans `deferred-work.md` (entrées du 2026-12-31) : téléphone à 390 px, cause brute du fournisseur, deux onglets, horloge du futur déploiement cloud, aléas des E2E, GIF et vidéo du README.

## Revue

### Passe 1 (2026-12-31, C4, SHA revu a3579119, CI en cours, aucun échec connu)

- **Important** (medium, orchestrateur, défaut antérieur ajouté à la story) : en projection de 1881 à 2280 px, chiffres de la jauge coupés (0 à 81 px à 1920 px au repos). Corrigé : chiffres sous la barre jusqu'à 2280 px. Contrôle ajouté à `raisons_grisees` ; il échoue dans les trois langues sans le correctif.
- **Important** (medium, second avis) : rien ne vérifiait que les raisons du scénario et de « Réinitialiser » ne sont pas dessinées. Corrigé : boîte de 1 px au plus, exigée à chaque largeur.
- **Important** (medium, second avis) : ni volet lié ni « Dépense » pendant un tour. Corrigé : les deux ensemble à 1280 et 1920 px, trois langues, normal et projection.
- **Nit** (low, second avis) : bordure de 2 px du scénario et du bouton du modèle. Rejeté : leur largeur mesurée ne change pas entre repos et tour ; seul « Réinitialiser » grandit de 2 px, compensés par la marge, qui disparaît au repos.
- Vérifié sans défaut : le scénario et « Réinitialiser » ne se grisent que hors de l'état `idle`, où le bouton du modèle l'est toujours (chargement compris) ; une connexion perdue ne change pas cet état.
- **Pre-existing** (low) : en mode normal, chiffres coupés par endroits de 1600 à 1980 px. Reporté dans `deferred-work.md`.
