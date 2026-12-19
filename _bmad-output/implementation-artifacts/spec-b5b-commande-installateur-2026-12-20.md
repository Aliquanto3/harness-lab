---
status: review
story: B5b
---

# B5b : composant absent, une phrase simple et la commande « Pour l'installateur »

Reste de B5 (constats Mo-02, S-06 de l'audit externe). Lexique : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/lexique.md`.

## Inventaire (texte -> rendu)

| Texte (clé) | Rendu |
|---|---|
| `compression.missing`, `compression.wrong_version`, `session.compression.load_failed_reason` | `reason_text` de la brique Compression (`p.brick-reason`, app.js) + détail |
| `guardrails.missing` | brique Garde-fous, les trois cartes `install_text` (app.js, security.js) + détail |
| `session.rag_lab.decision_extra`, `rag_lab.not_installed`, `session.rag_lab.import.failed` | raison d'une option de l'Atelier RAG (rag.js) + détail |
| `rag_lab.otel.missing` / `tree.otel_missing_text` | note d'export OTLP (rag-tree.js) + détail |
| `greenops.local.missing`, `greenops.local.not_loaded` | note d'empreinte d'un appel : phrase simple, pas de détail (report) |
| `scenarios.yaml` (scénario compression) | consigne : « demandez à votre formateur » |

## Contrat

- La phrase ne contient plus la commande. La commande reste une donnée : variable `command` du `Message` (constantes `INSTALL_COMMAND`). `messages.install_command(valeur)` la lit dans les variables (jamais par regex, uniquement si elle commence par `uv sync`).
- Charges utiles : `install_command` à côté de `reason_text` (briques), de `install_text` (cartes de garde-fous), des options de l'atelier RAG et de `rag_lab_otel`. `None` si le composant est installé : pas de détail.
- Front : `install-hint.js` (`installDetails(command)`) rend `<details class="b5b-install"><summary>Pour l'installateur</summary><code>…</code></details>`, replié. Texte du résumé : `common.b5b_installer_summary` (fr, en, de). Style `.b5b-install` dans app.css, par jetons.
- Aucun `uv sync` dans `content/**` (fr, en, de).

## Critères

- Extra absent : phrase sans commande, détail fermé avec la commande exacte.
- en et de : phrase et résumé traduits, commande identique.
- Composant installé : aucun détail.

## Tests

`tests/test_b5b_install_command.py` (aucune commande dans les textes, `install_command`, charges utiles briques et cartes, résumé traduit, détail replié). Réalignés : test_compression, test_greenops, test_rag_lab_alt, test_rag_lab_decision, et six contrôles de `tools/e2e/run_e2e.py` (compression, greenops, rag lab compress, rag-alt).

## Reports

- GreenOps : la commande n'est plus affichée (pas de détail dans l'infobulle d'un appel).
- Page Sécurité : détail sans style dédié (pages.css hors périmètre), rendu natif.
- Les textes de l'atelier RAG hors option (préréglages) n'affichent pas le détail.

## Revue

### Passe 1 (2026-12-20, SHA revu 011e7273, CI absente)

Base à jour (origin/main e4874b1e). CI de branche : pas de run sur ce SHA avant la PR (les contrôles de la PR font foi).

- Important, high, second avis 1 : commandes affichées nues (`uv sync --extra decision`, `--extra otel`, `--extra greenops`…) : lancées telles quelles, elles désinstallent les autres extras ; la consigne « gardez vos autres extras » avait disparu. Corrigé : module `harness_lab/extras.py`, source unique (`install_command(*extras)` = `uv sync --extra X --inexact`), toutes les constantes `INSTALL_COMMAND` en dérivent ; rag-alt n'a plus besoin de `--extra compression`. Consigne pour l'installateur (dossier, HarnessLab arrêté, rôle de `--inexact`) dans le détail : `common.b5b_installer_note` (fr, en, de).
- Important, medium, second avis 2 : commande affichée différente de celle que lance le bouton « Installer ». Corrigé : `_run_install_extra` lance `uv` + `extras.sync_args("guardrails")` + `--no-install-project` (option propre à une installation HarnessLab ouvert) ; test `test_one_command_per_extra_shown_as_the_app_runs_it` (exécute `_run_install_extra` et compare à la commande affichée).
- Nit, low, second avis 3 : `renderExport` (rag-tree.js) recréait le détail à chaque rendu (détail refermé). Corrigé : détail gardé tant que la commande ne change pas. rag.js : rejeté, tout l'éditeur d'étape est reconstruit à chaque changement, le détail suit le sort des autres contrôles.
- Nit, low, second avis 4 : docstring périmée de test_content_no_dev_notes. Corrigé.
- Nit, low, second avis 5 : assertion faible (`"uv" not in text.split()`). Corrigé (`"uv sync"`, `--extra`, accent grave absents).
- Nit, low, second avis 6 : journaux sans la commande. Rejeté : ces raisons ne sont pas journalisées en texte (l'erreur journalisée est `load_failed` + l'exception), la commande reste une variable du `Message` et figure dans docs/installation.md.
- Nit, low, second avis 7 : GreenOps sans commande visible. Reporté (déjà dans « Reports ») : l'infobulle d'un appel n'a pas de place pour un détail ; docs/installation.md donne la commande.
- Pre-existing, low, revue : docs/installation.md (« Extras optionnels ») donne `uv sync --extra compression --extra rag-alt --extra greenops` sans `--inexact` ; cohérent (liste complète), pas modifié.

Tests : ciblés de la fiche (596 passés, 14 sautés), contrôle rapide, `ruff format --check`, `node --check`. E2E compression, security_page, reasoning_dropped non relancés par la revue : un autre run_e2e tournait (rag_lab_decision, autre branche) ; à relancer par l'orchestrateur (contrôles `code` du détail Compression et rag-alt réalignés sur `--inexact`).

### Passe 2 (2026-12-20, SHA revu 38c4bcae, CI absente)

Relu : `git diff 011e7273..38c4bcae` (base à jour sur origin/main e4874b1e ; aucun run de CI pour ce SHA).

- Vérifié, sans constat : `_run_install_extra` passe toujours `uv sync --extra guardrails --inexact --no-install-project` (même ordre, un seul `--inexact`, aucun extra ajouté) ; tests/test_guardrails_install.py vert, route web/app.py `install_guardrails_extra` inchangée.
- Vérifié, sans constat : `harness_lab.extras` n'importe rien, donc pas d'import circulaire depuis greenops, availability, otel, headroom_adapter ou rag.lab.
- Vérifié, sans constat : l'extra `rag-alt` (pyproject : faiss-cpu, lancedb) n'exige pas Headroom ; `compression` n'était dans l'ancienne commande que pour ne pas le désinstaller, ce que fait `--inexact`.
- Vérifié, sans constat : consigne `common.b5b_installer_note` exacte sur `--inexact` (garde les extras déjà installés) et alignée en fr, en et de ; rag-tree.js ne recrée le détail que si la commande change (ouvert conservé, retiré si le composant est installé).
- Nit, low, orchestrateur : docs/installation.md, section « Extras optionnels » et puce FAISS et LanceDB, sans `--inexact`. Corrigé : `--inexact` ajouté, avec la consigne « HarnessLab arrêté » et le lien au détail « Pour l'installateur ». Remplace le constat Pre-existing de la passe 1.
- Nit, low, revue : docs/guide.md (lignes 206, 210, 532, 558) et docs/securite.md:134 montrent encore `uv sync --extra …` sans `--inexact`, ce qui désinstalle les extras non nommés. Reporté : hors du périmètre demandé, à aligner dans une passe doc.

Tests : contrôle rapide, `ruff format --check`, test_b5b_install_command, test_guardrails_install, test_compression, test_rag_lab_alt, test_rag_lab_decision, test_i18n, test_docs_links, test_content_no_dev_notes (511 passés, 8 sautés). Pas d'E2E (lancés par l'orchestrateur).
