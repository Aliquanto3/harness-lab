# E1 — Page Modèles : retours de la première recette (2026-12-19)

Status: review. Décisions d'Anaël du 2026-12-19 (recommandations 1 A, 2 A, 3 oui, plus points 4 et 5).

## Objectif
Corriger ce qu'Anaël a vu sur la page Modèles avec ses vrais modèles (v2.3.0, poste 32 Go + RTX 3050).

## Points
1. **Import Ollama `manifests-v2`** (défaut). Les versions récentes d'Ollama rangent les fiches dans `<root>/manifests-v2/<hôte>/<espace>/<modèle>/<tag>` (hôtes vus : `ollama.com`, `hf.co`) au lieu de `<root>/manifests/registry.ollama.ai/...`. `discovery._ollama_candidates` ne lit que `manifests/` : 6 modèles servis (`qwen35-temoin:latest`, `qwen3.5-s1:0.8b`, `qwen4-ud:35b-a3b-iq1_s`…) sont classés « Fichier GGUF introuvable » à tort. Lire les deux dossiers ; nom du modèle identique à celui d'`/api/tags` (`ollama.com/library/x/tag` → `x:tag` ; `hf.co/u/r/tag` → `hf.co/u/r:tag`, comme l'ancien `registry.ollama.ai/library` et `hf.co`) ; si un nom est dans les deux, garder celui dont le blob est lisible. Les blobs restent dans `<root>/blobs`. Tests avec une arborescence factice des deux formes.
2. **Modèles qui ne sont pas des LLM** (embedding, reranking, et toute autre famille non conversationnelle détectable : `pooling_type`, architectures d'encodeur comme `bert`, `nomic-bert`, `modern-bert`, `xlm-roberta`…). Ils ne vont plus dans « Modèles non utilisables » : nouvelle section repliée sur la page Modèles, « Modèles spécialisés (hors conversation) (N) », qui dit pour chacun son rôle (embedding, reranking, autre encodeur) et à quoi il pourrait servir (ex. atelier RAG), sans promettre que l'atelier RAG les utilise s'il ne le fait pas aujourd'hui (vérifier dans le code de l'atelier RAG et le dire tel quel). Un modèle d'encodeur que llama-cpp-python ne sait pas charger (Laya Multilingual, `modern-bert`) y va aussi : on le reconnaît par son architecture lue dans l'en-tête GGUF, avant la tentative de chargement. Ils restent exclus du choix de modèle actif.
3. **Messages de refus clarifiés** (fr, en, de) pour les modèles qui restent « non utilisables » : une phrase « ce qui se passe », une « que faire ». Architecture trop récente : nommer llama-server comme voie (lien vers l'aide existante si elle existe). Gabarit de conversation absent : dire que le fichier n'est pas fait pour la conversation ou qu'il faut un GGUF avec gabarit. Fichier introuvable (s'il en reste) : dire où HarnessLab a cherché (les deux dossiers).
4. **Menu des modèles d'un fournisseur** (OpenRouter, 456 modèles) : « Recommandés » en tête, puis un `<optgroup>` par éditeur (préfixe de l'id avant « / », ou champ éditeur déjà dans le contrat C5a), éditeurs triés par ordre alphabétique de leur nom affiché, modèles triés par nom affiché ; un fournisseur sans éditeurs distincts (Mistral, Groq…) garde le groupe unique « Tous les modèles ». Le filtre texte (> 20 modèles) filtre aussi les groupes (groupe vide masqué). Option disparue et option choisie toujours visibles.
5. **Avertissement mémoire** : quand le budget retenu est limité par la RAM disponible mais vaut au moins 4 096 Mo, la ligne `memory` du diagnostic est une information (statut ok, sans « fermez des applications ») ; l'avertissement `ram_limited` reste sous 4 096 Mo. Texte d'information : dire simplement que le budget suit la RAM libre au lancement. `low`, `fixed_over` inchangés.
6. **Logos Groq et OpenRouter** : fichiers fournis par l'orchestrateur dans `C:\Users\Utilisateur\AppData\Local\Temp\claude\s\659418264216\scratchpad\logos-dl\` (`groq.png` PNG 256², `openrouter.png` en réalité JPEG 256²). Les convertir en PNG 128² (`uv run --with pillow python …`, hors dépôt), les poser dans `web/static/logos/groq.png` et `openrouter.png`, les brancher dans `PROVIDER_LOGOS` (`session/diagnostic.py`), et ajouter deux lignes à `logos/SOURCES.md` au format existant : source `https://avatars.githubusercontent.com/u/7464134` (GitHub groq, Groq) et `https://avatars.githubusercontent.com/u/139423088` (GitHub OpenRouterTeam, OpenRouter), relevé le 2026-12-19, « marque de son propriétaire, usage nominatif », `interne`.
7. **Pastille d'initiales** (`.model-logo.is-initial`, pages.css) : « OR » dépasse de la case. Taille de police adaptée à deux lettres, texte centré, jamais hors de la case (vérifier 1 et 2 lettres, clair et sombre).

## Critères d'acceptation
- Given un `manifests-v2/ollama.com/library/x/latest` dont le blob existe, When la découverte tourne, Then `x:latest` est utilisable (pas « introuvable »).
- Given un GGUF d'embedding (pooling_type) ou d'architecture `modern-bert`, Then il est dans « Modèles spécialisés », pas dans « non utilisables », et pas proposé comme modèle actif.
- Given OpenRouter avec des modèles de plusieurs éditeurs, Then le menu a « Recommandés » puis un groupe par éditeur trié ; le filtre masque les groupes vides.
- Given 9 529 Mo disponibles (budget 5 717 Mo), Then la ligne mémoire n'est pas un avertissement ; Given 3 000 Mo disponibles (budget < 4 096), Then elle l'est.
- Given les cartes Groq et OpenRouter, Then leur logo s'affiche ; une pastille d'initiales de deux lettres tient dans sa case.

## Contraintes
Textes fr/en/de alignés. AD-8, AD-15, AD-20 inchangés. Vue compacte C4 : CA9 (toutes les cartes visibles à 1600×900) doit tenir. E2E à réaligner si une section ou un compte change (`diagnostic`, `cloud_catalog`, `model_catalog`, `local_server`).

## E1 livrée (2026-12-19)

Fichiers : `models/discovery.py` (`MANIFEST_DIRS`, `_manifest_candidates`, `_ollama_name` pour `ollama.com`, `_blob_missing` qui cite les deux dossiers et `blobs`), `models/engine.py` (`ENCODER_ARCHITECTURES`, `specialized_role`), `models/capabilities.py` (`ENCODER_FR`), `models/catalog.py` (`ModelEntry.specialized`, texte de rôle en `disabled_text`), `session/diagnostic.py` (`_specialized_role` avant la sonde, `RAM_LIMITED_WARN_MB`, `PROVIDER_LOGOS` Groq et OpenRouter), `web/static/diagnostic.html` (état `specialized`, section `details.specialized-models`, menu par éditeur), `web/static/pages.css` (sections, pastille d'initiales), `web/static/logos/{groq,openrouter}.png` + `SOURCES.md`, textes fr/en/de (`messages.yaml`, `ui.yaml`). Tests : `test_specialized_models.py` (nouveau), `test_discovery.py`, `test_model_servers.py`, `test_memory_budget.py`, `test_model_cards.py`, `test_cloud_provider_cards.py`, `test_rag_lab_embeddings.py`, `test_ui_texts.py`, `test_e2e_fake_openai.py`. E2E réalignés : `cloud_catalog` (faux relais à 22 modèles de trois éditeurs, groupes, filtre, logos, pastilles), `model_catalog` (section spécialisée), `diagnostic`/`local_server` (texte du fichier introuvable).

Écarts et choix :
- Atelier RAG vérifié : il n'utilise que les modèles déclarés dans sa configuration (`[rag.embedding]`, `[[rag_lab.embeddings]]`, `[[rag_lab.rerankers]]`) rangés sous `models/embedding/` ou `models/reranker/` ; les textes le disent tel quel.
- Rôle lu dans l'en-tête : `pooling_type` 4 → reranking, autre `pooling_type` > 0 → embedding, architecture d'encodeur sans pooling (Laya : `modern-bert`, `classifier.pooling_type`) → encodeur. Un encodeur avec gabarit est aussi refusé comme modèle de conversation (`models.capabilities.encoder`).
- Le compteur « N modèles utilisables · N non utilisables » ne compte les spécialisés ni d'un côté ni de l'autre : leur section porte leur nombre.
- Menu : le nom affiché d'un éditeur est le préfixe du libellé OpenRouter (« Anthropic: … »), sinon le préfixe de l'id ; les options sans éditeur (déclarées, disparues) vont dans un dernier groupe « Autres modèles ». Un seul éditeur : groupe unique « Tous les modèles », ordre inchangé.
- Aide llama-server : pas de lien cliquable dans un texte de refus ; le texte cite `docs/modeles.md`, section « Utiliser un serveur déjà lancé ».
- Pastille : taille fixe (18 px, 11 px en petit), plus liée à l'échelle typographique (23 px en projection) ; vérifiée par E2E sur « OR », « WM », « G ». Thème sombre : seules les couleurs changent, non revérifié à l'œil.

Reports : aucun.

## Revue

### Passe 1 (2026-12-19, SHA revu 22cef1a5, CI absente)
Base `main` ec5e5d4d à jour ; branche non poussée (consigne), pas de run de CI de branche : tests ciblés et E2E locaux.
- Important · medium · second avis 1 · corrigé : un modèle servi (Ollama ou llama-server) dont le GGUF est un embedding ou un encodeur restait choisissable (`select_model{kind: server}`, choix mémorisé), la découverte ne lisant l'en-tête que des fichiers. `_discover` lit désormais le rôle des candidats `server` qui ont un `gguf_path` et les passe `incompatible` (raison pooling ou encodeur) : `_served` les refuse ; la carte reste dans « Modèles spécialisés » (le catalogue lit le rôle dans l'en-tête). Test `test_a_served_embedding_model_is_never_chosen` (échoue sans le correctif).
- Nit · low · second avis 2 · corrigé : le nom d'un groupe d'éditeur venait du libellé de sa première option visible ; il vient maintenant du préfixe le plus fréquent de ses libellés, sur la liste non filtrée (`publisherNames`), sinon du préfixe d'id.
- Pre-existing · low · second avis 3 · corrigé (garde triviale) : un `digest` de manifeste pouvait viser un fichier hors de `blobs/` (`../x`) ; il est ignoré, ainsi qu'une couche qui n'est pas un objet. Test `test_a_digest_never_leaves_the_blobs_folder`.
- Nit · low · second avis 4 · corrigé : un même nom sous deux hôtes d'un dossier (`ollama.com` et `registry.ollama.ai`) donnait deux candidats ; même règle que entre dossiers (`_keep_readable`). Test `test_one_name_under_two_hosts_of_one_folder_is_one_model`.
- Vérifié : CA9 (1600 × 900, vue compacte) passe dans l'E2E `diagnostic` ; capture `01f` en thème sombre : logos Groq et OpenRouter, pastilles d'une lettre dans leur case (pastille de deux lettres non capturée en sombre, seules les couleurs changent).
- Complexité : aucun constat (listes bornées par le nombre de modèles, une passe par rendu).
Tests : 595 tests ciblés verts, contrôle rapide vert, E2E `diagnostic cloud_catalog model_catalog local_server` 148/148 (captures inchangées restaurées).

### Passe 2 (2026-12-19, SHA revu 45fa36d6, CI non consultée)

- Rien d'Important. Lecture d'en-tête des modèles servis : tête seulement (`stop_at="tokenizer."`), comme pour les modèles trouvés, sans cache propre (coût identique aux fichiers locaux) ; `gguf_path` absent ou blob illisible : `try_read_metadata` rend `None`, le modèle reste utilisable comme avant. Modèle mémorisé devenu `incompatible` : refusé avec la raison encodeur/pooling, sans plantage. Tests ciblés 241 verts, contrôle rapide vert.
