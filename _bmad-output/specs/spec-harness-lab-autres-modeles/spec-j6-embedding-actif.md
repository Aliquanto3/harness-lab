---
id: SPEC-J6-embedding-actif
status: review
story: J6 (lot J, cadrage AM-6, § 2 ligne Embedding) ; dépend de J5 (mécanisme `active_models`, `select_other_model`, `_active_unsaved`) ; contrat 3 du SPEC ; D1 A
---

# J6 : embedding actif et reconstruction de l'index

## Objectif
Depuis l'onglet « Autres modèles », l'apprenant rend actif un autre embedding GGUF pour la brique RAG ([rag.embedding] ou [[rag_lab.embeddings]] ; fastembed exclu, atelier seulement). Il lit d'abord la conséquence chiffrée, puis reconstruit l'index depuis la même carte. Les index et caches de l'atelier ne changent pas.

## Contrat (J5 étendu)
- `POST /api/intentions/select_other_model` `{category: "embedding", id}` : `Literal` élargi, `ACTIVABLE_CATEGORIES = ("reranking", "embedding")`. Candidats : `active_models.embedding_candidates(cfg)` (`[rag.embedding]` puis `[[rag_lab.embeddings]]`) ; un id fastembed ou inconnu donne 422.
- Même garde que J5 : `idle` seulement (409 avec la raison), fichiers absents (409 `other_models.active.absent`), budget contrôlé comme un remplacement de l'embedding courant (slot `EMBEDDING`, `budget_refusal` généralisé). En cas de refus chiffré, l'ancien reste actif et rien n'est écrit. Même id : 200 sans effet.
- Bascule sous `_lock` : `_rag_model` = nouveau, l'embedder chargé est détaché puis fermé hors verrou, `active_models.record("embedding", id, _active_unsaved)`, puis `_rag_refresh()` : l'index devient `other_model` (règle existante `_rag_index_mismatch`, aucun code neuf) et la brique est indisponible. `_load_rag` lit `resolve_embedding(cfg, _active_unsaved)` (même forme que `resolve_reranker`, valeur périmée : retour au toml avec avertissement, J5 Q4).
- Réponse 200 `{category, id, active: true, message_text}`. La page relit `GET /api/other_models`.

## La carte avant confirmation (registre)
`OtherModel` gagne `consequence_text` (facultatif, `null` hors embedding ; à ajouter au contrat 1), calculé côté serveur dans `models/other_models.py` (textes `other_models.embedding.*`) : « La brique RAG sera indisponible jusqu'à la reconstruction de l'index. Dimensions : 384 → 1024 » (ou « restent 384 », cas Granite → e5). « Reconstruction estimée : environ 40 s (73 extraits du corpus français × 0,55 s mesurées lors de la dernière construction). » Le gabarit de J5 (`om-confirm`) affiche ce texte à la place du texte fixe quand il est présent.

## D'où vient la durée
`N` = `len(chunk_corpus(content, rag_chunk_max_chars, langue de la séance))` (73 extraits en fr, 65 en en et 78 en de, lus dans les index livrés). Vitesse par extrait, dans cet ordre :
1. mesurée : `built_ms / meta.chunks` de la dernière construction de la brique **par ce modèle**. Le fichier `.cost.json` voisin de l'index garde déjà `built_ms` (StageCost `embedding`) ; les deux valeurs sont lues ensemble seulement si `meta.embedding_model_id` est ce modèle ;
2. déclarée : `measured_ms_per_chunk` (champ facultatif neuf, entier > 0, validé dans `config.py` comme `measured_rss_mb`) dans `[rag.embedding]` et chaque `[[rag_lab.embeddings]]` ;
3. ni l'un ni l'autre : « N extraits ; durée inconnue : ce modèle n'a jamais construit d'index sur ce poste. » Le texte reste factuel, sans estimation inventée (voir Q3).

## Enchaînement « Rendre actif → Reconstruire »
Après la réponse 200, la carte de l'onglet montre « Reconstruire l'index » (même intention `build_rag_index`, même état `index_build`, progression et « Arrêter » repris de la carte RAG, `/api/state`). La carte RAG du Harnais montre sa raison `other_model` et son bouton existant. Une fois l'index construit, la brique se recharge avec le nouveau modèle (`_rag_caught_up`). La trace `rag.retriever` et le nœud d'architecture nomment l'id actif.

