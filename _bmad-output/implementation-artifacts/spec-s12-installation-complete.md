---
title: 'S12 : installation complète par défaut, avec repli'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

`install.ps1` et `install.sh` installent la base, Qwen, tous les extras et le modèle témoin. Un extra ou le témoin en échec est nommé, sans arrêter le reste.

## Réalisation

- Ordre : place libre, `uv sync --locked --inexact` (bloquant), Qwen et `-Models` (bloquants, comme avant), `uv sync --locked --all-extras --inexact`, sinon un essai par extra en cumulant les réussis, témoin (SHA-256), bilan, lancement. Mêmes variables `UV_*` du début à la fin.
- Qwen passe avant les extras : un disque rempli par eux ne prive pas l'application de son modèle.
- Témoin : `models/granite-4.0-350m-Q8_0.gguf`, là où `load_path` le cherche. Extras et témoin comparés à `pyproject.toml` et `harness-lab.toml` par un test.
- Place : 500 Mo (base), 1 300 (Qwen), 361 (témoin), 1 400 (extras). Ce qui est présent ne compte pas. Trop juste pour les extras : `uv sync --check` dit s'ils sont déjà là, sinon ils sont sautés et nommés.
- `-Minimal`, `--minimal`, `HARNESS_LAB_MINIMAL=1`. Une option inconnue d'`install.sh` est refusée ; elle était ignorée.

## Écart : `pyproject.toml` et `uv.lock`

GitHub bloqué, `uv sync --locked` et `uv run harness-lab` échouaient sur la base, même installée : pour vérifier le verrou, uv relit la roue `fr-core-news-sm`, prise par URL. `[[tool.uv.dependency-metadata]]` déclare ses métadonnées. Aucune dépendance ajoutée ni version changée.

## Limite du critère 2

La roue de `llama-cpp-python`, dans la base, vient aussi des releases GitHub (l'index abetlen y renvoie). Sur un poste neuf où GitHub Releases est bloqué, la base échoue donc. Le critère tient quand la base est déjà installée ou en cache, ou quand seul le modèle spaCy est inaccessible. `docs/installation.md` le dit maintenant (hôtes à autoriser).

## Vérification

- `tests/test_installers.py` : les deux scripts tournent pour de vrai, avec un `uv` de remplacement et un serveur local pour le témoin.
- Essai réel sous Windows, dossier temporaire : `-Minimal` ; complet avec GitHub bloqué par un proxy (il manque Garde-fous seul) ; complet ; relance avec GitHub bloqué, sans aucune requête ; `install.sh` par Git Bash sur la même installation ; application lancée, extras gardés par `uv run`.
- Non essayé : macOS et bash 3.2 (syntaxe de bash 4 cherchée par un test), Linux hors CI, poste sans `uv`, proxy avec authentification.

## Reports

- S13 : `docs/guide.md` donne encore des commandes `uv sync --extra` qui, tapées à la main, visent `.venv` et non l'environnement de l'installeur.
- S3 : le témoin est à la racine du dossier des modèles, comme les modèles de conversation ; décider s'il doit apparaître dans leur liste.
