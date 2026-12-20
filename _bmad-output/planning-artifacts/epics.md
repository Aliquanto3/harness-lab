---
stepsCompleted: [1, 2, 3]
inputDocuments:
  - _bmad-output/planning-artifacts/spec-autres-modeles.md
  - _bmad-output/planning-artifacts/architecture/architecture-agentic-harness-training-demo-2026-09-23/ARCHITECTURE-SPINE.md (AD-8, AD-15, AD-20, AD-22, AD-23)
---

# HarnessLab, page Modèles en deux onglets (« LLM » et « Autres modèles ») : découpage en epics

## Vue d'ensemble

Ce document découpe la spec `spec-autres-modeles.md` (cadrage terminé, décisions D1 à D9 tranchées par Anaël le 2026-12-19) en epics et stories prêtes pour la chaîne `dev-story` → `second-avis` → `reviewer`. La spec tient lieu de PRD ; les contraintes techniques viennent des décisions d'architecture qu'elle cite.

Numérotation : les epics 12 à 17 existent déjà dans `sprint-status.yaml`. Les trois lots prennent donc les numéros 18 (lot 1, local), 19 (lot cloud) et 20 (lot compression). Chaque story garde son identifiant de spec (AM-n) entre parenthèses.

## Inventaire des exigences

### Exigences fonctionnelles

