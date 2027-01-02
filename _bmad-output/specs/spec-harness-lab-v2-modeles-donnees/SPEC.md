---
id: SPEC-harness-lab-v2-modeles-donnees
status: réalignée le 2027-01-02, décision 13 (option A) retenue — décisions 1 à 11 retenues le 2026-12-20 (3 et 10 remplacées par docling-rs sous réserve de Q0) ; décision 12 (OCRia-nano en option) à trancher après Q0 ; N6, N7, Q7, Q13 et Q14 livrées
companions:
  - stories.yaml
sources:
  - ../../planning-artifacts/prds/prd-agentic-harness-training-demo-2026-09-22/prd.md
  - ../../planning-artifacts/architecture/architecture-agentic-harness-training-demo-2026-09-23/ARCHITECTURE-SPINE.md
  - ../spec-harness-lab-lfm3/SPEC.md
  - ../spec-harness-lab-lfm3/rapport-mesures-2026-10-28.md
  - ../spec-harness-lab-v1-2-atelier-recherche-documentaire/SPEC.md
  - ../spec-lot-5-atelier-rag-2026-10-04/SPEC.md
  - ../spec-harness-lab-v2/SPEC.md
  - ../spec-harness-lab-audit-externe-2026-12/stories.yaml
  - ../spec-harness-lab-v2-agents/stories.yaml
  - https://github.com/open-knowledge-format/open-knowledge-format (SPEC.md v0.3, lu le 2026-12-20)
  - https://github.com/docling-project/docling.rs et https://pypi.org/project/docling-rs/ (lus le 2026-12-20 par la session de coordination)
  - https://hf.co/llamaindex/OCRia-nano et https://pypi.org/project/liteparse/ (lus le 2026-12-20 par la session de coordination)
  - ../../implementation-artifacts/deferred-work.md
---

> **Contrat canonique.** Ce SPEC et `stories.yaml` disent quoi construire, tester et valider pour les lots N et Q de la V2. Les sources du frontmatter servent à la traçabilité. Les fichier:ligne cités ont été relus dans le code de `main` à `f9398d3c`, le 2026-12-20.

# HarnessLab V2 : modèles servis et données (lots N et Q)

## Réalignement du 2027-01-02

Les fiches ont été relues contre `main` de1f3e4e (v2.11.0, plus le lot V), en supposant la PR #443 fusionnée. Chaque fiche touchée porte un champ `realignment`, qui l'emporte sur son texte d'origine et se transmet avec elle à l'agent. Les numéros de ligne de ce SPEC sont périmés : chercher le symbole nommé. L'ordre de reprise est dans `_bmad-output/implementation-artifacts/run-autonome-j-q-2026-12-20.md`, « Réalignement du 2027-01-02 ».

**Livrées :** N6, N7, Q7, Q13, Q14, et les bancs N0, Q0, Q10, **dont les mesures restent à faire**. **Restent :** N1 à N5, N8, Q1 à Q6, Q8, Q9, Q11, Q12, Q15 à Q18.

- **Panneau des briques** : une ligne par brique et un tiroir (S17), plus de carte dépliée. La ligne porte l'état et ce qui bloque ; les choix, explications et coûts sont dans le tiroir (`app.js`, `brickLine` et `brickDetail`). Partout où ce SPEC dit « la carte » d'une brique, lire « le tiroir ».
- **Parcours guidé** (lot V) : tout scénario porte `do_steps_text` et `guide_steps`, aux mots de `session/guide.py`. Un test l'exige. N4 et Q15 en tiennent compte.
- **Garde cloud** : la PR #443 empêche déjà la copie de travail modifiée de partir vers un modèle cloud. Q2 étend cette garde à « Mes documents », Q3 la rend conditionnelle à une autorisation. Aucune ne la réécrit. La question seule part toujours, et l'écran le dit. Q2 attend la fusion de la PR #443.
- **Place de « Mes documents »** : en haut de « Construire », pas à côté de la copie de travail, qui est au bas de l'onglet.
- **Q1 sans les PDF** (décision 13, option A) : texte, Markdown et Word par la bibliothèque standard, sans dépendance ni mesure. Les PDF deviennent la story Q18, qui attend Q0. Là où ce SPEC lie la lecture des PDF ou l'extra `docs` à Q1, lire Q18.
- **Extra `docs`** (Q18) : à inscrire aussi dans `extras.py`, pour le bouton « Installer » et l'installation complète (S12, S13).
- **Q5** : le classifieur par défaut est libre et sans jeton (S15).
- **N5** : l'atelier LLM lit les poids par la bibliothèque livrée avec llama-cpp-python ; un changement de version doit aussi passer ses tests. **N8** : le modèle témoin reste en f16.
- **Q8** part après la recette de J9 et J10. **Q9** part en cloud sans attendre Q10 ; la construction locale sur Mes documents reste grisée tant qu'elle n'est pas mesurée.
- **Image** : L9 seule en définit le format ; Q16 stocke, Q17 réutilise.

Bloquées par une mesure d'Anaël : N1, N3, N5, N8 (N0), et avec elles N2 et N4 ; Q18 (les PDF) et Q16 (Q0).

## Why

Deux chantiers de la V2 restent ouverts dans le PRD (§ 7.2). Le premier fait d'un **serveur local au format chat** une voie prise en charge. Le second ajoute le **RAG avancé** et l'**indexation des documents de l'apprenant**.

- **Lot N, modèles servis.** Aujourd'hui, un modèle servi par llama-server ou Ollama passe par leur point d'entrée en texte brut. HarnessLab écrit lui-même le gabarit, et le Contexte LLM montre au token près ce que lit le modèle (FR-34). C'est une leçon forte, mais elle laisse de côté la voie qu'utilisent presque tous les outils réels : le format chat compatible OpenAI. Avec lui, le serveur applique son propre gabarit. Cette voie sert aussi un serveur partagé (lot I), qui servira ses modèles locaux à plusieurs apprenants par une API de chat. Le lot N l'ajoute sans perdre la leçon du gabarit : HarnessLab montre ce qu'il envoie, et ce que le serveur en fait quand celui-ci sait le dire. Il solde aussi les restes LFM3 et llama-server.
- **Lot Q, données.** L'Atelier RAG montre déjà HyDE, Corrective RAG et les décisions « System One ». Il ne travaille cependant que sur le corpus fictif Exemplia, et la brique RAG du Harnais ne connaît que la recherche simple et le reranking. Le lot Q laisse l'apprenant indexer **ses propres documents**, sous conditions : documents non fiables, rien ne sort du poste sans le dire, taille et formats bornés, budget mémoire mesuré, un espace par apprenant pour préparer le lot I. Il complète le RAG avancé là où il manque : Self-RAG dans l'atelier, HyDE dans la brique du Harnais, embedding et reranking cloud. Quatre chantiers ont été ajoutés le 2026-12-20 à la demande d'Anaël :
  - construire le wiki, l'arbre PageIndex, le graphe et l'arbre RAPTOR **par un modèle sur les documents de l'apprenant**, et comparer cette version à celle de la règle ;
  - exporter le LLM Wiki au **format OKF** ;
  - comparer, chiffres à l'appui, la **recherche agentique** et le RAG à index dans le Harnais ;
  - un **RAG sur des images de pages** par un modèle de vision cloud, qui remplace ColPali.

## Décisions appliquées

| Date | Décision d'Anaël | Effet |
|---|---|---|
| 2026-12-20 | **Le verrou du brouillon V2 est levé pour ces chantiers.** Le brouillon (`spec-harness-lab-v2/SPEC.md`, « Déclenchement ») n'autorisait aucune story de fonction avant une session pilote et une demande réelle. Ce SPEC peut partir sans elles. | Lots N et Q prêts pour le prochain run, après la fin des lots A à H. |
| 2026-12-20 | **Une fonction peut marcher avec des modèles cloud seulement.** Raisons : le déploiement prévu sur un serveur pour plusieurs apprenants (lot I), et l'usage réel d'Anaël, qui projette surtout des modèles cloud pour ménager la RAM. Le local reste valorisé, et la règle « rien ne sort du poste sans le dire » tient toujours : coût et avertissement affichés. L'exigence « CPU seul, 16 Go » ne bloque plus une fonction qui n'a de sens qu'en cloud. | Chaque story dit si elle est **locale**, **cloud seulement** ou **les deux**. Une option cloud seulement est grisée sans clé, et sa raison est écrite à côté (`reasons.js`, D1). |
| 2026-12-20 | **Les documents se lisent avec docling-rs**, en module facultatif à version figée, **sous réserve de l'essai Q0**. Faits vérifiés le 2026-12-20 :<br>- version 2.114.0 du 2026-12-18, licence MIT, 41 versions depuis le 2026-10-08 : un projet jeune, qui change vite ;<br>- roue Windows `cp39-abi3-win_amd64` de 28,6 Mo, qui ne dépend que de `docling-core` et `pydantic`, sans torch ni pdfium (rendu en Rust) ;<br>- API compatible avec docling (`from docling_rs import DocumentConverter`) ;<br>- modèles ONNX INT8 de moins de 1 Go (mise en page RT-DETR Heron, OCR PP-OCR, tableaux TableFormer en option), téléchargés une fois, ou lus depuis un miroir (`DOCLING_RS_MODELS_URL`) ;<br>- chiffres annoncés, à vérifier par Q0 : pic de 2,8 Go en mise en page, tableaux et OCR, 74 Mo en texte seul, 41 Mo en Word. | Remplace les décisions 3 (pypdf) et 10 (pypdfium2). Q0 essaie docling-rs, Q1 lit le texte, Q16 fait l'OCR et la mise en page sur le poste. Si l'essai échoue, retour à pypdf pour les PDF à texte, à la bibliothèque standard pour Word, et à pypdfium2 pour rendre les scans. |
| 2026-12-20 | **OCRia-nano entre dans l'essai Q0, comme comparaison seulement.** Faits vérifiés le 2026-12-20 :<br>- OCRia-nano-1.5 (LlamaIndex) : 32 M de paramètres, sept modèles ONNX, environ 60 Mo, sha256 vérifiés ;<br>- il tourne dans LiteParse (Apache-2.0, `liteparse` 2.26.0 du 2026-12-17, roue Windows de 13 Mo sans dépendance Python, 66 versions depuis le 2026-03-19) ;<br>- chiffres annoncés : ParseBench-2 à 63,1, 5,24 pages/s sur 2 vCPU et 4 Go, graphiques non lus, pas de formules sur les scans ;<br>- **licence des poids** « OCRia-nano Model License », dérivée d'Open RAIL-M : gratuite pour la recherche, l'enseignement académique ou à but non lucratif et l'évaluation ; en commercial, gratuite seulement sous 2 M$ de chiffre d'affaires et 2 M$ de financement ; interdite dans un service d'extraction concurrent de LlamaParse ou LlamaCloud. | docling-rs reste la voie par défaut. OCRia-nano échoue au critère de licence de Q0 pour un défaut. S'il est retenu après l'essai, ce sera une option que l'utilisateur installe lui-même (décision 12). Le cas d'une formation interne en entreprise relève du juridique d'Anaël, pas de cette spec. |
| 2026-12-20 | **Compression du cache KV du LLM local** (story N8). Mesure du jour : Python et l'application web pèsent environ 110 Mo, contre 3,7 Go pour une séance locale. Le cache KV est un levier plus fort qu'une réécriture du code. | L'essai N0 compare q8_0 et f16, puis N8 pose le réglage, éteint ou allumé selon le verdict. |
| 2026-12-20 | L'objectif « modules de formation à vendre » du brouillon V2 **n'est pas cadré aujourd'hui**. | Hors de ce SPEC. Le brouillon V2 reste du contexte et n'est pas modifié. |

