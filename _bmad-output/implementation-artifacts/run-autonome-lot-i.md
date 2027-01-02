# Run autonome du lot I : HarnessLab sur un serveur, pour plusieurs apprenants

Spec : `_bmad-output/specs/spec-harness-lab-deploiement-cloud/` (`SPEC.md`, `stories.yaml` : 17 stories, I0 à I16).
Architecture : `ARCHITECTURE-SPINE.md`, AD-29 à AD-39 et paragraphes « Mode serveur (lot I) » d'AD-3, AD-8, AD-15,
AD-18 et AD-20 (amendement fusionné le 2026-12-20). Décisions d'Anaël : `research/deploiement-cloud-2026-12/decisions-a-trancher.md`
(1 à 13, toutes retenues). Enchaînement par story : dev-story → second-avis → reviewer → PR → CI verte → fusion, avec
le modèle conseillé dans `stories.yaml` (Opus pour I1, I2, I3, I5, I6, I7, I11, I14).

**Nom du fichier.** Le run des lots A à H tient encore `run-autonome.md` (branche `chore/etat-run-2026-12-19`). Ce
fichier-ci prendra ce nom quand le run A à H sera archivé (`run-autonome-audit-externe-2026-12-19.md`), pour que
`/agent-cost-kit:avancement-run` le lise. D'ici là, la V0 se suit ici seulement : la branche d'état du run A à H appartient à son orchestrateur, et les lignes `sprint-status.yaml` du lot I (I0 à I16)
s'ajoutent au renommage.

**État : V0 fusionnée le 2026-12-20 (I0, I15) ; attend les mesures et l’essai d’Anaël, puis la fin des lots A à H et J à Q pour V1.** Base : `main` 6b9aa9b8 (G8 fusionnée ; C3, F5, F6 et
les lots E, H encore en cours).

## Périmètre

| Périmètre | Epics | Note |
|-----------|-------|------|
| Dans le run | Stories I0 à I16 | Lot I, 17 stories ; V0 dès maintenant, V1 à V4 après les lots A à H et J à Q |
| Hors run | Plusieurs instances, modèle local partagé, calcul dans le navigateur, SAML | Non-objectifs du SPEC ; Deferred de la spine |

Au plus 5 stories en développement à la fois sur le PC, en comptant celles du run A à H tant qu'il tourne (un seul E2E à la fois)

## Ordre et attentes

- **V0 tout de suite (I0, I15).** Aucune des deux ne dépend d'une autre story, et leurs fichiers ne recoupent pas ceux
  du run A à H (C1 et G3, qui touchaient fournisseurs et prix, sont fusionnées). Elles prennent les places libres du
  plafond commun de 5.
- **V1 à V4 attendent la fin des lots A à H et J à Q.** I1, I2 et I5 réécrivent `session/app_session.py`,
  `web/app.py` et `trace/journal.py`, que presque toutes les stories de ces lots touchent. I6 attend aussi
  `rag/user_docs.py` (lot Q), absent de `main` le 2026-12-20. I13 attend la progression H2 et le mode formateur H4.
- **Banc local I0 (a) après la fusion des lots J à Q, avant V1.** Sur le PC calme, sans suite de tests ni E2E en cours :
  les mesures de 10 à 150 séances fixent les seuils dont V1 a besoin.
- **Points de contrôle d'Anaël.** Les stories marquées ★ (`spec_checkpoint: true`) font relire leur spec avant le
  code. Les stories `done_checkpoint: true` (I0, I9, I12, I16) s'arrêtent sur une recette d'Anaël.

## Sprint 0 — Essais et fournisseur souverain (V0)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V0 | I0 (mixte) · I15 (mixte) | — |

- I0 : Essai : charge d'une instance et base serverless chez Scaleway
- I15 : Fournisseur Scaleway Generative APIs au catalogue cloud (décision 13)

