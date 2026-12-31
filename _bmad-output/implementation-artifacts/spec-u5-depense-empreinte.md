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
| Bouton | coût, carbone, « * » à toutes les largeurs si le total est partiel ou mêle cloud et local, « (partiel) » (caché sous 1240 px, 1440 px en projection, 1500 px en allemand ; gardé dans le nom et l'infobulle) ; « CO₂e non mesuré » sans aucune mesure |
| Panneau | tableau, ce que couvrent les chiffres, appels non mesurés avec leur raison et « Installer » (`install_extra`, `greenops`) ; il défile en lui-même quand la fenêtre est basse |
| Ailleurs | carbone sur sa ligne : corps de l'appel, sous-agent, Activité, Atelier LLM, coûts du RAG, mémo ; à part dans l'en-tête du tour |

## Reports

- Lignes du journal technique (volet Journal) : électricité et carbone y restent dans la même ligne de texte.
- Atelier LLM : lignes à pictogrammes ici ; le tableau y vient avec U9 et U10.
- Un appel à l'API de décision du RAG sans coût rendu n'est compté nulle part (comportement antérieur) ; avec un coût, il compte comme non mesuré.

## Vérifications

- Tests ciblés : serveur et empreinte 1080 réussis ; pages, catalogue, langues et gardes 7957 réussis ; après fusion de `main`, 597 réussis (sous-ensemble).
- E2E sous Edge : `bar_footprint`, `ui_language`, `raisons_grisees`, `linked_view`, `h5`, `barre_du_bas`, `gemini_shape`, `local_server`, `priced_estimate`, `bar_panels`, `bar_journal`, `cache_bilan`, `llm_screen`, `llm_structured`, `rag`, `rag_rerank`, `rag_lab_mcp`. Verts au dernier passage de chacun ; `llm_screen` a échoué une fois sur une route de test laissée par `priced_estimate`, vert rejoué sans lui.
- Bouton : le coût et le carbone ne sont jamais coupés de 768 à 1920 px (sous 840 px, les boutons passent sur une seconde ligne s'il le faut). Cèdent d'abord « (partiel) », puis, en allemand sous 1500 px, le mot « Ausgaben » ; sous 1100 px, le carbone passe sous le coût.

## Revue

### Passe 1 (2026-12-31, SHA revu 08bf397f, CI verte)

- Important, medium, second avis : le bouton additionnait cloud et local sans signe à l'écran. Corrigé : « * » après le carbone, « cloud et local additionnés » dans le nom accessible, phrase précédée de « * » dans l'infobulle et le panneau (`bar_footprint`).
- Important, medium, second avis : sous 1200 px, un total partiel n'était plus annoncé. Corrigé par le même signe, contrôlé sur six pages de 360 à 1600 px.
- Important, medium, relecteur : à 768 px, coût et carbone coupés de 37 à 55 px, au repos et pendant un tour, volet lié et modèle distant ; l'E2E excluait cette largeur. Corrigé : seconde ligne sous 840 px quand « Dépense » est affichée ; 768 px entre dans `ui_language` et `raisons_grisees`.
- Important, medium, relecteur : en projection, total coupé juste au-dessus de 1600 px (1620 px : 20 px en français, 29 px en allemand). Corrigé : barre resserrée jusqu'à 1760 px.
- Nit, low, second avis : « partiel » de l'eau fondé sur l'énergie. Corrigé (`water_measured`), testé.
- Nit, low, second avis : `price_unknown` ignoré à côté d'un montant. Corrigé : « 0,02 $ (partiel) », testé.
- Nit, low, second avis : doublures du module d'empreinte dans `test_llm_around.py`. Corrigé : le vrai module est exécuté, les lignes « non mesuré » et leur raison sont vérifiées.
- Nit, low, second avis : contrôle de `_gemini_footprint` assoupli. Corrigé : un nombre et son unité exigés pour Wh, g CO₂e et L.
- Nit, low, second avis : `llm_screen` après `priced_estimate`. Cause : `page.unroute` retire la route pendant que sa fonction attend encore `route.fetch()` ; l'erreur sort au premier appel du scénario suivant (reproduit hors de l'application). Corrigé : `unroute_all(behavior="wait")` dans `priced_estimate` et `bar_footprint`.
- Rejeté, low, second avis : mélange dans l'en-tête du tour. Un tour n'a qu'un modèle actif, sous-agent compris (AD-11), et le modèle ne change qu'au repos : ses sommes ne mêlent jamais les deux.
- Vérifiés sans défaut : fourchettes, énergie à 0, eau en litres, « Installer » (aucune requête avant le clic, refus dit, offre retirée ou motif montré à la fin), nombres en fr, en et de. L'installation réelle de CodeCarbon n'a pas été jouée.
- Complexité : 0 constat (sommes en O(1) par appel).

Proposé pour REVIEW.md : « E2E : une route dont la fonction appelle `route.fetch()` se retire par `page.unroute_all(behavior="wait")`, jamais par `page.unroute` seul. »