## Cas d'erreur
| Cas | Modèle actif | Index |
|---|---|---|
| budget refusé à l'activation | l'ancien, rien d'écrit | inchangé |
| fichier absent | l'ancien (409) | inchangé |
| fichier abîmé (sha256) : vu au build | le nouveau reste actif ; le build échoue avec la raison (`session.build.failed`) | l'ancien est gardé (`write_index` passe par `.tmp` puis `os.replace`) |
| reconstruction arrêtée | le nouveau | ancien gardé (`BuildCancelled` avant écriture) |
| reconstruction en échec ou budget refusé au build | le nouveau | ancien gardé |
| écriture de `settings.json` impossible | le nouveau pour la séance (`_active_unsaved`), message « non enregistré » | inchangé |
Dans chaque cas où l'ancien index est gardé, rendre l'ancien modèle actif rend la brique disponible tout de suite, sans reconstruction (voir Q1 et Q2).

## Pas touché
L'atelier RAG (D1 A) : ses options `[[rag_lab.embeddings]]`, fastembed et ses caches par identité de modèle (`_rag_lab_identity`) restent valides. Son option « declared » garde le modèle du toml (`_declared_rag_model`, sur le modèle de `_declared_rerank_model`) : `_rag_lab_catalog`, `_rag_lab_embedder`, `_rag_lab_identity` ; voir Q4. Les cibles `download_model` ne changent pas. Le reranking reste celui de J5.

