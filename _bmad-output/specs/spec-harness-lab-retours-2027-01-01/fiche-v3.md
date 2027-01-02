# Fiche V3 : bilan de la séance

Complète la section V3 de `SPEC.md` et la partie 1 de la maquette (validée par Anaël). Part de V2.

## But
Anaël : le reste du bilan doit être « d'aussi bonne qualité que le tableau du haut ». Résultats d'abord, méthode repliée, chaque chiffre écrit une fois, gras rare.

## Ce qui existe
`static/bar.js` : `renderSpendPanel`, `renderFootprint`, `renderMissing`, `savingsBar`, `cacheColumn`, `ringNode`, `renderCacheBilan`, `detailSentence` ; `pages.css` : `.bar-flyout*`, `.bar-savings*` ; textes `common.bar.spend.*`. Le HTML statique du panneau est copié dans les sept pages (un test compare).

## Écran, de haut en bas
1. Titre et « Détail par appel ».
2. Tableau (V2), largeur de la fenêtre ; dessous, appels non mesurés avec « Installer ».
3. « Économies » : deux barres (« Sans cache ni compression », « Coût réel »), puis le résultat (pourcentage en gras, montant, cause). Aucune économie : une seule phrase, sans barre ni définition. Surcoût du cache : dit ici.
4. « Cache de prompt » : un tableau, une ligne par mesure, deux colonnes « Conversation » et « Depuis le lancement » ; lignes sans valeur des deux côtés omises. Dessous, s'il y a lieu : temps évité en local, signal d'écriture, « Sans cache : … ».
5. « Où part l'argent » (si un appel est chiffré), replié ou compact.
6. « Comment ces chiffres sont calculés », replié : périmètres cloud et local, non compté, prix inconnus.
7. Plafond et remise à zéro, en texte doux.
- Total partiel ou mêlant cloud et local : « * » et son explication visibles sans déplier.
- Le volet replié garde son état quand le panneau se redessine pendant un tour ; le focus aussi.

## Règles
- Police : Atkinson pour tout le panneau sauf les titres. Aucun `font-weight` de `.site-nav` hérité. Chiffres alignés (`tabular-nums`).
- Inventaire avant de coder : liste chaque texte affiché aujourd'hui (`common.bar.spend.*`), et dis dans le rapport où il va. Rien ne se perd sans être nommé.
- L'infobulle du bouton garde la phrase complète (`detailSentence`).
- V4 refera le bouton de la barre : ne pas changer la barre, seulement le panneau.

## Tests
- E2E par clics, avec au moins ces états : aucune dépense ; local seul ; cloud seul avec cache ; les deux ; surcoût ; prix inconnu ; total partiel avec « Installer ».
- Mesures : `font-weight` calculé de chaque texte, aucun chiffre en double entre tableau et phrases, pas de débordement à 360, 390, 1280, 1920 px, clair, sombre, projection, trois langues. « Fermer », Échap et focus comme aujourd'hui.
