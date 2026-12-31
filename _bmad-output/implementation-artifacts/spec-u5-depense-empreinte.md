---
title: 'U5 : coût et empreinte de la séance, tableau commun à pictogrammes'
type: 'feature'
created: '2026-12-31'
status: 'review'
---

## Eau : vérifiée en premier

Calcul d'essai hors réseau (`llm_impacts`, trois modèles, trois zones) : `wcf` porte `unit = "L"`, une valeur seule (Mistral) ou une fourchette (Gemini, Claude). Il est égal à celui de la phase d'usage ; la phase de fabrication n'en a pas. L'eau est donc affichée pour le cloud. Si une version d'EcoLogits change l'unité, l'eau n'est plus affichée (`greenops._litres`).

## Ce qui change

| Point | Choix |
|---|---|
| Serveur, un appel | `model_call_ended` et `llm_generation_ended` portent `hosting` (`network`, `local`) et `water_l_min/max` ; `turn_ended` et la fin du sous-agent, `water_l_*` et `unmeasured_calls` |
| Serveur, la séance | `consumption_updated.footprint.{network,local}` : appels, appels mesurés, durée, sommes min et max (`null` si rien n'est mesuré), raison du dernier appel non mesuré, extra manquant. Les champs à plat restent |
| Mesure à 0 | un appel trop court pour CodeCarbon (énergie 0) compte comme non mesuré |
| `static/footprint-table.js` | `footprintTable({ columns, rows, label })`, `footprintRows(measures)`, `footprintNotes(measures)`, `footprintLines(measure)` ; format écrit en tête du fichier |
| Bouton | coût, carbone, « (partiel) » (caché sous 1200 px, 1400 px en projection, 1500 px en allemand ; gardé dans le nom et l'infobulle) ; « CO₂e non mesuré » sans aucune mesure |
| Panneau | tableau, ce que couvrent les chiffres, appels non mesurés avec leur raison et « Installer » (`install_extra`, `greenops`) ; il défile en lui-même quand la fenêtre est basse |
| Ailleurs | carbone sur sa ligne : corps de l'appel, sous-agent, Activité, Atelier LLM, coûts du RAG, mémo ; à part dans l'en-tête du tour |

## Reports

- Lignes du journal technique (volet Journal) : électricité et carbone y restent dans la même ligne de texte.
- Atelier LLM : lignes à pictogrammes ici ; le tableau y vient avec U9 et U10.
- Un appel à l'API de décision du RAG sans coût rendu n'est compté nulle part (comportement antérieur) ; avec un coût, il compte comme non mesuré.

## Vérifications

- Tests ciblés : serveur et empreinte 1080 réussis ; pages, catalogue, langues et gardes 7957 réussis ; après fusion de `main`, 597 réussis (sous-ensemble).
- E2E sous Edge : `bar_footprint`, `ui_language`, `raisons_grisees`, `linked_view`, `h5`, `barre_du_bas`, `gemini_shape`, `local_server`, `priced_estimate`, `bar_panels`, `bar_journal`, `cache_bilan`, `llm_screen`, `llm_structured`, `rag`, `rag_rerank`, `rag_lab_mcp`. Verts au dernier passage de chacun ; `llm_screen` a échoué une fois sur une route de test laissée par `priced_estimate`, vert rejoué sans lui.
- Bouton : le coût et le carbone ne sont jamais coupés de 840 à 1920 px. Cèdent d'abord « (partiel) », puis, en allemand sous 1500 px, le mot « Ausgaben » ; sous 1100 px, le carbone passe sous le coût.
