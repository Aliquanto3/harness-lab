# Story C4 : Couleurs d'état, contrastes et boutons désactivés

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (C4), constats K-04, K-05, K-07, décision 3 a. Statut : review (passe 1 faite).

## Attendu

- Jeton `ok-soft` propre à HarnessLab (`#E2F1E6` clair, `#14301E` sombre) dans `tokens.css`, pour « OK, réussi, faible, Autoriser » : ligne `diagnostic-row.ok`, `.ae-status.passed`, `.ae-verdict` (réussi), puce de risque faible et puce d'état MCP, bouton « Autoriser » choisi (fond `ok-soft`, encre, filet `state-ok`). L'orange (`warning-soft` et `warning-line`) reste « à confirmer ». L'or (`accent-soft`) ne dit plus « OK ».
- Texte secondaire : déjà en `ink-soft` partout (aucun `color: muted/line` en texte) ; le test le garde (≥ 4,5:1 sur fond de page, de carte et fonds doux).
- Bordures de cartes et de volets en `line-strong` (`app.css` : menu des volets, cartes de brique, groupes de tours, tiroir, entrées de mémoire, boîte d'audit, groupes du schéma, carte d'accueil, bulle d'info, carte de la carte du harnais, menu de compactage ; `diagnostic.html` : lignes de contrôle).
- Boutons désactivés : opacité 1 (plus de 0,4 / 0,5 / 0,55), fond `surface`, texte `ink-soft`, bordure `line-strong` en tirets (`app.css`, `rag.css`, `llm.css`, `diagnostic.html`, y compris `[data-d1][aria-disabled]`).

## Écarts et reports

- **Frontmatter de DESIGN.md** : il faut ajouter `ok-soft: '#E2F1E6'` après `logo-tile` et `ok-soft-dark: '#14301E'` après `logo-tile-dark` ; sans cela, `tests/test_web_tokens.py` échoue (jeton orphelin). L'orchestrateur les pose.
- Écart à la charte générique v2.1 : `ok-soft` est propre à HarnessLab (le test charte l'exempte).
- Texte désactivé en `ink-soft` (comme `pages.css` pour les pages annexes) et non `muted` (4,21:1 sur `surface`, sous 4,5:1).
- Règles de `pages.css` non touchées (hors périmètre) : `.pane { box-shadow: 0 0 0 1px var(--color-line) }` (bordure des volets, à passer en `line-strong`), `.annex-page .state-pill.is-ok/.is-active` et `.status-chip` (fond `accent-soft`, à passer en `ok-soft` pour les états OK), `.pane-actions button:disabled` et `.pane-text-action:disabled` (opacité 0,4).

## Tests

- `tests/test_web_tokens.py` : `ok-soft` dans les deux thèmes (valeurs exactes), paires de contraste (ink/ink-soft/JSON sur `ok-soft`, `state-ok` sur `ok-soft` ≥ 4,5, `warning-line` sur `warning-soft` ≥ 4,5), texte secondaire ≥ 4,5 sur page, carte et fonds doux, gardes CSS : aucune opacité < 0,6 sur un contrôle désactivé, bouton inerte D1 opaque en tirets, états OK en `ok-soft`, aucun texte en gris `muted`/`line`.
- E2E : aucun scénario ne lit ces couleurs ou opacités (la seule opacité lue, 0,5, est l'estompage du survol de brique).
