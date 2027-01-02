# REVIEW.md

Ce que la revue vérifie pour HarnessLab (un point manqué = défaut Important).

## Invariants
- Aucun secret (jeton Hugging Face, clés d'API) dans une réponse API, un log, une trace, un message ni `settings.json`.
- Aucun appel réseau hors `net` (AD-15) ; aucun téléchargement hors hôtes Hugging Face ; rien ne sort sans le dire.
- Licence restreinte (Meta, Prompt Guard) : acceptation vérifiée (`check_licence`) avant tout poids, par tous les chemins ; sans jeton, refus sans requête ; jamais pris par « Tout télécharger » ; « Built with Llama » affiché tant qu'il est actif. Un modèle d'injection sans `gated_probe` n'est accepté que si son id est dans la liste fermée de `config.py`, où Prompt Guard ne figure jamais ; aucun jeton ne lui est envoyé.
- Sans clé ni extra, l'application se comporte comme avant ; pas de téléchargement silencieux au premier tour.
- Textes visibles en français avec surcouches `content/i18n/en` et `de` (mêmes clés) ; code en anglais.
- Pas de dépendance ajoutée à `pyproject.toml` / `uv.lock`. `CHANGELOG.md` intact : fragment `changes/<ID>.md`.

## Points d'accroche
| Quand on touche… | Penser aussi à… |
|---|---|
| une constante de modèle | `harness-lab.toml`, `config.py` (validation), `models/other_models.py`, textes fr/en/de |
| une cible `download_model` | `session/app_session.py` (`_download_target`), `web/app.py`, registre J1 |
| un test qui lit `docs/`, `_bmad-output/`, README ou CONTRIBUTING | job `sans-code` de `.github/workflows/ci.yml` : y ajouter le test |
| un garde-fou | `guardrails/*`, `bricks/registry.py`, tests `test_guardrails*`, E2E security_page et hooks |

## Tests
- Pas de mock de module interne ; seul le réseau est simulé (`httpx.MockTransport`), fichiers dans `tmp_path`.
- Valeurs, bornes et messages écrits en dur ; cas d'erreur couverts (hôte, licence 403, hors `idle`).
- Tests lancés sous `env -u OPENROUTER_API_KEY` ; ciblés, jamais la suite complète en local.
- `git grep` des symboles retirés dans `tests/` et `tools/` ; réaligner ce qui les cite.

## Écran (défauts trouvés en revue du lot T)
- Nouveau bouton : anneau `:focus-visible` avec `--color-focus`, vu en clair et en sombre. Pictogrammes par le jeu existant, jamais un caractère comme « ✕ » (`test_pictograms`).
- Panneau flottant : Échap le ferme même après un clic dedans ; le focus revient au bouton d'ouverture, jamais perdu au nouveau rendu.
- Contrôle ajouté ou changé dans la barre du bas : jouer `h5`, `linked_view` et `barre_du_bas` (840 à 1600 px, volet lié, projection) ; un seuil de largeur élargi pour un état (volet lié) ne vaut que pour cet état.
- Barre du haut ou du bas modifiée : la vérifier aussi pendant un tour et avec « Dépense » affichée ; une règle de `.site-nav` va dans `pages.css`, chargé par toutes les pages.
- Avertissement cloud : un champ ajouté s'affiche dans `openWarning` et dans `openCloudWarning`.
- Message d'erreur : testé en entier, sans texte brut du fournisseur qui contredise le conseil donné.
- Texte qui décrit un atelier : vérifié contre la fonction exécutée ; mot utile seulement dans un titre replié = introuvable par la recherche.
- Faux état E2E : il change une entrée (mémoire libre, fichier absent), jamais le résultat du contrôle testé.

## Écran et mesures (défauts trouvés en revue du lot U)
- Panneau flottant ou `z-index` changé, à 390 et 800 px : « Fermer » n'est pas sous la barre du haut, « Annuler » reste cliquable, rien ne couvre les commandes, `.d1-reason` ni `.top-status`.
- Barre du bas : la mesurer aussi à 768 px, volet lié et modèle distant ; si sa hauteur change, mesurer la conversation et le champ de message à 360 px. Comparer à `main` avant de relever un seuil E2E.
- Barre du haut : la mesurer avec de vrais textes (« 2 refus », l'allemand), jamais un texte écrit par le test. Un mot ne cède à son symbole que là où il ne tient pas (1280, 1366, 1440, 1920 px).
- Élément estompé mais cliquable : texte à 4,5:1, opacité comprise (`_contrast_sweep` saute `opacity < 1`).
- `dialog.js` : E2E avec l'ouvreur redessiné ou disparu, et une bulle ouverte dedans. Un état « changé » se compare à la valeur en vigueur, jamais à un drapeau.
- Page qui se redessine d'elle-même (réponse tardive, flux) : le choix, le focus et un clic en cours sont gardés.
- Envoi : deux clics ne font qu'une demande ; après un refus (409), réglages et résultats reviennent. Avertissement vérifié visible (`elementFromPoint`) à 390 px et en projection.
- Somme, comparaison ou tableau de mesures : dit ce qui lui manque ; vérifier l'appel arrêté, en erreur et refusé. Un coût connu ne disparaît jamais de l'écran.
- Branche `except` d'un fil de travail : la faire échouer pour de vrai dans un test ; l'état revient et le bilan dit l'échec.
- E2E : route avec `route.fetch()` retirée par `unroute_all(behavior="wait")` ; après un chargement, attendre un état stable, pas la première valeur lue. Fausse clé : jamais quatre chiffres (une date en contient).
- Après plusieurs fusions qui touchent la même barre ou page : rejouer leurs E2E ensemble (U5 et U7, vertes séparément, se gênaient).

## Preuves et parcours (défauts trouvés en revue du lot V)
- E2E : l'état testé est atteint par l'écran (clics, saisie), jamais par l'API ni une réponse préparée qui le force. Un E2E qui rallonge un prompt livré cache un scénario qui ne marche pas.
- Texte corrigé : à tous ses endroits d'affichage (`git grep` de la clé **et** du mot, trois langues). Une énumération du demandeur donne un critère par élément ; un « report » devient une story ou une question.
- Hauteur et largeur : mesurer en fr, en et de à 1280 × 720, 1366 × 768 et 390 px, avec un message d'état affiché ; tableau ou icône dans une carte : aussi à 601, 768 et 900 px. Comparer à `main`.
- Élément replié faute de place : un clic visible le ramène, il ne disparaît pas s'il a le focus. Élément désigné dans un volet : sa position est mesurée, il est visible, pas seulement le volet ouvert.
- Parcours guidé : refus, outil non appelé, brique ou extra absent, réseau ou clé manquants laissent toujours une raison et un bouton. Le jouer aussi sans les extras. Une consigne reprend les mots de `ui.yaml` dans les trois langues. E2E qui lance des cas d'évaluation : après `agent_eval`.
- Ligne du parcours guidé changée : jouer `parcours_v9`, `parcours_contexte` et `parcours_securite` sans index ni extras, et le cadre à 1280 × 720, normal et projection.
- Bouton stylé par son id : vérifier son état grisé. Colonnes comparées : alignement mesuré quand l'une attend, est arrêtée ou n'a pas démarré.
- Données venues d'un modèle : tester le format cloud (arguments en JSON, plusieurs outils dans un même appel). Un 404 page ouverte s'affiche, jamais un bloc vide.
- Limite de sortie d'un appel payant changée : le coût annoncé suit la même limite (test sur le corps envoyé). Cause d'erreur insérée entre deux phrases : `messages.sentence`.
