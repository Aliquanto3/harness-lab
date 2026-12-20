# Story D3 : Accessibilité au clavier et au lecteur d'écran

Source : `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/stories.yaml` (D3), constats K-08, K-09, H-16, K-14, idée I-16, et points « non vérifiés » du § 4 de la consolidation. Statut : review.

## Inventaire (avant)

- Panneaux flottants : « Dépense » et « Journal » (bar.js, déjà un à la fois entre eux), « Affichage ▾ » (site-nav.js), Glossaire (glossary.js), « Fenêtre ▾ » (window-picker.js), « Compacter ▾ » et « Volets ▾ » (app.js). Chacun ne connaissait que ses propres règles : plusieurs pouvaient être ouverts ensemble. Échap sur « Volets ▾ » ne rendait pas le focus au bouton.
- Tiroirs « Modifier le prompt » et « Mémoire » : `role="dialog" aria-modal="true"` mais Tab sortait vers le reste de la page ; le focus revenait toujours au bouton de la carte, pas à l'ouvreur.
- Aucun lien d'évitement. Cinq boutons « Mode focus » (et quatre sur /mcp, un sur /rag) portaient le même nom.
- `security.js` : `scrollIntoView({ behavior: "smooth" })` sans test de « réduire les animations ».
- Aucun aide-mémoire. Raccourcis réels relevés dans le code : Tab, Échap, Entrée (message, question RAG), flèches/Début/Fin dans la barre du bas (nouveau), flèches sur une poignée de volet (panes.js), Entrée/Espace sur une carte de brique (app.js), ↑ ↓ Début Fin sur les flèches MCP et ← → Début Fin sur les onglets MCP (mcp.js).
- Barre du bas : `role="group"`/région nommée par B2.

## Contrat

