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
