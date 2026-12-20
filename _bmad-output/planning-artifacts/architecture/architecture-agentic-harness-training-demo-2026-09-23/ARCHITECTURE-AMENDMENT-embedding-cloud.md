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

## À valider ou corriger par Anaël (8 points)

Les points 1 et 2 reprennent des décisions déjà prises (SPEC, D7 B) et en précisent l'effet. Les points 3 à 7 sont des règles **nouvelles**, que ni la spec ni les décisions du 2026-12-20 n'écrivent : elles s'appliquent seulement si vous les gardez. Le point 8 est une contradiction entre deux textes déjà retenus, à trancher.

1. **Jamais de retour au local, même en cours de séance** (SPEC, décidé). Si la clé disparaît, est refusée, si le réseau tombe ou si le plafond de dépense est atteint, la brique RAG devient « recherche indisponible » avec la raison écrite. Elle ne repasse **jamais** en silence à l'embedding local, et ne le propose pas d'elle-même : c'est vous qui rechoisissez un modèle. *Conséquence en démonstration :* si le Wi-Fi tombe pendant un partage d'écran, la recherche s'arrête au lieu de continuer avec un modèle local lent ; elle revient dès que la clé et le réseau reviennent, sans reconstruire l'index.
2. **Audience (D7 B, décidé), et ce que la règle ne couvre pas.** Vers un embedding ou un reranking cloud, seuls partent les documents du corpus livré dont l'audience vaut `all` ; les documents réservés RH ne partent pas. *Conséquences :* avec l'embedding cloud, le profil RH de la carte « Droits d'accès » ne les retrouve plus (la carte RAG le dit : « 2 documents réservés RH non indexés ») ; la **question** de l'apprenant part toujours, et l'avertissement le dit. *Ce que la règle ne couvre pas :* (a) dans le code, un document sans audience déclarée vaut `all` (`rag/corpus.py`) : c'est la déclaration de `content/rag.yaml` qui protège, pas une liste blanche ; (b) les documents de l'apprenant (Q1, Q3, Q4, Q8) n'ont pas d'audience : ils suivent l'autorisation de Q3 (décisions 31 et 32), §5 ; (c) les extraits que la brique met dans le contexte d'un **LLM cloud** actif partent avec le tour, RH compris si le profil les voit : c'est le comportement actuel, non changé ici.
3. **Reranking par le LLM cloud : les extraits restreints restent derrière.** Le reranking cloud est « le LLM cloud actif note les extraits » (décision 1 C). La section `[[cloud.rerankers]]` n'existe pas encore : J11 la crée avec une seule entrée « LLM actif », sans `provider_id` ; un vrai fournisseur de reranking (décision 1 B) est pour le lot I. Règle nouvelle : quand un extrait restreint est parmi les candidats (embedding local), il n'est pas envoyé à noter et garde sa place après les extraits notés, dans l'ordre de l'embedding.
4. **Prix obligatoire.** Une entrée d'embedding cloud **sans prix déclaré est refusée au chargement** (contrairement à un LLM cloud, dont le prix peut manquer) : sans prix, pas d'estimation à montrer ni de plafond à tenir. (Le refus d'un coût estimé au-delà du reste du plafond, avant tout envoi, vient de J10 : décidé.)
5. **Confirmation pour la séance seulement.** La confirmation « le corpus part hors du poste » n'est écrite ni dans `settings.json` ni ailleurs. Après un redémarrage, un index cloud déjà construit et valable sert sans nouvelle confirmation (seule la question part, comme un LLM cloud mémorisé est repris sans réafficher l'avertissement, AD-21) ; toute **reconstruction** la redemande, chiffres à jour, comme un corpus changé ou une autre langue (J10).
6. **Confirmation dans l'intention.** Rendre actif un embedding cloud passe `select_other_model{category, id, acknowledged: true}` (champ ajouté au contrat 3 du SPEC, sur le modèle de `select_model` d'AD-21) ; sans lui, refus « avertissement non confirmé ».
7. **Troncature.** Un texte plus long que `max_tokens` est coupé avant l'envoi, selon une estimation prudente par caractères, et compté (`last_truncated`), comme l'embedder local le fait déjà avec le compte exact de llama.cpp ; il n'est jamais refusé.
8. **Contradiction à trancher : décision 4 et Q8.** La décision 4 réserve l'embedding cloud à la brique RAG « pour ce run » ; or Q8 (spec `v2-modeles-donnees`, même run, après J9) l'ajoute à l'atelier RAG. Cet amendement n'interdit pas Q8 : ses contrats (§1 à §7) servent tels quels à l'atelier. Dites si Q8 reste dans ce run (décision 4 levée pour Q8) ou en sort.