- `floating.js` (nouveau) : `announceFloating(id)` à l'ouverture, `closeWhenOtherOpens(id, close)` à l'écoute (fermeture sans prendre le focus), `trapTab(event, container)`.
- Un seul panneau flottant : bar (2), Affichage, Glossaire, Fenêtre, Compacter, Volets ; l'ouverture d'un tiroir ferme aussi les menus. Échap ferme et rend le focus au bouton d'origine (corrigé pour « Volets ▾ » ; Échap ferme le glossaire où que soit le focus).
- Tiroirs : piège de Tab et Maj+Tab (`trapTab`), Échap, retour du focus à l'ouvreur (`drawerOpener`, `memoryOpener`), repli sur le bouton de la carte si l'ouvreur a été redessiné.
- Lien `a.skip-link` « Aller au contenu » premier élément du `<body>` des six pages (avant la barre commune), visible au focus (`pages.css`) ; cible `#main-content` + `tabindex="-1"` : le `<main>` de llm, rag, security, diagnostic ; le `<h1>` d'index et de mcp (leur `<main>` garde l'id `layout`, lu par panes.js).
- « Mode focus : <volet> » (`aria-label` et `title`), posé par panes.js (`common.d3_ui.focus_named`) ; rag : `focus_sequence`.
- Page Sécurité : `behavior: "auto"` sous `prefers-reduced-motion: reduce`.
- Aide-mémoire : commande « Raccourcis clavier » dans « Affichage ▾ » (toutes les pages, injectée par site-nav.js), `<dialog>` modal de 8 lignes, Échap ferme et rend le focus à « Affichage ». Aucun raccourci d'ouverture inventé.
- Barre du bas : `role="toolbar"` (nom « Barre du bas : … » inchangé), `toolbar.js` : tabindex mobile sur ses boutons et son lien (jauge de cache, Fenêtre, Évaluer l'agent, pastilles, Volets, lien du modèle, Charger, Réinitialiser), ← → (avec retour), Début, Fin. Les deux listes déroulantes restent des arrêts de Tab propres (← → leur appartiennent).
- Textes : `common.d3_ui.*` (fr, en, de).

## Critères

- Given une page quelconque, When Tab est pressé une fois, Then « Aller au contenu » a le focus et se voit ; When Entrée, Then le focus est sur `#main-content`.
- Given le glossaire ouvert, When « Affichage ▾ » est ouvert, Then le glossaire est fermé (idem pour chaque paire) ; When Échap, Then le panneau se ferme et son bouton a le focus.
- Given un tiroir ouvert, When 14 Tab puis 14 Maj+Tab, Then le focus reste dans le tiroir ; When Échap, Then le tiroir se ferme et le focus est sur son ouvreur.
- Given la barre du bas, When → depuis le premier bouton, Then les boutons se parcourent dans l'ordre puis reviennent au premier ; Début et Fin vont aux extrémités ; Tab sort de la barre.
- Given « Réduire les animations », When une carte de la page Sécurité est cliquée, Then le défilement n'est pas animé.

## Tests

- `tests/test_d3_keyboard.py` (contrat statique : lien d'évitement et cible sur les six pages, noms des « Mode focus », barre d'outils, lignes de l'aide-mémoire et textes fr/en/de, annonces des panneaux) ; `tests/test_web_app.py` (la barre commune reste identique, précédée du lien) ; `tests/test_lexique.py` (barre du bas : barre d'outils).
- E2E `clavier_lecteur` (71+ vérifications) : toutes les puces ci-dessus au clavier réel.

## Points « non vérifiés » du § 4 (rejoués en direct)

| Point | Reproduit | Décision |
|---|---|---|
| claude-code-52 (glossaire : Maj+Tab sort, Échap muet) | oui (code : pas de piège, Échap seulement dans le panneau) | corrigé (piège de Tab, Échap partout), E2E |
| claude-code-53 (« Écrivez un message… » non annoncé) | oui (`#composer-reason` sans `role`, champ non relié) | corrigé (`role="status"`, `aria-describedby` du champ), test statique |
| antigravity-49 (retour du focus de `#pane-menu-list`, tiroirs) | oui pour Volets ▾ et tiroirs ; `audit-dialog` : dialogue natif, non reproduit | corrigé (Volets, tiroirs) ; `aria-controls`, `alertdialog`, `:focus-visible` de agent-eval : non repris (hors D3, reportés) |
| MV-45 (◀/▶ grisés sans raison) | oui | corrigé : `title` « Première étape… » / « Dernière étape… » |
| claude-code-84 (« Inconnue lignes × Inconnue ») | oui (code llm.js : texte rendu avec « inconnue ») | corrigé : ligne omise si l'une des deux valeurs manque |
| claude-code-57 (cibles trop petites) | oui en mesure brute : « i » 18 × 18, interrupteurs 36 × 20, case 13 × 13 | non corrigé : le « i » a déjà une zone de clic élargie (`::after`), la case est cliquable par son libellé ; l'interrupteur demande une décision de design (report) |
| claude-code-59 (légende dans le menu de modèle, raison des modèles indisponibles) | légende : non (option désactivée) ; raison : seulement en `title` | non corrigé : report (raison écrite dans une liste native, à décider avec F) |
| claude-code-67 (survol à 35-40 %) | oui (`opacity: 0.35`, app.css) | non corrigé : décision de design, le E2E `linked_view` attend moins de 0,5 |
| antigravity-09 (troncatures de l'en-tête, allemand) | non à 1440 px en français et en allemand (`scrollWidth == clientWidth`) | rien changé |
| antigravity-45 (511 px) | oui : page de 667 px dans 511, « Activité » réduit à 18 px | non corrigé : refonte de mise en page (M), report |
| antigravity-11 (menu de modèle coupé) | non mesurable (liste native du navigateur) | rien changé |
| antigravity-50 (aria-label figés, `scope`, `data-href`) | non rejoué | report |

## Reports

- Cibles de 24 px des interrupteurs (57), raison des modèles grisés dans le menu (59), atténuation du survol (67), 511 px (45), `alertdialog` et `:focus-visible` d'agent-eval (49), `aria-label`/`scope` des pages RAG, Sécurité, MCP (50).
- E2E en échec avant et après D3 (même résultat sur `origin/main`) : `linked_view` (barre en projection à 840-911 px), `harness_map` (style commun des deux boutons), `llm_screen` (légende « Les couleurs (bleu, orange) »).

## Revue

### Passe 1 (2026-12-20, SHA revu 0cbf2210, CI verte)

Rebasée sur `origin/main` b11af3a4 (2.5.0), sans conflit.

- Nit, medium (second avis 1) : rejeté. Un tiroir ouvert ne se ferme pas à l'ouverture d'un menu. Le contrat ne demande que l'inverse. Le tiroir est une surface d'édition : le fermer perdrait le texte ou afficherait l'alerte « non enregistré ». Le clavier reste piégé dedans (`trapTab`), et consulter le glossaire pendant une édition reste utile.
- Nit, low (second avis 2) : corrigé pour le popover « candidats » de /llm. Une fois épinglé par un clic, il s'annonce (`announceFloating("candidates")`) et se désépingle quand un autre panneau s'ouvre. Au survol, il reste une infobulle. « Évaluer l'agent » : rejeté, c'est un volet inséré dans la rangée et non un panneau flottant.
- Important, medium (second avis 3) : corrigé. Dans `rag.js`, Échap sur la séquence dépliée respecte maintenant un `dialog[open]`. Avant, l'aide-mémoire ouvert sur /rag ne se fermait plus à Échap.
- Pre-existing, low (second avis 4) : pas corrigé dans la story. La pastille « + Volet » est détruite par `renderChips` quand on l'active, et le focus tombe sur `body`. Ce comportement existait avant D3. Après coup, la barre d'outils se resynchronise sur le premier bouton.
- Nit, low (second avis 5) : corrigé. Dans `trapTab`, le conteneur lui-même (`tabindex="-1"`) compte comme le début : Maj+Tab depuis le glossaire ne sort plus.
- Nit, low (second avis 6) : rejeté. L'E2E `clavier_lecteur` (réel, au clavier) couvre les comportements. Le test statique ne fait que garder le contrat.
- Nit, low (relecture) : `displayMenuOpen =()` reformaté.
- Pre-existing : l'E2E `rag_lab_views` échoue à l'identique sur `origin/main` b11af3a4 (TimeoutError `Locator.click`, après `rag rag_rerank`). `llm_screen` échoue sur la légende des couleurs, comme avant D3. Rien ne vient de D3.
- Complexité : 0 constat. `toolbar.js` relit ses boutons à chaque touche et à chaque mutation de la barre, regroupées par micro-tâche. La barre compte une dizaine de nœuds, et aucune structure ne grossit.

### Passe 2 (2026-12-20, SHA revu 675ba8d9, CI non relue : aucun code modifié)

Relecture du seul diff de la passe 1. Aucun constat Important.

- Échap de la séquence RAG : la garde `dialog[open]` ne vise que les `<dialog>` modaux (aide-mémoire, avertissement cloud, audit) ; hors dialogue, le chemin est inchangé. Pas de régression.
- Popover des candidats : `announceFloating("candidates")` n'est émis qu'au clic ou à Entrée qui épingle ; le survol et les redessins de jetons ne l'émettent pas. Le désépinglage ne se déclenche que si `store.pinned` est non nul. Rien ne ferme le popover au survol ni à chaque token.
- `trapTab` : le cas `active === container` renvoie vers le dernier élément ; Tab avant reste inchangé. Pas de boucle ni de blocage.
- Nit, low, Pre-existing : survoler puis quitter une autre pastille ferme le popover d'une pastille épinglée (`mouseleave` ne teste que la pastille survolée). Antérieur à D3, non corrigé.
- Tests : contrôle rapide, `ruff format --check`, `node --check` (floating, llm, rag, site-nav), `tests/test_d3_keyboard.py` + `tests/test_web_app.py` (50 passés). Pas d'E2E.