| Story | Fichiers principaux | Note |
|-------|---------------------|------|
| I0 | `tools/bench_server/` (nouveau), `rapport-essai-i0.md` | Rien dans `src/`. Partie (a), banc local : sur un PC calme, jamais avec une suite de tests ni un E2E (vérifier la RAM libre ; 7,2 Go libres le 2026-12-20 à 09:54, run A à H en cours). Parties (b) et (c), Scaleway : commandes préparées par l'agent, exécutées par Anaël avec son compte ; aucune ressource payante sans son accord, budget < 2 €. psycopg 3 épinglé dans le banc seulement, pas dans `pyproject.toml` (c'est I6). |
| I15 | `harness-lab.toml` (`[net] allowed_hosts` :7-9, `[[cloud.providers]]` :449-560, `[[cloud.models]]` dès :561), `tests/test_cloud_catalog.py`, textes du fournisseur (fr, en, de) | Modèle à suivre : préréglage `mistral` (:463, :585). Prix de `research.md` § 7, relevés le 2026-12-20, en euros : `pricing` est en USD, convertir au taux `[finops] eur_per_usd` (0,86) et le dire en commentaire, sans nouveau champ. Essai modèle par modèle (outils, raisonnement, `usage` en flux, 429) avec `SCW_SECRET_KEY` d'Anaël : sans clé, le test « cloud » est sauté et le préréglage reste limité aux modèles non vérifiés marqués comme tels, à trancher avec Anaël. Embeddings : notés pour plus tard (la spec « autres modèles » n'est pas encore sur `main`). |

## Sprint 1 — Fondations, mode local inchangé (V1)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V1a | I1 ★ · I2 ★ | — |
| V1b | I3 ★ · I4 ★ | I3 ← I2 ; I4 ← I1 |

- I1 : Mode d'exécution et ServerPolicy
- I2 : Périmètre courant et journal par séance
- I3 : Registre de dépense par apprenant et quatre plafonds
- I4 : Clés : une seule voie, fournisseurs selon l'audience

