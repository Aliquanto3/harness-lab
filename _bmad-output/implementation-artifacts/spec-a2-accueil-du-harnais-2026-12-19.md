# Story A2 : Accueil du Harnais intégré à la page

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (A2), constats H-02, H-03, idée I-20.

## Attendu

- Avant le premier tour et sans scénario, la Vue humain montre une carte « Commencez ici · Module 1 · LLM nu » (dans la page, jamais une modale), avec un bouton qui lance le scénario et un lien « Explorer librement ».
- Le texte vide de la Vue humain est distinct de celui de Contexte LLM.
- Flèches « scénario précédent / suivant » : reportées à la story C2 (décision d'Anaël du 2026-12-19), retirées de A2 (balisage, logique, styles, textes, E2E `scenario_fleches`). Les constats de revue ci-dessous qui les citent sont caducs.
- Jetons de `tokens.css`, textes fr, en, de. E2E : premier lancement, bouton, « Explorer librement » (`accueil_harnais`).

## Revue

### Passe 1 (2026-12-19, SHA revu f8d9780c, CI absente)

Base : origin/main 2d63eb98, à jour (pas de rebase). Pas de CI de branche lancée (consigne : ne pas pousser) ; E2E locaux à la place.

- Important, medium, second avis 1 : « Explorer librement » ne tenait qu'en mémoire, un rechargement ou un changement de langue faisait revenir la carte. Corrigé : choix gardé pour l'onglet (`sessionStorage`), effacé par « Réinitialiser » et par tout `harness_reset` reçu en direct. E2E : la carte reste fermée après rechargement et revient après « Réinitialiser ».
- Important, medium, relecture : la carte testait `store.turns.length`, qui garde les tours d'avant une réinitialisation, si bien qu'elle ne revenait pas après « Réinitialiser » une fois un tour joué (l'E2E ne le voyait pas, car il rechargeait la page). Corrigé : `shownTurns()` et `!cleared()` (vider la conversation ne remet pas la carte).
- Important, medium, second avis 2 : la raison des flèches était en position absolue au-dessus de la barre et recouvrait le bas des volets. Corrigé : elle est maintenant dans le flux de la Vue humain, à côté des flèches, et masquée tant que la carte d'accueil est visible. E2E : elle ne couvre ni la Vue humain ni le champ de saisie.
- Important, medium, second avis 3 : mesuré par `ui_language` et `disciplines`, les deux boutons de 32 px font sortir la barre du bas de sa ligne à 1280 px en fr, en et de, en mode normal comme en projection. Les chiffres de la jauge sont coupés de 20 à 76 px et le sélecteur de modèle est tronqué. Les noms de la barre sont déjà à leur largeur minimale (règle « ≈ 6 caractères »), donc des flèches plus compactes ne suffiraient pas. Corrigé : les flèches (icônes ‹ ›, nom dans `aria-label`) passent dans une ligne de la Vue humain, au-dessus de « À faire », avec leur raison. **Écart à la spec (« près du sélecteur »), à confirmer par l'orchestrateur ou Anaël.** Les critères des E2E de la barre ne changent pas.
- Nit, low, second avis 4 : le bouton de la carte et les flèches, désactivés hors repos, ne donnaient leur raison que dans `title`. Corrigé : la raison est déjà écrite par `#composer-reason` (visible hors repos), qui est maintenant relié par `aria-describedby` au bouton de la carte et aux flèches.
- Nit, low, second avis 5 : « Module 1 » et `bare_llm` étaient écrits en dur. Corrigé : le titre et le bouton prennent tous deux le premier scénario du premier module non vide, avec son numéro de module.
- Nit, low, second avis 6 : le focus partait sur un champ de saisie désactivé. Corrigé : il va au sélecteur de scénario si le champ est désactivé.
- Nit, low, second avis 7 : double clic rapide sur une flèche. Rejeté, sur décision de l'orchestrateur (laissé en l'état).
- Pre-existing, medium, E2E `ui_language` : en de, à 1600 × 1000 et en mode projection, les chiffres de la jauge sont déjà coupés de 29 px sur la base (mesuré flèches masquées). Reporté : hors story.
- Complexité : 0 constat. `scenarioOrder()` est en O(n) sur le programme, avec n d'environ 15.
