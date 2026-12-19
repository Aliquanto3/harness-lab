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
