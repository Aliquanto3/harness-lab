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
- Place : 500 Mo (base), 1 300 (Qwen), 361 (témoin), 1 400 (extras). Ce qui est présent ne compte pas. Trop juste pour les extras : après la base, `uv sync --check` dit, extra par extra, lesquels sont déjà là ; s'il en manque, aucun n'est installé et seuls les absents sont nommés.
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

## Revue

### Passe 1 (2026-12-29, SHA revu 457db454, CI en cours à la relecture, 7 tests sur 8 verts, aucun rouge)

- Important, medium, revue : sortie redirigée (`.\install.ps1 *> journal.txt`), Windows PowerShell 5.1 arrêtait le script dès la première ligne d'uv sur stderr, un extra compris. Corrigé (`Invoke-Native`, aussi pour `git clone`) et testé ; le défaut existait déjà pour `uv run`.
- Important, medium, demande de revue : `docs/installation.md` ne disait pas qu'un poste neuf sans accès aux releases GitHub ne peut pas installer la base. Corrigé (proxy et « Si un composant échoue »).
- Pre-existing, high, revue : `install.sh`, un motif de `case` sans parenthèse ouvrante dans `$( )`, que bash 3.2 (macOS) refuse à la lecture. Corrigé (un caractère) et gardé par un test. Déduit du défaut connu de bash 3.2, sans bash 3.2 sur le poste : à essayer sur un Mac.
- Nit, low, second avis 3 : place trop juste, les six composants étaient dits manquants dès que `uv sync --check` échouait, y compris après une simple mise à jour de la base. Corrigé : contrôle après la base, extra par extra.
- Nit, low, second avis 5 : téléchargement tronqué du témoin non testé. Test ajouté. Windows PowerShell 5.1 ne signale pas la coupure ; l'empreinte l'arrête.
- Pre-existing, medium, revue : pour la même raison, un Qwen tronqué sous PowerShell 5.1 est renommé et gardé, car il n'a pas d'empreinte (URL sur `main`). Reporté : épingler sa révision et vérifier son SHA-256, comme pour les autres modèles.
- Rejeté, second avis 1 : la roue `fr_core_news_sm` 3.8.0 (empreinte égale à celle du verrou) n'a aucune ligne `Requires-Dist` ; `requires-dist = []` est exact. La plage de spaCy n'y est que descriptive, et l'extra épingle spaCy 3.8.7.
- Rejeté, second avis 2 : « l'application proposera de l'installer » suppose S13, du même lot. Formulation gardée ; à revoir si S13 sort du lot.
- Rejeté, second avis 4 : sans les métadonnées déclarées, `uv sync --locked` et `uv run` échouent quand GitHub est bloqué. Quatre lignes dans le verrou, aucune version changée : c'est le plus petit moyen.
- Vérifié sans constat : `set -e` et sous-shells, `-Minimal` sur une installation complète (petit projet uv réel : l'extra reste, y compris par `uv run`), message d'espace disque. Complexité : 0 constat.
