---
title: T1 - Options d'une brique éteinte lisibles dans le tiroir
status: review
lot: T
story: T1
date: 2026-12-30
---

# T1 - Options d'une brique éteinte lisibles dans le tiroir

Story : entrée `T1` de `stories.yaml`.

## Revue

### Passe 1 (2026-12-30, SHA revu 20ad00d5, CI verte)

- Important, medium, revue, corrigé : en sombre, l'anneau de focus de « Activer » était celui du navigateur, noir sur fond presque noir, donc invisible au clavier. `.brick-edit:focus-visible` emploie `--color-focus` ; l'E2E `bare_llm` atteint le bouton par Tab et compare l'anneau. Le défaut touchait déjà les autres boutons `.brick-edit`, corrigés par la même règle.
- Nit, low, second avis, corrigé : `EXPERIENCE.md`, carte de brique, décrivait encore la raison au survol et l'ancienne phrase.
- Nit, low, second avis, corrigé : les vérifications E2E du tiroir affirment d'abord que la brique est éteinte.
- Nit, low, second avis, rejeté : « Activer » en anglais et en allemand ; vérifié à l'écran (tiroir à 460 et 390 px, deux lignes au plus, bouton entier, brique allumée), même code dans les trois langues, clés comparées par `test_i18n.py`.
- Nit, low, second avis, rejeté : `changes/T1.md` a le format des fragments du lot S.
- Nit, low, dev, rejeté : brique indisponible sans raison ; `_availability` donne toujours une raison avec `False`, la branche n'est qu'un repli.
- Vérifié, sans défaut : « Activer » MCP et RAG (phrase partie, focus sur la première option) ; pendant un tour, l'intention est acceptée (AD-3) et l'état reste cohérent ; sur une erreur 500, la phrase et le bouton reviennent, le focus reste sur la première option, inerte et décrite ; une brique dont la dépendance manque est indisponible, donc sans bouton.
- Complexité : 0 constat.
