---
title: S29 - Sécurité, frise de l'AI Act et limites regroupées
status: review
lot: S
story: S29
date: 2026-12-29
---

# S29 - Sécurité : frise de l'AI Act et limites regroupées

Story : entrée `S29` de `stories.yaml`. Maquette : vue Sécurité, onglet 5.

## Fait

- `ol.sec-timeline > li > time` : une colonne par date, verticale quand la boîte fait moins de 48em. Un bouton par date (`aria-pressed`) affiche son texte sous la frise.
- « Aujourd'hui » est une entrée de la liste, placée après la dernière date atteinte, d'après le jour local du poste, lu une fois par dessin de la page. Choisi à l'ouverture, il dit le nombre d'échéances passées et à venir.
- « Passée », « Aujourd'hui » (le jour même) ou « À venir » est écrit sous chaque date. Le jour d'une échéance, son point est plein et cerclé de la couleur d'« Aujourd'hui », et l'encadré la nomme (« Échéance du jour »).
- Titres courts de la maquette sous les dates ; textes juridiques, dates et source inchangés.
- Familles dans `_LIMIT_FAMILIES` (`app_session.py`), champ `family` de `limits`. Familles et nombres affichés viennent de ces données.
- `/security#limit-<id>` ouvre l'onglet et la famille, et donne le focus à la limite.

## Acceptation

| Critère | Vérification |
|---|---|
| Au 29 décembre 2026, « Aujourd'hui » entre le 2 décembre 2026 et le 2 décembre 2027 ; au 3 décembre 2027, après le 2 décembre 2027, donc avant le 2 août 2028 (« cette dernière date » du critère est le 2 décembre 2027, pas la dernière de la frise) | E2E `security_page` et `clavier_lecteur` (date simulée, aussi avant la première et après la dernière) |
| Douze limites, chacune une fois | E2E (mêmes scénarios), `test_each_limit_has_exactly_one_family` |

## Reports

- La page ouverte à minuit garde la date de son dessin jusqu'au rechargement.

## Revue

### Passe 1 (2026-12-29, SHA revu e108c3d5, CI absente)

CI : aucun run sur le SHA revu (fusion locale de `main` dans abe3653e). Celui d'abe3653e est rouge sur un seul test, `test_list_during_a_tool_call_keeps_its_own_scope`, une course MCP étrangère à la story, corrigée sur `main` par Z3 (#352) et reprise par la fusion.

- Nit, low, second avis (annoncé medium) : 3 décembre 2027 placé avant le 2 août 2028. Rejeté : « cette dernière date » est le 2 décembre 2027. Tableau d'acceptation précisé.
- Important, low, second avis : le jour d'une échéance, point identique à une date passée, cas ni décrit ni testé, et échéance absente du compte de l'encadré (2 passées, 2 à venir sur 5). Corrigé : règle `li.is-today`, ligne « Échéance du jour » (fr, en, de), fragment, E2E au 2 décembre 2026.
- Nit, low, second avis : contraste du texte « Aujourd'hui ». Rejeté, mesuré dans Edge : 5,89 en clair, 8,97 en sombre, projection comprise (seuil 4,5).
- Nit, low, second avis : `new_context` et `clock` sous Playwright 1.56.0. Rejeté : joués avec la commande du README, sous Edge.
- Nit, low, revue : lien `#limit-<id>` suivi depuis un autre onglet, puis retour arrière, non testé. Comportement correct ; E2E ajouté.
- Nit, low, revue : quatre captures du diagnostic, sans rapport avec la story, dans la PR. Corrigé : celles de `main` rétablies.
- Nit, low, revue : paramètre `lang` inutilisé dans `_dated_security`. Corrigé.
- Nit, low, revue : segment gris à venir peu contrasté (1,39 en clair, 1,65 en sombre). Rejeté : décor ; l'état est écrit et les points à venir sont à 3,29 et 3,76.
- Complexité : 0 constat (listes fixes de cinq dates et douze limites).
