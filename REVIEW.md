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
