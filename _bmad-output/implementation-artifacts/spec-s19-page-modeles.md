---
title: 'S19 : page Modèles, grands onglets et tiroir des LLM'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Rendre visibles les deux types de modèles, sortir le détail des cartes et donner une seule carte à un même fichier (`stories.yaml`, S19).

## Cas où le regroupement échouait

Relevés sur un poste de 19 modèles Ollama, puis écrits en tests avant tout changement (`test_model_cards.py`).

- `_same_file` groupe bien le blob d'Ollama et le modèle qu'Ollama en sert : c'est le nom qui était faux (« Source », `2B_dequant_qat_it_hf`, un condensat).
- Une copie du fichier (dossier des modèles, Hugging Face, LM Studio) restait à part quand l'en-tête n'a pas `general.basename`, ce qui est fréquent, ou quand Ollama seul nomme la quantification (`Q1_0`) ou répond « unknown ».
- Un lien physique : `realpath` ne le reconnaît pas.

## Réalisation

- `models/catalog.py` : règles `_same_inode` et `_same_content` (16 fenêtres de 4 Ko, lues seulement entre fichiers de même taille, gardées par chemin, taille et date). Deux fichiers de même en-tête aux poids différents restent séparés. `_card_name` : nom d'Ollama si toutes les sources sont à lui, sinon nom de l'en-tête s'il est lisible, sinon Ollama, sinon le fichier. `default_value` et `default_reason_text` : HarnessLab s'il lit le fichier, sinon le serveur, avec la raison.
- `diagnostic.html` : une carte ouvre `detail-drawer.js`. Le détail affiché est corrigé en place (`detailItem`), jamais redessiné : clé en cours de saisie, menu ouvert et chemin déplié tiennent. `#models-activity` dit le choix ou le test en cours, puis son issue, tiroir fermé.
- Onglets dans `.page-head`, contrôles et « Aller au Harnais » sur une ligne : les 16 cartes de CA9 tiennent toujours à 1600 x 900.
- Le calcul du repère de poids, qui n'était qu'en infobulle, est dans le résumé et dans le détail.

## Points d'accroche

- S20 : `openDetail` depuis `other-models.js` ; le tiroir se ferme au changement d'onglet (événement `models-tab`). La clé : `POST /api/intentions/set_provider_key` avec `provider: "openrouter"`.
- S21 : `#g3-price-alerts`, inchangé, dans `.page-head`, rempli par `paint()` à chaque réponse de `/api/diagnostic` ; ses lignes sont recréées à chaque passage, un champ de saisie devra donc passer par `patchList`.

## Vérification

- Tests : `test_model_cards.py`, `test_model_catalog.py`, `test_starter_model.py`, `test_web_app.py`, `test_ui_texts.py`.
- E2E : `diagnostic_accueil`, `diagnostic`, `model_catalog`, `cloud_catalog`, `local_server`, `model_switch`, `context_window`, `other_models`, `finitions_communes`, `themes`, `projection_pages`, `clavier_lecteur`, `annex_language`.
- Déjà en échec sur `main` : `model_catalog` (groupe « Réseau · Qwen » absent de la liste attendue) et `finitions_communes` (panneau des briques en projection).

## Reports

- `other_models`, contrôle J4 « téléchargement échoué » : un échec sur quatre passages, cause non cherchée.
