---
story: I0
title: Rapport de l'essai de charge (instance et base serverless Scaleway)
status: review
---

# Rapport de l'essai I0

Gabarit rempli à moitié : l'outillage est prêt (`tools/bench_server/`), seul `--quick` a tourné
(PC occupé par le run des lots A à H). Les mesures complètes restent **à mesurer**.

## (a) Banc local de séances

Commande : `uv run python tools/bench_server/bench_sessions.py --sessions 10 50 100 150 --out bench.json`
(PC calme, 10 min par niveau, un tour toutes les 30 s par séance, faux moteur à 2 s).

Résultat du seul `--quick` (N = 2, 20 s, un tour toutes les 8 s ; Windows, Python 3.13, 12 CPU) :
RSS de base 99,3 Mo, RSS pic 117,1 Mo, soit 8,9 Mo par séance ; 4 threads (1,5 par séance) ;
4 tours, p95 d'un tour 2,07 s (faux moteur à 2,0 s) ; 0 erreur. À N = 2 le chiffre par séance
n'est pas extrapolable (imports et caches communs comptés dans le pic).

| N | RSS pic (Mo) | Mo / séance | Threads | p95 tour (s) | Erreurs |
|---|---|---|---|---|---|
| 10 | à mesurer | | | | |
| 50 | à mesurer | | | | |
| 100 | à mesurer | | | | |
| 150 | à mesurer | | | | |

Limite connue : le banc mesure l'Python et les threads d'une séance sans navigateur ni flux
SSE réel ; la RSS d'une séance qui a aussi un RAG ou un modèle local chargé sera plus haute (le
mode serveur n'a que des modèles cloud, AD-31).

### Règle de calcul de `max_sessions` (2 vCPU / 4 Go)

1. Mémoire : `max_sessions_mem = floor((4096 Mo × 0,75 − RSS_base) / RSS_par_séance_N100)`.
   La marge de 25 % couvre le système, les pics et les flux SSE ; RSS_par_séance se lit au niveau
   N = 100 (pente entre N = 50 et N = 150 si elle diffère de plus de 20 %).
2. Latence : on retient le plus grand niveau mesuré dont le p95 d'un tour reste sous
   `2 s + 1 s` (faux moteur + 1 s de coût du serveur) ; au-dessus, le CPU est saturé.
3. `max_sessions = min(max_sessions_mem, niveau retenu par la latence, connexions SSE tenues
   sans refus en (b))`, arrondi à la dizaine inférieure. Cible de concurrence de l'amendement : 80.
4. `session_idle_min` : la séance libère `RSS_par_séance` ; on le choisit pour que, au rythme
   d'arrivée prévu, les places libérées reviennent avant la saturation (départ : 15 min, aligné
   sur la coupure d'inactivité de Scaleway, à confirmer en (b)).

Valeurs retenues : `max_sessions = ` à mesurer ; `session_idle_min = ` à mesurer ; taille
d'instance = à mesurer (2 vCPU / 4 Go si la règle donne au moins 80, sinon passer à la taille
supérieure ou réduire la cible).

## (b) Serveur SSE sur Scaleway Serverless Containers (`max_scale = 1`)

Outillage : `sse_stub/` (image linux/amd64) et `sse_load.py`. À remplir après l'essai :

| Question | Réponse |
|---|---|
| 100 connexions tenues 10 min : coupures, refus ? | à mesurer |
| 150 connexions tenues 10 min : coupures, refus ? | à mesurer |
| Une deuxième instance créée malgré `max_scale = 1` ? | à mesurer |
| Concurrence maximale par instance observée (valeur par défaut de Scaleway) | à mesurer |
| Démarrage à froid (première requête après `min_scale = 0`) | à mesurer |
| Coupure d'une connexion inactive (15 min ?) | à mesurer |
| Délai de reprise par `Last-Event-ID` (moyen, max), trous de numéros | à mesurer |

## (c) Serverless SQL Database et psycopg 3 (3.3.10)

