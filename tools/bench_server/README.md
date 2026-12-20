# Banc de l'essai I0 (lot I, déploiement cloud)

Outils de l'essai de charge qui fixe `max_sessions`, `session_idle_min` et la taille d'instance
avant le registre de séances (I5). Rien ici n'est dans `src/` ni dans les dépendances du projet.
Le rapport à remplir : `_bmad-output/specs/spec-harness-lab-deploiement-cloud/rapport-essai-i0.md`.

## (a) Séances dans un processus : `bench_sessions.py`

N `AppSession` avec un faux moteur cloud (`MockTransport`, aucun appel réseau) qui répond en 2 s ;
un tour toutes les 30 s par séance. Mesure : RSS totale et par séance (psutil), threads,
p95 de la latence d'un tour.

```
uv run python tools/bench_server/bench_sessions.py --quick                 # N=2, 20 s : contrôle
uv run python tools/bench_server/bench_sessions.py --sessions 10 50 100 150 --out bench.json
```

Options : `--duration-min` (10), `--interval-s` (30), `--fake-latency-s` (2). À lancer PC calme
(aucun autre run). Chaque niveau tourne dans un processus neuf (`--in-process` pour tout garder
dans un seul) ; la base est mesurée après l'import de l'application web. Le dossier de données
est un dossier temporaire, et l'environnement de l'appelant est rendu tel quel à la fin.

## (b) Flux SSE : `sse_stub/` et `sse_load.py`

`sse_stub/app.py` : Starlette, `GET /events` (battement numéroté toutes les 15 s, reprise par
`Last-Event-ID`, identifiant d'instance en en-tête `X-Instance`), `GET /events?silent=1` (aucun
battement : coupure d'une connexion inactive), `GET /healthz`. `sse_stub/Dockerfile` : image linux/amd64.

```
uv run python tools/bench_server/sse_stub/app.py                  # local, port 8080 (PORT, BEAT_S)
uv run python tools/bench_server/sse_load.py http://127.0.0.1:8080 --connections 150 --minutes 10
```

Le client note connexions tenues, refus (code HTTP), coupures (une lecture muette pendant
`--read-timeout-s`, 60 s, en est une), durée tenue par chaque flux, délai de reprise (de la
coupure à l'en-tête de la réponse suivante), trous de numéros, instances vues et redémarrages
(identifiant changé : numérotation repartie de zéro, ni trou ni perte). `--silent` mesure la
coupure d'inactivité ; le run s'arrête toujours à son échéance. Commandes Scaleway : dans le rapport.

## (c) PostgreSQL : `pg_probe.py`

Pilote : psycopg 3, **version épinglée 3.3.10**, non ajouté à `pyproject.toml` (c'est I6).
L'URL vient de l'environnement, jamais d'un argument.

```
HL_PG_URL='postgresql://...' uv run --with "psycopg[binary]==3.3.10" python tools/bench_server/pg_probe.py
```

Sortie JSON : temps de connexion, de la première requête (réveil), d'écriture et de lecture ;
`jsonb_ok`, `bytea_ok`, `timestamptz_ok`. Code de sortie 2 sans `HL_PG_URL`, 3 sans psycopg, 1
en cas d'échec. La table temporaire `hl_i0_probe` est supprimée à la fin.

Test : `uv run pytest -q tests/test_bench_server.py` (moins de 10 s, sans réseau).
