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

## Revue

### Passe 1 (2026-12-19, SHA revu 0bae5e57, CI absente au moment de la revue : branche non poussée, la CI de la PR fait porte)

- Important · medium · second avis 1 · corrigé : `.mcp-chip` avait un fond `ok-soft` par défaut, donc « Déconnecté » (état par défaut, `github_auth.py:308`) s'affichait en vert. Fond `surface` et filet `line-strong` par défaut, `ok-soft` et filet `state-ok` pour `data-status="connected"` seulement ; test étendu.
- Important · medium · second avis 2 · corrigé : `.welcome-start`, `.scenario-picker`, `.reset-button`, `.model-picker`, `.model-picker-apply` et `.ae-button` (agent-case-form.css) désactivés restaient à 0,6 (texte vers 4,4:1). Même traitement que les autres (opacité 1, fond `surface`, texte `ink-soft`, tirets `line-strong`). Le test exige désormais une opacité 1 et un texte `ink-soft` sur toute règle `:disabled`/`aria-disabled` de toutes les feuilles et pages, sauf `pages.css` (C5) et `.brick-toggle` (sans texte) ; il échoue sur l'ancien `app.css`.
- Nit · low · second avis 3 · rejeté : `.ae-verdict.fails` affiche « Le tour d'origine échoue bien à ce cas. », un succès pour l'auteur du cas (le cas attrape la défaillance) ; le vert est voulu.
- Nit · low · second avis 4 · rejeté : bouton inerte et bouton secondaire actif se distinguent par la bordure en tirets et l'encre douce, plus la raison écrite à côté (D1) : c'est le traitement de DESIGN.md.
- Nit · low · second avis 5 · reporté à l'orchestrateur : DESIGN.md (« Après l'audit externe », bouton désactivé) dit texte `muted` ; le code met `ink-soft` (`muted` à 4,21:1 sur `surface`). Phrase à corriger dans DESIGN.md.
- Nit · low · second avis 6 · rejeté en partie : le sélecteur `.mcp-risk-chip {` vise bien la règle de base ; le bloc `prefers-color-scheme: light` est déjà comparé au bloc clair (`test_media_block_is_the_light_block`), donc au frontmatter. La puce GitHub est maintenant testée.
- Pre-existing · low · second avis 7 · reporté : `pages.css` (0,4 et 0,6, déjà reporté à C5) ; `.brick-toggle:disabled` 0,4 (interrupteur sans texte) ; `rag.css`/`llm.css` n'ont plus de `:disabled` avec opacité (balayage du test sur toutes les feuilles).
- Complexité : 0 constat (CSS et tests statiques).
- E2E à rejouer : `themes`, `disciplines`, `mcp_full`, `mcp_lab_page`, `agent_case`, `agent_eval`, `raisons_grisees`, `accueil_harnais`, `model_switch`, `compact_button`, `global_memory`, `reload_and_reset`.

### Passe 2 (2026-12-19, SHA revu 6680a409, CI verte)

Relu : `git diff 0bae5e57..6680a409` (base à jour sur `origin/main` f9398d3c).
- Nit · low · reviewer · rejeté : dans la barre du haut, `.reset-button:disabled` (et pickers) remplace la bordure `on-ink-soft` de `.top-bar > …` (même spécificité, règle postérieure) par des tirets `line-strong` ; mesuré 3,0:1 sur `ink-fill` en sombre, 5,1:1 en clair, texte `ink-soft` sur `surface` 6,6 et 8,2:1. Lisible, le contrôle inerte reste distinct.
- Nit · low · reviewer · rejeté : la puce GitHub couvre les cinq statuts de `github_auth.py` (`disconnected` neutre par défaut, `connected`, `waiting`, `expired`, `error`) ; texte `ink` sur `surface` 15,7:1 au moins. Aucun autre statut n'est posé par `renderGithub` (`mcp.js`).
- Nit · low · reviewer · rejeté : les sélecteurs `:disabled` ajoutés ne visent que l'état inerte (aucun `aria-disabled="false"`, `.is-active` ni bouton pressé touché). Le test balaie aussi les règles `:not(:disabled)` (sans opacité aujourd'hui) et ne contrôle l'encre que des règles qui posent une opacité : limite connue, les autres règles inertes relevées ont toutes `ink-soft`.
- Complexité : 0 constat.
