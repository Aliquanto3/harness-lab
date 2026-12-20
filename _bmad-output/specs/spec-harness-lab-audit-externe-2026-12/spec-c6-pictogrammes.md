---
title: C6 - Pictogrammes au trait à la place des émojis porteurs de sens
status: review
lot: C
story: C6
date: 2026-12-20
---

# C6 - Pictogrammes au trait à la place des émojis porteurs de sens (K-06, I-17, décision 3 a)

Story de `stories.yaml` (C6), sans fiche à part. Critères retenus : un jeu de pictogrammes SVG locaux au trait (un par brique, ✓ ⚠ ✕ pour les états, une personne pour « Demander » dans l'orange de « à confirmer », le globe de « RÉSEAU » dessiné au trait) ; plus d'émoji porteur de sens dans la barre commune, les cartes et les étiquettes ; pictogrammes `aria-hidden`, libellé toujours écrit ; aucune ressource internet.

## Revue

### Passe 1 (2026-12-20, SHA revu 51f2c03d, CI absente : branche non poussée avant la revue, CI sur PR)

Base à jour (origin/main = d196d3ea, aucun rebase nécessaire). Rendu vérifié dans msedge : schéma clair et sombre, atelier, projection (Harnais, MCP), page Sécurité.

- Important · medium · second avis 1 · corrigé : la rangée « Réinjecte le résultat » passait `icon: "↩"`, absent du sprite, donc un pictogramme vide. Symbole au trait `i-return` ajouté, rangée branchée dessus.
- Important · medium · second avis 3 · corrigé : le tracé dépendait d'une classe `.s` définie dans le `<style>` du sprite externe, que `<use href>` n'applique pas partout (les marqueurs du schéma et le badge du robot ne portent pas `.ico`). Les attributs de présentation (`fill="none"`, `stroke="currentColor"`, largeur, bouts et jointures) sont maintenant sur chaque `<symbol>`.
- Important · low · second avis 2 · corrigé : le garde-fou des noms ne lisait que `[a-z-]+` et la forme `icon: "x"` littérale (ni les ternaires, ni les repli `||`, ni `marker(...)`). Il lit désormais tout littéral d'une valeur `icon:` (sauf l'opérande d'une comparaison), les noms de `marker(...)` et `#i-` de n'importe quel caractère. Vérifié : il échoue sur `"↩"`. Ajout E2E `_pictograms_resolve` dans `linked_view` : chaque `<use>` de l'atelier résout un symbole et chaque `svg.ico` visible a sa taille (46 `<use>`, 0 manquant). L'élargissement de `EMOJI` à ⊘ et ⓘ est rejeté : ce sont des glyphes de texte, ⓘ sur un bouton à `aria-label`, ⊘ attendu par l'E2E `mcp_lab_page`.
- Nit · low · second avis 4 · corrigé : la puce de règle préfixait une espace au texte (« " Demander" »), en double avec la marge de `.ico`. Espace retirée.
- Nit · low · second avis 5 · rejeté : le cadenas de « Raisonnement » est `aria-hidden` depuis la story 33, et la raison est écrite sous l'interrupteur (D1, `markBlocked`) : le lecteur d'écran a déjà le sens.
- Nit · low · second avis 6 · rejeté : `WarningRow.icon` n'a pas besoin d'un `Literal` ; `test_every_name_used_by_the_code_is_in_the_sprite` vérifie déjà chaque nom de `cloud.yaml` dans les trois langues contre le sprite.
- Nit · low · relecture · corrigé : sur la page Sécurité, le crayon des outils qui écrivent tombait seul sur une ligne, sous le chevron (le bouton du nom est en `display: flex`). Il est maintenant dans le bouton, à côté du nom.
- Pre-existing · low · relecture · reporté : `⊘` dans le nom d'un onglet MCP indisponible (mcp.js) est lu par le lecteur d'écran ; la raison est déjà liée par `aria-describedby`. À traiter avec l'E2E `mcp_lab_page`, qui l'attend.
- Complexité : 0 constat (`setPicto` ne reconstruit un nœud qu'au changement de nom).

### Passe 2 (2026-12-20, SHA revu f68daf92, CI absente : revue locale, base origin/main inchangée)
- Aucun constat. Sprite : 52 `<symbol>`, tous avec `fill="none" stroke="currentColor"` (le 53e « match » est le commentaire d'en-tête), plus de classe `.s` ni de `<style>` ; aucun symbole plein. `i-return` présent. Garde-fou lu : il couvre ternaires, `||`, noms non alphabétiques et `marker(...)`. `_pictograms_resolve` échoue sur `missing` non vide ou `<use>` vide (46 `<use>`, 0 manquant). Page Sécurité : le crayon est `aria-hidden` dans le bouton en flex, nom accessible inchangé. E2E `security_page linked_view` : 101 réussies, seul échec connu « 8 flux Liste des modèles » (R3, main).
