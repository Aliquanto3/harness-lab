# Story D1 : Raison des options grisées écrite en clair

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (D1), constat K-02. Statut : review (passe 1 faite).

## Attendu

- Une option qui ne peut pas agir reste atteignable au clavier (`aria-disabled="true"`, pas `disabled`) et sa raison est écrite à côté, visible sans survol (jamais seulement en infobulle) ; le motif est celui de l'atelier MCP (`aria-disabled` + phrase).
- Activer l'option (clic, Entrée, Espace) ne déclenche rien : un écouteur en capture sur le document avale le clic ; pour un `<select>`, ouverture à la souris et touches sont refusées (Tab et Échap passent).
- Module commun `static/reasons.js` : `setUnavailable(contrôle, raison, {after})` (marque, écrit la phrase dans un `span.d1-reason` juste après, `aria-describedby`) ; `markBlocked(contrôle, bloqué, by)` quand la raison est déjà écrite ailleurs. Style `[data-d1][aria-disabled]` et `.d1-reason` dans `app.css`, `rag.css`, `llm.css` et le `<style>` de `diagnostic.html` (pas `pages.css`).
- Textes : aucune clé neuve, les raisons déjà écrites sont reprises (`common.unavailable_outside_turn`, `main.chat.nothing_to_replay`, `main.chat.compare_needs_two`, `main.chat.clear_cache_cloud`, `main.chat.compact_disabled.*`, `main.model.list_unavailable`, `main.window.*`, `common.panes.one_visible`). Pas de préfixe `d1_` utile.

## Inventaire (élément, fichier, raison, traitement)

Traités (raison écrite à côté, atteignable) :
- Rejouer `#replay-last`, Vider la conversation, Vider le cache, Comparer, Compacter `#compact-conversation`, Réinitialiser, sélecteur de scénario, sélecteur de modèle, « Charger » : `app.js` `renderComposer`, `renderCompactMenu`, `renderScenarioControls`, `renderModelPicker`. Raison : hors tour, aucun prompt, moins de deux tours, cache cloud, liste indisponible.
- Entrées du menu Compacter (`.compact-menu-item`) et boutons de la carte de débordement (`.compact-choice-button`) : inertes mais focalisables, raison déjà écrite dessous.
- Menu des volets : dernière case visible (`common.panes.one_visible`), `app.js` `renderMenu`.
- Sous-options d'une brique éteinte ou indisponible (`markParentOff`), interrupteur de brique verrouillé ou indisponible, « Reranking » indisponible, bouton « Télécharger » du reranking : `app.js`.
- Fenêtre de contexte : bouton d'ouverture, « Appliquer », choix refusés (verdict écrit), cache Claude (note écrite) : `window-picker.js`.
- RAG `rag.js` : « Lancer la chaîne » (`#rag-run`), « Télécharger » (ligne `rag-busy`), « Reconstruire » des contextes. LLM `llm.js` : Découper, Générer, Comparer (ligne `llm-busy`), « Tirer » (`#llm-step-button`). Évaluation d'agent `agent-eval.js` : Lancer, choix, supprimer, suite, vider. `diagnostic.html` : Tester et Choisir des cartes cloud sans clé.

Écartés, avec la raison :
- Options natives `<option disabled>` (sélecteur de modèle, `pickerOption`, `app.js` 2455 à 2590) : un `<select>` natif ne les rend pas focalisables ; l'étiquette porte déjà le suffixe visible « indisponible » ou « incompatible » et la légende est la deuxième option.
- Sélecteur de langue (`site-nav.js` 79-84, `picker.disabled` et `title`) : fichier tenu par B2, à faire après sa fusion (voir report).
- Entrées et boutons sans `title` ni raison écrite par état propre (`#composer-input`, `#composer-send` dont la raison est la ligne `composer-reason` déjà visible, `#rag-stop`, `#rag-pin`, `#llm-stop`, `llm-step-append` et `-undo`, boutons déplacer de la chaîne RAG, `rag-copy`, `agent-case-form`) : aucun `title` à côté d'un `disabled`, état évident ou raison déjà visible ; pas de perte.
- Atelier MCP (`mcp.js`, `setAvailable`) : le modèle de référence, non modifié.