Mises à jour de la spine à valider avec ce texte (elles écrivent ce que le code fait déjà) : AD-20 « Accès à la clé » nomme `config.provider_key` (clé de fournisseur, C1) à côté de `config.cloud_key` ; AD-15 dit que l'hôte d'un `[[cloud.providers]]` activé est autorisé (`Config.allowed_hosts`) et ajoute l'embedding et le reranking cloud à la liste fermée des sorties hors brique.

## Ce que cet amendement amende (code actuel)

| Symbole actuel | Où | Ce qui change |
|---|---|---|
| `CloudModel`, `CloudProvider`, `Config.cloud_providers`, `Config.cloud_models`, `Config.allowed_hosts` | `config.py` | Deux modèles voisins `CloudEmbedding` et `CloudReranker`, mêmes règles (`_Strict`, aucun champ de clé), même héritage du fournisseur que `[[cloud.models]]` ; `allowed_hosts` ne change pas (l'hôte est celui du fournisseur, déjà autorisé). |
| `provider_key`, `provider_key_slot`, `provider_key_source` | `config.py` | Servent tels quels (C1, C5a : emplacement `provider:<id>` d'`api_keys.json`, puis les anciens emplacements des modèles du fournisseur, chacun seulement pour son hôte, sinon `key_env`). Aucun nouvel accès à une clé. AD-20 ne nommait que `cloud_key` : la spine nomme désormais aussi `provider_key`. |
| `Config.allowed_hosts` | `config.py` | Inchangé : il contient déjà l'hôte de chaque `[[cloud.providers]]` activé (C1), ce que la spine (AD-15) n'écrivait pas. |
| Intention `select_other_model{category, id}` | contrat 3 du SPEC (J5) | Gagne `acknowledged` pour une entrée cloud (§7). |
| `Embedder` (Protocol), `EmbedderRefused`, `normalize`, `LlamaCppEmbedder` | `models/embedding.py` | Inchangés. `CloudEmbedder` (nouveau `models/cloud_embedding.py`) est un second adaptateur du même port. |
| `Reranker` (Protocol), `RerankerRefused`, `RerankScore` | `models/reranker.py` | Inchangés. `CloudLlmReranker` (nouveau `models/cloud_rerank.py`, J11) est un second adaptateur. |
| `record_spend`, `session_spend`, `session_cap_error`, `run_call`, `CallCost` | `models/cloud_base.py` | `session_cap_error` accepte toute entrée tarifée (pas seulement `CloudModel`) ; l'embedding passe par `record_spend`. |
| `IndexMeta`, `build_index`, `corpus_digest`, `read_meta` | `rag/index.py` | `embedding_model_id` porte l'id cloud ; `model_size` et `model_sha256` restent vides ; une clé `excluded_documents` s'ajoute (valeur 0 par défaut pour un index existant). |
| `Config.rag_index_path(lang)`, `AppSession._rag_index_path` | `config.py`, `session/app_session.py` | Inchangés : un index par langue, donc un envoi de corpus par langue. |
| `rag_rerank_candidates` | `config.py` | Inchangé : c'est le nombre d'extraits envoyés au LLM qui rerank. |
| `Document.audience` (`Literal["all", "hr"]`, défaut `all`), `access.py` (profils `all`, `hr`) | `rag/corpus.py`, `rag/access.py` | Lues, jamais modifiées : source de la règle d'audience du corpus livré. |
| `net` (fabrique), `NetworkBlocked`, `outbound_request` | AD-15 | Aucun changement de mécanisme ; un nouvel appelant. |
| `CappedApi`, `read_key` | `rag/decision.py` | Modèle de forme, non modifiés. |
| Dialogue `#cloud-warning` | `web/static/diagnostic.html` | Réutilisé par J10 avec un contenu « corpus ». |

## Règles

### AD-40 — Embedding et reranking cloud : un adaptateur de plus, jamais un repli

- **Binds :** `config`, `models`, `rag`, `session`, FinOps (AD-32), clés (AD-20, AD-33), garde réseau (AD-15), avertissement cloud (AD-21), J9 à J11, Q3, Q4 et Q8 (documents de l'apprenant, atelier RAG).
- **Prevents :** un corpus qui part sans que l'apprenant le sache ; un document réservé envoyé à un tiers ; un retour silencieux à un embedding local qui change les résultats sans le dire ; une dépense hors du compteur de séance ; un nouvel hôte ou une nouvelle clé par la bande.

#### 1. Déclaration : `[[cloud.embeddings]]` et `[[cloud.rerankers]]`

- **Héritage.** Une entrée porte `provider_id`, qui désigne un `[[cloud.providers]]` activé. Elle hérite de lui `base_url`, `auth_header`, `extra_headers`, `hosting_text`, `training`, `notes_text`, et les champs de politique de données d'E3 (comme `_with_provider` pour `[[cloud.models]]`). Fournisseur absent ou `enabled = false` : l'entrée est écartée au chargement, avec un `diagnostic_check` d'avertissement et la raison, sans bloquer le lancement (même règle qu'AD-20).
- **Embedding.** `CloudEmbedding{id, provider_id, model, api = openai_embeddings, dims, max_tokens, batch_max_inputs, query_prefix = "", passage_prefix = "", pricing{input_usd_per_mtok, checked}, enabled}`.
  - `extra = "forbid"`, aucun champ de clé (AD-20). `id` (`[a-z0-9_]+`) est unique **parmi tous les embeddings, locaux (`[rag.embedding]`, fastembed) et cloud**, parce qu'il est écrit dans l'index.
  - `pricing` est obligatoire ; `checked` est une date `AAAA-MM-JJ` (format de G3) ; le prix et la liste des fournisseurs sont relus à la source le jour de J9. Une entrée sans prix est refusée.
  - `api = openai_embeddings` : `POST <base_url>/embeddings`, corps `{model, input: [textes], encoding_format: "float"}`, réponse `data[i].embedding`, `usage`. Tout fournisseur qui ne parle pas ce dialecte n'est pas déclaré dans ce lot.
  - L'hôte est forcément celui du fournisseur : une entrée n'a pas de `base_url` propre. **Aucun hôte nouveau n'entre dans la liste d'AD-15** ; ajouter un fournisseur passe par `[[cloud.providers]]`.
- **Reranking.** `CloudReranker{id, provider_id?, kind = provider | active_llm, model?, max_tokens, pricing?, enabled}`. La section `[[cloud.rerankers]]` n'existe pas encore dans `config.py` ni dans `harness-lab.toml` : J11 la crée.
  - Ce lot ne déclare qu'une entrée `kind = active_llm` : pas de `provider_id`, pas de `model`, pas de `pricing` (elle prend ceux du LLM cloud actif, `CloudModel` de la conversation). `kind = provider` exige `provider_id`, `model`, `pricing` : prévu pour le lot I (décision 1 B), non utilisé ici.
- **Visibilité.** Les entrées cloud sont des cartes de l'onglet « Autres modèles » (contrat 1 du SPEC, `hosting = cloud`). Sans clé du fournisseur, elles restent visibles, grisées, avec la raison écrite à côté (règle D1).
- **Atelier RAG.** J9 à J11 ne branchent l'embedding cloud que dans la brique (décision 4 A) ; tant que Q8 n'est pas livrée, l'atelier montre ces entrées grisées avec « réservé à la brique RAG dans cette version ». `CloudEmbedder`, `CloudLlmReranker` et les règles §4 à §7 ne dépendent pas de la brique : Q8 (option « cloud » de l'atelier, même run, point 8 ci-dessus) les réutilise tels quels, sans rien redéclarer, avec son avertissement par expérience et l'autorisation de Q3 sur les documents de l'apprenant.

#### 2. Adaptateur d'embedding : le contrat de l'embedder local

- `CloudEmbedder` (dans `models/cloud_embedding.py`) satisfait `Embedder` : `model_id` (l'`id` de l'entrée), `dims`, `embed_queries`, `embed_passages`, `close`. Mêmes vecteurs normalisés (`normalize`) ; comme `LlamaCppEmbedder` (hors du Protocol), il expose `max_tokens` et `last_truncated` (nombre de textes tronqués au dernier appel).
- Les textes partent par lots d'au plus `batch_max_inputs`. Un texte plus long que `max_tokens` est tronqué avant l'envoi (estimation prudente par caractères, comptée dans `last_truncated`), jamais refusé (point 7 à valider).
- Le premier lot vérifie `len(vecteur) == dims` ; sinon `EmbedderRefused` (clé de message `models.embedding.wrong_dims`, déjà existante). Une réponse sans `embedding`, ou en nombre différent des textes envoyés, lève `EmbedderRefused` aussi.
- **Réseau.** Chaque lot passe par la fabrique de `net` (AD-15), `origin = "model"` (donc `follow_redirects=False` : un 3xx est une erreur), avec le hook `outbound_request` : l'adresse, les en-têtes (clé masquée) et **le corps exact** sont dans la trace, avant l'envoi. La garde réseau refuse tout autre hôte (`NetworkBlocked`). Portée tracée : à l'indexation (hors tour), `turn_id = null`, `component = rag.retriever` ; pour la question d'un tour, la portée du tour, `component = rag.retriever` ; pour le reranking, la portée du tour, `component = rag.reranker`. Cette sortie entre dans la liste fermée d'AD-15. L'espacement `min_interval_s` et les reprises du fournisseur (AD-16) s'appliquent comme pour un tour cloud.
- **Clé.** `config.provider_key(provider)`, seule (la fonction de C1 et C5a, déjà dans le code ; AD-20 la nomme désormais à côté de `cloud_key`). Elle ne part que vers l'hôte de son fournisseur (la clé enregistrée pour un autre hôte est ignorée, AD-20). En mode serveur : variable d'environnement seulement, et seulement pour les fournisseurs de `[server] public_providers` quand l'audience est publique (AD-33) ; `provider_key` lit aujourd'hui `api_keys.json` : le lot I lui applique la même fermeture qu'à `cloud_key`.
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

#### 5. Ce qui a le droit de partir : audience du corpus, autorisation de l'apprenant

- **Corpus livré (D7 B).** Un extrait d'un document du corpus livré (`content/rag.yaml`) part vers un embedding ou un reranking cloud seulement si l'audience de son document est exactement `all`. Toute autre valeur (`hr` aujourd'hui, et tout ce qu'ajoutera `Document.audience`) est restreinte : le test s'écrit `audience == "all"`, jamais `audience != "hr"`. Limite : `Document.audience` vaut `all` par défaut (`rag/corpus.py`), donc un document réservé doit être déclaré comme tel ; ce lot ne change pas ce défaut.
- **Documents de l'apprenant (décisions 31 et 32 ; Q3, Q4, Q8).** Ils n'ont pas d'audience et ne passent jamais par la règle ci-dessus. Ils partent seulement si l'apprenant a autorisé **ce fournisseur pour cette séance** (Q3 : `_docs_cloud_allowed`, jamais mémorisé) ; sinon l'étape est refusée avec la raison de Q3 et rien n'est envoyé. Un texte dont l'origine (corpus livré ou apprenant) n'est pas connue ne part pas.
- **Où.** Une seule fonction décide pour chaque extrait, avant la mise en lots (indexation) et avant la construction de l'appel (reranking) ; elle reçoit l'origine de l'extrait, son audience et le fournisseur visé. Elle est testée avec un faux transport qui enregistre les corps (J9, J11 ; Q8 pour les documents de l'apprenant) : aucun texte refusé n'y figure.
- **Effets.** Les documents restreints ne sont pas dans l'index cloud ; la carte RAG écrit leur nombre (`excluded_documents`). Ils ne sont pas non plus retrouvables par le profil RH tant que l'embedding cloud est actif (la carte « Droits d'accès » l'indique). Pour le reranking par le LLM cloud, les extraits restreints ne sont pas envoyés et prennent la suite des autres, dans l'ordre de l'embedding (point 3 à valider).
- **Ce qui part malgré tout.** La question de l'apprenant (embedding, à chaque tour ; reranking) : l'avertissement le dit. Cet amendement ne filtre pas le texte de la question.
- **Limite connue.** Les extraits que la brique place dans le contexte d'un LLM cloud actif partent avec le tour et ne sont pas régis ici : c'est le comportement actuel d'un tour cloud (AD-12, AD-20) ; pour les documents de l'apprenant, Q3 le régit.