Sonde : `pg_probe.py`. Testée ici : sans `HL_PG_URL`, elle s'arrête proprement (code 2).

| Mesure | Valeur |
|---|---|
| Réveil (connexion + première requête, base au repos) | à mesurer |
| Écriture et lecture `jsonb` | à mesurer |
| Écriture et lecture `bytea` (256 octets) | à mesurer |
| Écriture et lecture `timestamptz` | à mesurer |
| Écriture / lecture à chaud (s) | à mesurer |

## Pour Anaël : commandes dans l'ordre

Prérequis : compte Scaleway, projet d'essai, CLI `scw` initialisée (`scw init`), Docker.
Région `fr-par`. Les noms de sous-commandes de `scw` évoluent : en cas d'erreur, `scw <groupe> --help`
fait foi, ou passer par la console (Containers, Container Registry, Serverless SQL Databases).

1. Image (depuis la racine du dépôt, worktree `hl-i0` ou après fusion) :
   ```
   scw registry namespace create name=hl-i0-essai region=fr-par
   docker login rg.fr-par.scw.cloud/hl-i0-essai -u nologin --password-stdin   # secret key du projet
   docker build --platform linux/amd64 -t rg.fr-par.scw.cloud/hl-i0-essai/sse-stub:1 tools/bench_server/sse_stub
   docker push rg.fr-par.scw.cloud/hl-i0-essai/sse-stub:1
   ```
2. Conteneur serverless :
   ```
   scw container namespace create name=hl-i0-essai region=fr-par
   scw container container create namespace-id=<id du namespace> name=sse-stub \
     registry-image=rg.fr-par.scw.cloud/hl-i0-essai/sse-stub:1 port=8080 \
     min-scale=0 max-scale=1 memory-limit=1024 cpu-limit=560 privacy=public
   scw container container deploy <id du conteneur>
   scw container container get <id du conteneur>      # noter l'adresse (domain-name)
   ```
   Vérifier : `curl https://<adresse>/healthz`.
3. Essai SSE (depuis ce PC, calme) :
   ```
   uv run python tools/bench_server/sse_load.py https://<adresse> --connections 100 --minutes 10
   uv run python tools/bench_server/sse_load.py https://<adresse> --connections 150 --minutes 10
   ```
   Pendant ces 10 min, relever dans la console le nombre d'instances actives ; ensuite laisser une
   connexion ouverte 20 min sans trafic pour voir la coupure d'inactivité, et appeler `/healthz`
   après 10 min d'attente pour le démarrage à froid.
4. Base serverless : console, Serverless SQL Databases, créer `hl-i0-essai` (min 0, max 1 vCPU),
   créer un utilisateur, copier l'URL de connexion (`postgresql://...?sslmode=require`).
   ```
   HL_PG_URL='postgresql://...' uv run --with "psycopg[binary]==3.3.10" python tools/bench_server/pg_probe.py
   ```
   Pour mesurer le réveil, lancer la sonde après au moins 15 min sans requête.
5. Banc local (PC calme) : `uv run python tools/bench_server/bench_sessions.py --sessions 10 50 100 150 --out bench.json`.
6. Tout supprimer :
   ```
   scw container container delete <id du conteneur>
   scw container namespace delete <id du namespace>
   scw registry image delete <id de l'image>
   scw registry namespace delete <id du registre>
   ```
   Base : console, supprimer `hl-i0-essai`. Vérifier que la facturation du projet est à 0.

Coût estimé : moins de 2 €. Le palier gratuit couvre le conteneur (400 000 Go-s et 200 000 requêtes
par mois, research.md [1]) pour quelques dizaines de minutes à 1 Go, et la base serverless au repos ;
le stockage de l'image est de quelques dizaines de Mo. À confirmer sur la grille du jour.

## Reports

- Remplir les tableaux ci-dessus avec les mesures réelles, puis écrire `max_sessions`,
  `session_idle_min` et la taille d'instance ; I5 les lit.
- AD-31 et AD-36 : refermer leurs questions ouvertes après les mesures.
