---
story: S27
title: 'Sécurité : cinq sous-onglets'
type: 'feature'
created: '2026-12-29'
status: review
---

# S27 : la page Sécurité en sous-onglets

Source : S27 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/stories.yaml`.

## Rangement (page de la 2.8.0 → onglet)

| Partie | Onglet |
|---|---|
| Bloc « à remplir » et son bouton | `#agent` : une ligne (`#sec-fill`), et le bouton du premier scénario ; plus rien de grisé |
| Cartes-questions, trio létal | `#agent` |
| Chemin d'un message | `#controls` : une étape choisie montre son réglage dans `#sec-step` |
| Matrice, ses filtres, sa légende, « Régler dans MCP » | `#controls`, étape « Règle de l'outil » |
| Contrôles actifs (8 lignes) | `#controls` |
| Journal, filtres, CSV | `#journal` |
| Repères (AI Act, OWASP), 12 limites | `#limits` |
| Titre, légende « Ce qui se clique » | hors onglets, toujours visibles |

Textes retirés : « Rien à montrer pour l'instant » (les cartes montrent leur 0), « Lancer ce scénario » (devenu « Ouvrir dans Harnais ») et deux libellés de lien des étapes. Les phrases passées dans « À faire / À retenir » ne sont plus répétées dessous.

## Décisions

- Adresses : `setTab` écrit `#<onglet>`. `goTo(<id>)` ouvre l'onglet, puis l'étape, avant de défiler. Toute ancre d'une section (`#h-sec-journal`…) ouvre son onglet. Une ancre inconnue laisse l'onglet affiché.
- « Journal de sécurité » du bouton Activité mène à `/security#journal` sur les six pages.
- `scenario_results` gagne `module_number`, `module_text` (rang et titre du module dans `program`) et, par règle, `reason_text` (raison du dernier blocage, celle du journal).
- « Joué, rien bloqué » dit : si un envoi allait sortir, c'est la démonstration qui l'a retenu, et en vrai il serait parti. Au conditionnel, car un tour peut n'avoir demandé aucun envoi. La phrase suit aussi un blocage sans refus d'appel (H1 seul).
- Résultats relus au retour (`focus`, `pageshow`, `visibilitychange`) ; seule la dernière réponse est affichée.

## Écarts à la maquette

- « À retenir » de l'onglet 1 ajoute « et votre refus » : le scénario 1 est arrêté par H1 et par l'utilisateur.
- « À faire » du journal cite « Bloqué » et « Refusé » : H1 bloque, l'utilisateur refuse.

## Points d'accroche

- S28 : retirer `hidden` de `#sec-tab-rag`, remplir `#sec-panel-rag` ; numéros, flèches et `#rag` suivent. Nom de l'onglet : `security.tabs.rag`. Encadré : `fillTaskBox` dans `setupTabs`. À réaligner : `test_the_rag_tab_waits_hidden_and_the_others_follow_the_addresses`, l'E2E `_security_tabs` et les « 3 Le journal », les numéros de `docs/securite.md`.
- S29 : `renderLandmarks` et `renderLimits`, dans `#sec-panel-limits` (`#sec-landmarks`, puis `#sec-limits`).