## Ce qui existe déjà (relu dans le code le 2026-12-20, corrigé le 2027-01-02)

Ce SPEC ne refait rien de ce qui suit.

- **Les trois écarts LFM3 sont corrigés** depuis la version 1.7.2 (PR #166, #167, #168). La consigne de rédaction et la mémoire du projet les disaient encore ouverts.
  - Capacités : `models/capabilities.py:156` reconnaît le gabarit `<function=` quelle que soit l'architecture, famille `lfm3`, parseur `qwen3_coder`, arrêt `<|im_end|>` (l.178-188).
  - KV à fenêtre glissante : `models/probe.py:110-200`. `sliding_window_pattern` est lu, et seules les couches globales comptent pour llama-server (`servers.py:1101-1109`).
  - Mémoire d'un modèle servi : RSS du processus à l'écoute du port (`servers.py:1015-1081`, psutil). Un `-m` relatif est résolu sous `models_dir`, et une provision `SERVER_BUFFERS_BYTES` sert de repli.
  - Reste : le chargement **en direct**, qui suppose une llama-cpp-python capable de lire l'architecture `lfm3`. Le verrou est 0.3.35 (`uv.lock`), la contrainte `>=0.3.35,<0.4` (`pyproject.toml:17`). Sur l'index CPU d'abetlen, lu le 2026-12-20, une roue Windows existe pour 0.3.36 et 0.3.38, sans 0.3.37 ; 0.3.38 est publiée sur PyPI le 2026-11-23. Les essais du 2026-10-28 avaient échoué avec 0.3.36. Personne n'a encore vérifié si 0.3.38 lit `lfm3` : c'est le rôle de N0.
- **Modèles servis en texte brut** : `LlamaServerEngine` par `/completion` (`servers.py:363`), Ollama par `/api/generate` en mode `raw`. La découverte ne sonde que deux ports (`harness-lab.toml:32-35`, `servers.PROVIDERS` l.57).
- **Format chat** : le moteur `openai_chat` (`models/openai_chat.py:82`) sert aux modèles cloud seulement (`cloud_api.py:20-41`). Le corps chat est construit à partir de l'entrée cloud active (`app_session.py:4921-4940`, `chat_fields(entry, …)`). Une `base_url` en `http://127.0.0.1` est déjà acceptée (`config.py:204`, `:243`), mais la session traite alors le modèle comme un modèle cloud : clé exigée (`app_session.py:2677-2682`), avertissement, coût, mémoire nulle.
- **Atelier RAG** (`rag/lab.py`). Les options de l'étape « requête » sont réécriture, décomposition, question de suivi et **HyDE** (l.102, `HYDE_MAX_CHARS` l.186). Les décisions « System One » `router`, `passage_filter` et `grounding_check` s'exécutent en local ou en cloud (l.86, l.133-136). Le préréglage **Corrective RAG** et le repli `retry` / `abstain` existent (l.138, l.472-506). Self-RAG n'existe nulle part.
- **Copie de travail** : l'atelier accepte déjà des documents tapés dans la page, 20 000 caractères au plus (`rag/workcopy.py:28`). Modifiée, elle ne part vers aucun modèle cloud (PR #443) : génération, compression « résumé », décisions, juge, reconstruction et mise à jour sont sautés ou refusés avec leur raison ; seule la question part. Aucun envoi de fichier ni aucun lecteur PDF ou DOCX n'existe dans le dépôt.
- **Structures construites par un modèle** : « Reconstruire » existe déjà pour les contextes, PageIndex, le graphe, le wiki et RAPTOR (`RebuildRun`, `rag/lab.py:7291-7302`, aiguillage l.7366-7400). Le modèle actif de l'atelier, local ou cloud, écrit les résumés de l'arbre (l.7403), les synthèses du wiki (l.7450, vocabulaire recalculé par la règle, `wiki.select_concepts` l.277), les entités et relations du graphe (l.7504, `graph.parse_extraction` l.320) et les résumés de RAPTOR (l.7604). Le résultat va sous `rag_lab_dir()/{cible}/{langue}.yaml` (`method: llm`), et « Rétablir » le supprime.
  - La structure suit les documents de la chaîne, copie de travail comprise.
  - Une estimation en tokens existe (`wiki_estimate_tokens`, l.1861), mais aucun coût en dollars n'est montré avant de lancer.
  - **Garde cloud** (PR #443) : `_rag_lab_rebuild_blocked` refuse un modèle cloud quand la copie de travail est modifiée, et ce qui a été reconstruit depuis la copie disparaît avec elle (`rag/set_aside.py`). Q3 rend ce refus conditionnel, Q9 s'y branche.
  - Le wiki relie ses pages par `[[page]]` (`rag/wiki.py:66`). OKF ne reconnaît pas cette syntaxe comme un lien (voir Q13).
- **Recherche agentique dans le Harnais** : les outils natifs `search_documents` et `read_file` lisent le corpus actif (`tools/native.py:154`, `:208`, règle `match_lines` l.220, liste `NATIVE_TOOLS` l.244, branchés dans `app_session.py:5360-5368`). Le scénario `rag_agentic`, « RAG injecté ou recherche agentique », fait déjà jouer la même question avec la brique RAG, puis avec l'outil (`content/scenarios.yaml:216-233`). « Comparer deux tours » (`app.js:4631`, textes `ui.yaml:538-550`) montre les contextes, les tokens d'entrée et de sortie et la durée, mais ni le nombre d'appels au modèle, ni ce que chaque tour a lu, ni son coût. L'atelier a son agent à part (`rag/agent_tools.py`, actions `list_files`, `grep`, `read_file`), sans lien avec le Harnais. Les outils du Harnais ne lisent jamais les documents de l'apprenant.
- **Ports** : `Retriever` (`rag/retriever.py:31`), `Embedder` (`models/embedding.py:25`), `Reranker` (`models/reranker.py:44`). Les modèles d'embedding et de reranking sont locaux (GGUF ou fastembed).

## Epics

Un lot = un epic. Identifiants `N0` à `N8` et `Q0` à `Q18` (`stories.yaml`). Aucun ne se confond avec une ligne de `sprint-status.yaml`, relu le 2026-12-20.

### Lot N : serveur local au format chat, et restes des modèles servis

- **intent :** Le même modèle servi par llama-server ou Ollama se choisit en **texte brut** (HarnessLab applique le gabarit) ou en **format chat** (le serveur l'applique). Le Contexte LLM dit qui applique le gabarit, montre ce que le serveur en fait quand il sait le dire, et un serveur seulement compatible OpenAI (LM Studio, par exemple) devient utilisable. LFM3 se charge en direct si une version de llama-cpp-python le permet.
- **success :** llama-server lancé, le formateur bascule un même modèle de « texte brut » à « format chat ». Le Contexte LLM passe des tokens exacts aux tokens estimés, puis rapprochés, et le bouton « Ce que le serveur en fait » montre le prompt réellement formé. Le modèle reste « sur ce poste » : aucun avertissement de sortie de données, aucun coût, sa mémoire est comptée. Le scénario « Qui applique le gabarit ? » se joue avec le faux serveur.
- **stories :** N0 (essai), N1 à N4 (format chat), N5 (LFM3 en direct, conditionnelle), N6 et N7 (restes), N8 (cache KV compressé, ajoutée le 2026-12-20).
- **Exécution :** locale, par nature.

### Lot Q : RAG avancé et documents de l'apprenant

- **intent :** L'apprenant importe ses propres documents (texte, Markdown, Word et PDF, lus par docling-rs sous réserve de Q0 ; PDF scannés par son OCR, Q16), les interroge dans l'Atelier RAG puis dans le Harnais, et voit à chaque étape ce qui sort du poste. Il compare Self-RAG à Corrective RAG, et voit HyDE ajouter un appel au modèle dans un tour du Harnais. Il fait construire par un modèle le wiki, l'arbre et le graphe de ses documents, voit ce que le modèle change par rapport à la règle, et exporte le wiki au format OKF. Il voit qu'un agent trouve la même réponse sans vecteurs, mais au prix de plus d'appels. Il interroge enfin des pages scannées par un modèle de vision cloud.
- **success :** Avec un modèle cloud actif, un apprenant importe un PDF. L'atelier refuse les étapes cloud tant qu'il n'a pas autorisé ce fournisseur. Après autorisation, le Journal montre la sortie. Le préréglage Self-RAG désigne les passages gardés et les phrases non appuyées. « Effacer mes documents » ne laisse aucune copie, et la vérification le liste. En local, le même parcours tient dans le budget mémoire mesuré par Q0. Le coût d'une construction par un modèle cloud s'affiche avant le lancement. « Comparer deux tours » donne, pour le RAG et pour l'agent, les appels au modèle, ce qui a été lu et le coût.
- **stories :**
  - Q0 : banc ;
  - Q1 à Q5, Q18 : documents de l'apprenant ;
  - Q6 à Q8 : RAG avancé ;
  - Q9 à Q12 : structures construites par un modèle ;
  - Q13 : export OKF ;
  - Q14 et Q15 : recherche agentique face au RAG ;
  - Q16 et Q17 : RAG sur des images de pages.
- **Exécution :** les deux. Q8, Q16 et Q17 sont en cloud seulement, et Q9 passe d'abord par le cloud.

## Exécution par story

| Story | Exécution | Raison grisée quand l'option n'est pas disponible |
|---|---|---|
| N0 à N7 | locale | — (un serveur absent n'est simplement pas listé) |
| N8 | locale (modèle chargé en direct) | « Ce serveur règle lui-même sa mémoire de conversation. » |
| Q0 | locale (banc sur le PC cible) | — |
| Q1, Q2, Q4 | les deux : stockage et index sur le poste, génération par le modèle actif | — |
| Q3 | les deux : garde des envois cloud | « Vos documents ne partent pas chez {fournisseur} tant que vous ne l'avez pas autorisé. » |
| Q5 | locale (classifieur local) | « Installez le module garde-fous et téléchargez son modèle pour signaler les passages suspects. » (sans jeton depuis S15) |
| Q6, Q7 | les deux (en local, la latence est affichée) | — |
| Q9, Q11, Q12 | les deux, **cloud d'abord** : en local, seulement sous la borne fixée par le banc Q10 | « Sur ce poste, construire ce {objet} avec le modèle local prendrait environ {durée} : choisissez un modèle cloud, ou un document plus court (au plus {borne} caractères). » |
| Q10 | locale (banc sur le PC cible) | — |
| Q13 | locale (export d'un fichier) | — |
| Q14, Q15 | les deux | — |
| Q16 | les deux : OCR et mise en page **sur le poste** (docling-rs), pages gardées en images pour Q17 | « Téléchargez les modèles de lecture (moins de 1 Go, une fois). » ; si le budget mémoire manque : la raison du LoadRegistry |
| Q17 | **cloud seulement** | « Lire une image demande un modèle cloud qui voit les images (vision) : choisissez-en un sur la page Modèles. » |
| Q8 | **cloud seulement** | Embedding : « Aucun modèle d'embedding cloud n'est déclaré avec une clé : ajoutez-en un sur la page Modèles, onglet Autres modèles. » Reranking : « Demande un modèle cloud actif. » (texte de J11) |

## Contrats partagés (décidés avant le run)

Ces noms sont fixés ici et envoyés aux agents dès le lancement. Une story qui doit en changer un le signale à l'orchestrateur avant de coder.

**Lot N**
- `servers.ServingMode = Literal["raw", "chat"]` (`models/servers.py`). `"raw"` est la voie d'aujourd'hui.
- `servers.PROVIDERS` gagne `"openai_compatible": "Serveur compatible OpenAI"`, et `[net.loopback_ports]` gagne `openai_compatible = 1234` (port par défaut de LM Studio). Ce serveur n'a que la voie `chat`.
- `discovery.ModelCandidate` : `engine` admet `"openai_compatible"`, nouveau champ `modes: tuple[ServingMode, ...]`, `("raw", "chat")` pour llama-server et Ollama.
- `ModelChoice.mode: ServingMode = "raw"` (`models/load_registry.py:49`), pris en compte par l'égalité. Il est écrit `selected_model.mode` dans `settings.json`, et une absence vaut `"raw"`.
- Moteur : `models/local_chat.py`, `LocalChatEngine`. Il réutilise le socle `CloudEngine` et la lecture du flux d'`OpenAIChatEngine`, sans clé ni FinOps, avec `metadata().input == "chat"`. Le corps vient de `servers.chat_entry(candidate) -> CloudModel`, une entrée **synthétique** qui ne sert qu'à `chat_fields` et n'est jamais lue ni écrite dans `harness-lab.toml`.
- Ce qui reste propre au cloud (avertissement, clé, coût, mémoire nulle, pictogramme réseau, NFR-4) dépend de `ModelChoice.kind == "cloud"`, jamais du seul format chat. `ActiveModel.hosting` reste `"local"` (`trace/catalog.py:113`), et `ActiveModel` gagne `mode`.
- Cache KV (N8) : `[context] kv_cache_type = "f16" | "q8_0"`, repris dans `settings.json` (`context.kv_cache_type`), lu par `Config.kv_cache_type`. `LlamaCppEngine(model_path, n_ctx, kv_cache_type="f16")`. L'estimation applique un facteur par type (q8_0 : 34/64) sans changer la valeur f16 rendue par `probe.kv_bytes_per_token`.
- Prompt formé par le serveur : `GET /api/served_prompt?call_id=…`, à la demande, jamais dans le journal. Réponse : `{available, text, token_count, exact, reason_text}`, où `reason_text` explique un serveur qui ne montre pas son gabarit (Ollama, LM Studio).

**Lot Q**
- Propriétaire : `config.LOCAL_OWNER = "local"` et `config.user_docs_dir(owner: str = LOCAL_OWNER) -> Path` = `data_dir()/user_docs/{owner}/`. La session garde `self._owner_id` (une seule affectation, dans `AppSession.__init__`). Le lot I la remplacera par l'apprenant connecté. Aucun état global de l'application.
- Section `[user_docs]` de `harness-lab.toml` : `formats`, `max_files`, `max_file_mb`, `max_total_chars`, `extract_timeout_s`. Valeurs provisoires 20, 5, 300 000 et 30 s, fixées par Q0 et validées au point de contrôle de Q1.
- Module `rag/user_docs.py` :
  - `UserDoc{doc_id, title_text, kind, chars, sha256, added_at, suspect_chunks, reader}`, où `kind` vaut `txt`, `md`, `docx` ou `pdf`, et `reader` vaut `docling_rs_text`, `docling_rs_layout`, `pypdf` ou `stdlib` ;
  - fonctions `import_doc(owner, name, data) -> UserDoc`, `list_docs(owner)`, `erase_doc(owner, doc_id)`, `erase_all(owner) -> ErasureReport` et `read_texts(owner) -> list[DocText]` (`DocText` de `rag/corpus.py:202`).
- Lecture : module `rag/doc_reader.py`, avec `ReadMode = Literal["text", "layout"]`, `read_document(data, kind, mode) -> ExtractedDoc{text, pages, tables, reader, seconds, peak_rss_mb}`. La lecture se fait dans un processus enfant, et le mode `layout` passe par le composant `docs_layout` du LoadRegistry. Extra `docs` de `pyproject.toml` : `docling-rs==<version figée par Q0>`, ou `pypdf` en repli. L'import est paresseux : sans l'extra, l'application démarre, et le PDF est grisé avec sa raison.
- API : `GET /api/user_docs`, `POST /api/user_docs` (JSON `{name, data_base64}`, sans multipart), `DELETE /api/user_docs/{doc_id}` et `DELETE /api/user_docs`.
- Événements (amendement d'AD-2), hors tour, `context_id = "docs"` : `user_doc_added{doc_id, title_text, kind, chars}`, `user_doc_refused{name, reason_text}`, `user_docs_erased{count, report}` et `user_docs_cloud_allowed{provider, scope: "session"}`.
- Atelier : `Pipeline.corpus: Literal["shipped", "user"] = "shipped"`. Brique RAG : sous-option `rag.index_source: Literal["demo", "user"]`, avec un index de l'apprenant dans `user_docs_dir(owner)/index.sqlite`.
- Consentement cloud : `AppSession._docs_cloud_allowed: set[str]` (identifiants de fournisseur), dans la séance seulement, jamais écrit sur disque (décision 4). Intention `allow_docs_cloud{provider}`. Clé de refus unique `rag.user_docs.cloud_consent`, qui couvre aussi la copie de travail : tout texte venu de l'apprenant suit la même règle.
- RAG avancé :
  - préréglage `self_rag` dans la famille `search` ;
  - paramètre `regenerate_once` (0 ou 1, comme `judge_cascade`) sur `grounding_check` ;
  - sous-option `rag.hyde` de la brique ;
  - appel HyDE du tour : `step_id {turn}.rag.hyde`, avec ses `model_call_*` ;
  - options d'étape `cloud` pour `embedding` (J9) et `rerank` (J11), alimentées par le lot J (voir « Dépendances externes »).
- Structures par un modèle (Q9 à Q12) :
  - `RebuildRun` reçoit un dossier de sortie. Pour `Pipeline.corpus == "user"`, c'est `user_docs_dir(owner)/structures/`, jamais `rag_lab_dir()`. Les quatre modules acceptent déjà un dossier : `rebuilt_path(lang, folder)` existe dans `pageindex.py:279`, `wiki.py:467`, `graph.py:855` et `raptor.py:446`.
  - `rag_lab.rebuild_estimate(target, documents, model) -> {calls, input_tokens, output_tokens, usd, seconds, source}`, affiché avant tout lancement. `source` vaut `price` (prix cloud déclaré, `cloud_base.call_cost` l.299), `bench` (débit local mesuré par Q10) ou `unknown`.
  - `[user_docs] live_rebuild_max_chars` : la borne d'une construction « en direct » par un modèle local. `[user_docs.local_rebuild_s_per_call]` donne une durée par appel et par cible (`wiki`, `pageindex`, `graph`, `raptor`). Les deux valeurs sont mesurées par Q10.
  - Comparaison : `GET /api/rag_lab/structure_compare?target=…` → `{rule, model, differences}`, calculée par le serveur, jamais par le front.
  - Wiki : `[rag_lab] wiki_concepts = "rule" | "model"`, pour la décision 8.
- OKF (Q13) : nouveau module `rag/okf.py`, avec `OKF_VERSION = "0.3"` et `export_bundle(wiki, lang, profile) -> bytes` (zip de la bibliothèque standard) ; route `GET /api/rag_lab/wiki/okf`.
- Recherche agentique (Q14, Q15) :
  - `turn_ended` gagne `summary{model_calls, tool_calls, tool_blocked, rag_excerpts, rag_tokens, searches, search_tokens, files: [{path, tokens}]}` (amendement d'AD-2, `TurnSummaryPayload` de `trace/catalog.py`, tous les champs avec défaut). Il est calculé par la session et lu tel quel par « Comparer deux tours » ; absent d'un journal plus ancien (« non mesuré », jamais zéro). Forme retenue à la revue de Q14 à la place de `read: [{kind, ref, tokens}]` prévue d'abord : des compteurs nommés se lisent sans tri par `kind`, et aucun autre lecteur ne dépendait de `read[]`. `model_calls` compte les appels répondus ou facturés (sous-agent compris), `tool_calls` les appels d'outil exécutés (même en erreur), `tool_blocked` ceux qu'un hook ou le formateur a refusés avant exécution ; `rag_tokens` compte tout le bloc du RAG, son introduction comprise. Écart : la compaction n'émet pas un `summary` vide, elle compte son appel de résumé (`model_calls: 1`).
  - Le coût reprend les champs FinOps que `turn_ended` porte déjà (`cost_in_usd`, `cost_out_usd`, `cost_source`, `app_session.py:9463`).
  - Préfixe `native.USER_DOCS_PREFIX = "user_docs/"` : les outils `search_documents` et `read_file` lisent les documents de l'apprenant sous ce nom virtuel quand `rag.index_source == "user"`, sans jamais montrer de chemin réel.
- Images de pages (Q16, Q17) :
  - `UserDoc.kind` admet `png`, `jpeg` et `pdf_pages` ; nouveau champ `UserDoc.pages`. Bornes : `[user_docs] max_pages`, `max_image_pixels` et `page_dpi`, fixées d'après L8. Les images sont gardées sous `user_docs_dir(owner)/pages/`, débarrassées de leurs métadonnées EXIF.
  - Préréglage d'atelier `page_images` (famille `structure`) : option de découpage `page_transcribe`, option de contexte `page_images`.
  - Rien n'est redéclaré : Q17 lit `CloudModel.vision`, `SegmentKind.IMAGE` et les parties « image » du format pivot de la spec agents (L9), et la règle de calcul des tokens d'une image de son essai L8.

## Constraints

- **Pédagogie d'abord, SM-C2.** Une story qui n'ajoute pas une leçon visible (dans le Contexte LLM, l'Orchestration, le Journal ou une fiche) n'a pas sa place ici. Chaque nouvelle option a sa fiche de composant courte, au format de F3 (sans code interne).
- **Rien ne sort du poste sans le dire.** Un envoi cloud reste tracé (`outbound_request`, AD-15). Le texte de l'apprenant n'atteint un fournisseur qu'après son autorisation pour ce fournisseur, dans cette séance (Q3). Un serveur local en format chat n'est pas une sortie : boucle locale, aucun avertissement.
- **Documents non fiables.**
  - Seul le texte des documents est extrait. Aucune macro, aucune image ni aucun lien suivi, aucun appel réseau.
  - La lecture tourne dans un processus enfant borné en temps et en mémoire, sur le modèle de la sonde d'AD-7. Un seul processus de lecture à la fois, parce que docling-rs est du code natif qui lit un fichier non fiable. Une archive DOCX est bornée en taille décompressée.
  - Le type se vérifie par l'extension et par les premiers octets.
  - Le texte passe par la normalisation d'AD-4 (étape 2) comme tout `rag_excerpt`.
  - L'interface le marque « document de l'apprenant, non fiable ».
- **Budget mémoire (NFR-2).** Un composant ou un index ajouté passe par le `LoadRegistry` (`load_registry.py:166`, `check_component` l.354) et coûte une valeur mesurée par Q0 ou N0, jamais devinée. Un modèle cloud ne coûte rien, mais son embedder local ne change pas d'emplacement.
- **Installation sans droits administrateur.** Une nouvelle dépendance demande l'accord d'Anaël, donné au point de contrôle de la story : docling-rs, ou pypdf et pypdfium2 en repli, ou une autre version de llama-cpp-python. docling-rs reste facultatif (extra `docs`) et à version figée. Ses modèles se téléchargent une fois, sur une action de l'apprenant, avec leurs licences affichées, ou se lisent depuis un miroir hors ligne. Aucun service à démarrer.
- **Langues.** Textes en français dans `content/`, surcouches `content/i18n/{en,de}/` dans la même story. Aucun littéral français dans le code Python. Le test anti-jargon de B1 s'applique.
- **Fichiers carrefour** (`content/ui.yaml`, `content/messages.yaml`, `content/rag_lab.yaml`, `harness-lab.toml`, `session/app_session.py`, `web/app.py`, `static/app.js`) : ajouts seulement, groupés par section propre à la story, puis rebase avant la revue.
- **Tests.** Faux moteurs et faux serveurs (`tools/e2e/fake_local_server.py`, `tools/e2e/fake_openai.py`) ; aucun vrai modèle dans la suite par défaut. Les stories marquées (mixte) ont une partie à rejouer par Anaël sur le PC cible. Les tests ciblés se lancent pendant la story ; la CI de branche joue la suite complète.
- **Images de l'apprenant.** PNG et JPEG seulement, reconnus par leurs premiers octets. Dimensions lues dans l'en-tête, nombre de pages et de pixels bornés. Métadonnées EXIF retirées avant tout stockage ou envoi (une photo peut porter une position GPS). Une image ne part qu'en cloud, après l'autorisation de Q3.
- **Amendements du spine.**
  - N1 amende AD-5 et AD-7 (voie chat locale).
  - Q1 amende AD-2 (événements `docs`) et AD-20 (dossier `user_docs`).
  - Q6 amende AD-2 (appel HyDE du tour) et AD-10 (l'appel compte dans `max_calls`).
  - Q14 amende AD-2 (`turn_ended.summary`).
  - Q17 s'appuie sur l'amendement de L9 sans en écrire un autre.

  Chaque amendement est écrit dans la story qui le crée.

## Non-goals

- **Late chunking** (`deferred-work.md`, V1.2 story 6). Aucune mesure nouvelle ne le rend faisable en local. La décision cloud ouvre une piste, une API d'embedding qui découpe après le passage du modèle, mais personne ne l'a relue ni mesurée. Elle relève d'une story de banc future, pas de ce run.
- **ColPali et ColSmol en local** (`deferred-work.md`, mesure du 2026-10-25 : pic de 4 244 Mo pour ColSmol, plafond de 16 Go dépassé pour ColPali). Ils ne sont pas remesurés. La recherche sur des images de pages devient un objectif par une autre voie : un modèle de vision cloud (Q16, Q17). Un embedding multimodal cloud, qui chercherait directement dans les images, n'est pas cadré.
- **Import d'un paquet OKF** (décision 9) et la partie « calculs attestés » d'OKF (§ 10 de la spec v0.3) : hors de ce run.
- **OCRia-nano par défaut**, ou téléchargé d'office : la licence de ses poids n'est pas libre pour tout usage commercial. Au plus, une option que l'utilisateur installe lui-même (décision 12).
- **`docling`** (le paquet Python d'origine) : il tire torch, trop lourd pour l'installation visée.
- **`docling-slim`** : il tire torch par `models-local` pour la mise en page. Son option `models-onnxruntime` installe `onnxruntime-gpu` sous Windows, en conflit avec notre `onnxruntime==1.23.2` (`pyproject.toml`).
- Un autre moteur d'OCR (Tesseract, etc.). L'OCR local passe par docling-rs (Q16) ; si Q0 l'écarte, un PDF scanné n'est lu que par la vision cloud (Q17).
- L'anonymisation automatique des documents avant un envoi cloud. L'écran d'autorisation dit que HarnessLab ne retire pas les données personnelles.
- Le serveur partagé, l'authentification et les espaces séparés par apprenant (lot I) : seul le contrat `owner` est posé.
- Un tuteur ou un routeur de modèles (lots L, M, P, autre spec).
- La déclaration des modèles d'embedding, de reranking et de classification, et l'onglet « Autres modèles » (lot J, autre spec).
- Lancer ou arrêter un serveur local depuis HarnessLab (AD-7 : sondés, jamais lancés), ou proposer LFM3 au téléchargement tant que N5 n'est pas fusionnée.
- Les modules de formation à vendre (brouillon V2, non cadré).

## Fichiers partagés (découpage en vagues)

| Fichier | Stories |
|---|---|
| `src/harness_lab/session/app_session.py` | N2, N7, Q1, Q3, Q4, Q6, Q9, Q14 |
| `src/harness_lab/rag/lab.py` | Q2, Q3, Q7, Q8, Q9, Q11, Q12, Q17 |
| `src/harness_lab/rag/wiki.py` | Q12, Q13 (lecture seule) |
| `src/harness_lab/rag/okf.py` (nouveau) | Q13 |
| `src/harness_lab/tools/native.py` | Q15 |
| `src/harness_lab/models/servers.py` | N1, N3 |
| `src/harness_lab/models/engine.py`, `models/probe.py` | N5 (probe), N8 |
| `src/harness_lab/models/load_registry.py` | N1 (`ModelChoice.mode`), N8, Q16 (composant `docs_layout`) |
| `src/harness_lab/config.py` | N1, N8, Q1 |
| `src/harness_lab/models/local_chat.py` (nouveau) | N1, N3 |
| `src/harness_lab/rag/user_docs.py` (nouveau) | Q1, Q5, Q16 |
| `src/harness_lab/web/app.py` | N3, Q1, Q11, Q13 |
| `src/harness_lab/web/static/app.js` | N3, Q4, Q6, Q14 |
| `src/harness_lab/web/static/rag.js`, `rag.html` | Q2, Q3, Q5, Q7, Q9, Q16, Q17 |
| `rag-wiki.js`, `rag-tree.js`, `rag-graph.js`, `rag-raptor.js` | Q9, Q11, Q13 (`rag-wiki.js`) |
| `src/harness_lab/web/static/diagnostic.html` | N2 |
| `content/rag_lab.yaml` (+ en, de) | Q2, Q3, Q7, Q8, Q9, Q11, Q12, Q13, Q17 |
| `content/bricks/rag.yaml` (+ en, de) | Q4, Q6 |
| `content/scenarios.yaml` (+ en, de) | N4, Q14 |
| `content/ui.yaml`, `content/messages.yaml` (+ en, de) | presque toutes : section propre à chaque story |
| `harness-lab.toml` | N1 (`[net.loopback_ports]`), Q1 et Q10 (`[user_docs]`), Q12 (`[rag_lab]`) |
| `pyproject.toml`, `uv.lock` | N5, Q1 (extra `docs` : docling-rs figé, ou pypdf en repli), Q16 (pypdfium2 en repli seulement) |
| `src/harness_lab/rag/doc_reader.py` (nouveau) | Q1, Q16 |

## Vagues et dépendances

Au plus quatre stories en parallèle. Le lot Q passe d'abord, parce qu'il sert aussi l'usage cloud et le lot I. Le lot N commence par son essai, pour que la décision 1 se prenne sur des faits.

| Vague | Stories en parallèle | Après |
|---|---|---|
| V0 | Q0 (mixte) · N0 (mixte) · Q7 · N6 | fin du run A à H |
| V1 | Q1 ★ · N7 · Q13 · Q14 | Q1 sans attente (décision 13) ; Q18 ← Q0, Q2 |
| V2 | Q2 · N1 ★ · N5 (mixte) | Q2 ← Q1, PR #443 ; N1 ← N0 ; N5 ← N0 |
| V3 | Q3 ★ · Q5 · N2 · Q10 (mixte) | Q3 ← Q2 ; Q5 ← Q2 ; N2 ← N1 |
| V4 | Q4 · Q8 · N3 · Q9 ★ | Q4 ← Q3 (et J6, J9 s'ils sont du même run) ; Q8 ← Q3, J9 (J11) ; N3 ← N2 ; Q9 ← Q3, Q10 (Q8 et Q9 touchent des régions distinctes de lab.py, l.94-138 et l.7291+) |
| V5 | Q6 · N4 · Q11 · Q16 | Q6 ← Q4 ; N4 ← N3 ; Q11 ← Q9 ; Q16 ← Q2 et L8 (pas avec Q2 : même panneau « Mes documents ») |
| V6 | Q12 · Q15 · Q17 · N8 | Q12 ← Q9 (pas avec Q11 : même carte wiki) ; Q15 ← Q4, Q14 ; Q17 ← Q16, Q3 et L9 ; N8 ← N0, N5 (mêmes fichiers que N5 et que l'estimation mémoire : jamais dans la même vague que N5, N1 ou Q16) |

Dépendances internes :
- lot Q : `Q18 ← Q0, Q2 ; Q16 ← Q18 ; Q2 ← Q1 ; Q3 ← Q2 ; Q5 ← Q2 ; Q4 ← Q3 ; Q6 ← Q4 ; Q8 ← Q3 ; Q9 ← Q3, Q10 ; Q11 ← Q9 ; Q12 ← Q9 ; Q15 ← Q4, Q14 ; Q16 ← Q2 ; Q17 ← Q16, Q3` ;
- lot N : `N1 ← N0 ; N5 ← N0 ; N2 ← N1 ; N3 ← N2 ; N4 ← N3 ; N8 ← N0, N5`.

Dépendances vers les autres specs : Q16 ← L8 ; Q17 ← L9 ; Q8 ← J9. Si la décision 1 retient l'option B, N1 à N4 sortent du run, et N0, N5, N6 et N7 restent. Si L8 conclut qu'aucun modèle déclaré ne lit les images, Q16 et Q17 sont reportées.

## Dépendances externes

- **Lots A à H (run en cours).** Ce SPEC part après leur fin, sur leur `main`.
  - **A5** : onglets numérotés de l'atelier (1 Construire…). Q2 place « Mes documents » dans « 1 Construire ».
  - **F1 à F3** : introduction, Évaluer et fiches sans code interne. Q7 et Q8 écrivent leurs fiches au format de F3.
  - **F6** : chemins locaux masqués. Q2 et Q5 n'affichent jamais le chemin du dossier `user_docs`.
  - **G5** : sorties structurées. Q7 réutilise la grammaire du juge, sans y toucher.
  - **D1** : `reasons.js` (`setUnavailable`, l.52) pour toute option grisée.
  - **E1** : module Sécurité et document piégé. Q5 renvoie vers lui sans le dupliquer.
  - **B1** : test anti-jargon sur les nouveaux textes.
  - **G3** : prix à jour, pour le coût d'un appel HyDE cloud.
- **Lot J (`spec-harness-lab-autres-modeles`, relue le 2026-12-20).** Elle couvre la brique RAG et laisse l'atelier de côté (sa décision D1 A). Q8 branche dans l'atelier ce qu'elle livre, sans le redéclarer :
  - **J9** : `[[cloud.embeddings]]` et `models/cloud_embedding.py`, au contrat de l'embedder local ;
  - **J11** : « Reranking par le LLM cloud actif », `models/cloud_rerank.py`, si Anaël garde la décision 1 de la spec J ;
  - **J10** : l'avertissement chiffré « Le corpus part hors du poste » (N extraits, X Mo, fournisseur, coût). Q3 en reprend la forme pour les documents de l'apprenant, mais garde sa portée, la séance (décision 4), et ne la remplace pas.
  - **J6 et J9** changent l'index de la brique RAG (`app_session.py`, région `_rag_index_*`). Dans un même run, Q4 passe après eux.
  - Sans J9, Q8 se réduit au reranking ou est reportée. Les autres stories ne dépendent pas de J.
- **Lots L, M, P (spec `spec-harness-lab-v2-agents`, relue le 2026-12-20).**
  - **L8**, essai sur les images chez les modèles cloud déclarés : il dit quels modèles lisent une image, sous quelle forme dans chaque API, et ce qu'elle coûte en tokens et en prix. Q16 en tire ses bornes et son estimation de coût.
  - **L9**, image vers un modèle de vision : il crée `CloudModel.vision`, `SegmentKind.IMAGE` et les parties « image » du format pivot, traduites par API. Il n'importe que des images de démonstration. Q17 réutilise tout cela pour les pages de l'apprenant, sans rien redéclarer et sans passer par le routage de L5 : le modèle actif doit lire les images, sinon l'option est grisée.
  - Pour le reste, aucun fichier commun n'est prévu, hormis les carrefours. Un sous-agent sur un autre modèle (I-31) peut un jour choisir un modèle servi en format chat : le contrat `ModelChoice.mode` lui suffit.
- **Lot I (serveur partagé).** Q1 pose le contrat `owner` et range tout l'état dans la séance. N1 à N3 rendent possible un modèle local servi par API de chat. Ni l'un ni l'autre n'implémente le lot I.

## Décisions à trancher

**Décisions 1 à 11 retenues par Anaël le 2026-12-20 ; la 3 et la 10 remplacées par docling-rs sous réserve de Q0.** Le texte des options est gardé pour la trace.

Les stories sont écrites selon la recommandation de chaque décision. Une réponse courte suffit, par exemple « 1 A ; 3 B ».

1. **Le lot N vaut-il son coût maintenant ?**
   - *Contexte.* Anaël projette surtout des modèles cloud, et le format chat local ne sert que les démonstrations en local.
   - *Question.* Faut-il garder N1 à N4 (voie chat locale) dans ce run ?
   - *Options.*
     - **A** : les garder, derrière le lot Q dans les vagues. Coût : environ 4 stories, dont une L. Gain : la leçon « qui applique le gabarit », les serveurs comme LM Studio, et la voie qu'empruntera un serveur partagé (lot I).
     - **B** : ne garder que N0 (essai), N5 (LFM3 en direct si l'essai réussit), N6 et N7 (restes), et reporter N1 à N4 au cadrage du lot I. Gain : un run plus court. Perte : la leçon du gabarit côté serveur attend.
   - *Recommandation : A.* Le lot I aura besoin de cette voie, et la décider maintenant évite de la recoder sous contrainte multi-apprenant. La leçon est courte et nouvelle (SM-C2 respecté).
2. **Voie par défaut d'un modèle servi par llama-server ou Ollama.**
   - *Options.*
     - **A** : le texte brut reste le défaut, et le format chat est un choix explicite. Les tokens restent exacts au premier contact, et la leçon du gabarit vient d'abord.
     - **B** : le format chat devient le défaut, et le texte brut un mode « pour voir le gabarit ». C'est plus proche des outils réels, mais les tokens sont estimés.
   - *Recommandation : A.* Le PRD place la leçon du gabarit au cœur de la V1, et le scénario de N4 montre l'autre voie. Un serveur seulement compatible OpenAI n'a que le format chat.
3. **Formats des documents de l'apprenant.**
   - *Options.*
     - **A** : texte et Markdown seulement. Aucune dépendance, mais l'usage réel en entreprise est mal couvert.
     - **B** : A plus Word (DOCX), lu avec la bibliothèque standard (archive zip et XML). Aucune dépendance.
     - **C** : B plus PDF (texte déjà présent dans le fichier), par **pypdf**. Dépendance pure Python, licence BSD, sans code natif ; elle demande ton accord.
   - *Recommandation : C.* Le PDF est le format le plus courant des documents qu'un apprenant voudra interroger. Q0 mesure pypdf avant Q1, et Q1 s'arrête à B si tu refuses la dépendance.
   - **Tranché le 2026-12-20 : remplacée.** Les formats de C sont gardés, mais lus par docling-rs (extra `docs`, version figée), sous réserve de Q0. pypdf et la bibliothèque standard deviennent le repli.
4. **Portée de l'autorisation d'envoyer ses documents au cloud.**
   - *Options.*
     - **A** : par fournisseur, pour la séance seulement, redemandée après un redémarrage.
     - **B** : mémorisée dans `settings.json`, comme le choix d'un modèle cloud.
   - *Recommandation : A.* Un document de l'apprenant est plus sensible qu'une question tapée. Redemander à chaque séance tient la promesse « rien ne sort sans le dire » et prépare le lot I, où un serveur partagé ne doit rien mémoriser pour un autre apprenant.
5. **Où vivent les documents de l'apprenant ?**
   - *Options.*
     - **A** : Atelier RAG seulement.
     - **B** : l'atelier, puis la brique RAG du Harnais (Q4).
   - *Recommandation : B.* Le PRD (FR-16) attend l'indexation de documents propres pour la brique du Harnais. L'atelier passe d'abord, parce qu'il montre chaque étape.
6. **HyDE dans la brique RAG du Harnais (Q6) ?**
   - *Contexte.* HyDE est déjà montré dans l'atelier.
   - *Options.*
     - **A** : le porter aussi dans le Harnais. L'apprenant voit un appel au modèle de plus dans le tour, avec son coût et sa latence. C'est la leçon « RAG avancé = plus d'appels ».
     - **B** : le laisser à l'atelier.
   - *Recommandation : A.* C'est la seule technique de RAG avancé qui tient en un appel et se lit dans l'Orchestration du Harnais. Self-RAG, plus lourd, reste dans l'atelier (Q7).
7. **Mise à jour de llama-cpp-python pour LFM3 en direct (N5).**
   - *Contexte.* Changer de version touche tous les modèles chargés en direct.
   - *Options.*
     - **A** : mettre à jour seulement si N0 montre que la nouvelle version charge LFM3 **et** que le modèle par défaut garde ses mesures (mémoire, débit, appels d'outils).
     - **B** : ne pas mettre à jour, et laisser LFM3 passer par llama-server.
   - *Recommandation : A*, avec ton accord au point de contrôle de N5. Sinon, N5 se ferme en report.

8. **Le modèle choisit-il aussi les concepts du wiki (Q12) ?**
   - *Contexte.* Aujourd'hui, même quand on reconstruit le wiki avec un modèle, c'est la règle qui choisit les concepts qui ont une page : les mots les plus distinctifs de chaque document. Le modèle n'écrit que les synthèses.
   - *Options.*
     - **A** : un appel par document demande au modèle ses concepts, puis on fusionne. Les pages diffèrent vraiment de celles de la règle, et la comparaison (Q11) montre ce qu'un modèle « comprend ». En contrepartie, il y a un appel par document de plus, et le résultat varie d'une construction à l'autre.
     - **B** : la règle garde le vocabulaire. C'est moins cher et reproductible, mais seules les synthèses changent.
   - *Recommandation : A*, réglable (`[rag_lab] wiki_concepts`), avec B par défaut sur Exemplia pour garder le wiki livré reproductible. C'est le cœur du motif LLM Wiki, et c'est ce qu'Anaël veut montrer.
9. **Importer un paquet OKF (Q13) ?**
   - *Options.*
     - **A** : export seulement dans ce run.
     - **B** : export et import. L'import fait lire à l'atelier le wiki de quelqu'un d'autre. C'est une archive zip non fiable : chemins, taille, liens qui sortent du paquet, que la spec OKF interdit de suivre. Il faut aussi convertir des types de concepts inconnus.
   - *Recommandation : A.* L'export porte la leçon (un standard ouvert, des liens Markdown ordinaires, la provenance). L'import coûte une story de sécurité de taille L pour un usage incertain.
10. **Lire les PDF scannés comme des images (Q16) ?**
    - *Contexte.* Transformer une page de PDF en image demande une bibliothèque de rendu. **pypdfium2** a une roue binaire Windows et s'installe sans droits administrateur ; ses licences (Apache-2.0 ou BSD-3) sont à relire. Sans elle, l'apprenant importe des captures PNG ou JPEG.
    - *Options.*
      - **A** : ajouter pypdfium2, avec ton accord.
      - **B** : images PNG et JPEG seulement.
    - *Recommandation : A.* Le cas réel est le PDF scanné, et l'export page par page fait perdre la leçon en démonstration. Si tu refuses, Q16 se limite à B sans autre changement.
    - **Tranché le 2026-12-20 : remplacée.** Les PDF scannés sont lus sur le poste par l'OCR et la mise en page de docling-rs, qui rend aussi les pages en images, sous réserve de Q0. pypdfium2 ne sert qu'en repli.
11. **Comment le modèle de vision sert-il la recherche (Q17) ?**
    - *Options.*
      - **A** : à l'import, le modèle de vision transcrit et décrit chaque page en texte (un appel par page). La recherche se fait sur ce texte, puis les 1 à 3 pages trouvées partent **en images** avec la question.
      - **B** : sans recherche, toutes les pages partent à chaque question. C'est simple, mais cher, et cela ne vaut que pour quelques pages.
    - *Recommandation : A.* C'est la version tenable de l'idée de ColPali : la page reste une image pour la réponse. Le Contexte LLM montre les deux temps, et le coût de chaque page s'affiche. B est montrée en une phrase de la fiche, comme le « contexte long » des images.

12. **Proposer OCRia-nano en option que l'utilisateur installe lui-même ? (à trancher après Q0)**
    - *Contexte.* Q0 compare LiteParse avec OCRia-nano à docling-rs sur les mêmes documents. La licence des poids ne permet pas d'en faire la voie par défaut. Une option resterait possible, sur le modèle de Llama Prompt Guard (`guardrails/injection.py:61-78`, licence Meta acceptée par l'utilisateur) :
      - licence affichée et acceptée avant tout téléchargement ;
      - HarnessLab ne télécharge jamais les poids d'office ;
      - option grisée avec sa raison tant que la licence n'est pas acceptée.
    - *Options.*
      - **A** : écrire la story d'option (taille M, environ, avec Opus pour la licence et le téléchargement).
      - **B** : ne rien ajouter, et garder la mesure dans le rapport.
    - *Recommandation :* A seulement si l'écart de mémoire est net : environ moitié moins de pic que docling-rs en mise en page et OCR, pour une qualité au moins égale. Sinon B. Dans tous les cas, l'usage en formation interne payante se fait valider par ton juridique avant d'activer l'option.

13. **Commencer « Mes documents » sans attendre la mesure du PDF (Q1) ? (ajoutée le 2027-01-02)**
    - **Retenue par Anaël le 2027-01-02 : option A.** Les PDF passent dans la story Q18.
    - *Contexte.* Q1 attend le banc Q0, qui dit avec quel outil lire les PDF. Ce banc n'a jamais été joué sur le PC cible. Or le texte, le Markdown et le Word se lisent sans aucune dépendance.
    - *Options.*
      - **A** : livrer Q1 avec texte, Markdown et Word, le PDF grisé (« lecture des PDF pas encore disponible »), puis ajouter le PDF après la mesure. Q2 à Q6 peuvent partir.
      - **B** : attendre la mesure. Tout le lot « Mes documents » reste en attente.
    - *Recommandation : A.* Aucun travail n'est perdu : la lecture du PDF se branche derrière la même fonction (`read_document`).

## Success signal

- **Données.** Un apprenant importe un de ses PDF dans l'Atelier RAG, voit les étapes cloud refusées avec leur raison, autorise son fournisseur, puis joue Corrective RAG et Self-RAG sur la même question. Il épingle la première exécution et voit côte à côte les passages gardés et les phrases non appuyées. Il efface ses documents, et la vérification liste chaque copie supprimée.
- **Modèles servis.** Avec llama-server lancé, le formateur joue « Qui applique le gabarit ? ». La même question passe en texte brut, puis en format chat. Le Contexte LLM dit qui applique le gabarit, et « Ce que le serveur en fait » montre le prompt formé, au token près.
- **Budget.** Chaque composant ou index ajouté a son coût mesuré sur le PC cible, et le parcours local tient dans 4 Go.
- **Structures et OKF.** Sur un document de l'apprenant, un modèle cloud construit le wiki après affichage du coût estimé. « Règle ou modèle » montre les concepts et les synthèses qui changent. Le paquet OKF exporté s'ouvre comme un simple dossier de Markdown, avec des liens qui marchent.
- **Agent ou index.** « Comparer deux tours » montre, pour la même question, 1 appel et 3 extraits lus pour le RAG, contre plusieurs appels, une recherche et un fichier entier pour l'agent, avec le coût de chacun.
- **Pages scannées.** Un PDF scanné est lu sur le poste par l'OCR de docling-rs, et « Lire la structure » montre côte à côte le texte à plat et la lecture avec mise en page. Pour une figure que l'OCR ne lit pas, « Pages en images » l'envoie à un modèle de vision cloud, après autorisation. Le Contexte LLM montre les pages envoyées et leur coût.
- **Version.** Chaque lot livré a son numéro de version, son tag et sa release.

## Open Questions

- Lot J : la décision 1 de sa spec (reranking cloud) décide si Q8 ajoute le reranking à l'atelier. Les noms de classes de `models/cloud_embedding.py` et `models/cloud_rerank.py` se relisent dans le code fusionné de J avant Q8.
- N0 vérifie que llama-server b11938 ou plus récent expose `/apply-template` et `/tokenize` sur un prompt formé. Sinon, N3 se réduit à la phrase « ce serveur ne montre pas son gabarit », sans bouton.
- LM Studio est propriétaire (NFR-10). HarnessLab ne l'embarque pas : il se connecte à un serveur que l'apprenant a lancé, comme pour Ollama. Le README le dit. Anaël confirme que cela suffit.
- **OCRia-nano** : les chiffres (ParseBench-2, pages par seconde) viennent de LlamaIndex et sont mesurés sur un autre poste. Q0 les refait sur le PC cible.
- **docling-rs** : tout chiffre de mémoire ou de vitesse vient du projet lui-même, jusqu'à la mesure de Q0. On ne sait pas encore si son mode texte seul se passe des modèles, s'il lit le PNG et le JPEG, s'il exporte une page en image, ni si l'on peut choisir le dossier de ses modèles : Q0 le vérifie. Le projet est jeune, et la version figée se relit à chaque lot.
- **OKF**, relu le 2026-12-20 :
  - Faits lus :
    - billet de Google Cloud du 12 juin 2026, version 0.1 ;
    - le dépôt d'origine (`GoogleCloudPlatform/knowledge-catalog/okf`) est figé ;
    - `GoogleCloudPlatform/open-knowledge-format` (v0.2) est déprécié au profit de `open-knowledge-format/open-knowledge-format` (v0.3, Apache-2.0, créé le 2026-10-07, mis à jour le 2026-12-15) ;
    - en v0.3, `type` est le seul champ obligatoire, l'identité d'un concept est son chemin sans `.md`, et un lien est un lien Markdown, relatif ou depuis la racine (`/`) ;
    - la syntaxe `[[wikilink]]` n'est **pas** un lien OKF (§ 6.1), et un lien cassé est permis ;
    - `index.md` (sections de `* [Titre](chemin) - description`, avec `okf_version` dans l'en-tête du `index.md` racine) et `log.md` (dates `AAAA-MM-JJ`, la plus récente d'abord) sont facultatifs et réservés ;
    - la provenance (`sources`), la confiance (`generated`, `verified`) et la fraîcheur (`stale_after`) apparaissent en v0.2.
  - Sources ouvertes par Q13 (2026-12-21, pages lues, relues en revue) : [Open Knowledge Format](https://github.com/open-knowledge-format/open-knowledge-format), un dossier de Markdown avec en-tête YAML, spécification v0.3, qui rend la provenance et la fraîcheur explicites, sans notion d'audience ni de profil ; [AGENTS.md](https://agents.md/), un fichier de consignes de travail pour les agents de code (« un README pour les agents »). Ce sont les sources de la fiche de l'export du LLM Wiki.
  - Non vérifié : la date de publication de la v0.3, l'existence d'un validateur officiel utilisable en test, et la stabilité de la spec (des changements incompatibles restent permis avant la 1.0). Q13 relit le dépôt canonique au début de la story et s'aligne sur sa version du jour.
- Classifieurs d'injection (Q5), mesurés depuis S15 (`rapport-banc-garde-fou-injection.md`) : en français, le modèle par défaut trouve 31 injections sur 40, Prompt Guard 2 en trouve 2 sur 40. Le texte de Q5 reprend ces chiffres et dit qu'un document sans signalement n'est pas garanti sûr.
- `deferred-work.md` : N6 et N7 ferment trois entrées ouvertes (SmolLM3 servi, dimensions d'un modèle servi dans l'Atelier LLM, ligne `probe.incompatible` en français). L'entrée « la RSS de llama-server croît avec les requêtes » est remesurée dans N0.

## Revue

### Q0, passe 1 (2026-12-20, SHA revu d1e6717f, CI absente : branche non poussée, tests ciblés locaux)

- Important, high, second avis : `report` plantait sur toute ligne d'erreur (index, lecteurs) ; l'index de l'atelier importait fastembed absent du projet. Corrigé : rendu tolérant (`_cell`), `--with fastembed==0.9.1`, test des lignes d'erreur.
- Important, high, second avis : `licences_commerciales_ok` jamais écrit, voie toujours « à mesurer ». Corrigé : identifiants de licence lus dans `models.json`, décision d'Anaël par `licences --decision ok|ko`.
- Important, medium, second avis : aucune commande pour le miroir hors ligne. Corrigé : `mirror` (modèles servis sur 127.0.0.1 sous leurs noms de release, DOCLING_RS_MODELS_URL, sha256 comparés), vérifié ici de bout en bout avec 31 petits fichiers factices. Reste hors de la voie (les replis de la story ne le citent pas), comme avant.
- Important, medium, second avis : `readers` ne lisait pas les modèles de `--models-dir`. Corrigé : DOCLING_RS_CACHE_DIR et DOCLING_RS_PDF_THREADS=1 passés aux enfants docling-rs ; `models` sans les modèles CodeFormula (~740 Mo inutiles).
- Important, medium, second avis : OCRia sans `models.pull` dans un dossier jetable. Corrigé : `child-ocria-pull` sous LITEPARSE_MODEL_DIR temporaire, supprimé en fin de passe.
- Important, medium, second avis : un `--only` partiel écrasait les lignes précédentes ; sauvegarde en fin de boucle seulement. Corrigé : lignes fusionnées et écrites une à une.
- Important, medium, second avis : version, sha256 et licence de l'ONNX Runtime de LiteParse annoncées sans être lues. Corrigé : fichiers et sha256 du dossier de LiteParse, textes de licence, onnxruntime du projet avant et après.
- Important, medium, second avis : cas hostiles lus par le seul lecteur naïf du banc. Corrigé : PDF vide, PDF de 500 pages lus par pypdf, pypdfium2 et docling-rs (texte seul), DOCX trop gros aussi par docling-rs ; texte du rapport reformulé.
- Important, medium, second avis : contrôle du LoadRegistry absent. Corrigé : `registry_check` avec le vrai `LoadRegistry` (modèle `[models] starter` accordé, enfant de lecture contrôlé comme composant), critère `registre_ocr` dans la voie complète, commande `registry --starter-gguf` si le GGUF n'est pas trouvé.
- Important, medium, revue : dossier de relevé daté du jour, les étapes jouées sur deux jours se seraient séparées. Corrigé : `tools/bench/results/v2q0/`.
- Nit, low, second avis : « essayée ici : docling-rs » (seule la roue était installée). Corrigé.
- Nit, low, second avis : chiffres pypdf et pypdfium2 sans relevé enregistré. Corrigé : relevé rejoué et gardé sous `tools/bench/results/2026-12-20-v2q0-poste-dev/`.
- Nit, low, second avis : délai de 7200 s non rattrapé. Corrigé (`TimeoutExpired` devient une ligne d'erreur).
- Nit, low, second avis : `install_sans_admin` sans vérification du compte. Corrigé : `install_as_admin` relevé, un passage en administrateur ne prouve rien (critère « à mesurer »).
- Rejeté, second avis : le fragment `changes/Q0.md` (banc, sans changement visible).
- Reporté (Anaël, PC cible) : tous les passages docling-rs, LiteParse et OCRia-nano, l'indexation réelle, le miroir avec les vrais modèles ; non vérifiés ici : `text_layer_only` sans modèles et le rendu de page `doc.pages[1].image`, dont un échec devient une ligne d'erreur du rapport.
- Complexité : 0 constat.

### Passe 2 (2026-12-20, SHA revu 77eb19cb, CI non relue : passe ciblée)

- Important, high, revue : la commande `registry --starter-gguf` annoncée par le rapport était absente du parseur (« invalid choice ») ; ajoutée, avec test. Corrigé.
- Reste du commit de correctifs relu : rapport tolérant aux lignes d'erreur, fastembed par `--with`, dossier de relevé stable, `licences`, `DOCLING_RS_CACHE_DIR`, `mirror`, OCRia jetable, cas hostiles, `registre_ocr`, fusion des relevés : sans défaut. Les 8 étapes du rapport sont des lignes `uv run python ...` exécutables sous PowerShell.
- Reporté (poste réel) : `child_mirror` lit `docling_rs.models._RECORDS/_REQUIRED/_OPTIONAL` (privés) et suppose que `download_models` rend un dossier dont les chemins relatifs égalent ceux de `--models-dir` ; à vérifier au premier `mirror`.

### N6, passe 1 (2026-12-21, SHA revu 61da4bc8, CI absente : branche non poussée, tests ciblés locaux)

- Important, medium, second avis : les tests de bascule (`test_model_switch.py`, E5 de `test_scenarios.py`) étaient passés au gabarit Qwen3.5 (`<function=`) et ne couvraient plus Qwen3 hermes ; aucun test pour arch `qwen3` + gabarit sans aller-retour. Corrigé : `QWEN3_TEMPLATE` (fake_engine) dans les deux tests, test paramétré arch `qwen3` + SmolLM3 ou ChatML nu, famille `qwen3` et aucun lecteur.
- Important, medium, second avis : fixture Qwen3 réduite, sans provenance. Corrigé : gabarit officiel de Qwen3 (révision `reasoning_content`, `last_query_index`), réécrit de mémoire faute de copie dans le dépôt, provenance en commentaire ; passe la sonde avec arch absente, `qwen3` et `qwen3moe`.
- Nit, low, second avis : échec de rendu de la sonde sans trace. Corrigé : `logger.debug` avec la pile.
- Nit, low, second avis : test SmolLM3 sur le seul parseur. Corrigé avec le test arch `qwen3` (famille et parseur).
- Nit, low, revue : le critère 2 attend « hermes et qwen3_coder » pour Qwen3.5 et LFM3 ; les deux ont `<function=` et restaient déjà `qwen3_coder`. Le code garde le comportement d'avant (intention de la story) ; formulation du critère à corriger, sans effet.
- Pre-existing, low, second avis : `app_session.py:9971`, `assert self._caps.tool_call_parser is not None` hors verrou. Noté, non corrigé.
- Reporté (poste réel) : charger un vrai GGUF Qwen3 (fichier et servi) et vérifier `tool_call_parser == "hermes"` ; la fixture est réécrite de mémoire, pas copiée du GGUF.
- Complexité : 0 constat (sonde en cache par gabarit).

### N7, passe 1 (2026-12-21, SHA revu 0ead7639, CI absente : branche non poussée, tests ciblés locaux)

- Important, medium, second avis : `str(dims["source_text"])` rendait en français le `Message` des adaptateurs, puis le suffixe en/de s'y ajoutait (phrase mixte). Corrigé : `Message` gardé, rendu dans la langue de la séance avant le suffixe ; test en et de.
- Important, medium, second avis (en partie) : l'architecture était bien lue pour un modèle servi (`read_architecture(file)` ne dépend pas des dimensions), mais les tests ne l'établissaient qu'avec un moteur qui rend `{}`, forme absente en production. Corrigé : tests avec la forme réelle (`Message` d'Ollama) et avec le vrai `LlamaServerEngine` derrière `SizedServer` dont `/props` donne un GGUF lisible (critère 1). La branche de lecture des dimensions par l'en-tête reste pour un moteur sans dimensions.
- Important, medium, second avis : `local_path` rendait tel quel un chemin absolu venu de `/props` (UNC, périphérique, FIFO). Corrigé dans `local_path` (profite à tous ses appelants, défaut en partie antérieur) : `\\…` et `//…` refusés sans accès au disque, chemin absolu gardé seulement s'il est un fichier ordinaire ; tests ; `test_model_catalog.py` réaligné (fichier absent : `None`).
- Nit, low, second avis : suffixe « le serveur ne donne pas de fichier lisible » ajouté aussi quand le fichier est lu sans architecture. Corrigé : suffixe seulement sans fichier lisible ; test.
- Nit, low, second avis : six captures `tools/e2e/screenshots/*.jpg` modifiées sans lien. Corrigé : reprises de origin/main (toutes y existent).
- Rejeté, low, second avis : en-tête relu à chaque appel. En production les adaptateurs rendent leurs dimensions, `_lab_dimensions` ne relit donc pas l'en-tête ; l'architecture passe par `read_architecture`, en cache par date de modification. La lecture des dimensions par `_header_dimensions` à chaque tokenisation est antérieure (Pre-existing).
- Pre-existing, low, second avis : chemin relatif résolu sous `models_dir` (fichier homonyme). Règle de `local_path` antérieure à la story, choisie (lot de la découverte) ; noté.
- Pre-existing, low, revue : `discovery` garde `model.model_path` brut quand `local_path` le refuse (`gguf_path`) ; ses lecteurs passent par `local_path`, sauf l'affichage. Noté.

### Q7, passe 1 (2026-12-21, SHA revu e24d7f5a, CI absente : branche non poussée, tests ciblés locaux)

Branche rebasée sur `origin/main` (77db09f5) sans conflit, un seul commit, rien de perdu.

- Important, medium, second avis : Comparer, ligne « Réponse », prenait la première génération (la réponse rejetée par le contrôle). Corrigé : `roleOf` lit la réponse finale du contrôle qui a régénéré (`self_rag.final_answer`), sinon la génération.
- Important, medium, second avis : test des préréglages rendu tautologique (`check_pipeline(...) is None == available`, qui est calculé par `check_pipeline`) et Corrective RAG sorti de l'assertion de disponibilité avec un commentaire faux (il est disponible). Corrigé : tous les préréglages de Recherche sauf Self-RAG sont disponibles et sans refus ; Self-RAG est refusé à l'étape du routeur, raison nommant `[rag_lab.decision.classifier]`.
- Écart à la spec, medium, second avis : « Q7 réutilise la grammaire du juge » (dépendance G5). La grammaire de G5 (`session/llm_structured.py`, `GRAMMAR = grammar_for(SCHEMA)`) est celle de l'objet de démonstration `name/age/color` ; `grammar_for` ne sait écrire que des champs chaîne ou entier, sans liste fermée de valeurs : elle ne peut pas contraindre « search / no_search » ni « appuyé ou non » sans modifier G5. La grammaire du juge d'Évaluer (`rag/evaluation.py`, `GRAMMAR`) rend `yes/partly/no`, pas les étiquettes du routeur. Décision de l'orchestrateur appliquée : le juge actuel de System One est gardé (texte libre lu par son premier mot, `judge_word` / `judge_label`, cascade éteinte par défaut). À corriger dans la spec par Anaël : soit « Q7 réutilise le juge de System One », soit une story qui ajoute à `grammar_for` un type « liste fermée ».
- Rejeté, medium, second avis : « Second generation » et « Second grounding check » en anglais dans `rag_lab.yaml` fr et de. Les noms des lignes de la séquence sont des noms techniques identiques dans les trois langues (convention écrite en tête de `steps:`, comme « Grounding check » ou « Graph building ») ; action et explication sont traduites.
- Nit, low, second avis : second contrôle impossible, seconde réponse gardée sans le dire hors de l'avertissement. Corrigé : phrase de l'étape et fait « Réponse finale : la seconde réponse, non vérifiée », message `self_rag.unchecked` en fr, en, de ; test ajouté.
- Nit, low, second avis : docstring de `_router_gate` citant `GATE_HYPOTHESES`. Corrigé (`GATE_LABELS`).
- Nit, low, second avis : route « ne pas chercher » sans contrôle d'ancrage, non dite. Corrigé : phrase ajoutée au `when_text` de la fiche Self-RAG (fr, en, de).
- Nit, low, second avis : « l atelier » dans `litterature.md`. Corrigé. Source arXiv 2310.11511 : citée telle que l'implémenteur l'a relue (résumé, 2026-12-21) ; non rouverte ici (pas d'appel réseau en revue).
- Nit, low, second avis : aucun test du coût de la régénération. Corrigé : coût « query » de la seconde génération et du second contrôle, compté une fois dans le total de la requête.
- Nit, low, revue : l'E2E `rag_lab_self_rag` joue la branche « indisponible » (pas de classifieur local dans l'environnement E2E) ; la comparaison Self-RAG / Corrective RAG (critère 3) n'y est donc pas rejouée, seulement par la lecture du code. Reporté : à rejouer par Anaël avec le classifieur installé (`uv run --with playwright==1.56.0 python tools/e2e/run_e2e.py --channel msedge --only rag rag_rerank rag_lab_self_rag`).
- Nit, low, revue : appliquer un autre préréglage après Self-RAG garde le contrôle d'ancrage (sans `regenerate_once`) ; c'est le comportement des étapes fixes ajoutées à la main. Non corrigé.
- Pre-existing : E2E `rag_rerank` (StopIteration, scénario annexe cherché dans les modules du programme) et `rag_lab_raptor_crag` (abstention de Corrective RAG) échouent aussi sur `origin/main` 77db09f5, rejoués à l'identique.
- Complexité : 0 constat.

### Q13, passe 1 (2026-12-21, SHA revu 8bfc43d7, CI absente : branche non poussée, tests ciblés locaux)

- Important, medium, second avis : `generated.by` et le journal disaient `harness-lab/2.0.0` (`__version__` figé, pyproject en 2.7.0) ; la version OTel aussi. Corrigé : `__version__` lu dans les métadonnées du paquet (`importlib.metadata.version("harness-lab")`, repli `0+unknown` hors installation) ; seuls autres usages : `trace_otel` (`service.version`), corrigé du même coup.
- Important, medium, second avis : test de version tautologique (comparait à `__version__`). Corrigé : version lue dans `pyproject.toml` par `tomllib`, et test `__version__ == pyproject`.
- Important, medium, second avis : profils inversés à l'œil (`hr` exportait tout, `all` retirait les pages RH ; le bouton exportait les pages RH). La spec OKF v0.3 ne connaît ni profil ni audience (relue en revue). Choix à confirmer par Anaël : `no_hr` (défaut, celui du bouton « Exporter au format OKF, sans les pages RH ») omet les pages d'audience RH ; `all` exporte tout, par l'API seulement (`?profile=all`). Un lien vers une page omise devient son simple nom, sans lien : chaque lien restant se résout dans le paquet (critère 1 tenu sur Exemplia, 54 fichiers en français, aucun lien cassé ; « tous » : 68). Corrigé, avec tests de route sur les deux profils.
- Important, low, second avis : un wiki dont toutes les pages sont RH refusait l'export par « le corpus n'a pas de document ». Corrigé : message `session.rag_lab.okf_only_hr` (fr, en, de), et le bouton est grisé avec cette raison.
- Nit, low, second avis : slugs réservés par Windows (`con`, `nul`, `com1`…). Corrigé : suffixe `-page`, testé.
- Rejeté, low, second avis : verrou ou refus hors `idle` pour l'export. L'export ne fait que lire, comme la carte Wiki ; une reconstruction remplace son fichier d'un bloc (`_replace`), l'export voit l'ancien ou le nouveau ; refuser hors `idle` bloquerait l'export pendant un tour sans rien protéger. Écrit dans la docstring.
- Important, low, second avis : `generated.by` d'un wiki modèle valait le libellé d'affichage (`Qwen3_4B`), qui n'est pas un acteur OKF (§ 7). Corrigé en partie : un nom `<fournisseur>/<modèle>` (catalogue cloud) est gardé ; tout autre (libellé local, `mistral-small-latest`, plusieurs modèles) devient l'acteur opaque `model:<nom>`, forme non humaine que la spec accepte. Reporté : le vrai `<fournisseur>/<modèle>` d'un modèle local ou d'un id cloud sans fournisseur demande que la reconstruction l'écrive dans `rag_wiki.yaml` (`WikiFile`, `rag/wiki.py`, lecture seule pour Q13) ; à reprendre avec Q12.
- Nit, low, second avis : assertion vacueuse (`len(all) <= len(hr)`) sur la route. Corrigé : un document passé en RH, la route par défaut l'omet, `profile=all` le garde, `profile=hr` (ancien nom) rend 422.
- Nit, low, second avis : apostrophes perdues dans `changes/Q13.md`. Corrigé.
- Nit, low, second avis : sources OKF ajoutées à `litterature.md` du lot v1-2, qu'aucun test de `test_rag_sheets` n'exige. Corrigé : rangées dans les notes OKF de ce SPEC (« Sources ouvertes par Q13 »), le test de la fiche lit ce fichier. Les deux pages ont été relues en revue (spec OKF v0.3 ; agents.md, « un README pour les agents ») : aucune supprimée.
- Complexité : 0 constat (chemins par ensemble, une passe par page et par lien).

### Q14, passe 1 (2026-12-21, SHA revu ed2ffce2, CI absente : branche non poussée, tests ciblés locaux)

- Important, medium, second avis : `summary` livré en compteurs nommés, SPEC annonçait `read: [{kind, ref, tokens}]`. Aucun autre lecteur prévu ne dépend de `read[]` (Q15 ne lit pas `summary`) : forme du code gardée, amendement réel d'AD-2 écrit plus haut (Recherche agentique).
- Important, medium, second avis : l'E2E attendait « Lu : rien » au premier tour ; joué après `s_rag` (ordre de la CI), la brique RAG lit 3 extraits et le contrôle échouait. Corrigé : « 3 extraits » attendus quand l'index existe, « rien » sinon ; RAG et Mémoire courte éteintes avant le second tour, comme la consigne.
- Important, medium, revue : la consigne du scénario faisait « Vider la conversation » puis « Rouvrez Comparer deux tours » : le vidage retire le premier tour du sélecteur, la comparaison promise était impossible. Corrigé (fr, en, de) : Mémoire courte éteinte à la place du vidage.
- Important, medium, second avis : critère 2 non couvert (assertion vide sur le coût cloud). Corrigé : deux tours Gemini comparés, dollars écrits en dur (0,000102 $ / 0,0000125 $, puis 0,000192 $ / 0,0000325 $), tour sans prix sans dollars. Critère 3 : la validation d'un ancien `turn_ended` est testée ; l'affichage « non mesuré » ne l'est que par lecture du code (module JS non joignable par l'E2E) : à vérifier à la main sur un journal d'avant Q14.
- Important, medium, second avis : appel d'outil bloqué par un hook (ou refusé par le formateur) ni compté ni dit. Corrigé : `tool_blocked`, « Appels d'outils : 0, 1 refusé » ; test avec H1.
- Important, medium, revue : le faux modèle de l'E2E est une entrée cloud sans prix ; la rangée disait « — » comme pour un local. Corrigé : « 0 $, offre gratuite » ou « non compté, prix inconnu » d'après `unpriced` / `price_unknown` des appels ; E2E réaligné.
- Nit, low, second avis : `ProviderError` facturé non compté dans `model_calls`. Corrigé, test.
- Nit, low, second avis : `rag_tokens` inclut l'introduction du bloc RAG. Docstring alignée (c'est ce que le contexte reçoit).
- Nit, low, second avis : tour en cours affiché « non mesuré ». Corrigé : « en cours ».
- Nit, low, second avis : la compaction compte son appel de résumé (`model_calls: 1`), la spec disait « summary vide ». Comptage gardé, écart écrit dans l'amendement.
- Pre-existing, low, second avis : `s_rag_agentic` échoue sur « module RAG : 60 min » (scenarios.yaml : 45 min, `rag_rerank` hors programme). Correctif à part.
- Complexité : 0 constat (compteurs O(1) par événement ; la rangée coût parcourt les appels du tour à chaque rendu de la comparaison).
