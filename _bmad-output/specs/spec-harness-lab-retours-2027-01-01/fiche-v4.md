# Fiche V4 : barre du haut et menu « Affichage »

Complète la section V4 de `SPEC.md`, l'audit « Barre du haut » et la partie 2 de la maquette (validée par Anaël). Part de V3.

## But
Anaël (R04 à R08) : le texte de « Affichage » sort de sa boîte ; l'icône de « Modèles » est-elle la bonne ; faut-il de la couleur ; les montants de « Dépense » ont la même allure que le titre du bloc.

## Ce qui existe
- HTML statique de `.site-nav` copié dans sept pages (un test compare), `pages.css`, `bar.js` (`renderSpend`, `#bar-spend-amount`, `#bar-spend-carbon`, `#bar-spend-saved`, `#bar-spend-partial`, `writeLogCount`), `site-nav.js`, `theme.js` (`data-theme-symbol`), `glossary.js`, `icons.js` / `icons.svg`.
- Défaut de « Affichage » : `.display-menu-panel { white-space: nowrap }` hérité par `.d1-reason`.
- Le lot U a déjà cassé cette barre deux fois (U5 avec U7, puis « 2 Ablehnungen ») : lire les règles « Barre du haut » de `REVIEW.md`.

## Écran
- Onglets : Harnais, LLM, RAG, MCP | Sécurité, Évaluation | Modèles. Deux filets décoratifs (`aria-hidden`), sans pictogramme sur « Modèles ». Repli mobile inchangé, filets masqués.
- « Dépense » : mot en texte doux ; montant et carbone en encre foncée, police de texte, icônes `measureIcon("cost")` et `measureIcon("carbon")`. Tout reste dans le bouton, qui ouvre le bilan. « * », prix inconnu, partiel, non mesuré et local seul gardent leur sens ; un coût connu ne disparaît jamais.
- La pastille « économisé… » (et « surcoût… », « s de calcul évitées ») quitte la barre : vérifier que chacune des trois se lit dans le bilan de V3. L'infobulle garde la phrase complète.
- Activité, Glossaire, Affichage : un pictogramme du jeu chacun, le mot écrit tant qu'il tient ; plus de « ◐ », « ▾ », « ? » en caractères. Le symbole du thème suit toujours le thème choisi, s'il le faisait.
- « FR » dans une pastille, distincte du mot.
- Menu « Affichage » : la raison du blocage tient dans la boîte, sur sa propre ligne, reliée au réglage bloqué par `aria-describedby`.
- Panneau « Activité » : police de texte comme le bilan (signalé par V3 : il hérite encore de Sora 600) ; gras réservé au titre.
- Priorité quand la place manque : les onglets et le montant restent lisibles, les mots d'Activité, Glossaire et Affichage cèdent d'abord à leur pictogramme, et seulement à la largeur où ils ne tiennent pas.

## Tests
- E2E de 360 à 1920 px (360, 390, 768, 800, 1024, 1280, 1366, 1440, 1920), trois langues, projection, avec de vrais textes obtenus à l'écran : vrais tours avec le modèle à prix connu, vrais refus (« 2 refus », « 2 Ablehnungen »), et pendant un tour. Aucun chevauchement, aucune coupe, une seule ligne là où `main` en a une, sept pages.
- « Affichage » ouvert par clic avec une conversation non vide : texte dans la boîte, trois langues, 390 px, projection.
- Clavier : ordre, focus visible, Échap. Lecteur d'écran : noms des boutons inchangés.