## Fichiers et tests
`config.py` (`measured_ms_per_chunk`), `harness-lab.toml`, `session/active_models.py` (`embedding_candidates`, `resolve_embedding`, budget généralisé), `session/app_session.py` (`_load_rag`, `select_other_model`, appels seulement), `models/other_models.py` (`activable`/`active` embedding, `consequence_text`), `web/app.py` (`Literal`), `other-models.js` (texte serveur, bouton Reconstruire), `messages.yaml`, `ui.yaml` et surcouches, `changes/J6.md`.
- `tests/test_active_models.py` : intention embedding (422 pour fastembed et pour un id inconnu, 409 hors `idle`, absent, budget avec l'ancien gardé et le fichier inchangé). Après la bascule, kind `other_model` et raison ; build puis tour : la trace `rag.retriever` nomme e5 et l'index porte son id ; arrêt ou échec : l'ancien index est gardé et le retour à Granite est immédiat. Faux embedder de `tests/`, `tmp_path`.
- `tests/test_other_models.py` : `consequence_text` exact (dims égales ou différentes, vitesse mesurée, déclarée, inconnue ; arrondi).
- À réaligner (repérés par symbole, les lignes 512 et 578 citées ont bougé) : `test_rag.py` (`test_index_of_another_model_names_both_models`, `test_state_and_scenario_rag`), `test_rag_review.py` (`test_an_index_built_from_another_file_is_refused`, `test_a_declared_sha256_is_checked_before_loading`), `test_rag_lab_embeddings.py` (`test_each_declared_model_is_an_option_available_only_with_its_file`, `test_each_model_has_its_own_vector_cache` : l'option « declared » reste celle du toml).
- E2E : `rag`, `rag_lab_no_index` et `other_models` (Rendre actif e5, durée affichée, Reconstruire, carte RAG revenue). Le build du faux moteur E2E est à vérifier dans `harness_lab_e2e.py`.

## Questions ouvertes (recommandation)
1. **L'index de la brique est un fichier suivi par git** (`data/rag_index.sqlite`, `.en`, `.de`, construits par Granite). Reconstruire avec e5 l'écrase : la copie git est modifiée, et le retour à Granite demande une reconstruction. Reco : un modèle autre que `[rag.embedding]` écrit son index dans le dossier de données (`rag/rag_index.<id>[.<lang>].sqlite`, avec son `.cost.json`) ; le fichier livré n'est jamais réécrit par un autre modèle. Tant que l'index du modèle actif est absent, la raison reste « index construit par un autre modèle » (lue dans le méta de l'index livré), ce qui respecte le critère 1. Avantage : le retour à Granite est immédiat, et la vitesse mesurée l'est par modèle. Variante B (le texte de la story) : un seul chemin, le fichier livré est écrasé comme le fait déjà le bouton quand l'index est périmé.
2. **Retour automatique à l'ancien en cas d'échec ?** J5 revient à l'ancien si le nouveau ne charge pas. Ici, la brique est indisponible par choix. Reco : pas de retour automatique (ni à l'arrêt, ni en cas d'échec) ; le message d'échec ajoute « <ancien> peut redevenir actif sans reconstruction » (vrai avec Q1 A et à l'arrêt ; avec B, seulement si le build n'a rien écrit). Fichier abîmé : `_build_embedder` contrôle le sha256 déclaré avant de construire (aujourd'hui seul `_load_embedder` le fait), pour échouer avant 73 appels plutôt qu'après.
3. **Vitesse déclarée** : le texte de la story demande une mesure « sur le poste du run », mais les règles du run interdisent de charger un modèle hors des tests. Reco : champ facultatif livré, valeurs absentes du toml, cas 3 affiché. La commande de mesure est donnée « à rejouer par Anaël » (construction réelle de la brique avec chaque modèle ; la vitesse mesurée remplit ensuite le cas 1 toute seule). Sinon, autoriser une mesure courte (Granite, e5 et Qwen3 l'un après l'autre, au plus 1,1 Go).
4. **Option « declared » de l'atelier** (« Modèle de la brique ») et son magasin `sqlite_vec`, qui lit l'index de la brique. Reco : garder le toml (D1 A, cohérent avec J5 Q2). Avec Q1 A, l'index livré reste celui de Granite et l'option ne change pas du tout. Avec B, l'option `sqlite_vec` devient indisponible avec la raison existante tant que l'index est celui d'un autre modèle.
5. **Autres langues** : seul l'index de la langue en cours est reconstruit ; les autres le seront à leur tour (raison et bouton existants quand on change de langue). La durée affichée vaut pour la langue en cours, et c'est écrit.
6. **`scripts/build_rag_index.py`** construit avec `[rag.embedding]`. Reco : le script lit le même `resolve_embedding` (`settings.json` puis toml), affiche le modèle utilisé et reçoit l'option `--model <id>` ; sinon, un index construit en ligne de commande redeviendrait « d'un autre modèle ».
7. **Numéros de `invoke_dev_with`** relus par symbole : `_load_rag` ~3592 (3291 cité), `_rag_index_mismatch` ~3802 (3411), `build_rag_index` ~8788 (7753), `_run_build` ~8822, `_build_embedder` ~8912, `IndexMeta` `rag/index.py:29`, `build_index` ~281, `write_index` ~157 ; slot `EMBEDDING` dans `models/load_registry.py`.

## Décisions (orchestrateur, 2026-12-21)
1. Variante A : l'index de tout modèle autre que celui du toml s'écrit dans le dossier de données (`rag/rag_index.<id>[.<lang>].sqlite` et son `.cost.json`) ; le fichier livré n'est jamais réécrit ; retour au modèle du toml immédiat. `_rag_index_state` lit l'index du modèle actif ; s'il est absent et que l'index livré existe, c'est la règle `other_model` (méta de l'index livré) qui donne la raison, ce qui garde le critère 1. **Écart au texte de la story** (« un seul index ») : écrit ici et dans le rapport.
2. Pas de retour automatique ; le message d'échec ou d'arrêt dit que l'ancien modèle peut redevenir actif sans reconstruction (quand son index convient). `_build_embedder` vérifie le sha256 déclaré avant de construire.
3. `measured_ms_per_chunk` livré sans valeur ; la carte dit « N extraits ; durée inconnue ». Mesure à faire par Anaël sur le PC cible. Aucun modèle réel chargé.
4. `_declared_rag_model` pour l'atelier (option « declared », identité de cache, magasin `sqlite_vec` sur l'index livré, serveur MCP, téléchargement `rag_embedding`) ; testé.
5. Seul l'index de la langue en cours est reconstruit ; la durée le dit.
6. `scripts/build_rag_index.py` lit `resolve_embedding` et accepte `--model <id>` ; testé.

## Mise en œuvre (écarts et précisions)
- `--model` existait déjà (chemin du fichier) : une valeur égale à l'id d'un embedding déclaré choisit ce modèle, toute autre valeur reste un chemin (compatibilité).
- La raison `session.rag.other_model` dit désormais « alors que la brique RAG utilise « {model} » » au lieu de « [rag.embedding] déclare » (fr, en, de) : le modèle actif peut venir de `settings.json`.
- La cible `rag_embedding` télécharge le modèle du toml (carte du toml, comme J5 pour le reranker) ; la carte RAG propose `rag_lab_embedding:<id>` quand le modèle actif est un autre.
- « Déjà construit » (pas de reconstruction) exige l'index du modèle à jour du corpus ; la vitesse mesurée est cherchée dans la langue en cours, puis dans les autres.
- `_run_build` relit l'index avant de repasser en `idle` : l'onglet relit le registre sur ce passage.
- `app_session.py` : +72 lignes ; logique pure dans `session/active_models.py`.
