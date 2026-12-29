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
| `guardrails_on`, données personnelles ; test Presidio | `tldextract` va chercher publicsuffix.org, refusé par le garde-réseau : le garde-fou entier échouait | application | forme du domaine contrôlée sur place, sans liste (revue, passe 1) |
| `guardrails_on`, document piégé (masqué par le précédent) | Presidio lit une URL dans `faq_mots_de_passe.md` | application | un nom de fichier n'est plus une adresse, les adresses restent signalées (revue, passe 1) |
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
- `annex_language` joué après un atelier RAG (`rag_lab_decision`, `rag_lab_tree` : `run_e2e.py` les joue avant lui quel que soit l'ordre demandé) : /rag en anglais garde des textes de la course faite en français (« Coût en dollars non chiffré… », « … pendant l'étape »).
- `test_mcp_lab.py::test_a_second_tool_ends_the_workshop` : instable, non traité ici.

## Revue

### Passe 1 (2026-12-29, SHA revu ffab784e, CI non attendue, suivie par l'orchestrateur)

- Important, high (second avis, décision de l'orchestrateur) : le retrait d'`UrlRecognizer` relâchait le garde-fou. Corrigé : `_is_file_name` écarte seulement un nom qui finit par une extension de fichier courante, sans schéma, `www.` ni `@` devant, ni chemin, requête, ancre ou port derrière. Essai sur 104 fichiers de `content/` et `docs/` : 259 noms écartés, aucune adresse parmi les 45 relus. Limite : un site moldave cité nu (`exemple.md`) n'est plus signalé.
- Important, medium (second avis) : e-mail à suffixe inconnu non masqué. `tldextract` avec réseau l'écartait déjà sur main, mais un garde-fou doit préférer masquer `jean@cabinet.local`. Corrigé : forme du domaine contrôlée, sans `tldextract` ; `react@18.2.0` et `logo@2x.png` restent hors alerte.
- Important, medium (second avis) : `HF_TOKEN` et `HUGGING_FACE_HUB_TOKEN` passaient à HarnessLab en E2E. Corrigé dans `stack.py`, testé.
- Nit (second avis, medium) : `[hidden]` et `.llm-button-*`. Défaut rejeté : dans Edge, les boutons du témoin sont déjà masqués par `.llm-witness [hidden]`. Le reste du gabarit (`.button-*`, `.llm-button-*`) ne l'était pas hors du témoin, sans bouton concerné aujourd'hui : règle étendue à tout le gabarit, le test la compare au gabarit.
- Nit, low (second avis) : test « sans réseau » trop faible. Corrigé : nouveau processus, cache vide, vrai garde-réseau ; il échoue si le reconnaisseur de Presidio revient.
- Nit, low (second avis) : tests Presidio sautés en CI (extra `guardrails` absent). Signalé seulement ; la règle du nom de fichier a son test sans Presidio, joué en CI.
- Nit, low (second avis) : `run_e2e.py`. Corrigé : la réponse du film (`is-new`) reste lue par le contrôle de langue, et la raison exigée est celle de l'option cloud elle-même.
- Complexité : 0 constat.

Version 2.8.0, installation neuve sans cache `tldextract` : garde-fou en panne dès qu'un texte contient un e-mail. Même `pii.py` que main et même version de Presidio ; essai avec cache vide et garde-réseau actif : `NetworkBlocked … publicsuffix.org`. L'utilisateur voit un bandeau sous le message, « Le garde-fou Données personnelles a échoué : Hôte réseau non autorisé : publicsuffix.org. Le tour continue. » ; le texte part en clair, en mode Masquer comme Bloquer, et la panne dure jusqu'à l'arrêt de la brique.
