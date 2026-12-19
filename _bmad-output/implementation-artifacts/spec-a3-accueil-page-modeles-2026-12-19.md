---
title: 'A3 — Accueil de la page Modèles (Mo-01)'
type: 'feature'
created: '2026-12-19'
status: 'review'
---

## Intent

Un poste neuf (aucun choix dans settings.json) ouvre /diagnostic sur deux phrases d'accueil, un modèle marqué « Pour débuter », les contrôles et les filtres repliés, et « Aller au Harnais » grisé avec sa raison écrite à côté ; le bouton s'active dès qu'un modèle est actif.

## Design

- Configuration : `[models] starter` dans harness-lab.toml (fragment de nom, sans casse ni ponctuation, `qwen3-4b` par défaut, vide = aucune marque). `Config.starter_model`, `config.starter_key`.
- Python (AD-1) : `catalog.mark_starter` pose `starter: true` sur la première carte locale utilisable correspondante (`ModelCard.starter`).
- Front (diagnostic.html, script en ligne) : `firstLaunch()` = ni `selected` ni `loaded` dans /api/diagnostic ; accueil, panneau « Filtres et tri » replié (choix de l'utilisateur prioritaire), bouton et raison écrite (infobulle = même texte).
- Textes : ui.yaml `diagnostic.welcome_*` (fr, en, de).

## Reports

- Ligne « Aller au Harnais » depuis la barre : non touchée (app.js hors périmètre).

## Tests

- pytest : tests/test_starter_model.py.
- E2E à lancer : `diagnostic_accueil` (poste neuf, avant `diagnostic`) et `diagnostic` (bouton actif après activation).

## Revue

### Passe 1 (2026-12-19, SHA revu a4b46e67, CI absente)

Branche à jour sur origin/main 7d9ed253 (pas de rebase), non poussée sur consigne de l'orchestrateur : CI de branche à lire par l'orchestrateur avant fusion.

- Important · medium · second avis 1 · corrigé · `mark_starter` marquait une carte sur le nom d'une source inutilisable dès qu'une autre source l'était ; le nom d'une source ne compte plus que si elle est utilisable (le nom de la carte, celui du modèle, compte dès qu'une source l'est). Test `test_an_unusable_source_never_marks_the_card`, rouge sur l'ancien code.
- Nit · low · second avis 2 · corrigé · sans carte marquée (clé vide, inconnue, modèle absent), la 2e phrase devient `diagnostic.welcome_line2_none` (fr, en, de), qui ne cite plus de marque.
- Nit · low · second avis 3 · rejeté · un modèle cloud actif compte comme actif (décision de l'orchestrateur) ; l'accueil est alors masqué (`loaded` non nul), aucune phrase ne le contredit.
- Nit · low · second avis 4 · corrigé · « Grisé : … » décrivait le style ; devient « Pas encore disponible : … » (en, de alignés), sous-chaîne E2E « aucun modèle n'est actif » conservée.
- Nit · low · second avis 5 · rejeté · au premier lancement le panneau des contrôles reste replié même pendant les contrôles (`wanted = blocking`) : la valeur de `r.poll` ne change pas l'assertion.
- Nit · low · second avis 6 · rejeté · l'ordre est garanti : `diagnostic_accueil` précède `diagnostic` dans `SCENARIOS`, et `--only` conserve cet ordre ; dit dans la docstring.
- Complexité : 0 constat (`mark_starter` en un parcours des cartes, appelé une fois par réponse).
