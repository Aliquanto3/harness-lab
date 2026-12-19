---
title: 'D4 Un nom par journal et un compteur juste'
type: 'feature'
created: '2026-12-19'
status: 'review'
---

## Intent

Constat K-10 : « Journal » désignait trois contenus (bouton de la barre du haut, journal d'événements de la séance, journal de sécurité) et le compteur de la page Sécurité ignorait les blocages des hooks sans le dire.

## Décisions

- Noms : bouton « Activité » ; « Journal des événements » ; « Journal de sécurité » ; « Journal d'audit » (voir `lexique.md`, section Journaux). en/de alignés.
- Le lien du panneau devient « Journal de sécurité complet (page Sécurité) » : il dit sa destination.
- Hooks : on ne compte pas, on l'écrit. Raison : le blocage d'un hook est une décision du harnais déjà tracée dans le journal d'audit ; l'ajouter au journal de sécurité créerait une 2e source de vérité et une nouvelle entrée à garder sans prompt ni réponse. La carte « bloqué » ajoute `d4_hooks_not_counted` (fr/en/de).

## Critères et tests

- `tests/test_lexique.py` : un nom par journal (fr/en/de), le lien dit où il mène, aucun « Journal » seul pour le bouton.
- `tests/test_hooks.py::test_d4_a_hook_block_is_not_counted_...` : compteur à 0, texte de la carte, aucune entrée du journal de sécurité ne contient le prompt ni la réponse.

## Report

- `index.html` : texte de repli de la barre (2 lignes) à aligner, test_ui_texts et test_web_app l'exigent.
- Libellés E2E : aucun ne lit « Tout le journal » ni le libellé du bouton ; les occurrences de `run_e2e.py` sont des intitulés de journal de scénario, inchangés.
