---
id: SPEC-harness-lab-autres-modeles
status: 'cadrage terminé — D1 à D9 tranchées par Anaël le 2026-12-19 (recommandations retenues)'
created: '2026-12-19'
sources:
  - demande d'Anaël du 2026-12-19 (page Modèles en deux onglets)
  - harness-lab.toml (sections rag, rag_lab, compression, cloud)
  - docs/modeles.md
  - src/harness_lab/web/static/diagnostic.html (section « Modèles spécialisés », E1, PR #202)
  - src/harness_lab/guardrails/{injection,toxicity}.py, src/harness_lab/compression/headroom_adapter.py
context:
  - _bmad-output/planning-artifacts/architecture/architecture-agentic-harness-training-demo-2026-09-23/ARCHITECTURE-SPINE.md (AD-8, AD-15, AD-20, AD-21, AD-22)
---

# HarnessLab : page Modèles en deux onglets, « LLM » et « Autres modèles »

## Pourquoi

La page Modèles ne montre que les LLM. Les autres modèles que l'application charge (embedding, reranking, classifieurs de décision et de sécurité) sont déclarés à trois endroits (`harness-lab.toml`, constantes Python des garde-fous, fichiers trouvés sur le disque) et se téléchargent depuis quatre écrans différents. Le stagiaire ne voit nulle part la liste de ce qui tourne sur son poste, ni ce que coûterait un autre choix. Pour un futur serveur partagé, il faudra aussi pouvoir remplacer ces modèles par des équivalents cloud.

Pédagogie visée : « un harnais, ce n'est pas un modèle, c'est une dizaine de modèles, chacun à son rôle ». L'onglet le montre par catégorie, avec le rôle, la brique qui s'en sert, la mémoire qu'il prend et ce qu'il en coûte de le changer.

## 1. Inventaire des modèles non LLM (relevé du 2026-12-19)

| # | Modèle | Catégorie | Qui s'en sert | Déclaré dans | Taille (fichiers) | RAM mesurée | Téléchargement aujourd'hui |
|---|---|---|---|---|---|---|---|
| 1 | Granite Embedding 107M multilingue (IBM, GGUF Q8_0) | Embedding | Brique RAG (recherche), atelier RAG (option « Modèle de la brique ») | `[rag.embedding]` | 121 Mo | 430 Mo (PC cible) | Carte de la brique RAG (`app.js`, cible `rag_embedding`) |
| 2 | multilingual-e5-small (intfloat, GGUF Q8_0) | Embedding | Atelier RAG, étape Embedding | `[[rag_lab.embeddings]]` | 132 Mo | 440 Mo (PC de dév.) | Étape « Composer » de l'atelier (`rag.js`, `rag_lab_embedding:<id>`) |
| 3 | Qwen3-Embedding 0.6B (GGUF Q8_0) | Embedding | Atelier RAG | `[[rag_lab.embeddings]]` | 639 Mo | 1 055 Mo (dév.) | Idem |
| 4 | Modèle fastembed (ONNX, au choix) | Embedding | Atelier RAG | `settings.json` → `rag_lab.fastembed` | variable | variable + 150 Mo d'import | Jamais : copie manuelle sous `models/fastembed` |
| 5 | BGE Reranker v2 M3 (BAAI, GGUF Q4_K_M) | Reranking | Brique RAG, sous-option « Reranking » ; filtre local de System One (relit son score) | `[rag.reranker]` | 438 Mo | 740 Mo (cible) | Sous-option Reranking de la carte RAG (`app.js`) |
| 6 | Qwen3-Reranker 0.6B (GGUF Q8_0) | Reranking | Atelier RAG | `[[rag_lab.rerankers]]` | 639 Mo | 937 Mo (dév.) | Étape « Composer » de l'atelier |
| 7 | DeBERTa-v3 xsmall zero-shot (ONNX quantifié) | Décision (zero-shot) | Atelier RAG, couche System One : routeur et contrôle d'ancrage | `[rag_lab.decision.classifier]` | 96 Mo (3 fichiers) | 351 Mo (dév.) | Étape de l'atelier (`rag_lab_decision:<id>`) ; extra `decision` |
| 8 | Llama Prompt Guard 2 22M (ONNX, conversion gravitee-io) | Garde-fou (classifieur) | Brique Sécurité, garde-fou « injection » | Constantes de `guardrails/injection.py` | 81 Mo | non mesurée | Au premier usage du garde-fou ; jeton Hugging Face et licence Meta acceptée obligatoires |
| 9 | DistilBERT multilingue toxicité (ONNX, gravitee-io) | Garde-fou (classifieur) | Brique Sécurité, garde-fou « toxicité » | Constantes de `guardrails/toxicity.py` | 138 Mo | non mesurée | Au premier usage du garde-fou |
| 10 | spaCy `fr_core_news_sm` | Garde-fou (NER) | Garde-fou « données personnelles » | Dépendance Python (roue) | ~15 Mo | non mesurée | `uv sync` (pas un téléchargement de l'application) |

**Sans modèle, mais à montrer :**
- **Compression** : Headroom tourne avec `kompress_model = "disabled"` (ni modèle, ni torch) et compte les tokens avec la table tiktoken `cl100k_base` livrée dans le dépôt. Caveman est un style de sortie, sans modèle. La catégorie existe donc, mais vide de modèle (voir D3). La brique passe déjà par une interface `Compressor` (`compression/port.py`, AD-22) : d'autres compresseurs s'y branchent sans refonte (voir § 4 bis et D9). Distincte de cette brique, la « compaction » de la V1.4 résume déjà l'historique quand la fenêtre déborde (`on_overflow = "compaction"`).
- **Retrieval** : BM25 (lexical), sqlite-vec, FAISS et LanceDB sont des moteurs d'index, pas des modèles. Leur coût mémoire est déclaré (`faiss_cost_mb`, `lancedb_cost_mb`), mais aucun ne se télécharge (voir D2).
- **Décision cloud** : l'API de décision d'OpenRouter (`[rag_lab.decision]`, modèles `typesafe/jev-1.14` et `perplexity/pplx-decider-flash-v1.2`) est déjà un équivalent cloud du classifieur n° 7.

**Modèles trouvés sur le disque** (E1) : tout GGUF de `models/` dont l'en-tête dit embedding, reranking ou encodeur (`engine.specialized_role`). Les n° 1, 2, 3, 5 et 6 y apparaissent quand ils sont téléchargés, mélangés aux fichiers non déclarés.

## 2. Catégories et « modèle actif par catégorie »

Catégories proposées (filtre de l'onglet) : **Embedding**, **Reranking**, **Décision**, **Garde-fous**, **Compression**. « Retrieval » n'est pas une catégorie de modèle (D2).

Le **modèle actif** d'une catégorie est celui que sert la *brique* (le harnais en conversation). L'atelier RAG garde son choix par expérience, à l'étape Composer : ses options sont les modèles de la catégorie, sans notion d'actif. Le choix est écrit dans `settings.json` sous `active_models.{embedding|reranking|decision|guardrail_injection|guardrail_toxicity}`. Sans valeur, c'est la déclaration de `harness-lab.toml` (`[rag.embedding]`, `[rag.reranker]`…) qui vaut, comme aujourd'hui.

Conséquences d'un changement, affichées **avant** confirmation :

| Catégorie | Ce que change le nouveau choix | Ce qu'il faut refaire |
|---|---|---|
| Embedding | L'`id` du modèle est écrit dans l'index : un autre modèle rend la brique RAG indisponible tant que l'index n'est pas reconstruit (règle de `[rag.embedding]`). Les dimensions peuvent changer (384 → 1024). | Reconstruire l'index (bouton existant `build_rag_index`), durée chiffrée sur le corpus. Les index de l'atelier faits avec l'ancien modèle restent valides. |
| Reranking | Le prochain tour avec reranking passe par le nouveau modèle. | Rien. Contrôle du budget mémoire (AD-8) au chargement. |
| Décision | Routeur et contrôle d'ancrage de System One. | Rien. |
| Garde-fous | Le classifieur du garde-fou. | Recalibrer le seuil (un seuil vaut pour un modèle). Hors périmètre tant que D5 n'est pas tranchée. |

Règles communes :
- Un changement n'est accepté qu'en `idle`, comme `select_model` (classe b). Le budget mémoire est contrôlé avant de libérer l'ancien modèle, et un refus chiffré garde l'ancien.
- Un modèle absent du disque ne peut pas devenir actif : sa carte propose « Télécharger », puis « Rendre actif ».
- Un modèle dont l'`id` n'existe plus (déclaration retirée) fait revenir au modèle du toml, avec un avertissement dans la carte.

## 3. L'onglet « Autres modèles »

**Onglets.** La page Modèles (`diagnostic.html`) gagne deux onglets : « LLM » (la page actuelle, inchangée hors section E1) et « Autres modèles ». L'onglet ouvert est gardé dans l'adresse (`#autres-modeles`), pour qu'un lien depuis la carte RAG ouvre directement l'onglet.

**Filtres.** Puces de catégorie (Toutes, Embedding, Reranking, Décision, Garde-fous, Compression), avec le nombre de modèles ; un filtre « Local / Cloud » ; un filtre « Téléchargés / À télécharger ». Mêmes conventions que les filtres de l'onglet LLM.

**Carte d'un modèle.** Nom et éditeur, catégorie, rôle en une phrase (« transforme un texte en vecteur pour retrouver les extraits proches »), qui s'en sert (brique, atelier), taille des fichiers et RAM mesurée (avec « PC cible » ou « PC de dév. »), licence, hébergement (Local ou le fournisseur cloud), état (Actif, Disponible, À télécharger, Téléchargement en cours, Indisponible avec la raison). Actions : « Télécharger » (sha256 vérifié, place disque contrôlée comme au lot 5c-4), « Rendre actif » avec la conséquence du § 2, « Arrêter » pendant un téléchargement.

**Téléchargement centralisé.** Toutes les cartes passent par la route existante `POST /api/intentions/download_model`, étendue aux garde-fous (nouvelles cibles `guardrail:<id>`). Le téléchargement de Prompt Guard garde son étape de licence et de jeton (sonde HEAD du dépôt Meta avant tout poids).

**Boutons dispersés** (carte RAG, sous-option Reranking, étape Composer de l'atelier, garde-fous au premier usage). Recommandation (D4) : ils **restent** là où le besoin apparaît, parce que la pédagogie veut qu'on télécharge au moment où la brique le demande. Mais ils appellent la même route, affichent le même état que la carte de l'onglet (un seul téléchargement à la fois, progression partagée), et gagnent un lien « Voir dans Autres modèles ». Les garde-fous perdent leur téléchargement silencieux au premier usage : ils affichent « Télécharger » comme la carte RAG.

**Section « Modèles spécialisés » d'E1.** Elle quitte l'onglet LLM, où une ligne la remplace (« 5 modèles spécialisés : voir l'onglet Autres modèles »). Dans le nouvel onglet, les fichiers du disque déclarés sont fusionnés avec leur carte, par chemin. Les autres sont regroupés dans une section repliée « Trouvés sur le disque, non déclarés (N) », avec le rôle lu dans l'en-tête et une aide pour les déclarer dans `harness-lab.toml`. Le test `tests/test_specialized_models.py` et la vérification `_diagnostic_card_states` de l'E2E sont à réaligner.

## 4. Équivalents cloud d'embedding et de reranking

**Ce que proposent les fournisseurs déjà déclarés** (connaissances au 2026-12, à relever sur la documentation de chacun avant la story AM-8) :

| Fournisseur déclaré | Embedding | Reranking |
|---|---|---|
| Mistral AI | Oui : `mistral-embed`, sur `/v1/embeddings` | Non |
| Google AI Studio | Oui : `gemini-embedding-001`, sur le point compatible OpenAI `/embeddings` | Non (le reranking de Google est sur Vertex AI, non déclaré) |
| OpenAI | Oui : `text-embedding-3-small` et `-large` | Non |
| OpenRouter | À vérifier (point `/embeddings` annoncé, catalogue à relire) | À vérifier |
| Groq | Non à notre connaissance | Non |
| Anthropic | Non (renvoie vers Voyage AI) | Non |

**Constat** : l'embedding cloud est possible avec trois fournisseurs déjà déclarés, donc sans nouvel hôte ni nouvelle clé : la clé `provider:<id>` d'`api_keys.json` sert, et ne part que vers son fournisseur (AD-20). **Aucun fournisseur déclaré ne propose de reranking.** Il faudrait déclarer un nouveau fournisseur (Cohere, Voyage AI ou Jina AI, par exemple), avec son hôte autorisé (AD-15) et sa carte de clé (D6).

**Ce qui part hors du poste :**
- **Embedding, à l'indexation : tout le corpus.** Chaque extrait du corpus RAG (ou du corpus de l'atelier, documents importés compris) est envoyé une fois. C'est bien plus que ce qu'envoie un tour de conversation.
- **Embedding, à chaque tour** : la question.
- **Reranking, à chaque tour** : la question et les `rerank_candidates` extraits candidats (8 par défaut).

**Avertissement.** Dans l'esprit d'AD-20 et de l'avertissement « Ce modèle tourne hors de votre poste », rendre actif un modèle cloud ouvre une confirmation qui dit ce qui part : pour l'embedding, « tout le corpus : N extraits, X Mo de texte, vers <fournisseur> (<hébergement>) », puis à chaque tour la question. Elle reprend aussi `training` et `notes_text` du fournisseur. Comme pour un LLM cloud, la confirmation vaut pour ce choix : une reconstruction d'index **avec un corpus qui a changé** la redemande, chiffres à jour, parce que de nouveaux documents partiraient. Chaque requête passe par `net` et laisse un `outbound_request` dans la trace (AD-15). FinOps compte les tokens d'embedding au prix déclaré.

**Contraintes d'architecture** (à écrire comme amendement d'AD-20 avant le code) :
- Une entrée `[[cloud.embeddings]]` / `[[cloud.rerankers]]` hérite d'un `provider_id`, comme `[[cloud.models]]`, et déclare `model`, `dims`, `max_tokens`, `pricing`.
- L'index garde l'`id` du modèle cloud. Sans clé valide, la recherche de la brique est indisponible, avec la raison, et rien ne repasse en local en silence.
- Un document à audience restreinte (`audience` autre que `all` dans `rag.yaml`, celle que montre la carte « Droits d'accès » de `rag/access.py`) ne part pas vers un embedding cloud. À confirmer en D7.

## 4 bis. Variantes de compression à comparer (demande d'Anaël du 2026-12-19)

La compression ne se fait pas seulement par règles. Il existe quatre familles, toutes branchables sur le port `Compressor`. Elles s'appliquent aux mêmes textes que la brique actuelle, les résultats d'outils et les extraits RAG. Les tailles et la faisabilité sur CPU sont à confirmer par un court banc (story AM-12a) :

| Variante | Principe | Modèle | Coût sur le PC cible | Ce qu'elle montre |
|---|---|---|---|---|
| **Règles** (Headroom, actuel) | Réduit le texte structuré (JSON, journaux), laisse la prose | Aucun | Quasi nul | Une compression sans modèle |
| **Extractive par surprise** (famille Selective Context / LLMLingua 1) | Un LLM calcule la surprise de chaque token ; on retire les plus prévisibles | **Le SLM déjà chargé** (une passe de lecture, sans génération) | Une lecture du texte par le SLM | Le LLM sert d'outil de mesure, pas de générateur |
| **Extractive par classifieur** (LLMLingua-2, Microsoft) | Un petit encodeur classe chaque token : garder ou jeter | À télécharger (encodeur BERT ou XLM-RoBERTa multilingue, quelques centaines de Mo, à vérifier) | Rapide, une passe d'encodeur | Un modèle spécialisé, entraîné pour compresser |
| **Abstractive** (résumé) | Le LLM actif réécrit le texte en plus court | Le LLM actif, local ou cloud | Une génération par texte (lente sur CPU) | Le résumé peut inventer ou perdre un fait |

Variante possible pour le RAG seul : l'élagage par reranker (famille Provence de Naver, à vérifier), qui retire d'un extrait les phrases hors sujet en même temps qu'il le note.

**Comparaison.** Dans la carte de la brique, ou à l'étape « Compression » du tour, une vue « Comparer » passe le même texte par chaque variante disponible. Elle affiche côte à côte le texte obtenu, les tokens avant et après, le taux, la durée et la RAM ajoutée. La variante active de la brique se choisit comme un « modèle actif » (§ 2, catégorie Compression), sans rien à reconstruire. L'onglet « Autres modèles » montre la variante LLMLingua-2 comme un modèle téléchargeable, et les trois autres comme des cartes sans téléchargement.

**Ce qui part hors du poste.** Une variante abstractive avec un LLM cloud envoie chaque résultat d'outil et chaque extrait à compresser. C'est déjà le cas quand le LLM cloud est actif, mais la vue « Comparer » le rappelle.

## 5. Question d'architecture séparée : un serveur partagé par plusieurs personnes

Hors du périmètre des stories ci-dessous. Aujourd'hui, tout est **unique au poste** : un dossier de données, un `settings.json` (modèle choisi, `active_models` demain), un `api_keys.json`, une mémoire, une trace, un index RAG, et une session (`app_session`) avec un seul état `idle`/`download`/`model_load`. Un serveur partagé pose des questions qui touchent tout le harnais, pas seulement cet onglet :
- **Clés** : clé de l'opérateur partagée (coût et quotas communs), ou clé par personne (stockage chiffré, authentification) ?
- **Réglages** : `settings.json` global (l'opérateur choisit les modèles) ou par personne ?
- **Mémoire, trace, conversation** : à séparer par personne (confidentialité entre stagiaires).
- **Modèles locaux** : un seul chargement partagé, ou un par personne ? Le budget mémoire (AD-8) suppose aujourd'hui une seule personne.
- **Corpus et index** : commun (lecture seule) ou par personne ?

Recommandation : le traiter dans une session d'architecture à part (`bmad-architecture`, mise à jour de la spine). Cette spec garantit seulement que l'onglet ne rend pas ce travail plus difficile : `active_models` vit à côté de `selected_model`, au même endroit, et suivra son sort.

## 6. Découpage en stories

Préfixe AM. Taille : **P** = petite (au plus 3 fichiers source, `dev-story` direct) ; **M** = fiche courte et `REVIEW.md` ; **R** = à risque (spec relue avant le code).

| Story | Contenu | Fichiers principaux | Taille |
|---|---|---|---|
| AM-1 | Registre des autres modèles : une liste unique (toml + fastembed + fichiers du disque d'E1), catégorie, rôle, utilisateurs, taille, RAM, état ; route `GET /api/other_models` | `models/other_models.py` (nouveau), `web/app.py`, `tests/test_other_models.py` | P |
| AM-2 | Garde-fous déclarés dans le toml (`[[guardrails.models]]`), cible `guardrail:<id>` de `download_model`, fin du téléchargement silencieux | `harness-lab.toml`, `guardrails/injection.py`, `guardrails/toxicity.py` (+ `config.py`) | M |
| AM-3 | Onglets « LLM » / « Autres modèles » ; la section E1 remplacée par une ligne de renvoi ; textes fr/en/de | `diagnostic.html`, `content/ui.yaml` et surcouches | P |
| AM-4 | Contenu de l'onglet : filtres, cartes, téléchargement centralisé, section « Trouvés sur le disque, non déclarés » | `web/static/other-models.js` (nouveau), `other-models.css` (nouveau), `diagnostic.html` (inclusion) | M |
| AM-5 | Modèle actif par catégorie (reranking, décision) : intention `select_other_model`, `settings.json.active_models`, budget mémoire, repli sur le toml | `session/app_session.py`, `config.py`, `web/app.py` | M |
| AM-6 | Embedding actif : refus tant que l'index n'est pas reconstruit, enchaînement « Rendre actif → Reconstruire », durée estimée | `session/app_session.py`, `rag/index.py`, `other-models.js` | R (multi-couches) |
| AM-7 | Boutons dispersés alignés : même état, lien « Voir dans Autres modèles » | `web/static/app.js`, `web/static/rag.js` | P |
| AM-8 | Amendement d'AD-20 et embedding cloud (Mistral, Google, OpenAI) : `[[cloud.embeddings]]`, adaptateur, FinOps | `config.py`, `models/cloud_embedding.py` (nouveau), `harness-lab.toml` | R (sécurité) |
| AM-9 | Avertissement « Le corpus part hors du poste » : chiffres, confirmation, redemande si le corpus change | `session/app_session.py`, `other-models.js`, `content/ui.yaml` | R |
| AM-10 | Reranking cloud (selon D6) : nouveau fournisseur, hôte autorisé, adaptateur | `harness-lab.toml`, `models/cloud_rerank.py` (nouveau), `config.py` | R |
| AM-11 | Documentation : `docs/modeles.md` (section « Autres modèles »), surcouches en/de | `docs/modeles.md`, `content/i18n/{en,de}/…` | P, en parallèle des revues |
| AM-12a | Banc court des variantes de compression sur le PC cible : taille, RAM, durée, qualité sur 10 textes français (résultats d'outils, extraits RAG) | `tools/bench/compression_variants.py` (nouveau), rapport sous `_bmad-output/` | P (banc, pas de code livré) |
| AM-12b | Variantes « surprise » (SLM chargé) et « abstractive » (LLM actif) sur le port `Compressor`, choix de la variante active | `compression/surprisal.py`, `compression/abstractive.py` (nouveaux), `session/app_session.py` | M |
| AM-12c | Variante LLMLingua-2 (selon le banc) : déclaration dans le toml, téléchargement, chargement ONNX | `harness-lab.toml`, `compression/llmlingua2.py` (nouveau), `config.py` | M |
| AM-12d | Vue « Comparer » : même texte, toutes les variantes, côte à côte | `web/static/app.js` (carte de la brique), `content/compression.yaml`, `web/app.py` | M |

**Vagues par fichiers touchés** (deux stories qui partagent un fichier ne vont pas dans la même vague) :

| Vague | Stories en parallèle | Après |
|---|---|---|
| V0 | AM-1 · AM-3 | — |
| V1 | AM-4 · AM-2 | AM-4 ← AM-1, AM-3 ; AM-2 ← AM-1 (registre) |
| V2 | AM-5 · AM-7 | AM-5 ← AM-4 ; AM-7 ← AM-4 |
| V3 | AM-6 ★ | AM-6 ← AM-5 (même `app_session.py`) |
| V4 | AM-8 | AM-8 ← AM-6 ; amendement d'AD-20 validé avant |
| V5 | AM-9 · AM-11 | AM-9 ← AM-8 |
| V6 | AM-10 | selon D6, AM-10 ← AM-8 (`config.py`, toml) |

Les vagues V0 à V3 (onglet et modèle actif, tout en local) forment un premier lot livrable seul. V4 à V6 (cloud) forment un second lot.

Lot compression (selon D9), indépendant du cloud :

| Vague | Stories en parallèle | Après |
|---|---|---|
| C0 | AM-12a | — (peut tourner pendant le lot 1, ne touche aucun fichier livré) |
| C1 | AM-12b | AM-12b ← AM-6 (même `app_session.py`), AM-12a |
| C2 | AM-12c | AM-12c ← AM-12b, AM-12a (si le banc la retient) ; après AM-8 si le lot cloud est en cours (`config.py`, toml) |
| C3 | AM-12d | AM-12d ← AM-12b ; après AM-7 (`app.js`) |

**À réaligner** : `tests/test_specialized_models.py`, `tests/test_ui_texts.py`, `tests/test_rag_lab_embeddings.py` ; E2E `_diagnostic_card_states`, `s_rag`, `s_rag_rerank`, plus un nouveau scénario `other_models`.

## 7. Décisions pour Anaël

**D1. Garder le choix de l'atelier séparé du modèle actif ?**
Aujourd'hui, l'atelier RAG choisit son embedding et son reranker par expérience, et la brique RAG utilise le modèle du toml.
- A. Le « modèle actif » ne vaut que pour la brique ; l'atelier garde son choix libre par expérience. *Conséquence* : on peut comparer deux embeddings dans l'atelier sans toucher à la conversation.
- B. Un seul choix pour les deux. *Conséquence* : plus simple à expliquer, mais chaque comparaison dans l'atelier changerait le modèle de la brique et imposerait une reconstruction d'index.
- **Recommandation : A.**

**D2. Que faire de « retrieval » ?**
Ce que vous appeliez retrieval, ce sont des moteurs d'index (BM25, sqlite-vec, FAISS, LanceDB), pas des modèles qu'on télécharge.
- A. Pas de catégorie : la carte d'un embedding précise « sert à la recherche (retrieval) ».
- B. Une catégorie « Moteurs de recherche » avec des cartes sans téléchargement (coût mémoire, extra `rag-alt` installé ou non).
- **Recommandation : A pour ce lot.** B serait utile pédagogiquement, mais elle mélange modèles et bibliothèques ; à reprendre plus tard si le besoin se confirme.

**D3. Catégorie « Compression » sans modèle ?**
Headroom tourne sans modèle (Kompress désactivé pour éviter torch) et Caveman n'en a pas.
- A. Montrer la catégorie avec une carte « Compression par règles, sans modèle », qui renvoie à la brique.
- B. La retirer du filtre tant qu'aucun modèle n'existe.
- C. Activer Kompress (modèle de Headroom). *Conséquence* : torch (plusieurs centaines de Mo), RAM en plus, contraire à la cible « PC sans GPU, sans droits ».
- **Recommandation : A.** Dire qu'une compression peut se passer de modèle a aussi une valeur pédagogique.

**D4. Les boutons de téléchargement dispersés.**
- A. Ils restent là où le besoin apparaît, mais branchés sur le même état, avec un lien vers l'onglet.
- B. Ils sont remplacés par un lien « Télécharger dans Modèles > Autres modèles ». *Conséquence* : le stagiaire quitte la page de la brique au milieu d'un exercice.
- **Recommandation : A.**

**D5. Les garde-fous dans l'onglet.**
Prompt Guard et le classifieur de toxicité sont codés en dur et se téléchargent seuls au premier usage.
- A. Les montrer et les télécharger depuis l'onglet (AM-2), sans choix d'un autre modèle.
- B. A, plus le choix d'un autre classifieur. *Conséquence* : chaque modèle a besoin de son propre seuil, donc d'un banc de calibration.
- C. Les laisser hors de l'onglet.
- **Recommandation : A.** B plus tard, avec un banc.

**D6. Reranking cloud : quel fournisseur ajouter, et faut-il le faire ?**
Aucun fournisseur déclaré n'en propose.
- A. Ne pas faire de reranking cloud dans ce lot : AM-10 est reportée. *Conséquence* : l'onglet montre « aucun équivalent cloud déclaré » pour le reranking.
- B. Ajouter Cohere (Rerank 3.5, hébergement aux États-Unis, offre d'essai). *Conséquence* : un nouvel hôte autorisé et une nouvelle clé.
- C. Ajouter Voyage AI ou Jina AI (mêmes conséquences, conditions à relire).
- **Recommandation : A.** Le reranking ne prend que 8 extraits par tour et tourne bien en local. Le besoin cloud vient du serveur partagé, dont l'architecture n'est pas encore décidée (§ 5).

**D7. L'embedding cloud a-t-il le droit d'indexer tous les corpus ?**
- A. Oui, après l'avertissement chiffré (tout le corpus part).
- B. Oui, sauf les documents à audience restreinte (`audience` autre que `all` dans `rag.yaml`), qui ne partent pas ; ils manquent alors à l'index cloud, ce que la carte dit.
- C. Seulement le corpus de démonstration livré avec l'application, jamais les documents importés.
- **Recommandation : B.** On montre le risque sans l'imposer pour les documents marqués.

**D8. L'ordre des lots.**
- A. Lot 1, onglet et modèle actif en local (AM-1 à AM-7, AM-11) ; puis lot 2, cloud (AM-8, AM-9, AM-10 selon D6), après l'amendement d'AD-20.
- B. Tout d'un coup.
- C. Le cloud d'abord, pour préparer le serveur partagé.
- **Recommandation : A.** Le lot 1 est utile tout de suite et ne dépend d'aucune clé. Le lot 2 a besoin d'une décision d'architecture et de clés réelles pour la recette.

**Réponse d'Anaël (2026-12-19)** : recommandations retenues, soit 1 A ; 2 A ; 3 A ; 4 A ; 5 A ; 6 A ; 7 B ; 8 A. D3 est complétée par D9.

**D9. Des variantes de compression à comparer dans le harnais ?** (§ 4 bis)
Aujourd'hui, une seule compression, par règles, qui ne touche pas la prose.
- A. Lot compression complet : banc, puis les variantes « surprise » et « abstractive » (aucun modèle en plus), LLMLingua-2 si le banc la juge utilisable sur CPU, et la vue « Comparer ». *Conséquence* : quatre stories, dont un banc. La plus démonstrative montre qu'un LLM peut servir à mesurer et pas seulement à générer.
- B. Seulement les deux variantes sans nouveau modèle, plus « Comparer ». *Conséquence* : pas de téléchargement, la catégorie Compression de l'onglet reste sans modèle téléchargeable.
- C. Reporter.
- **Recommandation : A, en lot à part après le lot 1,** avec le banc AM-12a lancé tout de suite, puisqu'il ne touche aucun fichier livré. Si le banc écarte LLMLingua-2 (trop lourd ou mauvais en français), on retombe sur B sans rien perdre.

**Réponse d'Anaël (2026-12-19)** : D9 A. Lot compression complet, après le lot 1 ; banc AM-12a à lancer tout de suite.