FR1 : Un registre unique liste tous les modèles non LLM : déclarations de `harness-lab.toml` (`[rag.embedding]`, `[[rag_lab.embeddings]]`, `[rag.reranker]`, `[[rag_lab.rerankers]]`, `[rag_lab.decision.classifier]`, garde-fous), le modèle fastembed de `settings.json`, l'API de décision d'OpenRouter (`[rag_lab.decision]`, carte cloud en lecture seule : elle se choisit dans l'atelier, D1 A, et la carte le dit) et les fichiers spécialisés trouvés sur le disque (E1, `engine.specialized_role`). Pour chacun : catégorie, rôle, utilisateurs (brique, atelier), taille, RAM mesurée et poste de mesure, licence, hébergement, état. Route `GET /api/other_models`.
FR2 : Les garde-fous à classifieur (Prompt Guard 2 22M, DistilBERT toxicité) sont déclarés dans le toml (`[[guardrails.models]]`) et non plus en constantes Python ; ils se téléchargent par `download_model` avec la cible `guardrail:<id>`.
FR3 : Les garde-fous ne se téléchargent plus en silence au premier usage : ils affichent « Télécharger », comme la carte RAG. Prompt Guard garde son étape de licence Meta et de jeton (sonde HEAD avant tout poids).
FR4 : La page Modèles (`diagnostic.html`) a deux onglets, « LLM » et « Autres modèles » ; l'onglet ouvert est dans l'adresse (`#autres-modeles`), pour qu'un lien ouvre directement le bon onglet.
FR5 : La section « Modèles spécialisés » d'E1 quitte l'onglet LLM, remplacée par une ligne de renvoi (« N modèles spécialisés : voir l'onglet Autres modèles »).
FR6 : L'onglet « Autres modèles » a des filtres : puces de catégorie avec compteur (Toutes, Embedding, Reranking, Décision, Garde-fous, Compression), « Local / Cloud », « Téléchargés / À télécharger », avec les conventions de l'onglet LLM.
FR7 : Chaque modèle a une carte : nom et éditeur, catégorie, rôle en une phrase, qui s'en sert, taille et RAM mesurée (avec « PC cible » ou « PC de dév. »), licence, hébergement, état (Actif, Disponible, À télécharger, Téléchargement en cours, Indisponible avec la raison) ; actions « Télécharger », « Rendre actif », « Arrêter ».
FR8 : Tous les téléchargements passent par `POST /api/intentions/download_model` (sha256 vérifié, place disque contrôlée comme au lot 5c-4), un seul à la fois, progression partagée entre les écrans.
FR9 : Les fichiers du disque déclarés sont fusionnés avec leur carte par chemin ; les autres vont dans une section repliée « Trouvés sur le disque, non déclarés (N) », avec le rôle lu dans l'en-tête et une aide pour les déclarer.
FR10 : Un modèle actif par catégorie pour la brique (pas pour l'atelier, D1 A), choisi par une intention `select_other_model` et écrit dans `settings.json` sous `active_models.{embedding|reranking|decision|guardrail_injection|guardrail_toxicity|compression}` (la clé `compression` est réservée dès le lot 1 : la carte « Compression par règles » y est l'active par défaut) ; sans valeur, la déclaration du toml vaut.
FR11 : Un changement de modèle actif n'est accepté qu'en `idle` (classe b) ; le budget mémoire est contrôlé avant de libérer l'ancien modèle, et un refus chiffré garde l'ancien.
FR12 : Un modèle absent du disque ne peut pas devenir actif (« Télécharger » puis « Rendre actif ») ; un `id` actif qui n'existe plus revient au modèle du toml, avec un avertissement dans la carte.
FR13 : La conséquence d'un changement est affichée avant la confirmation (reranking et décision : rien à refaire ; embedding : reconstruire l'index).
FR14 : Changer l'embedding actif rend la brique RAG indisponible tant que l'index n'est pas reconstruit ; l'interface enchaîne « Rendre actif → Reconstruire » (bouton `build_rag_index`), avec la durée estimée sur le corpus. Les index de l'atelier faits avec l'ancien modèle restent valides.
FR15 : Les boutons de téléchargement dispersés (carte RAG, sous-option Reranking, étape Composer de l'atelier, garde-fous) restent en place (D4 A), appellent la même route, affichent le même état que la carte de l'onglet, et gagnent un lien « Voir dans Autres modèles ».
FR16 : Les garde-fous apparaissent dans l'onglet et se téléchargent depuis lui, sans choix d'un autre classifieur (D5 A).
FR17 : La catégorie Compression montre une carte « Compression par règles, sans modèle », qui renvoie à la brique (D3 A) ; « Retrieval » n'est pas une catégorie, la carte d'un embedding dit « sert à la recherche (retrieval) » (D2 A).
FR18 : Embedding cloud chez les fournisseurs déjà déclarés (Mistral `mistral-embed`, Google `gemini-embedding-001`, OpenAI `text-embedding-3-small` et `-large`) par des entrées `[[cloud.embeddings]]` qui héritent d'un `provider_id` et déclarent `model`, `dims`, `max_tokens`, `pricing` ; la clé `provider:<id>` d'`api_keys.json` sert et ne part que vers son fournisseur.
FR19 : L'index garde l'`id` du modèle cloud ; sans clé valide, la recherche de la brique est indisponible avec la raison, et rien ne repasse en local en silence.
FR20 : Les documents à audience restreinte (`audience` autre que `all` dans `rag.yaml`) ne partent pas vers un embedding cloud ; ils manquent à l'index cloud, et la carte le dit (D7 B).
FR21 : Rendre actif un embedding cloud ouvre une confirmation chiffrée (« tout le corpus : N extraits, X Mo de texte, vers <fournisseur> (<hébergement>) », puis la question à chaque tour), avec `training` et `notes_text` du fournisseur ; une reconstruction avec un corpus qui a changé la redemande, chiffres à jour.
FR22 : FinOps compte les tokens d'embedding cloud au prix déclaré.
FR23 : Le registre expose par catégorie une liste `cloud_equivalents` ; la carte affiche « aucun équivalent cloud déclaré » quand elle est vide (reranking pour toujours selon D6 A, embedding jusqu'à AM-8, qui la remplit). AM-10 reste au backlog.
FR24 : Un banc court mesure les variantes de compression sur le PC cible (taille, RAM, durée, qualité sur 10 textes français : résultats d'outils, extraits RAG) et dit si LLMLingua-2 est utilisable sur CPU.
FR25 : Deux variantes de compression sans nouveau modèle sur le port `Compressor` : « surprise » (le SLM chargé calcule la surprise de chaque token, sans génération) et « abstractive » (le LLM actif résume) ; la variante active se choisit comme un modèle actif de la catégorie Compression, sans rien à reconstruire.
FR26 : Variante LLMLingua-2, si le banc la retient : déclarée dans le toml, téléchargeable depuis l'onglet, chargée en ONNX.
FR27 : Vue « Comparer » : le même texte passe par chaque variante disponible ; côte à côte, texte obtenu, tokens avant et après, taux, durée, RAM ajoutée ; elle rappelle qu'une variante abstractive avec un LLM cloud envoie le texte hors du poste.
FR28 : Documentation : `docs/modeles.md` gagne une section « Autres modèles », avec les surcouches en et de.

### Exigences non fonctionnelles

NFR1 : Tout tourne sur CPU/RAM sans GPU, sur un PC pro de 16 Go sans droits administrateur ; aucune dépendance lourde nouvelle (pas de torch : Kompress reste désactivé, D3).
NFR2 : Tout modèle chargé passe par le `LoadRegistry` et le budget mémoire (AD-8) ; un refus est chiffré en français et garde l'état précédent.
NFR3 : Toute requête hors du poste passe par la fabrique `net`, vérifie la liste d'hôtes autorisés et laisse un `outbound_request` dans la trace (AD-15) ; une clé n'est jamais tracée ni renvoyée au front.
NFR4 : Les réglages ne s'écrivent que par la session, par effets `SettingWrite` (AD-23) ; `active_models` vit à côté de `selected_model` dans `settings.json`, pour suivre son sort dans la future architecture du serveur partagé (§ 5).
NFR5 : Textes d'interface en français, surcouches en et de sous `content/i18n/{en,de}/` (mêmes noms de fichiers).
NFR6 : Pédagogie d'abord : chaque carte explique le rôle du modèle et le coût d'un autre choix.
NFR7 : Tests et E2E réalignés : `tests/test_specialized_models.py`, `tests/test_ui_texts.py`, `tests/test_rag_lab_embeddings.py` ; E2E `_diagnostic_card_states`, `s_rag`, `s_rag_rerank` ; nouveau scénario `other_models`.

### Exigences complémentaires (architecture)

- AD-8 : le contrôle de changement compte `min(RSS, max(base, RSS − part du modèle remplacé)) + coût du nouveau` avant toute libération ; les composants non génératifs coexistent avec le modèle génératif dans le budget ; un modèle cloud coûte 0.
- AD-15 : embedding cloud par `net`, avec `origin` dédié, en-têtes tracés selon `PUBLIC_HEADERS`, redirections refusées pour les appels de modèle.
- AD-20 : **amendement à écrire et à valider avant AM-8, story 19.1 `(humaine)`**, en partant de la configuration des fournisseurs telle que le run C1 du 2026-12-18 l'a laissée : déclarations `[[cloud.embeddings]]` (et `[[cloud.rerankers]]` réservée), héritage du `provider_id`, `extra = "forbid"`, fusion toml / `settings.json` par `id` comme `CloudModel`, accès à la clé par `config.cloud_key` seul.
- AD-22 : toute nouvelle compression est un `Compressor`, appliqué à `transform_context` sur les seuls `tool_result` et `rag_excerpt`, tracé avec l'avant et l'après ; l'index RAG porte l'`id` de son modèle d'embedding, et un modèle différent rend la brique indisponible avec la raison.
- AD-23 : `select_other_model` est une intention de classe (b) qui produit des `SettingWrite`.
- Un futur serveur partagé (§ 5 de la spec) est hors périmètre ; à traiter dans une session `bmad-architecture` à part.

### Exigences UX

UX-DR1 : Onglets en haut de la page Modèles, avec la même apparence que les onglets existants de l'application ; ancre `#autres-modeles`.
UX-DR2 : Puces de filtre avec compteur, mêmes conventions et mêmes composants que les filtres de l'onglet LLM.
UX-DR3 : La carte d'un modèle suit la densité de la page Modèles (C4) ; états visibles par une pastille ; la conséquence d'un « Rendre actif » est affichée dans une confirmation avant toute action.
UX-DR4 : Section repliée « Trouvés sur le disque, non déclarés (N) », fermée par défaut.
UX-DR5 : La progression d'un téléchargement est la même sur la carte de l'onglet et sur le bouton dispersé correspondant.

### Couverture des FR

FR1 : Epic 18 - registre unique et route `GET /api/other_models`
FR2 : Epic 18 - garde-fous déclarés dans le toml, cible `guardrail:<id>`
FR3 : Epic 18 - fin du téléchargement silencieux des garde-fous
FR4 : Epic 18 - deux onglets, ancre `#autres-modeles`
FR5 : Epic 18 - section E1 remplacée par une ligne de renvoi
FR6 : Epic 18 - filtres de l'onglet
FR7 : Epic 18 - carte d'un modèle
FR8 : Epic 18 - téléchargement centralisé
FR9 : Epic 18 - fichiers du disque fusionnés ou « non déclarés »
FR10 : Epic 18 - modèle actif par catégorie, `active_models`
FR11 : Epic 18 - changement en `idle`, budget contrôlé avant libération
FR12 : Epic 18 - modèle absent ou `id` disparu
FR13 : Epic 18 - conséquence affichée avant confirmation
FR14 : Epic 18 - embedding actif et reconstruction de l'index
FR15 : Epic 18 - boutons dispersés alignés
FR16 : Epic 18 - garde-fous visibles et téléchargeables depuis l'onglet
FR17 : Epic 18 - carte « Compression par règles », pas de catégorie Retrieval
FR18 : Epic 19 - embedding cloud chez Mistral, Google, OpenAI
FR19 : Epic 19 - index à l'`id` cloud, pas de repli local silencieux
FR20 : Epic 19 - documents à audience restreinte exclus
FR21 : Epic 19 - confirmation chiffrée, redemande si le corpus change
FR22 : Epic 19 - FinOps des tokens d'embedding
FR23 : Epic 18 (champ `cloud_equivalents`, vide au lot 1) et Epic 19 (AM-8 remplit l'embedding ; AM-10 au backlog)
FR24 : Epic 20 - banc des variantes de compression
FR25 : Epic 20 - variantes « surprise » et « abstractive », variante active
FR26 : Epic 20 - LLMLingua-2 selon le banc
FR27 : Epic 20 - vue « Comparer »
FR28 : Epic 18 (partie locale) ; Epic 19 complète la section pour le cloud

## Liste des epics

### Epic 18 : Voir et choisir les modèles non LLM du harnais (lot 1, local)

Le stagiaire ouvre l'onglet « Autres modèles » de la page Modèles et y voit, par catégorie, tous les modèles que le harnais charge en plus du LLM : leur rôle, la brique qui s'en sert, leur taille et leur RAM. Il les télécharge depuis une seule carte (ou depuis le bouton de la brique, branché sur le même état), et choisit le modèle actif de la brique pour l'embedding, le reranking et la décision, en voyant avant de confirmer ce que le changement coûte. Tout reste local, sans clé.

**FR couvertes :** FR1 à FR17, FR23 (mention), FR28 (partie locale)
**Stories (vagues du § 6, V0 à V3) :** V0 AM-1 · AM-3 ; V1 AM-4 · AM-2 ; V2 AM-5 · AM-7 ; V3 AM-6 ★ · AM-11
**Notes :** livrable seul (D8 A). AM-6 est la story pivot à risque (multi-couches, spec relue avant le code). AM-11 part en parallèle d'AM-6 (aucun fichier commun), écrite d'après la spec et réalignée après la fusion d'AM-6. AM-5 réserve la clé `active_models.compression`. Tests et E2E à réaligner (NFR7).

### Epic 19 : Remplacer l'embedding local par un équivalent cloud, en sachant ce qui part (lot cloud)

Le formateur peut rendre actif un embedding cloud d'un fournisseur déjà déclaré (Mistral, Google, OpenAI) avec la clé qu'il a déjà saisie. Avant, une confirmation chiffrée lui dit combien d'extraits et de Mo de texte partiront, vers qui, et ce que le fournisseur en fait ; les documents à audience restreinte restent sur le poste. FinOps compte le coût. Le reranking cloud est reporté (D6 A).

**FR couvertes :** FR18 à FR22, FR23 (AM-10 au backlog), FR28 (partie cloud)
**Stories (V4 à V6) :** 19.1 amendement d'AD-20 `(humaine)`, AM-8 ← 19.1, AM-9, AM-10 (reportée, backlog)
**Notes :** dépend de l'Epic 18 (modèle actif d'embedding). La porte AD-20 est une story à part entière, validée par Anaël, pour que le suivi du run affiche « attente humaine » plutôt qu'un AM-8 bloqué. AM-8 remplit `cloud_equivalents` pour l'embedding ; AM-9 complète `docs/modeles.md` pour le cloud. Recette avec des clés réelles.

### Epic 20 : Comparer plusieurs façons de compresser le contexte (lot compression)

Le stagiaire passe le même résultat d'outil ou le même extrait par plusieurs compressions (règles, surprise mesurée par le SLM, classifieur LLMLingua-2, résumé) et voit côte à côte le texte obtenu, le gain en tokens, la durée et la RAM. Il choisit la variante active de la brique comme un modèle actif. Message pédagogique : un LLM peut servir à mesurer, pas seulement à générer.

**FR couvertes :** FR24 à FR27
**Stories (C0 à C3) :** AM-12a `(mixte)` (**lançable tout de suite**, pendant le lot 1 : il ne touche aucun fichier livré ; script écrit par l'agent, lancé par Anaël sur le PC cible ; vérifie d'abord que llama-cpp rend les logprobs du prompt sur CPU ; préalable : fusionner la branche de la spec), AM-12b, AM-12c (si le banc la retient), AM-12d
**Notes :** indépendant du lot cloud (D9 A) ; AM-12b attend AM-6 (même `app_session.py`), AM-12d attend AM-7 (`app.js`). Si le banc écarte LLMLingua-2, AM-12c sort du lot et l'epic reste complet (option B de D9).

## Epic 18 : Voir et choisir les modèles non LLM du harnais (lot 1, local)

Le stagiaire ouvre l'onglet « Autres modèles » de la page Modèles et y voit, par catégorie, tous les modèles que le harnais charge en plus du LLM. Il les télécharge depuis une seule carte (ou depuis le bouton de la brique, branché sur le même état) et choisit le modèle actif de la brique, en voyant avant de confirmer ce que le changement coûte. Tout reste local.

### Story 18.1 : Registre des autres modèles (AM-1)

*Repères : P · `models/other_models.py` (nouveau), `web/app.py`, `tests/test_other_models.py` · vague V0 · aucune dépendance.*

En tant que stagiaire,
je veux que l'application connaisse en un seul endroit tous les modèles non LLM qu'elle peut charger,
afin que l'onglet « Autres modèles » et les briques montrent la même liste, au même état.

**Acceptance Criteria:**

**Given** un `harness-lab.toml` livré et un dossier `models/` où sont téléchargés Granite Embedding et BGE Reranker
**When** le front appelle `GET /api/other_models`
**Then** la réponse liste les 10 modèles de l'inventaire (§ 1 de la spec : n° 1 à 7 du toml, fastembed de `settings.json` s'il est réglé, les deux garde-fous à classifieur lus dans les constantes actuelles de `guardrails/`, spaCy) plus la carte cloud de décision OpenRouter (`[rag_lab.decision]`) et la carte « Compression par règles, sans modèle »
**And** chaque entrée porte `id`, `category` (`embedding|reranking|decision|guardrail|compression`), `role_text`, `used_by` (brique, atelier), `size_bytes`, `ram_mb` et `ram_measured_on` (`target|dev|null`), `license`, `hosting` (`local` ou l'`id` du fournisseur), `state` (`available|to_download|downloading|unavailable` avec `reason_text`), `download_target` (`rag_embedding`, `rag_reranker`, `rag_lab_embedding:<id>`, `rag_lab_reranker:<id>`, `rag_lab_decision:<id>`, ou `null` quand l'application ne sait pas le télécharger)

**Given** la carte OpenRouter et la carte de compression par règles
**When** le registre les rend
**Then** elles ont `download_target = null` et `selectable = false` ; la carte OpenRouter a un `selectable_reason_text` qui dit qu'elle se choisit dans l'Atelier RAG, expérience par expérience

**Given** un GGUF de `models/` dont l'en-tête dit embedding, reranking ou encodeur (`engine.specialized_role`)
**When** son chemin est celui d'un modèle déclaré
**Then** il est fusionné avec la carte déclarée (pas de doublon)
**And** sinon, il apparaît dans une liste `undeclared` à part, avec son rôle lu dans l'en-tête

**Given** n'importe quelle catégorie
**When** le registre la rend
**Then** elle porte une liste `cloud_equivalents`, vide pour toutes les catégories dans ce lot (FR23)

**Given** la catégorie Embedding
**When** une carte d'embedding est rendue
**Then** son `role_text` dit « sert à la recherche (retrieval) » (D2 A)

### Story 18.2 : Onglets « LLM » et « Autres modèles » (AM-3)

*Repères : P · `web/static/diagnostic.html`, `content/ui.yaml` et surcouches `content/i18n/{en,de}/ui.yaml` · vague V0 · aucune dépendance. Réaligner `tests/test_ui_texts.py`, `tests/test_specialized_models.py`, E2E `_diagnostic_card_states`.*

En tant que stagiaire,
je veux que la page Modèles sépare les LLM des autres modèles par deux onglets,
afin de comprendre qu'un harnais charge plusieurs modèles, chacun à son rôle.

**Acceptance Criteria:**

**Given** la page Modèles ouverte sans ancre
**When** elle s'affiche
**Then** l'onglet « LLM » est ouvert et montre la page actuelle, inchangée hors de la section « Modèles spécialisés »
**And** les deux onglets ont l'apparence des onglets existants de l'application (UX-DR1)

**Given** l'adresse `…/diagnostic.html#autres-modeles`
**When** la page s'ouvre, ou quand on clique sur l'onglet « Autres modèles »
**Then** l'onglet « Autres modèles » est ouvert, et l'ancre de l'adresse suit l'onglet ouvert

**Given** l'onglet « LLM »
**When** il s'affiche
**Then** la section « Modèles spécialisés » d'E1 est remplacée par une ligne « N modèles spécialisés : voir l'onglet Autres modèles », dont le lien ouvre l'onglet
**And** l'onglet « Autres modèles » contient un conteneur vide prêt pour la story 18.3

**Given** la langue anglaise ou allemande
**When** la page s'affiche
**Then** les libellés des onglets et de la ligne de renvoi viennent des surcouches `content/i18n/{en,de}/`

### Story 18.3 : Contenu de l'onglet « Autres modèles » (AM-4)

*Repères : M (fiche courte et `REVIEW.md`) · `web/static/other-models.js` et `other-models.css` (nouveaux), `diagnostic.html` (inclusion) · vague V1 · après 18.1 et 18.2. Nouveau scénario E2E `other_models`.*

En tant que stagiaire,
je veux voir chaque modèle non LLM en carte, le filtrer et le télécharger depuis l'onglet,
afin de savoir ce qui tourne sur mon poste et ce que coûterait un autre choix.

**Acceptance Criteria:**

**Given** l'onglet « Autres modèles » ouvert
**When** le registre (`GET /api/other_models`) répond
**Then** une carte par modèle affiche nom et éditeur, catégorie, rôle en une phrase, qui s'en sert, taille, RAM mesurée avec « PC cible » ou « PC de dév. », licence, hébergement et état en pastille (UX-DR3)

**Given** les puces de catégorie (Toutes, Embedding, Reranking, Décision, Garde-fous, Compression), le filtre « Local / Cloud » et le filtre « Téléchargés / À télécharger »
**When** on en combine plusieurs
**Then** seules les cartes qui répondent à tous restent, chaque puce montre son compteur, et les conventions sont celles des filtres de l'onglet LLM (UX-DR2)
**And** le filtre « Cloud » montre la carte de décision OpenRouter

**Given** une carte dont `download_target` n'est pas nul et l'état `to_download`
**When** on clique « Télécharger »
**Then** l'onglet appelle `POST /api/intentions/download_model` avec cette cible, la carte passe à « Téléchargement en cours » avec la progression, et un bouton « Arrêter » l'interrompt
**And** un second téléchargement est refusé tant que le premier tourne, avec la raison

**Given** une carte dont `download_target` est nul
**When** elle s'affiche
**Then** elle n'a pas de bouton « Télécharger », et la raison est écrite (carte cloud, sans modèle, ou téléchargement à venir pour les garde-fous)

**Given** une catégorie dont `cloud_equivalents` est vide
**When** ses cartes s'affichent
**Then** elles disent « aucun équivalent cloud déclaré »

**Given** des fichiers `undeclared` dans le registre
**When** l'onglet s'affiche
**Then** une section repliée par défaut « Trouvés sur le disque, non déclarés (N) » les liste, avec leur rôle et une aide pour les déclarer dans `harness-lab.toml` (UX-DR4)

**Given** la carte OpenRouter
**When** on la regarde
**Then** elle n'a pas de bouton « Rendre actif » et dit pourquoi : elle se choisit dans l'Atelier RAG

### Story 18.4 : Garde-fous déclarés et téléchargés à la demande (AM-2)

*Repères : M · `harness-lab.toml`, `guardrails/injection.py`, `guardrails/toxicity.py`, `config.py`, `models/other_models.py` · vague V1 · après 18.1.*

En tant que formateur,
je veux que les classifieurs des garde-fous soient déclarés comme les autres modèles et se téléchargent quand je le demande,
afin que rien ne se télécharge en silence au milieu d'un exercice.

**Acceptance Criteria:**

**Given** le `harness-lab.toml` livré
**When** la configuration est lue
**Then** Prompt Guard 2 22M et DistilBERT toxicité y sont déclarés sous `[[guardrails.models]]` (dépôt, fichiers, sha256, taille, licence), et les constantes Python correspondantes ont disparu de `guardrails/`

**Given** un garde-fou dont le modèle n'est pas sur le disque
**When** le stagiaire l'active et envoie un message
**Then** aucun téléchargement ne part ; le garde-fou est indisponible avec la raison et un bouton « Télécharger », comme la carte RAG (FR3)

**Given** la cible `guardrail:<id>` passée à `download_model`
**When** le téléchargement se lance
**Then** sha256 et place disque sont contrôlés comme au lot 5c-4, et la carte de l'onglet « Autres modèles » montre la même progression (le registre rend désormais `download_target = guardrail:<id>`)

**Given** Prompt Guard, modèle sous licence Meta
**When** le téléchargement se lance sans jeton Hugging Face ou sans licence acceptée
**Then** la sonde HEAD du dépôt échoue avant tout poids, et la carte explique quoi faire (accepter la licence, saisir le jeton)

**Given** une cible `guardrail:<id>` inconnue
**When** elle est envoyée
**Then** la route la refuse avec une raison, sans rien télécharger

### Story 18.5 : Modèle actif du reranking et de la décision (AM-5)

*Repères : M · `session/app_session.py`, `config.py`, `web/app.py` · vague V2 · après 18.3.*

En tant que stagiaire,
je veux choisir le reranker et le classifieur de décision que sert la brique,
afin de comparer leur effet en conversation sans toucher au fichier de configuration.

**Acceptance Criteria:**

**Given** la session en `idle` et un reranker téléchargé autre que celui du toml
**When** le front envoie l'intention `select_other_model {category: reranking, id}`
**Then** le budget mémoire (AD-8) est contrôlé avant de libérer l'ancien, la session écrit `active_models.reranking` dans `settings.json` par un effet `SettingWrite` (AD-23), et le prochain tour avec reranking passe par le nouveau modèle

**Given** un contrôle de budget qui refuse
**When** l'intention arrive
**Then** l'ancien modèle reste actif et le refus chiffré en français s'affiche dans la carte

**Given** la session hors `idle` (téléchargement, chargement, tour en cours)
**When** l'intention arrive
**Then** elle est refusée avec la raison (classe b, comme `select_model`)

**Given** un modèle à l'état `to_download`
**When** on veut le rendre actif
**Then** l'intention est refusée ; la carte propose « Télécharger », puis « Rendre actif »

**Given** `active_models.decision` qui nomme un `id` retiré du toml
**When** l'application démarre
**Then** la brique revient au modèle du toml, et la carte affiche un avertissement

**Given** aucune valeur sous `active_models`
**When** la brique charge ses modèles
**Then** les déclarations du toml valent, comme aujourd'hui
**And** l'atelier RAG garde son propre choix par expérience (D1 A)

**Given** la carte « Compression par règles »
**When** le registre la rend
**Then** elle est « Active », lue sous la clé réservée `active_models.compression` (valeur par défaut `rules`)

**Given** un clic sur « Rendre actif »
**When** la confirmation s'ouvre
**Then** elle dit la conséquence avant toute action : « rien à refaire » pour le reranking et la décision (FR13)

### Story 18.6 : Boutons de téléchargement des briques alignés sur l'onglet (AM-7)

*Repères : P · `web/static/app.js`, `web/static/rag.js` · vague V2 · après 18.3. Réaligner E2E `s_rag`, `s_rag_rerank`.*

En tant que stagiaire,
je veux télécharger un modèle depuis la brique qui en a besoin et voir le même état dans l'onglet,
afin de ne pas quitter mon exercice ni lancer deux fois le même téléchargement.

**Acceptance Criteria:**

**Given** la carte de la brique RAG, sa sous-option Reranking et l'étape « Composer » de l'atelier
**When** on clique sur leur bouton « Télécharger »
**Then** ils appellent `download_model` avec la même cible que la carte de l'onglet, et les deux affichent la même progression (UX-DR5)

**Given** un téléchargement lancé depuis l'onglet
**When** on ouvre la brique concernée
**Then** son bouton montre « Téléchargement en cours » et ne relance rien

**Given** chacun de ces boutons et le bouton du garde-fou (18.4)
**When** il s'affiche
**Then** il porte un lien « Voir dans Autres modèles », qui ouvre `diagnostic.html#autres-modeles`

### Story 18.7 ★ : Embedding actif et reconstruction de l'index (AM-6)

*Repères : R (multi-couches, spec relue avant le code) · `session/app_session.py`, `rag/index.py`, `web/static/other-models.js` · vague V3 · après 18.5. Réaligner `tests/test_rag_lab_embeddings.py`.*

En tant que stagiaire,
je veux changer le modèle d'embedding de la brique en sachant qu'il faut reconstruire l'index,
afin de voir qu'un index est lié au modèle qui l'a calculé.

**Acceptance Criteria:**

**Given** la session en `idle` et un autre embedding téléchargé
**When** on clique « Rendre actif »
**Then** la confirmation dit, avant toute action, que la brique RAG sera indisponible jusqu'à la reconstruction, les dimensions avant et après (par exemple 384 → 1024) et la durée estimée de reconstruction sur le corpus

**Given** la confirmation acceptée
**When** `select_other_model {category: embedding, id}` est appliquée
**Then** `active_models.embedding` est écrit, la brique RAG est indisponible avec la raison « index calculé avec <ancien modèle> », et l'interface enchaîne sur « Reconstruire » (`build_rag_index`)

**Given** la reconstruction terminée
**When** l'index porte l'`id` du nouveau modèle
**Then** la brique RAG redevient disponible avec le nouveau modèle

**Given** des index de l'atelier faits avec l'ancien modèle
**When** l'embedding actif change
**Then** ils restent valides et utilisables dans l'atelier

**Given** une reconstruction interrompue ou en échec
**When** on revient à la brique
**Then** elle reste indisponible avec la raison, et le bouton « Reconstruire » est toujours proposé ; rien ne repasse sur l'ancien index en silence

**Given** un budget mémoire qui refuse le nouvel embedding
**When** on le rend actif
**Then** l'ancien reste actif et son index reste valide

### Story 18.8 : Documentation de l'onglet « Autres modèles » (AM-11)

*Repères : P · `docs/modeles.md`, `content/i18n/{en,de}/…` correspondants · vague V3, en parallèle de 18.7 · après 18.5.*

En tant que formateur,
je veux une section « Autres modèles » dans la documentation des modèles,
afin d'expliquer aux stagiaires les rôles, le modèle actif et ce que coûte un changement.

**Acceptance Criteria:**

**Given** `docs/modeles.md`
**When** la story est fusionnée
**Then** une section « Autres modèles » décrit les catégories, l'inventaire, le modèle actif (brique contre atelier, D1 A), le téléchargement centralisé, les garde-fous et la carte OpenRouter non activable, en français, avec les surcouches en et de

**Given** la story 18.7 fusionnée après celle-ci
**When** son enchaînement « Rendre actif → Reconstruire » diffère de ce qu'a décrit la doc
**Then** la doc est réalignée sur 18.7 dans la même vague, avant la clôture de l'epic

## Epic 19 : Remplacer l'embedding local par un équivalent cloud, en sachant ce qui part (lot cloud)

Le formateur peut rendre actif un embedding cloud d'un fournisseur déjà déclaré (Mistral, Google, OpenAI) avec la clé qu'il a déjà saisie. Avant, une confirmation chiffrée lui dit combien d'extraits et de Mo de texte partiront, vers qui, et ce que le fournisseur en fait ; les documents à audience restreinte restent sur le poste. FinOps compte le coût. Le reranking cloud est reporté (D6 A).

### Story 19.1 (humaine) : Amendement d'AD-20 pour les modèles cloud non génératifs

*Repères : document d'architecture, pas de code · `ARCHITECTURE-SPINE.md` (AD-20, renvois depuis AD-15 et AD-22) · vague V4, en tête · après l'Epic 18. Rédigé par un agent (Opus), validé par Anaël : le suivi du run affiche « attente humaine » tant que la validation manque.*

En tant qu'architecte du harnais,
je veux une règle écrite pour déclarer un embedding (et plus tard un reranker) cloud,
afin que le code d'AM-8 n'invente pas son propre format de déclaration ni son propre accès aux clés.

**Acceptance Criteria:**

**Given** la configuration des fournisseurs telle que le run C1 du 2026-12-18 l'a laissée (`[[cloud.providers]]`, héritage par `provider_id` des `[[cloud.models]]`, `pricing`)
**When** l'amendement est rédigé
**Then** il décrit `[[cloud.embeddings]]` (et réserve `[[cloud.rerankers]]`) : héritage du `provider_id`, champs `id`, `model`, `dims`, `max_tokens`, `pricing`, `extra = "forbid"`, fusion toml / `settings.json` par `id` comme `CloudModel`, clé lue par `config.cloud_key` seule et envoyée au seul hôte de son fournisseur

**Given** un index RAG calculé avec un embedding cloud
**When** l'amendement le décrit
**Then** l'index garde l'`id` cloud ; sans clé valide, la brique est indisponible avec la raison, sans repli local silencieux (renvoi depuis AD-22)

**Given** les documents à audience restreinte (`audience` autre que `all`, `rag/access.py`)
**When** l'amendement décrit l'indexation cloud
**Then** il pose qu'ils ne partent jamais vers un embedding cloud (D7 B) et que l'index cloud les signale comme absents

**Given** l'amendement rédigé
**When** Anaël l'a relu
**Then** sa validation est consignée dans la spine (date, « validé par Anaël »), et alors seulement la story 19.2 peut démarrer

### Story 19.2 : Embedding cloud chez Mistral, Google et OpenAI (AM-8)

*Repères : R (sécurité, spec relue avant le code) · `config.py`, `models/cloud_embedding.py` (nouveau), `harness-lab.toml` · vague V4 · après 19.1.*

En tant que formateur,
je veux rendre actif un embedding cloud d'un fournisseur dont j'ai déjà la clé,
afin de préparer l'usage sur un poste léger ou un serveur partagé sans nouvel hôte ni nouvelle clé.

**Acceptance Criteria:**

**Given** le `harness-lab.toml` livré
**When** la configuration est lue
**Then** il déclare `mistral-embed` (Mistral), `gemini-embedding-001` (Google, point compatible OpenAI) et `text-embedding-3-small` (OpenAI) sous `[[cloud.embeddings]]`, selon l'amendement de 19.1, avec `dims`, `max_tokens` et `pricing` relevés sur la documentation de chaque fournisseur à la date de la story
**And** une entrée invalide est écartée avec un `diagnostic_check` d'avertissement, sans bloquer le démarrage

**Given** une entrée `[[cloud.embeddings]]`
**When** le registre (18.1) la lit
**Then** elle apparaît en carte de la catégorie Embedding, hébergement = son fournisseur, RAM 0, et la catégorie Embedding a désormais des `cloud_equivalents`

**Given** l'adaptateur `cloud_embedding`
**When** il calcule des vecteurs
**Then** chaque requête passe par `net` (AD-15), vérifie l'hôte autorisé, laisse un `outbound_request` dans la trace avant l'envoi, et la clé n'apparaît ni dans la trace, ni dans les journaux, ni dans la réponse au front

**Given** un embedding cloud actif sans clé valide (absente, ou hôte enregistré différent)
**When** la brique RAG cherche
**Then** elle est indisponible avec la raison, et rien ne repasse sur l'embedding local

**Given** une indexation cloud
**When** les extraits sont envoyés
**Then** les extraits d'audience autre que `all` ne partent pas, et la carte de l'index dit combien en manquent (D7 B)

**Given** des appels d'embedding facturés
**When** FinOps fait le bilan
**Then** les tokens d'embedding sont comptés au `pricing` déclaré, à l'indexation et à chaque question (FR22)

**Given** des tests sans réseau
**When** la suite tourne
**Then** l'adaptateur est testé avec un transport injecté (`fake_openai.py` ou équivalent), sans aucun appel réel

### Story 19.3 : Avertissement « Le corpus part hors du poste » (AM-9)

*Repères : R · `session/app_session.py`, `web/static/other-models.js`, `content/ui.yaml` et surcouches, `docs/modeles.md` · vague V5 · après 19.2.*

En tant que stagiaire,
je veux savoir exactement ce qui part vers le fournisseur avant de rendre actif un embedding cloud,
afin de décider en connaissance de cause, comme pour un LLM cloud.

**Acceptance Criteria:**

**Given** un embedding cloud déclaré, avec une clé valide
**When** on clique « Rendre actif »
**Then** la confirmation dit, chiffres calculés sur le corpus actuel : « tout le corpus : N extraits, X Mo de texte, vers <fournisseur> (<hébergement>) », puis « à chaque tour : la question », le nombre d'extraits restreints qui ne partiront pas, et `training` et `notes_text` du fournisseur

**Given** la confirmation acceptée et l'index reconstruit
**When** le corpus change (document importé, document retiré) et qu'on relance une reconstruction
**Then** la confirmation est redemandée, chiffres à jour ; une reconstruction avec un corpus identique ne la redemande pas

**Given** la confirmation refusée
**When** on la ferme
**Then** l'embedding actif ne change pas et rien ne part

**Given** `docs/modeles.md` (section de 18.8)
**When** la story est fusionnée
**Then** la section gagne une partie « Équivalents cloud » : ce qui part, quand, vers qui, les documents restreints, FinOps, le reranking cloud reporté ; surcouches en et de

**Given** les textes de la confirmation
**When** la langue est l'anglais ou l'allemand
**Then** ils viennent des surcouches `content/i18n/{en,de}/`

### Story 19.4 : Reranking cloud (AM-10) — reportée (D6 A)

*Repères : R · `harness-lab.toml`, `models/cloud_rerank.py` (nouveau), `config.py` · vague V6 · **hors run, au backlog** ; à reprendre avec l'architecture du serveur partagé (§ 5 de la spec), après le choix d'un fournisseur (Cohere, Voyage AI ou Jina AI).*

En tant que formateur d'un futur serveur partagé,
je veux un reranker cloud déclaré comme les embeddings cloud,
afin de libérer la RAM du serveur quand plusieurs personnes l'utilisent.

**Acceptance Criteria:**

**Given** un fournisseur de reranking choisi par Anaël
**When** il est déclaré
**Then** il a son hôte autorisé (AD-15), sa carte de clé et une entrée `[[cloud.rerankers]]` selon l'amendement de 19.1

**Given** un reranker cloud actif
**When** un tour avec reranking passe
**Then** la question et les `rerank_candidates` extraits partent par `net`, tracés, et la carte de reranking a des `cloud_equivalents`

## Epic 20 : Comparer plusieurs façons de compresser le contexte (lot compression)

Le stagiaire passe le même résultat d'outil ou le même extrait par plusieurs compressions (règles, surprise mesurée par le SLM, classifieur LLMLingua-2, résumé) et voit côte à côte le texte obtenu, le gain en tokens, la durée et la RAM. Il choisit la variante active de la brique comme un modèle actif. Message pédagogique : un LLM peut servir à mesurer, pas seulement à générer.

### Story 20.1 (mixte) : Banc des variantes de compression sur le PC cible (AM-12a)

*Repères : P (banc, aucun code livré) · `tools/bench/compression_variants.py` (nouveau), rapport sous `_bmad-output/implementation-artifacts/` · vague C0 · **lançable tout de suite**, pendant l'Epic 18 : il ne touche aucun fichier livré. Préalable : la branche de la spec est fusionnée. L'agent écrit et essaie le script sur le PC de dév. ; Anaël le lance sur le PC cible (16 Go, CPU).*

En tant que formateur,
je veux mesurer chaque variante de compression sur le PC cible avant de la coder,
afin de ne livrer que celles qui tournent sur CPU dans un temps acceptable et qui gardent le sens en français.

**Acceptance Criteria:**

**Given** le script `compression_variants.py` et un SLM local du catalogue
**When** il démarre
**Then** il vérifie d'abord que llama-cpp rend les logprobs des tokens du texte d'entrée sur CPU (`logits_all` ou équivalent, sans génération) et, sinon, le dit en tête du rapport et marque la variante « surprise » non faisable

**Given** 10 textes français versionnés sous `tools/bench/data/` (au moins 5 résultats d'outils, dont JSON et journaux, et 5 extraits RAG en prose)
**When** le banc les passe par les quatre variantes (règles Headroom, surprise par le SLM, LLMLingua-2, résumé par le LLM local)
**Then** il note pour chacune et chaque texte : tokens avant et après, taux, durée, RAM ajoutée (RSS), et un contrôle de sens (faits clés de chaque texte, listés dans les données, présents ou perdus)

**Given** LLMLingua-2
**When** le banc la prépare
**Then** il relève le modèle multilingue retenu, sa taille, sa licence, son format (ONNX disponible ou conversion nécessaire, sans torch au moment de l'exécution) et sa qualité en français

**Given** le banc terminé
**When** le rapport est écrit
**Then** il conclut, variante par variante, « à livrer » ou « à écarter » avec la raison, et dit explicitement si AM-12c (20.3) entre dans le lot ; la règle : si LLMLingua-2 est trop lourde ou mauvaise en français, l'epic se poursuit sans elle (D9, repli sur B)

**Given** l'exécution du banc
**When** il tourne
**Then** il n'écrit rien dans `src/` ni dans `settings.json`, et ses résultats bruts vont sous `tools/bench/results/`

### Story 20.2 : Variantes « surprise » et « abstractive » et choix de la variante active (AM-12b)

*Repères : M · `compression/surprisal.py` et `compression/abstractive.py` (nouveaux), `session/app_session.py` · vague C1 · après 20.1 (conclusions du banc) et après 18.7 (même `app_session.py`).*

En tant que stagiaire,
je veux choisir une compression qui passe par le SLM ou par le LLM actif,
afin de voir qu'un LLM peut mesurer un texte, pas seulement en générer.

**Acceptance Criteria:**

**Given** la variante « surprise » et le SLM local chargé
**When** la brique compresse un `tool_result` ou un `rag_excerpt` à l'étape `transform_context`
**Then** le SLM lit le texte en une passe sans génération, les tokens les plus prévisibles sont retirés jusqu'au taux cible, et le remplaçant garde `brick`, `kind` et `compressed_from` (AD-22)
**And** la variante ne charge aucun second modèle génératif (NFR-2) : sans SLM local chargé (modèle cloud ou serveur actif), elle est indisponible avec la raison

**Given** la variante « abstractive »
**When** la brique compresse
**Then** le LLM actif (local ou cloud) résume le texte ; avec un LLM cloud, l'appel passe par `net` et laisse son `outbound_request` (AD-15)

**Given** les réponses des méta-outils (AD-25)
**When** une variante tourne
**Then** elles ne sont jamais compressées

**Given** la carte Compression de l'onglet « Autres modèles » et la carte de la brique
**When** on choisit une variante
**Then** `select_other_model {category: compression, id}` écrit `active_models.compression` (clé réservée en 18.5), sans rien à reconstruire, et l'onglet montre trois cartes sans téléchargement (règles, surprise, abstractive)

**Given** une étape de compression
**When** elle est tracée
**Then** la trace dit quelle variante a servi, avec l'avant et l'après

### Story 20.3 : Variante LLMLingua-2 (AM-12c) — si le banc la retient

*Repères : M · `harness-lab.toml`, `compression/llmlingua2.py` (nouveau), `config.py` · vague C2 · après 20.2 ; **n'entre dans le run que si le rapport de 20.1 la retient** ; après 19.2 si le lot cloud est en cours (`config.py`, toml).*

En tant que stagiaire,
je veux une compression faite par un petit modèle entraîné pour cela,
afin de comparer un modèle spécialisé à un LLM généraliste et à des règles.

**Acceptance Criteria:**

**Given** le `harness-lab.toml` livré
**When** la configuration est lue
**Then** le modèle retenu par le banc y est déclaré (dépôt, fichiers, sha256, taille, licence, RAM mesurée sur le PC cible), et le registre (18.1) le rend dans la catégorie Compression avec un `download_target`

**Given** la carte LLMLingua-2 dans l'onglet
**When** on clique « Télécharger »
**Then** le téléchargement passe par `download_model`, comme les autres (sha256, place disque, un seul à la fois)

**Given** la variante active LLMLingua-2
**When** elle compresse
**Then** le modèle se charge en ONNX par le `LoadRegistry`, dans le budget mémoire (AD-8), sans torch ; un refus de budget garde la variante précédente

**Given** le modèle absent du disque
**When** on veut rendre la variante active
**Then** c'est refusé ; la carte propose « Télécharger », puis « Rendre actif »

### Story 20.4 : Vue « Comparer » les compressions (AM-12d)

*Repères : M · `web/static/app.js` (carte de la brique), `content/compression.yaml` et surcouches, `web/app.py` · vague C3 · après 20.2 et après 18.6 (`app.js`) ; intègre 20.3 si elle a été livrée.*

En tant que stagiaire,
je veux passer le même texte par toutes les compressions disponibles et voir les résultats côte à côte,
afin de comprendre ce que chacune garde, perd et coûte.

**Acceptance Criteria:**

**Given** la carte de la brique Compression, ou l'étape « Compression » d'un tour
**When** on ouvre « Comparer » sur un résultat d'outil ou un extrait
**Then** le même texte passe par chaque variante disponible, et la vue affiche côte à côte le texte obtenu, les tokens avant et après, le taux, la durée et la RAM ajoutée

**Given** une variante indisponible (pas de SLM local, modèle LLMLingua-2 absent)
**When** la vue s'affiche
**Then** sa colonne dit pourquoi, et les autres variantes tournent quand même

**Given** la variante abstractive avec un LLM cloud actif
**When** on lance la comparaison
**Then** la vue rappelle, avant l'envoi, que le texte part vers le fournisseur, et la requête est tracée

**Given** la session hors `idle`
**When** on lance la comparaison
**Then** elle est refusée avec la raison (une comparaison ne double pas un tour en cours)

**Given** les textes de la vue
**When** la langue est l'anglais ou l'allemand
**Then** ils viennent des surcouches de `content/compression.yaml`
