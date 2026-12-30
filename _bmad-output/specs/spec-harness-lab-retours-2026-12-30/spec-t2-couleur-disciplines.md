---
title: T2 - Couleur des disciplines sur les briques et le bandeau du tiroir
status: review
lot: T
story: T2
date: 2026-12-30
---

# T2 - Couleur des disciplines sur les briques et le bandeau du tiroir

Story : entrée `T2` de `stories.yaml` ; variante A de `docs/retours-2026-12-30/maquettes.html`.

## Choix

- Contour de la ligne toujours en `--discipline`, fond `--discipline-soft` seulement si la brique est allumée. Survol, ou brique ouverte dans le tiroir : ombre de 3 px, donc aucune ligne ne grandit ni ne bouge.
- `--color-discipline-harness-soft` : `#FAE8F0` en clair, `#33192A` en sombre (valeurs de la maquette). La charte v2.1 n'a pas de fond doux pour `cat-4` : le jeton rejoint `ok-soft` parmi les couleurs propres à HarnessLab.
- `detail-drawer.js` : `tone` et `control`, facultatifs. Le nom de la discipline est lu dans `main.disciplines`, les mots de la légende. `--discipline*` vient de `app.css` : une page qui emploie `tone` doit la charger.
- `brickSwitch` construit les deux interrupteurs ; celui du bandeau reprend les `aria-describedby` de la ligne, donc les mêmes raisons. Clés de focus : `toggle:{id}` et `drawer-toggle:{id}`.
- État en un mot sous l'interrupteur du bandeau (Active, Éteinte, Indisponible), masqué sous 480 px.
- Interrupteur bloqué d'une ligne : sa pastille, presque invisible sur son fond, passe en encre douce.

## Écart à la maquette

- Le mot d'état est sous l'interrupteur, pas à côté : le tiroir fait 460 px et porte aussi « Fermer », absent de la maquette.
