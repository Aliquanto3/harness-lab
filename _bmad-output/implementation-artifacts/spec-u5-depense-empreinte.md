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
| Bouton | coût, carbone, « (partiel) » (caché sous 1200 px, gardé dans le nom et l'infobulle) ; « CO₂e non mesuré » sans aucune mesure |
| Panneau | tableau, ce que couvrent les chiffres, appels non mesurés avec leur raison et « Installer » (`install_extra`, `greenops`) ; il défile en lui-même quand la fenêtre est basse |
| Ailleurs | carbone sur sa ligne : corps de l'appel, sous-agent, Activité, Atelier LLM, coûts du RAG, mémo ; à part dans l'en-tête du tour |

## Reports

- Lignes du journal technique (volet Journal) : électricité et carbone y restent dans la même ligne de texte.
- Atelier LLM : lignes à pictogrammes ici ; le tableau y vient avec U9 et U10.
- Un appel à l'API de décision du RAG sans coût rendu n'est compté nulle part (comportement antérieur) ; avec un coût, il compte comme non mesuré.
