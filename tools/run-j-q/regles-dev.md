# Règles communes des stories du run J à Q (HarnessLab, nuit du 2026-12-20)

À lire avant de coder. Le `CLAUDE.md` du dépôt s'applique aussi (uv, ruff, pytest, code en anglais, textes en français
avec surcouches `content/i18n/en` et `content/i18n/de`).

## Travail
- Tu travailles **seulement** dans le worktree donné, sur sa branche. Ne touche ni à `main`, ni à la copie
  `C:/Users/Utilisateur/Documents/GitHub/harness-lab` (copie d'Anaël, ni pull ni commit), ni aux autres worktrees.
- La story est l'entrée de son `stories.yaml` (id donné) : description, critères (Given/When/Then), `invoke_dev_with`
  (fichiers, points de départ, tests), `touches`. Les contrats partagés sont dans le `SPEC.md` du même dossier : ne pas
  les renommer. Les numéros de ligne cités datent d'avant les lots A à H : chercher le symbole nommé.
- Point de contrôle d'Anaël (`spec_checkpoint`) : ce run ne l'attend pas pour les essais et bancs. Ce qui demande
  Anaël, le PC cible, un vrai serveur (Ollama, llama-server), une clé ou une dépense réelle est écrit dans le rapport
  comme « à rejouer par Anaël », avec la commande exacte. Aucun appel réseau payant, aucune clé lue (`.env` interdit).
- Aucune dépendance ajoutée à `pyproject.toml` / `uv.lock` sans que la story le dise expressément et que la décision
  soit retenue ; un essai passe par `uv run --with <paquet>==<version>`.
- Pas de serveur de modèle lancé, pas de modèle chargé en mémoire au-delà de ce que les tests font déjà : d'autres
  sessions tournent sur ce PC (RAM libre autour de 6 Go). Tests avec les faux moteurs du dépôt.

## Clés présentes dans l'environnement (incident de la nuit)
- **`OPENROUTER_API_KEY` est définie dans l'environnement de ce poste.** Ne jamais l'utiliser : aucun appel vers un
  fournisseur cloud, même si une clé est trouvée. Tout script ou banc lancé cette nuit l'est sans elle
  (`env -u OPENROUTER_API_KEY …` sous bash). Un appel cloud n'est possible que derrière une option explicite
  (`--spend`, `--cloud`) que seul Anaël passera.

## Données de l'utilisateur (incident du 2026-12-21)
- Tout script hors pytest qui importe `harness_lab` (mesure, essai, script du scratchpad) se lance avec `HARNESS_LAB_DATA_DIR` pointé vers un dossier temporaire neuf. Sans cela, il lit et **écrit** les vrais `%LOCALAPPDATA%\HarnessLab\settings.json`, `api_keys.json`, modèles et index d'Anaël. La variable `HARNESS_LAB_SETTINGS` n'existe pas.
- Ne jamais écrire, renommer ni supprimer quoi que ce soit sous `%LOCALAPPDATA%\HarnessLab`. En cas d'écriture accidentelle : s'arrêter, ne plus y toucher, le dire en tête du rapport.

## Bancs et essais (défauts déjà trouvés en revue cette nuit)
- Commandes « à rejouer » : une ligne chacune, exécutables dans **PowerShell** (pas de `\` de continuation, variables
  d'environnement en `$env:NOM = "…"`).
- Plafond de dépense cumulatif entre invocations (relire le journal des dépenses au démarrage) ; un arrêt au plafond garde
  les mesures déjà payées.
- Chaque commande écrit son propre fichier de résultats ou fusionne avec l'existant : jamais d'écrasement d'un relevé
  précédent ; le rapport se régénère même si une ligne est en erreur.
- Une exécution en erreur sort du dénominateur des taux (elle est comptée à part), sinon une panne fausse le verdict.
- Le rapport ne dit « essayé » ou « mesuré » que pour ce qui a vraiment tourné ; un identifiant de modèle, un prix ou une
  version non vérifiés sont marqués « à vérifier ».

## Textes
- Clés neuves sous un préfixe propre à la story, dans la section de premier niveau prévue ; mêmes clés dans `en` et
  `de` (traductions réelles, pas de recopie du français).
- Langage clair, sans note interne ni jargon de code dans les textes visibles.

## CHANGELOG
- **Ne pas modifier `CHANGELOG.md`.** Écrire l'entrée dans un fragment `changes/<ID>.md` (ex. `changes/J1.md`) :
  une ligne `### Contenu` (ou `### Technique`, `### Corrigé`), puis une puce au style de `CHANGELOG.md`. Si la CI ou
  un test exige une entrée dans `CHANGELOG.md`, le dire dans le rapport au lieu de l'écrire.

## Tests
- Pendant le travail : `uv run python .claude/cost-kit/controle_rapide.py` puis tests ciblés
  `uv run pytest -q --tb=short tests/test_<module>.py`. **Jamais la suite complète** (la CI de branche la joue).
- Tests garde-fous à lancer à la fin si tu as touché des textes ou du contenu : `tests/test_i18n.py`,
  `tests/test_content_language.py`, `tests/test_content_no_dev_notes.py`, `tests/test_text_accuracy.py`,
  `tests/test_ui_texts.py`, `tests/test_backend_messages.py`, `tests/test_text_fields.py`, `tests/test_glossary.py`,
  `tests/test_docs_links.py` ; si tu touches au réseau ou à un client : `tests/test_net_guard.py`.
- Avant de finir : `grep` dans `tests/` et `tools/` les textes, clés, sélecteurs et fichiers que tu as modifiés ou
  renommés, et réaligne ce qui les cite.
- **E2E** (seulement ceux que la story nomme, par tranches de 4 à 6 scénarios), toujours derrière le verrou partagé :
  `uv run python C:/Users/Utilisateur/Documents/GitHub/hl3-tools/e2e_lock.py <ID> -- uv run --with playwright==1.56.0 python tools/e2e/run_e2e.py --channel msedge --only <scénarios>`
  Un E2E « aucun tour en 5 s » sous charge peut venir de la charge du PC : rejoue-le une fois avant de conclure.

## Fin
- Commit(s) sur la branche, message en français au style du dépôt (`feat(zone): … (ID)`), terminé par
  la ligne `Co-Authored-By:` du modèle qui écrit (ex. `Claude Sonnet 5.5 <noreply@anthropic.com>`). **Pas de push, pas de PR.**
- Rapport court : ce qui est fait, critères couverts et par quels tests, fichiers touchés, ce qui reste « à rejouer par
  Anaël », écarts à la spec et pourquoi, SHA du dernier commit.