#### 6. Dépense : le compteur FinOps de la séance, un seul

- Chaque lot d'embedding et chaque appel de reranking est un appel tarifé : `record_spend(CallCost, …)`, donc dans `_spend` (la séance) ; l'embedding d'une question et le reranking d'un tour comptent aussi dans « cette conversation » (`in_conversation = True`), l'indexation non. En mode serveur, c'est une ligne du `SpendLedger` (AD-32) avec `source = embedding` (indexation et question) ou `source = rerank`.
- **Plafonds du mode serveur.** Les quatre plafonds d'AD-32 sont contrôlés dans `run_call`, que l'embedding n'emprunte pas (ce n'est pas un appel de chat en flux) ; `session_cap_error` ne contrôle que `max_session_usd`. Le lot I doit donc écrire le contrôle des quatre plafonds comme une fonction appelée à la fois par `run_call` et par `CloudEmbedder` (et le reranking s'il n'emprunte pas `run_call`) : ce n'est pas gratuit, c'est une contrainte posée au lot I.
- **Calcul.** Tokens d'entrée × `pricing.input_usd_per_mtok` ; le nombre de tokens est celui du `usage` renvoyé par le fournisseur, à défaut une estimation marquée « estimé ». Pas de sortie facturée pour un embedding. Le reranking par le LLM actif est compté au prix du modèle actif, entrée et sortie.
- **Plafond.** `session_cap_error` est contrôlé **avant chaque envoi** (un lot, un appel). L'indexation estime en plus son coût total avant le premier lot, pour J10 : au-delà du reste du plafond, refus chiffré, rien n'est parti. Un lot en cours n'est jamais interrompu (comme AD-32) ; le dépassement possible est borné par le coût d'un lot.
- Un seul compteur : ni un second registre, ni un compteur propre à la brique RAG. Le budget global du lot I le remplace sans toucher à cet amendement.
- La trace montre l'appel (`outbound_request`) et son coût (événement de consommation habituel) ; si J9 a besoin d'un nouvel événement, il reste dans le journal d'AD-1, ajouté par AD-23.

