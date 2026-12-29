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
- `POST /api/intentions/cloud_price` (`id`, `prices` ou rien pour « inchangé »), classe (b).
- `settings.json`, `cloud_prices.<id>` : `model`, `input`, `output`, `cache_*`, `long_prompt`, `checked`, écrit par `SettingWrite`.
- `pricing_url` dans `[[cloud.providers]]` : https obligatoire ; absent, pas de bouton.

## Règles

- `Config.cloud_models` applique les prix relevés. Une correction change l'entrée en place : moteur, séance, listes et plafond tiennent le même objet, aucun ancien prix ne reste.
- Le relevé le plus récent l'emporte ; à date égale, celui de l'utilisateur.
- Un prix enregistré invalide est ignoré en entier et dit (contrôles du poste et encadré) : négatif, nul là où le prix déclaré ne l'est pas, infini, texte, hors de 0,0001 à 10 000, champ non déclaré, autre `model`, date absente ou future. Le prix déclaré sert alors.
- `settings.json` illisible : prix déclarés, dit de la même façon, fichier jamais réécrit.

## Acceptation

| Critère | Vérification |
|---|---|
| « Le prix n'a pas changé » après 61 jours : date du jour, hors de la liste, relance comprise | `test_the_same_price_61_days_later_is_dated_today_and_leaves_the_list_for_good`, E2E `priced_estimate` |
| Prix corrigé : le tour emploie le nouveau prix | `test_a_corrected_price_counts_at_the_next_turn_without_reloading_the_model`, E2E `priced_estimate` |
| Saisie négative ou vide : refusée avec sa raison, ancien prix gardé | `test_an_invalid_price_is_refused_with_its_reason_and_nothing_changes`, E2E `priced_estimate` |

## Reports

- Un prix corrigé reste modifiable dans l'encadré jusqu'au rechargement de la page. Ensuite, seulement dans `settings.json`, jusqu'à la prochaine alerte.
- Prix livrés à relire : le 2026-12-29, la page de Groq donne 0,33 $ / 0,71 $ pour gpt-oss-120b (0,15 $ / 0,60 $ déclarés) ; celle d'OpenAI donne à gpt-6-luna un palier long et un prix d'écriture du cache, non déclarés.
- Les prix d'une liste de fournisseur (OpenRouter) viennent de cette liste, datée de sa lecture : ils ne se corrigent pas ici.
