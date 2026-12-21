# REVIEW.md

Ce que la revue vérifie pour HarnessLab (un point manqué = défaut Important).

## Invariants
- Aucun secret (jeton Hugging Face, clés d'API) dans une réponse API, un log, une trace, un message ni `settings.json`.
- Aucun appel réseau hors `net` (AD-15) ; aucun téléchargement hors hôtes Hugging Face ; rien ne sort sans le dire.
- Licence restreinte (Meta, Prompt Guard) : acceptation vérifiée (`check_licence`) avant tout poids ; sans jeton, refus sans requête.
- Sans clé ni extra, l'application se comporte comme avant ; pas de téléchargement silencieux au premier tour.
- Textes visibles en français avec surcouches `content/i18n/en` et `de` (mêmes clés) ; code en anglais.
- Pas de dépendance ajoutée à `pyproject.toml` / `uv.lock`. `CHANGELOG.md` intact : fragment `changes/<ID>.md`.

## Points d'accroche
| Quand on touche… | Penser aussi à… |
|---|---|
| une constante de modèle | `harness-lab.toml`, `config.py` (validation), `models/other_models.py`, textes fr/en/de |
| une cible `download_model` | `session/app_session.py` (`_download_target`), `web/app.py`, registre J1 |
| un garde-fou | `guardrails/*`, `bricks/registry.py`, tests `test_guardrails*`, E2E security_page et hooks |

## Tests
- Pas de mock de module interne ; seul le réseau est simulé (`httpx.MockTransport`), fichiers dans `tmp_path`.
- Valeurs, bornes et messages écrits en dur ; cas d'erreur couverts (hôte, licence 403, hors `idle`).
- Tests lancés sous `env -u OPENROUTER_API_KEY` ; ciblés, jamais la suite complète en local.
- `git grep` des symboles retirés dans `tests/` et `tools/` ; réaligner ce qui les cite.
