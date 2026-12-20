---
name: 'HarnessLab — amendement « embedding et reranking cloud » (lot J-cloud)'
type: architecture-spine-amendment
amends: ARCHITECTURE-SPINE.md
altitude: feature
status: proposed
applies_from: 'J9 (après validation d''Anaël de ce texte)'
created: '2026-12-20'
updated: '2026-12-20'
story: J8
sources:
  - ../../../specs/spec-harness-lab-autres-modeles/SPEC.md (contrat 6, décisions 1 à 4 retenues le 2026-12-20)
  - ../../../specs/spec-harness-lab-autres-modeles/cadrage-autres-modeles.md (§ 4)
  - ../../decisions-specs-2026-12-20.md
companions: [../../../specs/spec-harness-lab-autres-modeles/stories.yaml]
---

# Amendement « embedding et reranking cloud » (lot J-cloud)

**Statut.** Proposé. Le texte court qui en résume les règles est déjà posé dans `ARCHITECTURE-SPINE.md` (AD-20, AD-15, AD-32, paragraphes « Embedding et reranking cloud (lot J) »), marqué « proposé ». Après la validation d'Anaël, ce fichier passe en `status: merged`, comme l'amendement « mode serveur ». Aucun fait externe (offre, prix, licence d'un fournisseur) n'est écrit ici : J9 les relit à la source le jour de la story.

## À valider ou corriger par Anaël (4 points)

1. **Jamais de retour au local, même en cours de séance.** Si la clé disparaît, est refusée, si le réseau tombe ou si le plafond de dépense est atteint, la brique RAG devient « recherche indisponible » avec la raison écrite. Elle ne repasse **jamais** en silence à l'embedding local, et ne le propose pas d'elle-même : c'est vous qui rechoisissez un modèle. *Conséquence en démonstration :* si le Wi-Fi tombe pendant un partage d'écran, la recherche s'arrête au lieu de continuer avec un modèle local lent ; elle revient dès que la clé et le réseau reviennent, sans reconstruire l'index.
2. **Seuls les documents à audience « all » partent hors du poste, partout où des extraits partent** (indexation ET reranking par le LLM cloud). Toute autre valeur d'audience, même inconnue, est traitée comme restreinte (« dans le doute, ça ne part pas »). *Conséquences :* avec l'embedding cloud, les documents réservés RH ne sont pas dans l'index, donc le profil RH de la carte « Droits d'accès » ne les retrouve plus (la carte RAG le dit : « 2 documents réservés RH non indexés ») ; la **question** de l'apprenant part, elle, toujours, et peut nommer un sujet sensible : l'avertissement le dit.
3. **Reranking : pas de nouveau fournisseur, pas de nouvel hôte.** Le reranking cloud est « le LLM cloud actif note les extraits » (décision 1 C). La section `[[cloud.rerankers]]` existe dans le schéma pour le lot I (un vrai fournisseur de reranking, décision 1 B), mais ce lot ne déclare qu'une entrée « LLM actif », sans `provider_id`. Dans ce reranking, les extraits restreints ne sont pas envoyés : ils restent derrière les autres, dans l'ordre de l'embedding.
4. **Coût et confirmation.** (a) Une entrée d'embedding cloud **sans prix déclaré est refusée au chargement** (contrairement à un LLM cloud, dont le prix peut manquer) : sans prix, pas d'estimation à montrer ni de plafond à tenir. (b) Un coût estimé au-delà du reste du plafond de la séance est refusé **avant** d'envoyer quoi que ce soit ; un lot déjà parti n'est jamais interrompu. (c) La confirmation « le corpus part hors du poste » vaut pour **la séance en cours seulement** : après un redémarrage de HarnessLab, elle est redemandée (elle n'est écrite ni dans `settings.json` ni ailleurs), avec les chiffres à jour ; de même pour un corpus changé ou une autre langue d'index.

## Ce que cet amendement amende (code actuel)

| Symbole actuel | Où | Ce qui change |
|---|---|---|
| `CloudModel`, `CloudProvider`, `Config.cloud_providers`, `Config.cloud_models`, `Config.allowed_hosts` | `config.py` | Deux modèles voisins `CloudEmbedding` et `CloudReranker`, mêmes règles (`_Strict`, aucun champ de clé), même héritage du fournisseur que `[[cloud.models]]` ; `allowed_hosts` ne change pas (l'hôte est celui du fournisseur, déjà autorisé). |
| `provider_key`, `provider_key_slot`, `provider_key_source` | `config.py` | Servent tels quels (clé `provider:<id>` d'`api_keys.json`, ou `key_env`). Aucun nouvel accès à une clé (AD-20, AD-33). |
| `Embedder` (Protocol), `EmbedderRefused`, `normalize`, `LlamaCppEmbedder` | `models/embedding.py` | Inchangés. `CloudEmbedder` (nouveau `models/cloud_embedding.py`) est un second adaptateur du même port. |
| `Reranker` (Protocol), `RerankerRefused`, `RerankScore` | `models/reranker.py` | Inchangés. `CloudLlmReranker` (nouveau `models/cloud_rerank.py`, J11) est un second adaptateur. |
| `record_spend`, `session_spend`, `session_cap_error`, `run_call`, `CallCost` | `models/cloud_base.py` | `session_cap_error` accepte toute entrée tarifée (pas seulement `CloudModel`) ; l'embedding passe par `record_spend`. |
| `IndexMeta`, `build_index`, `corpus_digest`, `read_meta` | `rag/index.py` | `embedding_model_id` porte l'id cloud ; `model_size` et `model_sha256` restent vides ; une clé `excluded_documents` s'ajoute (valeur 0 par défaut pour un index existant). |
| `Config.rag_index_path(lang)`, `AppSession._rag_index_path` | `config.py`, `session/app_session.py` | Inchangés : un index par langue, donc un envoi de corpus par langue. |
| `rag_rerank_candidates` | `config.py` | Inchangé : c'est le nombre d'extraits envoyés au LLM qui rerank. |
| `Document.audience`, `access.py` (profils `all`, `hr`) | `rag/corpus.py`, `rag/access.py` | Lues, jamais modifiées : source de la règle d'audience. |
| `net` (fabrique), `NetworkBlocked`, `outbound_request` | AD-15 | Aucun changement de mécanisme ; un nouvel appelant. |
| `CappedApi`, `read_key` | `rag/decision.py` | Modèle de forme, non modifiés. |
| Dialogue `#cloud-warning` | `web/static/diagnostic.html` | Réutilisé par J10 avec un contenu « corpus ». |

## Règles

### AD-40 — Embedding et reranking cloud : un adaptateur de plus, jamais un repli

- **Binds :** `config`, `models`, `rag`, `session`, FinOps (AD-32), clés (AD-20, AD-33), garde réseau (AD-15), avertissement cloud (AD-21), J9 à J11, Q8.
- **Prevents :** un corpus qui part sans que l'apprenant le sache ; un document réservé envoyé à un tiers ; un retour silencieux à un embedding local qui change les résultats sans le dire ; une dépense hors du compteur de séance ; un nouvel hôte ou une nouvelle clé par la bande.

#### 1. Déclaration : `[[cloud.embeddings]]` et `[[cloud.rerankers]]`

- **Héritage.** Une entrée porte `provider_id`, qui désigne un `[[cloud.providers]]` activé. Elle hérite de lui `base_url`, `auth_header`, `extra_headers`, `hosting_text`, `training`, `notes_text`, et les champs de politique de données d'E3 (comme `_with_provider` pour `[[cloud.models]]`). Fournisseur absent ou `enabled = false` : l'entrée est écartée au chargement, avec un `diagnostic_check` d'avertissement et la raison, sans bloquer le lancement (même règle qu'AD-20).
- **Embedding.** `CloudEmbedding{id, provider_id, model, api = openai_embeddings, dims, max_tokens, batch_max_inputs, query_prefix = "", passage_prefix = "", pricing{input_usd_per_mtok, checked}, enabled}`.
  - `extra = "forbid"`, aucun champ de clé (AD-20). `id` (`[a-z0-9_]+`) est unique **parmi tous les embeddings, locaux (`[rag.embedding]`, fastembed) et cloud**, parce qu'il est écrit dans l'index.
  - `pricing` est obligatoire ; `checked` est une date `AAAA-MM-JJ` (format de G3) ; le prix et la liste des fournisseurs sont relus à la source le jour de J9. Une entrée sans prix est refusée.
  - `api = openai_embeddings` : `POST <base_url>/embeddings`, corps `{model, input: [textes], encoding_format: "float"}`, réponse `data[i].embedding`, `usage`. Tout fournisseur qui ne parle pas ce dialecte n'est pas déclaré dans ce lot.
  - L'hôte est forcément celui du fournisseur : une entrée n'a pas de `base_url` propre. **Aucun hôte nouveau n'entre dans la liste d'AD-15** ; ajouter un fournisseur passe par `[[cloud.providers]]`.
- **Reranking.** `CloudReranker{id, provider_id?, kind = provider | active_llm, model?, max_tokens, pricing?, enabled}`.
  - Ce lot ne déclare qu'une entrée `kind = active_llm` : pas de `provider_id`, pas de `model`, pas de `pricing` (elle prend ceux du LLM cloud actif, `CloudModel` de la conversation). `kind = provider` exige `provider_id`, `model`, `pricing` : réservé au lot I (décision 1 B), non utilisé ici.
- **Visibilité.** Les entrées cloud sont des cartes de l'onglet « Autres modèles » (contrat 1 du SPEC, `hosting = cloud`). Sans clé du fournisseur, elles restent visibles, grisées, avec la raison écrite à côté (règle D1). L'atelier RAG ne les propose pas (décision 4 A) : elles y sont grisées avec « réservé à la brique RAG dans cette version », et **le code de l'atelier (`rag/lab.py`) n'instancie jamais un `CloudEmbedder`**.

#### 2. Adaptateur d'embedding : le contrat de l'embedder local

- `CloudEmbedder` (dans `models/cloud_embedding.py`) satisfait `Embedder` : `model_id` (l'`id` de l'entrée), `dims`, `embed_queries`, `embed_passages`, `close`. Mêmes vecteurs normalisés (`normalize`), même `last_truncated` (nombre de textes tronqués au dernier appel), même `max_tokens`.
- Les textes partent par lots d'au plus `batch_max_inputs`. Un texte plus long que `max_tokens` est tronqué avant l'envoi (estimation prudente par caractères, comptée dans `last_truncated`), jamais refusé.
- Le premier lot vérifie `len(vecteur) == dims` ; sinon `EmbedderRefused` (clé de message `models.embedding.wrong_dims`, déjà existante). Une réponse sans `embedding`, ou en nombre différent des textes envoyés, lève `EmbedderRefused` aussi.
- **Réseau.** Chaque lot passe par la fabrique de `net` (AD-15), `origin = "model"` (donc `follow_redirects=False` : un 3xx est une erreur), avec le hook `outbound_request` : l'adresse, les en-têtes (clé masquée) et **le corps exact** sont dans la trace, avant l'envoi. La garde réseau refuse tout autre hôte (`NetworkBlocked`). L'espacement `min_interval_s` et les reprises du fournisseur (AD-16) s'appliquent comme pour un tour cloud.
- **Clé.** `config.provider_key(provider)`, seule. Elle ne part que vers l'hôte de son fournisseur (la clé enregistrée pour un autre hôte est ignorée, AD-20). En mode serveur : variable d'environnement seulement, et seulement pour les fournisseurs de `[server] public_providers` quand l'audience est publique (AD-33).
- **Pas de chargement local.** Un `CloudEmbedder` n'est pas enregistré dans `LoadRegistry` (AD-8) : il ne prend pas de RAM ; sa « mémoire » dans l'onglet est « aucune ».

#### 3. L'index garde l'id du modèle cloud

- `IndexMeta.embedding_model_id` vaut l'`id` de l'entrée cloud, `dims` ses dimensions, `model_size = 0` et `model_sha256 = ""` (il n'y a pas de fichier). `corpus_sha256` est le `corpus_digest` des seuls extraits **envoyés** (audience incluse). Une clé neuve `excluded_documents` y note le nombre de documents laissés de côté.
- Un index est valable pour l'embedding actif si et seulement si `embedding_model_id` et `dims` sont les siens. Changer d'embedding (local vers cloud, ou l'inverse) rend la brique indisponible jusqu'à la reconstruction : c'est le comportement de J6, inchangé.
- L'index est par langue (`rag_index_path(lang)`) : chaque langue indexée est un envoi complet du corpus.

#### 4. Sans clé valide : indisponible, jamais de repli

- La brique RAG est « recherche indisponible » (avec la raison, en clair, dans la carte) quand l'embedding actif est cloud et que : la clé manque ; le fournisseur répond 401 ou 403 ; le fournisseur est désactivé ou fermé par la politique du mode serveur ; le réseau est refusé ou en panne ; le plafond de séance est atteint (raison : « plafond », avec les chiffres d'AD-32).
- **Aucun appel réseau supplémentaire ni aucun embedding local n'est tenté.** Le chemin de repli n'existe pas dans le code : l'indisponibilité est un état de la brique, pas une exception rattrapée. Le modèle local n'est ni chargé ni proposé automatiquement ; seul un choix d'Anaël ou de l'apprenant dans l'onglet le rend actif.
- Une panne temporaire (réseau, 429, 5xx) ne reconstruit ni ne vide l'index : il reste sur le disque, valable.
- La question d'un tour dont la recherche est indisponible est répondue sans extrait, avec la raison dite (comme pour un index à reconstruire aujourd'hui), jamais avec un autre embedding.

#### 5. Audience : seuls les documents « all » partent

- **Règle unique.** Un extrait part vers un embedding ou un reranking cloud seulement si l'audience de son document est exactement `all`. Toute autre valeur (`hr` aujourd'hui, et tout ce qu'ajoutera `Document.audience`) est restreinte. Écrite en « liste blanche » : une audience inconnue ne part pas.
- **Où.** Une seule fonction filtre, avant la mise en lots (indexation) et avant la construction de l'appel (reranking). Elle est testée avec un faux transport qui enregistre les corps (J9, J11) : aucun texte d'un document restreint n'y figure.
- **Effets.** Les documents restreints ne sont pas dans l'index cloud ; la carte RAG écrit leur nombre (`excluded_documents`). Ils ne sont pas non plus retrouvables par le profil RH tant que l'embedding cloud est actif (la carte « Droits d'accès » l'indique). Pour le reranking par le LLM cloud, les extraits restreints ne sont pas envoyés et prennent la suite des autres, dans l'ordre de l'embedding.
- **Ce qui part malgré tout.** La question de l'apprenant (embedding, à chaque tour ; reranking) : l'avertissement le dit. Cet amendement ne filtre pas le texte de la question.
- **Limite connue.** Le texte envoyé en réponse au LLM cloud actif n'est pas régi ici : c'est le comportement actuel d'un tour cloud (AD-12, AD-20).

#### 6. Dépense : le compteur FinOps de la séance, un seul

- Chaque lot d'embedding et chaque appel de reranking est un appel tarifé : `record_spend(CallCost, …)`, donc dans `_spend` (la séance) ; l'embedding d'une question et le reranking d'un tour comptent aussi dans « cette conversation » (`in_conversation = True`), l'indexation non. En mode serveur, c'est une ligne du `SpendLedger` (AD-32) avec `source = embedding` (indexation et question) ou `source = rerank`, et les quatre plafonds s'appliquent sans autre code.
- **Calcul.** Tokens d'entrée × `pricing.input_usd_per_mtok` ; le nombre de tokens est celui du `usage` renvoyé par le fournisseur, à défaut une estimation marquée « estimé ». Pas de sortie facturée pour un embedding. Le reranking par le LLM actif est compté au prix du modèle actif, entrée et sortie.
- **Plafond.** `session_cap_error` est contrôlé **avant chaque envoi** (un lot, un appel). L'indexation estime en plus son coût total avant le premier lot, pour J10 : au-delà du reste du plafond, refus chiffré, rien n'est parti. Un lot en cours n'est jamais interrompu (comme AD-32) ; le dépassement possible est borné par le coût d'un lot.
- Un seul compteur : ni un second registre, ni un compteur propre à la brique RAG. Le budget global du lot I le remplace sans toucher à cet amendement.
- La trace montre l'appel (`outbound_request`) et son coût (événement de consommation habituel) ; si J9 a besoin d'un nouvel événement, il reste dans le journal d'AD-1, ajouté par AD-23.

#### 7. Avertissement : ce qui part, dit avant que ça parte

- Rendre actif un embedding cloud (AD-21, « jamais sans confirmation ») ouvre le dialogue d'avertissement existant, focus sur « Annuler », avec : N extraits et X Mo de texte (hors extraits restreints), le fournisseur et son `hosting_text`, `training`, `notes_text`, le coût estimé en euros et en dollars, puis « à chaque tour, la question ».
- La confirmation est liée à `(id de l'embedding, corpus_digest des extraits à envoyer, langue)`. Un corpus ou une langue différents la redemandent. Elle vit dans l'`AppSession` : ni `settings.json`, ni fichier. Un redémarrage la fait redemander.
- Pour le reranking par le LLM cloud, la carte dit ce qui part à chaque tour (la question et les extraits candidats autorisés) ; l'avertissement du LLM cloud actif de la conversation vaut déjà pour le fournisseur.

#### 8. Préparation du lot I (mode serveur), sans le faire

- Clés : uniquement par `config.provider_key` ; en serveur, par l'environnement (AD-33). Rien dans `settings.json`.
- Dépense : uniquement par le port `SpendLedger` (AD-32), jamais un total propre à ce lot.
- `select_other_model`, la reconstruction d'index et la confirmation sont des capacités de `ServerPolicy` (AD-35) : fermées par défaut en serveur, ouvertes au rôle `operator`. Qui paie une indexation faite par l'opérateur (son périmètre, l'application) est à décider au lot I.
- Le corpus indexé en cloud est celui de la brique (livré avec l'application) ; les documents importés dans l'atelier ne partent pas (décision 4 A).

## Ordre et dépendances

J9 (adaptateur, déclarations, index, dépense) lit ce texte ; J10 (avertissement chiffré) lit §7 ; J11 (reranking par le LLM actif) lit §1, §5, §6 ; Q8 (serveur partagé) lit §8. Aucune de ces stories ne renomme les contrats ci-dessus sans repasser par ce document.

## Questions laissées à J9

Le dialecte exact de chaque fournisseur (paramètre de dimensions, taille de lot, champ `usage`), les prix et la liste des fournisseurs retenus (relus à la source, datés dans `checked`), le nom des clés de message et le gabarit des cartes.