| Story | Fichiers principaux (partagés en gras) | Note |
|-------|----------------------------------------|------|
| I1 | `server_policy.py` (nouveau), **app_session.py** (classes d'intentions), **web/app.py** (:527, refus), `reasons.js`, `mcp/local_server.py`, `mcp/sandbox.py`, `mcp/github_auth.py`, **config.py** (`run_mode`) | Zones disjointes de celles d'I2 dans les fichiers partagés ; sinon passer I2 après. |
| I2 | `trace/scope.py` (nouveau), `trace/journal.py`, **app_session.py** (:919, thread de travail), **web/app.py** (:1918-1926, flux), `net/factory.py`, `tools/executor.py` | Opus effort high. 15 fichiers appellent `get_journal()` sur `main` 6b9aa9b8. |
| I3 | `models/spend.py` (nouveau), `models/cloud_base.py` (:513-776, :1222), **app_session.py** (:11965-11976), `rag/decision.py` (`CappedApi` :542), **config.py** (:245) | Lit `current_scope` d'I2. |
| I4 | `rag/decision.py` (`read_key` :360), **app_session.py** (:1024), **config.py** (:2179, :2090, :2297-2306), `mcp/github_auth.py`, `harness-lab.toml` (`[server]`) | `rag/decision.py` partagé avec I3 : fonctions distinctes. |

## Sprint 2 — Séances, stockage, identité (V2)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V2a | I5 ★ | I5 ← I0, I1, I2 |
| V2b | I6 ★ | I6 ← I3, I5 (et lot Q) |
| V2c | I7 ★ | I7 ← I5, I6 |

- I5 : Registre de séances, langue par séance, limites et santé
- I6 : Stockage derrière des ports : PostgreSQL, purge et effacement
- I7 : Identité par jetons, connexion et rôles (`/security-review` avant la fusion)

## Sprint 3 — Exploitation, interface, déploiement (V3)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V3a | I8 · I10 | I8 ← I7 ; I10 ← I3, I7 |
| V3b | I9 (mixte) | I9 ← I0, I7, I8 |
| V3c | I16 (humaine) | I16 ← I9, I10 |

- I8 : Journaux d'exploitation sans contenu, registre RGPD et mention d'information
- I10 : Interface du mode serveur : connexion, dépense, effacement, capacités fermées
- I9 : Image, module OpenTofu Scaleway et runbook
- I16 : Recette multi-apprenants sur l'instance Scaleway

## Sprint 4 — Seconde vague (V4)

| Vague | Stories en parallèle | Après |
|-------|----------------------|-------|
| V4a | I11 ★ (mixte) · I13 · I14 ★ | I11 ← I7 ; I13 ← I7, I10 (et H2, H4) ; I14 ← I7, I3 |
| V4b | I12 (mixte) | I12 ← I9, I11 |

- I11 : Connexion d'entreprise OIDC : Entra ID et Google Workspace
- I13 : Salle : vue formateur de la progression et de la dépense
- I14 : BYOK public : connexion OpenRouter par OAuth PKCE
- I12 : Cible Azure Container Apps et procédure « moins d'une heure »

## Règles du run

- **Points de départ.** Ceux de `stories.yaml` ont été revérifiés sur `main` 6b9aa9b8 le 2026-12-20 ; les relire
  au lancement de chaque story et donner à dev-story les lignes du jour.
- **Mode local intact (CAP-8).** Aucune attente de test existante ne change ; une story qui doit en changer une
  s'arrête et demande à Anaël.
- **Dépendances nouvelles.** Seulement celles de la spine (psycopg 3, limits, Authlib, OpenTofu), dans l'extra
  `server`, épinglées à la story, licence vérifiée ; toute autre sur accord d'Anaël.
- **Secrets.** Aucun secret dans le dépôt, les journaux ni les PR. Les clés et comptes Scaleway, Azure, Entra
  restent à Anaël : l'agent prépare les commandes, Anaël les exécute.
- **CI et E2E.** CI de branche = suite complète. E2E en local par tranches de 4 à 6 scénarios après la CI verte, un
  seul à la fois sur le PC (run A à H compris). Pas de suite complète en local pendant le run.
- **Fichier d'état.** Ce fichier et `sprint-status.yaml` sur une branche `chore/etat-run-…` à part, jamais dans les
  PR de story. Heure du journal prise par `date`.
- **Versions.** À la fusion de la dernière story d'un sprint qui change l'application (I15, V1, V2, V3, V4) :
  version mineure suivante, tag annoté et release GitHub, par une PR `chore/version-…` à part.

## Attentes d'Anaël

- **I0** : compte Scaleway (projet, clé d'API), accord sur les ressources de l'essai (< 2 €), lecture du rapport.
- **I15** : `SCW_SECRET_KEY` dans l'environnement pour l'essai des quatre modèles.
- **Relectures de spec** : I1, I2, I3, I4, I5, I6, I7, I11, I14.
- **Recettes** : I9 (appliquer le module), I12 (chronomètre), I16 (campagne).

## Journal

- 2026-12-20 09:54 · run · décision · plan préparé : 17 stories, V0 (I0 · I15) lançable pendant le run A à H, V1 à V4 après les lots A à H et J à Q ; spine fusionnée (AD-29 à AD-39) ; points de départ revérifiés sur main 6b9aa9b8 · 6b9aa9b8
- 2026-12-20 10:01 · run · décision · Anaël : PR #240 et lancement de la V0 ; SCW_SECRET_KEY absente du poste, essai I15 sauté sans clé · 6b9aa9b8
- 2026-12-20 10:01 · I15 · dev · lancé (Sonnet ; run A à H : C3, F5, F6 en cours ; 7,7 Go libres) · 6b9aa9b8
- 2026-12-20 10:01 · I0 · dev · lancé (Sonnet ; banc --quick seulement, PC partagé) · 6b9aa9b8
- 2026-12-20 10:07 · I0 · dev · fini (banc, stub SSE, sonde PostgreSQL, rapport gabarit ; --quick N=2 : 8,9 Mo/séance, p95 2,07 s ; 6 tests en 9 s) · 48ee8a9a
- 2026-12-20 10:07 · I0 · second-avis · lancé (Haiku) · 48ee8a9a
- 2026-12-20 10:10 · I15 · dev · fini (préréglage scaleway, 4 modèles, outils seulement mistral-small et gpt-oss ; essai -m cloud sauté sans clé ; 444 tests ciblés verts) · a07c0823
- 2026-12-20 10:10 · I15 · second-avis · lancé (Haiku) · a07c0823
- 2026-12-20 10:10 · I0 · second-avis · 1 high (battement SSE masque la coupure d'inactivité), 4 medium (timeout de lecture, redémarrage, taille d'instance de l'essai, niveaux dans un seul processus), 6 low · 48ee8a9a
- 2026-12-20 10:10 · I0 · review · lancé (Opus) · 48ee8a9a
- 2026-12-20 10:12 · I15 · second-avis · 2 medium (fixture sans les key_env des fournisseurs ; commentaire tools trop affirmatif), 4 low · a07c0823
- 2026-12-20 10:12 · I15 · décision · orchestrateur : tools=true gardé pour mistral-small-3.2 et gpt-oss en attendant l'essai ; raison sans clé = gabarit commun (D1) ; fixture v2.2.0 sans Scaleway acceptée · a07c0823
- 2026-12-20 10:12 · I15 · review · lancé (Opus) · a07c0823
- 2026-12-20 10:17 · I0 · review · passe 1 : 6 medium corrigés (mode silencieux, lecture muette, identifiant d'instance, taille cible 4 Go / 2,24 vCPU, un processus par niveau, environnement rendu), nits corrigés ; rebasée sur d97d6341 ; PR #243 ouverte · 22d5b759
- 2026-12-20 10:17 · I15 · review · passe 1 : 2 medium corrigés (fixture des clés de fournisseur, commentaire tools) ; commentaire réécrit par l'orchestrateur sans source supposée ; rebasée sur d97d6341 ; PR #242 ouverte · 1e4eb07d
- 2026-12-20 10:17 · I0 · review · passe 2 lancée (Opus) · 22d5b759
- 2026-12-20 10:17 · I15 · review · passe 2 lancée (Opus) · 1e4eb07d
- 2026-12-20 10:37 · I0 · review · passe 2 : 1 medium corrigé (décodage UTF-8 de la sortie des sous-processus sous Windows), 1 low écarté ; correctif de 2 lignes relu par l'orchestrateur, pas de passe 3 · 387f76c4
- 2026-12-20 10:55 · I15 · review · passe 2 : 1 medium corrigé (test_security_page comptait 6 fournisseurs), mécanique, pas de passe 3 · 2f58944e
- 2026-12-20 10:55 · I15 · CI · verte 8/8 · 2f58944e
- 2026-12-20 10:55 · I15 · fusion · PR #242 MERGED · 9cf6c30a
- 2026-12-20 10:55 · I15 · attente humaine · essai -m cloud avec SCW_SECRET_KEY (essai-i15-scaleway.md) · 9cf6c30a
- 2026-12-20 11:00 · I0 · CI · verte 8/8 · 387f76c4
- 2026-12-20 11:00 · I0 · fusion · PR #243 MERGED · e74951d5
- 2026-12-20 11:00 · I0 · attente humaine · banc 10 à 150 séances PC calme, essai Scaleway (b), sonde PostgreSQL (c) : rapport-essai-i0.md « Pour Anaël » · e74951d5
- 2026-12-21 08:43 · I0 · décision · banc local I0 (a) après la fusion des lots J à Q, avant V1 (demande d'Anaël) · —