## Tests

- E2E `raisons_grisees` (non lancé ici) : rejouer sans tour, comparer, puis pendant un tour sélecteur de modèle, sélecteur de scénario, vider le cache, réinitialiser : raison visible, atteignable au clavier, clic, Entrée et Espace sans effet, flèche sans effet sur le sélecteur de modèle, retour à l'état actif en fin de tour.
- E2E réalignés (lecture de `title`/`aria-description` remplacée par la phrase écrite) : `parent_off` (assistant de la classe Run), brique RAG éteinte (Reranking), RAG indisponible, Compacter (deux contrôles), entrée du menu Compacter, « Appliquer » de la fenêtre, « Générer » pendant un tour de l'atelier, « Tirer » après changement de texte. Playwright compte `aria-disabled="true"` comme désactivé : les autres `is_disabled` et `to_be_enabled` restent valables.
- Pytest ciblé : `tests/test_web_app.py`, `tests/test_i18n.py`.

## Reports

- `site-nav.js` 79-84 (langue, à faire après B2) : `aria-disabled` plutôt que `disabled`, phrase écrite à côté (`common.language.locked`, `common.unavailable_outside_turn`), `import { setUnavailable } from "./reasons.js"`, refus du changement dans le gestionnaire (le module avale déjà souris et touches d'un `<select>`).
- E2E : les assertions sur `#language-picker` (`is_disabled`, titre) attendent ce changement.

## Revue

### Passe 1 (2026-12-19, SHA revu b4c30448, CI absente)

Rebasée sur `origin/main` (fabbfbb8, version 2.4.0). Pas de CI de branche avant la PR : jugée sur contrôle rapide, ruff, pytest ciblé et E2E du poste.

- Important · medium · E2E orchestrateur (`rag_lab`) · corrigé : « BM25 sans fusion » lisait `title` sur « Lancer la chaîne », retiré par `setUnavailable` ; l'attente lit maintenant la phrase reliée par `aria-describedby` (le bouton restait bien bloqué).
- Important · medium · second avis 1 · corrigé : `rerankParts` écrasait `aria-describedby` (raison « brique éteinte » perdue quand Reranking est aussi indisponible) ; ajout par `describedBy` (exporté de `reasons.js`), idem pour `always-*`. `page_text_of` et `bricks_off` des E2E lisent plusieurs ids.
- Important · medium · second avis 2 · corrigé : `#reasoning-toggle` et `#candidates-toggle` (`llm.js`) gardaient `disabled` + `title` ; passés en `markBlocked` reliés à `#reasoning-reason` / `#candidates-reason` (raison déjà écrite dessous).
- Important · medium · second avis 3 · corrigé : Alt+Flèche haut/bas ouvrait un `<select>` inerte sous Windows ; seules ces deux combinaisons Alt sont avalées (Alt+Gauche, historique, passe).
- Nit · low · second avis 4 · corrigé : interrupteur de brique indisponible relié à sa ligne `brick-why-<id>` ; boutons du diagnostic reliés à `card-why-<id>`.
- Nit · low · second avis 5 · reporté : la phrase `.d1-reason` des sous-options est dans le `<label>`, donc lue deux fois (nom et description). La sortir du label touche la mise en page et trois E2E ; à faire avec une passe de mise en page.
- Rejeté · low · second avis 6 : `.compact-menu-reason` est dans le bouton, elle fait déjà partie de son nom accessible.
- Vérifié : Playwright 1.56 (`getAriaDisabled` = `disabled` natif ou `aria-disabled="true"` sur les rôles button, checkbox, switch, combobox/select…) : `is_disabled`/`to_be_enabled` restent valables sur les contrôles convertis.
- Nit · low · revue · accepté : `rag.js` (`button:not(:disabled)`) donne maintenant le focus à un « Télécharger » inerte (avec sa raison) au lieu d'attendre ; conforme à D1.
- Important · medium · CI de branche (quart 1) · corrigé : `tests/test_agent_eval_ui.py` figeait les imports d'`agent-eval.js` ; `./reasons.js` ajouté à la liste.
- Complexité : 0 constat.

### Passe 2 (2026-12-19, SHA revu 2a80df42, CI verte)

Relu `b4c30448..2a80df42` (correctifs de la passe 1), base toujours `origin/main` fabbfbb8. CI de PR verte sur 2a80df42 (Windows et Ubuntu, 4 quarts).

- Vérifié : pas de `aria-describedby` dupliqué ni périmé : les interrupteurs de brique, de Reranking et les boutons du diagnostic sont recréés à chaque rendu ; `markBlocked(…, by, said)` retire l'id dès que le contrôle redevient actif ou que la raison manque (`card-why-<id>` n'est relié que si la ligne existe, `reasoning-reason` / `candidates-reason` seulement quand une raison y est écrite).
- Vérifié : `#reasoning-toggle` / `#candidates-toggle` ne gardent plus aucun `disabled` dans `llm.js` (aucune autre écriture), donc se débloquent dès `mode === "toggle"` / `available` ; le clic (souris, label, Espace) est avalé par l'écouteur de capture tant qu'ils sont bloqués ; l'envoi lit toujours `mode`/`available`, pas l'état de la case.
- Vérifié : Alt+Flèche n'est avalé que sur `select[data-d1][aria-disabled="true"]` ; un `<select>` actif s'ouvre normalement.
- Vérifié : les autres `setAttribute("aria-describedby")` restants (`downloadParts`, menu de compaction, accueil, échantillonnage, `rag.js`) portent sur des contrôles sans id D1 : aucun écrasement.
- Nit · low · revue · accepté : un interrupteur de brique indisponible mais encore voulu (actif pour l'éteindre) n'est pas relié à `brick-why-<id>` ; il n'est pas bloqué, la ligne reste visible juste dessous.
- Complexité : 0 constat.
- Rejeté · medium · E2E `model_switch` (arrêt de la sonde < 3 s, vu à 3,4 s et 3,9 s) : pas de cause dans D1. La mesure part avant `stop.click()` (attentes Playwright) et couvre deux lectures de la page ; sur main (fabbfbb8) le même scénario donne 1,8 à 2,4 s sous la charge du poste, sur D1 0,2 à 1,9 s (6 passages, tous verts). Variance due à la charge des agents parallèles, seuil laissé à 3 s.

## D1b : sélecteur de langue de la barre commune

Reste de D1. `site-nav.js` (`renderLanguagePicker`) remplace `disabled` + `title` par `setUnavailable(picker, raison)` : le sélecteur verrouillé (`common.language.locked`) ou hors tour (`busy_text` ou `common.unavailable_outside_turn`) reste focalisable (`aria-disabled`), la raison est écrite après `#language-picker-box` (`.d1-reason`, reliée par `aria-describedby`) et disparaît à la réactivation. `changeLanguage` ignore tout changement tant que le sélecteur est inerte (`reasons.js` avale déjà clic, souris et touches d'un `<select>` inerte, inchangé). Seul le `changing` d'une requête en cours garde `disabled`. E2E réalignés : `_language` et le scénario `/diagnostic` lisent la raison via `_picker_reason` (aria-describedby).

### Revue D1b (2026-12-20, SHA revu fc8749cb après rebase sur be41d6cd, CI : non lue, E2E réels verts)
- Important, high, second avis : l'E2E `language` focalisait le sélecteur sans ouvrir le menu « Affichage » (panneau masqué) : corrigé (`_open_display` avant `focus()`), confirmé par l'échec puis le vert.
- Important, medium, second avis : `.d1-reason` sans style sur mcp, security et diagnostic : corrigé (règle commune dans `pages.css`, copie de celle d'app.css).
- Nit, low, second avis : `renderLanguagePicker(null)` laissait aria-disabled et la raison : corrigé (`setUnavailable(picker, "")`).
- E2E `language diagnostic mcp_lab_page security_page` : 81 réussies, 0 échec. `ui_language` (1600 × 1000) : antérieur, confié à C2, ignoré.
