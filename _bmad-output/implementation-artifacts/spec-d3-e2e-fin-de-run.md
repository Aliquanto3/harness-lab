---
title: 'E2E rouges après le run B1–B4, C1–C6, D1, D2 (D3)'
type: 'bugfix'
created: '2026-12-19'
status: 'review'
baseline_revision: 'c7d224d7'
---

# E2E rouges après le run (D3)

Passe complète des 86 scénarios sur main (c7d224d7), par tranches de 6. Chaque échec rejoué
seul sur main, puis sur une référence d'avant le run : `14b2e321` (2.2.0 + #186). La 2.2.0 nue
(`02edf7cc`) ne sert pas de référence : son faux fournisseur ne reconnaît pas la sonde « Test de
connexion », aucun modèle ne devient actif et tous les scénarios échouent.

## Tri

| Scénario | Classe | Cause | Correction |
|---|---|---|---|
| native_tools (E031) | R (C2) | `cloud_catalog_updated` sans résumé dans `eventSummary` | produit : résumé « fournisseur · n modèles » ou raison de l'échec ; `common.count.model` fr/en/de |
| security_page | R (C6) | l'attente compte 6 flux, mais la pile E2E déclare 2 fournisseurs factices de plus (C5b), dont un relais public sans clé | scénario : 8 flux, les 2 factices nommés, 2 « sans clé ni donnée » |
| bar_journal (1272 px) | R (C4) | la référence débordait déjà de 11 px (barre commune, corrigée par D2) ; sur main, c'est le compte « n modèles au dernier diagnostic », en `nowrap` sur la ligne des filtres (C4), qui déborde de 245 px | produit : la bande des filtres peut passer à la ligne à partir de 1200 px ; le compte descend alors sous les filtres, aligné à droite ; à 1600 px, tout reste sur une ligne (contrôle C4 tenu) |
| rag_lab, rag_lab_views, _query, _diagnosis, _tree, _chunking, _context, _decision, _no_index, _graphrag, _raptor_crag, _evaluate, _mcp | F (découpage) | ces scénarios supposent `rag` et `rag_rerank` (fichiers des faux modèles téléchargés), et `rag_lab_views` suppose `rag_lab`, dans la même pile ; le découpage par 6 les a séparés (C5b a ajouté `cloud_catalog` en tête, ce qui a décalé les tranches) | aucune : passent avec leurs prérequis dans le même appel |
| native_tools (`--color-produced-soft`) | P | identique sur la référence | — |
| harness_map (style des boutons) | P | identique sur la référence | — |
| llm_screen (légende des couleurs, étape 6) | P | identique sur la référence ; le contrôle à 1366 × 768 passe rejoué seul (F) | — |
| ui_language (de, 1600 × 1000, projection) | P | échoue aussi sur la référence, avec 3 échecs de plus à 1280 px que D2 a corrigés | — |
| linked_view (zoom 150 %, projection) | P | la référence déborde davantage (237 px contre 105 px) | — |

## Reports

- Rendre les prérequis des scénarios rag_lab* explicites dans `run_e2e.py` (lancés d'office, ou
  un avertissement si `--only` les omet), pour que le découpage par tranches reste sûr.
- Les échecs P ci-dessus restent à traiter, chacun dans sa propre story.

## Revue

### Passe 1 (2026-12-19, SHA revu 1b55407d, CI absente : worktree local, pas de push)

- Nit, low, second avis : résumé `cloud_catalog_updated` affichait `provider_id` : corrigé, `provider_name` ajouté au payload (sans clé) et affiché.
- Nit, low, second avis : `error_text` en français quelle que soit la langue : reporté (le payload ne porte que le texte masqué, pas de `Message` ; refonte hors D3).
- Nit, low, second avis : commentaire CSS F12 contredit par D3 : réécrit.
- Nit, low, second avis : « 0 modèle » au singulier en fr : rejeté (règle CLDR).
- CA9 et bar_journal rejoués : voir rapport.
