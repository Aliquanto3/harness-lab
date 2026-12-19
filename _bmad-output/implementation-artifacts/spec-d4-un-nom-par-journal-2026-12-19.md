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
- docs/guide.md:29 : lien « Page Sécurité et bouton Journal » à renommer en « bouton Activité » par la story B6 (l'ancre ancienne reste valide grâce à une ancre HTML dans docs/securite.md, à retirer par B6).

## Revue

### Passe 1 (2026-12-19, SHA revu 6f61eb90, CI absente)

- Nit→Important, medium, second avis : docs/securite.md décrivait encore le bouton « Journal » et « Tout le journal » : corrigé (« Activité », lien « Journal de sécurité (page Sécurité) », mention des appels de modèle).
- Nit, low, second avis : titre et ancres « bouton Journal » de docs/securite.md : renommés « bouton Activité », ancienne ancre conservée (guide.md:29, B6).
- Nit, low, second avis : commentaires « Journal » dans bar.js, app.js, llm.js, mcp.js, rag.js : rejeté, de simples commentaires, app.js est à D2 et les scripts n'ont pas à bouger pour cela.
- Important, low, second avis : le lien du panneau « Activité » (qui liste aussi les appels de modèle) disait « Journal de sécurité complet » alors que la page Sécurité ne montre que les décisions de sécurité : libellé « Journal de sécurité (page Sécurité) » / « Security journal (Security page) » / « Sicherheitsprotokoll (Seite Sicherheit) » ; six replis HTML et lexique alignés.
- Vérifié : TOP_BAR_OK accepte déjà « Activité » / « Activity » / « Aktivität » ; ligne « Barre du haut » du lexique corrigée (« Dépense » et « Activité »).