#### 7. Avertissement : ce qui part, dit avant que ça parte

- Rendre actif un embedding cloud (AD-21 empêche « un modèle cloud choisi d'office ou sans confirmation ») ouvre le dialogue d'avertissement existant, focus sur « Annuler », avec : N extraits et X Mo de texte (hors extraits restreints), le fournisseur et son `hosting_text`, `training`, `notes_text`, le coût estimé en euros et en dollars, puis « à chaque tour, la question ».
- **Intention.** Le dialogue envoie `select_other_model{category: embedding, id, acknowledged: true}` ; pour une entrée cloud sans `acknowledged`, la session refuse avec la raison « avertissement non confirmé », comme `select_model` (AD-21). Le champ s'ajoute au contrat 3 du SPEC (point 6 à valider).
- La confirmation est liée à `(id de l'embedding, corpus_digest des extraits à envoyer, langue)`. Un corpus ou une langue différents la redemandent. Elle vit dans l'`AppSession` : ni `settings.json`, ni fichier. Après un redémarrage, un index cloud déjà construit et valable sert sans la redemander (seule la question part, comme un LLM cloud mémorisé, AD-21) ; toute reconstruction la redemande (point 5 à valider).
- Pour le reranking par le LLM cloud, la carte dit ce qui part à chaque tour (la question et les extraits candidats autorisés) ; l'avertissement du LLM cloud actif de la conversation vaut déjà pour le fournisseur.

#### 8. Préparation du lot I (mode serveur), sans le faire

- Clés : uniquement par `config.provider_key` ; en serveur, par l'environnement (AD-33). Rien dans `settings.json`.
- Dépense : uniquement par le port `SpendLedger` (AD-32), jamais un total propre à ce lot.
- `select_other_model`, la reconstruction d'index et la confirmation sont des capacités de `ServerPolicy` (AD-35) : fermées par défaut en serveur, ouvertes au rôle `operator`. Qui paie une indexation faite par l'opérateur (son périmètre, l'application) est à décider au lot I.
- Dans J9 à J11, le corpus indexé en cloud est celui de la brique (livré avec l'application). Les documents de l'apprenant n'y partent qu'avec Q4 ou Q8, et seulement après l'autorisation de Q3 (§5).

## Ordre et dépendances

J9 (adaptateur, déclarations, index, dépense) lit ce texte ; J10 (avertissement chiffré) lit §7 ; J11 (reranking par le LLM actif) lit §1, §5, §6 ; Q3, Q4 et Q8 (documents de l'apprenant, atelier RAG) lisent §1, §2, §5, §6 et §7 ; le lot I (serveur partagé) lit §6 et §8. Aucune de ces stories ne renomme les contrats ci-dessus sans repasser par ce document.

## Questions laissées à J9

Le dialecte exact de chaque fournisseur (paramètre de dimensions, taille de lot, champ `usage`), les prix et la liste des fournisseurs retenus (relus à la source, datés dans `checked`), le nom des clés de message et le gabarit des cartes.

## Revue

### Passe 1 (2026-12-20, SHA revu 54656614, CI absente)

Texte seulement, branche non poussée : pas de run de CI de branche. Base `origin/main` 28c4313e à jour.

- Important · medium · second avis 1 · corrigé : « l'atelier n'instancie jamais un `CloudEmbedder` » interdisait Q8 ; contrats déclarés réutilisables par l'atelier, contradiction décision 4 / Q8 au point 8.
- Important · medium · second avis 2 · corrigé : la règle d'audience ignorait les documents de l'apprenant (Q3, Q4, Q8, décisions 31 et 32) ; §5 les soumet à l'autorisation de Q3 ; ajout du défaut `audience = all` de `rag/corpus.py`, qui ôtait son sens à la « liste blanche ».
- Important · medium · second avis 3 · corrigé : « les quatre plafonds s'appliquent sans autre code » était faux (`run_call` seul) ; §6 pose la contrainte au lot I.
- Important · medium · second avis 4 · corrigé : redemande après redémarrage précisée (index existant utilisable, reconstruction redemandée), troncature ajoutée ; toutes les règles nouvelles sont aux points 3 à 7.
- Important · medium · second avis 5 · corrigé : AD-20 ne nommait que `cloud_key` ; la spine nomme `provider_key` (déjà dans le code, C1, C5a).
- Important · medium · second avis 6 · corrigé : sortie ajoutée à la liste fermée d'AD-15, avec sa portée (`turn_id = null` à l'indexation, `rag.retriever`, `rag.reranker`).
- Nit · low · second avis 7 à 11 · corrigés : hôte des fournisseurs écrit dans AD-15 ; « partout où des extraits partent » restreint ; Q8 n'est pas le serveur partagé ; `[[cloud.rerankers]]` créée par J11 ; citation d'AD-21 exacte ; `acknowledged` ajouté à `select_other_model` (point 6).
- Nit · low · second avis 12, 13 · reportés (hors J8) : numéros de ligne périmés dans `invoke_dev_with` de J9 (les règles du run disent de chercher le symbole) ; `J11 depends_on J15` à vérifier au sprint planning.
