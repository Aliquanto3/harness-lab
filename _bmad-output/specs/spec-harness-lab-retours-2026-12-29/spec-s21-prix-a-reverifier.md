---
title: S21 - « Prix à revérifier », expliqué et corrigeable
status: review
lot: S
story: S21
date: 2026-12-29
---

# S21 - « Prix à revérifier », expliqué et corrigeable

Story : entrée `S21` de `stories.yaml`. Maquette : page Modèles, encadré des prix.

## Fait

- L'encadré `#g3-price-alerts` dit pourquoi ces prix sont listés et propose, par modèle, « Ouvrir la page de tarifs », « Le prix n'a pas changé » et « Corriger le prix ». Ouvert, il prend une ligne sous les onglets au lieu de flotter.
- Les lignes passent par `patchList` : un prix tapé, le focus et le formulaire ouvert survivent à un redessin.
- Le formulaire reprend les prix déclarés du modèle (entrée, sortie, cache, palier long), en dollars par million de tokens, virgule ou point.
- `POST /api/intentions/cloud_price` (`id`, `prices` ou rien pour « inchangé », `confirmed`, `shipped`), classe (b).
- `settings.json`, `cloud_prices.<id>` : `model`, `input`, `output`, `cache_*`, `long_prompt`, `checked`, écrit par `SettingWrite`.
- `pricing_url` dans `[[cloud.providers]]` : https obligatoire ; absent, pas de bouton.

## Règles

- `Config.cloud_models` applique les prix relevés. Une correction change l'entrée en place : moteur, séance, listes et plafond tiennent le même objet, aucun ancien prix ne reste.
- Le relevé le plus récent l'emporte ; à date égale, celui de l'utilisateur.
- Un prix enregistré invalide est ignoré en entier et dit (contrôles du poste et encadré) : négatif, nul là où le prix déclaré ne l'est pas, infini, texte, hors de 0,0001 à 10 000, champ non déclaré, autre `model`, date absente ou future. Le prix déclaré sert alors.
- `settings.json` illisible : prix déclarés, dit de la même façon, fichier jamais réécrit.
- Un prix saisi au moins dix fois plus bas ou plus haut que celui en vigueur n'est pas enregistré : la réponse porte `confirm_texts` (ancien → nouveau, par champ) ; il l'est avec `confirmed`.
- Les prix corrigés sur ce poste restent dans une liste repliée du même encadré, modifiables, avec « Revenir au prix livré » (`shipped` : l'entrée quitte `cloud_prices`).

## Acceptation

| Critère | Vérification |
|---|---|
| « Le prix n'a pas changé » après 61 jours : date du jour, hors de la liste, relance comprise | `test_the_same_price_61_days_later_is_dated_today_and_leaves_the_list_for_good`, E2E `priced_estimate` |
| Prix corrigé : le tour emploie le nouveau prix | `test_a_corrected_price_counts_at_the_next_turn_without_reloading_the_model`, E2E `priced_estimate` |
| Saisie négative ou vide : refusée avec sa raison, ancien prix gardé | `test_an_invalid_price_is_refused_with_its_reason_and_nothing_changes`, E2E `priced_estimate` |

## Reports

- Prix livrés à relire : le 2026-12-29, la page d'OpenAI donne à gpt-6-luna un palier long et un prix d'écriture du cache, non déclarés.
- Les prix d'une liste de fournisseur (OpenRouter) viennent de cette liste, datée de sa lecture : ils ne se corrigent pas ici.

## Revue

### Passe 1 (2026-12-29, SHA revu 0e616164)

CI de la tête précédente rouge à l'arrivée (quart 4, Ubuntu et Windows : `test_web_tokens.py`, tailles en `rem` dans `diagnostic.css`), corrigée dans cette passe ; la CI du SHA poussé reste à lire par l'orchestrateur.

- Important, medium, CI : trois tailles en `rem` dans `diagnostic.css`. Corrigé (`ch`).
- Important, medium, second avis 1 : un prix environ cent fois trop bas passait sans rien dire et neutralisait le plafond. Corrigé : confirmation à partir d'un facteur dix, ancien et nouveau prix montrés ; modifier la saisie retire la demande.
- Important, medium, second avis 2 : après rechargement, un prix mal corrigé ne se reprenait que dans `settings.json`. Corrigé : liste « Prix corrigés sur ce poste (n) » et « Revenir au prix livré ».
- Important, medium, prix livré : Groq `openai/gpt-oss-120b` à 0,15 / 0,60 $, deux fois trop bas à l'entrée. Corrigé à 0,33 / 0,71 $, cache lu 0,17 $, relevé du 2026-12-29 sur la page du modèle ; entrée et sortie confirmées par la page des modèles.
- Nit, low, second avis 3 : prix de cache ou de palier gardés avec la nouvelle date. Rejeté : le formulaire exige tous les champs déclarés ; seul un `settings.json` écrit à la main peut en omettre, et le prix déclaré sert alors.
- Nit, low, second avis 4 : date future après un changement d'horloge. Rejeté : au-delà d'un jour, le prix est ignoré, la raison est dite et le prix déclaré sert.
- Nit, low, second avis 5 : `date.today()` dans `config.py`. Rejeté : `Config` n'a pas de `_today()` (il est à `DiagnosticSession`, pour les tests) ; en service, les deux donnent le même jour.
- Nit, low, second avis 6 : simulation d'un module interne. Rejeté ici (Pre-existing) : les tests de la story n'en ajoutent pas ; ils passent par `_app` de `test_cloud.py`, déjà présent, qui neutralise la découverte des serveurs locaux et le test réseau. Un test pose à la main l'état « tour en cours ».
- Vérifié : la virgule décimale est acceptée (« 0,33 », « 3,0 »), le point aussi.
- Complexité : 0 constat.
