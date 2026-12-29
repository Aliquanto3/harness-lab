---
title: Z3 - Échecs E2E et pytest présents sur main
status: review
story: Z3
date: 2026-12-29
---

# Z3 - Échecs E2E et pytest présents sur main

| Échec | Cause | Qui avait tort | Correction |
|---|---|---|---|
| `model_catalog`, groupes du sélecteur | I15 ajoute un modèle Qwen chez Scaleway | vérification | « Réseau · Qwen (Alibaba) » attendu à sa place |
| `cache_module` | E1 : module à 30 min, `cache_expiry` en annexe | vérification | durée, trois scénarios et annexe exacts |
| `guardrails_on`, données personnelles ; test Presidio | `tldextract` va chercher publicsuffix.org, refusé par le garde-réseau : le garde-fou entier échouait | application | copie livrée de la liste, sans cache |
| `guardrails_on`, document piégé (masqué par le précédent) | Presidio lit une URL dans `faq_mots_de_passe.md` | application | reconnaisseur d'URL retiré |
| `finitions_communes`, panneau des briques | textes `sr-only` (S17) comptés comme coupés | vérification | `sr-only` écarté |
| `barre_du_bas`, `scenario_changed` | la première option est un parcours (`journey:full`) | vérification | première option qui est un scénario |
| `barre_du_bas`, raison de ‹ (masqué par le précédent) | une brique défilée hors du panneau comptée comme recouverte | vérification | rectangle coupé par les ancêtres à défilement |
| `annex_language`, « France » | tokens de la phrase mesurée (S9), en français par nature | vérification | `.llm-transfo-token` et les tokens d’exemple de l’Entrée (S5) écartés |
| `rag_lab_tree`, bouton OTLP | `display: inline-flex` l'emporte sur `hidden` | application | règle `[hidden]` dans `pages.css` |
| `rag_lab_decision`, option cloud sans clé | la raison n'est écrite que sur la ligne sélectionnée | vérification | ligne cliquée, option grisée et raison exigées |
| même contrôle, selon le poste | les clés du poste entraient dans HarnessLab (contrôle sauté avec une clé) | poste | `stack.py` retire les variables de clé de `harness-lab.toml` |
| `test_public_server_discovery_…` | le faux serveur répond avant le contrôle « pas encore contacté » | test | réponse retenue (PR 352) |
| `test_compression_variants` (CI) | tour lancé avant le chargement du nouveau compresseur | test | `session.join()` (PR 352) |
| `test_list_during_a_tool_call_…` (CI) | « listing » dit avant que `resources/list` soit tracé | test | attente de son départ (PR 352) |

`reload_and_reset` (jauge de 155 à 230 px) : non reproduit (300 px avant et après), aucune correction.

## Reports

- Un tour envoyé pendant le chargement d'un compresseur part sans compression : la carte dit « Chargement », le tour ne le redit pas. Choix d'origine (story 20), inchangé.
- `annex_language` joué juste après `rag_lab_decision` : /rag en anglais garde « Coût en dollars non chiffré… » de la course faite en français.
