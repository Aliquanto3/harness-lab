---
story: I0
title: Rapport de l'essai de charge (instance et base serverless Scaleway)
status: review
---

# Rapport de l'essai I0

Parties (b) et (c) mesurées sur Scaleway le 2026-12-20 (région `fr-par`, de 20:44 à 22:43).
Partie (a) **à mesurer** : seul `--quick` a tourné, le banc complet attend un PC calme (fin du
run des lots A à H).

## (a) Banc local de séances

Commande : `uv run python tools/bench_server/bench_sessions.py --sessions 10 50 100 150 --out bench.json`
(PC calme, 10 min par niveau, un tour toutes les 30 s par séance, faux moteur à 2 s). Chaque
niveau tourne dans un processus neuf (pas de mémoire laissée par le niveau précédent) ; la RSS de
base est prise après l'import de l'application web (`harness_lab.web.app`), comme sur le serveur.

Résultat du seul `--quick` (N = 2, 20 s, un tour toutes les 8 s ; Windows, Python 3.13, 12 CPU),
après la revue : RSS pic 123,4 Mo, soit 8,1 Mo par séance au-dessus de la base (environ 107 Mo
avec l'application web) ; 4 threads au pic ; 4 tours, p95 d'un tour 2,09 s (faux moteur à
2,0 s) ; 0 erreur. À N = 2 le chiffre par séance n'est pas extrapolable (imports et caches
communs comptés dans le pic).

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

Les seuils marqués **hypothèse** sont des choix de départ, **à valider par Anaël** avant d'écrire
les valeurs retenues : marge mémoire de 25 %, barre de 1 s de coût serveur, `session_idle_min`
de départ à 15 min.

1. Mémoire : `max_sessions_mem = floor((4096 Mo × 0,75 − RSS_base) / RSS_par_séance_N100)`.
   La marge de 25 % (**hypothèse**) couvre le système, les pics et les flux SSE ; RSS_par_séance se lit au niveau
   N = 100 (pente entre N = 50 et N = 150 si elle diffère de plus de 20 %).
2. Latence : on retient le plus grand niveau mesuré dont le p95 d'un tour reste sous
   `2 s + 1 s` (faux moteur + 1 s de coût du serveur, **hypothèse**) ; au-dessus, le CPU est saturé.
3. `max_sessions = min(max_sessions_mem, niveau retenu par la latence, connexions SSE tenues
   sans refus en (b))`, arrondi à la dizaine inférieure. Cible de concurrence de l'amendement : 80.
4. `session_idle_min` : la séance libère `RSS_par_séance` ; on le choisit pour que, au rythme
   d'arrivée prévu, les places libérées reviennent avant la saturation (départ : 15 min,
   **hypothèse**). Mesure (b) : Scaleway ne coupe pas une connexion pour inactivité, il coupe
   toute requête à la durée maximale du conteneur (`timeout`, 15 min), active ou non. La valeur
   de 15 min ne s'appuie donc plus sur une coupure d'inactivité : elle reste à choisir par la
   règle ci-dessus).

Valeurs retenues : `max_sessions = ` à mesurer ; `session_idle_min = ` à mesurer ; taille
d'instance = à mesurer (2 vCPU / 4 Go si la règle donne au moins 80, sinon passer à la taille
supérieure ou réduire la cible).

## (b) Serveur SSE sur Scaleway Serverless Containers (`max_scale = 1`)

Outillage : `sse_stub/` (image linux/amd64) et `sse_load.py`. Le conteneur est réglé à la taille
cible, 2 vCPU / 4 Go, pour que les connexions tenues entrent dans la règle de `max_sessions`.
Le stub tire un identifiant d'instance à chaque démarrage : `sse_load.py` compte les instances
vues (`instances`) et les redémarrages (`restarts`) à part des trous de numéros (`gaps`), et
donne la durée tenue par chaque flux avant sa coupure (`held_s_*`).

Conteneur réellement créé (CLI 2.66.0, 2026-12-20) : 4 Go et 2240 mvCPU acceptés, `timeout`
15 min, `min_scale = 0`, `max_scale = 1`, bac à sable v2, http1, stockage local 1 Go, seuil de
mise à l'échelle par défaut de 50 requêtes simultanées par instance. Client lancé depuis ce PC
(Windows, fibre), un battement toutes les 15 s.

| Question | Réponse |
|---|---|
| 100 connexions tenues 10 min : coupures, refus ? | 100 ouvertes, 0 refus, 0 coupure, 0 trou, 4 000 événements |
| 150 connexions tenues 10 min : coupures, refus ? | 150 ouvertes, 0 refus, 0 coupure, 0 trou, 5 901 événements |
| Une deuxième instance créée malgré `max_scale = 1` ? (console, et `instances` du client) | Non : une seule instance vue par le client (`d7daa123`) aux deux niveaux ; console non relevée |
| Flux coupés malgré le battement à la durée maximale d'une requête (`timeout` du conteneur) ? `held_s_max` | Oui : flux avec battement de 17 min coupé à 900,0 s (`RemoteProtocolError`), repris en 1,17 s, 68 événements sans trou |
| Concurrence maximale par instance observée (valeur par défaut de Scaleway) | 150 flux tenus sur une instance ; le seuil par défaut (50) ne crée pas d'instance au-delà de `max_scale` |
| Démarrage à froid (première requête après `min_scale = 0`) | 2,34 s après 45 min sans requête (nouvelle instance `c853dcfc`), puis 0,10 s à chaud. Après 16 min sans requête, l'instance tournait encore (0,14 s) : l'arrêt arrive entre 16 et 45 min |
| Coupure d'une connexion inactive (15 min ?) : `--silent`, `held_s_max` | Coupée à 900,0 s, comme le flux avec battement : c'est le `timeout` de la requête, pas une règle d'inactivité |
| Délai de reprise par `Last-Event-ID` (moyen, max), trous de numéros | 1,17 s et 1,20 s (deux reprises), 0 trou |

Conséquences pour la suite :

- **Coupure tous les quarts d'heure.** Tout flux SSE est coupé à 15 min, actif ou non. La reprise
  par `Last-Event-ID` (I9) n'est pas un cas rare mais le régime normal : l'apprenant voit une
  reprise par quart d'heure de séance ouverte, en un peu plus d'une seconde, sans perte. Le
  plafond du `timeout` (peut-il dépasser 15 min ?) n'a pas été cherché.
- **Arrêt de l'instance.** L'instance reste allumée au moins 16 min après la dernière requête :
  le critère d'I12 « instance sans visite depuis 15 min » doit compter avec ce délai (temps
  facturé après la dernière visite).
- **Charge.** 150 flux sur une instance de 2 vCPU / 4 Go sans refus ni coupure : la limite SSE ne
  borne pas `max_sessions` sous 150, la mémoire et la latence (a) décideront.

## (c) Serverless SQL Database et psycopg 3 (3.3.10)

Sonde : `pg_probe.py`. Testée ici : sans `HL_PG_URL`, elle s'arrête proprement (code 2).

| Mesure | Valeur |
|---|---|
| Réveil (connexion + première requête, base au repos) | 2,91 s (connexion 2,88 s, première requête 0,03 s) ; premier démarrage de la base, environ 30 min après sa création |
| Écriture et lecture `jsonb` | OK |
| Écriture et lecture `bytea` (256 octets) | OK |
| Écriture et lecture `timestamptz` | OK |
| Écriture / lecture à chaud (s) | 0,039 / 0,049 |

Base PostgreSQL 16, 0 à 1 vCPU. Connexion : l'utilisateur est l'identifiant IAM du principal
(utilisateur ou application), pas l'Access Key ; le mot de passe est la Secret Key.
Un réveil de 3 s ne touche que la première requête après une période creuse.

## Pour Anaël : commandes dans l'ordre

Prérequis : compte Scaleway, projet d'essai, CLI `scw` initialisée (`scw init`), Docker.
Région `fr-par`. Les noms de sous-commandes de `scw` évoluent : en cas d'erreur, `scw <groupe> --help`
fait foi, ou passer par la console (Containers, Container Registry, Serverless SQL Databases).

Sous Windows (essai du 2026-12-20) : `winget install --id Scaleway.cli --exact` installe la
commande `scaleway-cli` (poser `Set-Alias scw scaleway-cli`), `winget install --id
Docker.DockerDesktop --exact` installe Docker, qu'il faut démarrer une fois. Ouvrir un nouveau
terminal après l'installation. `scw init` demande l'Access Key (`SCW…`) puis la Secret Key.
Avec la CLI 2.66.0, les commandes de l'étape 2 et de l'étape 4 ci-dessous sont celles qui ont
marché ; en PowerShell, `curl.exe` et `$env:HL_PG_URL = "..."`.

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
     image=rg.fr-par.scw.cloud/hl-i0-essai/sse-stub:1 port=8080 \
     min-scale=0 max-scale=1 memory-limit-bytes=4GB mvcpu-limit=2240 timeout=900s privacy=public
   scw container container get <id du conteneur>      # attendre Status ready, noter PublicEndpoint
   ```
   Couple mémoire / vCPU (4096 Mo, 2240 mvCPU) et plafond de `timeout` (durée maximale d'une
   requête, donc d'un flux SSE) : à vérifier par `scw container container create --help` ;
   noter la valeur retenue dans le tableau (b). Vérifier : `curl https://<adresse>/healthz`.
3. Essai SSE (depuis ce PC, calme) :
   ```
   uv run python tools/bench_server/sse_load.py https://<adresse> --connections 100 --minutes 10
   uv run python tools/bench_server/sse_load.py https://<adresse> --connections 150 --minutes 10
   ```
   Pendant ces 10 min, relever dans la console le nombre d'instances actives. Ensuite, coupure
   d'une connexion inactive (aucun battement) :
   ```
   uv run python tools/bench_server/sse_load.py https://<adresse> --silent --connections 1 --minutes 20
   ```
   Enfin, démarrage à froid : attendre que la console montre 0 instance (au moins 15 min sans
   requête), puis `curl -s -o NUL -w "%{time_total}\n" https://<adresse>/healthz`.
4. Base serverless : `scw sdb-sql database create name=hl-i0-essai cpu-min=0 cpu-max=1`, puis
   l'URL `postgresql://<id IAM>:<Secret Key>@<id de la base>.pg.sdb.fr-par.scw.cloud:5432/hl-i0-essai?sslmode=require`
   (`<id IAM>` : `UserID` ou `ApplicationID` de `scw iam api-key get <Access Key>`).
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
   scw sdb-sql database delete <id de la base>
   ```
   Vérifier que la facturation du projet est à 0.

Coût estimé : moins de 2 €. Le palier gratuit couvre le conteneur (400 000 Go-s et 200 000 requêtes
par mois, research.md [1]) : une heure à 4 Go fait 14 400 Go-s, et la base serverless au repos ;
le stockage de l'image est de quelques dizaines de Mo. À confirmer sur la grille du jour.

## Reports

- Banc local (a) sur PC calme, puis écrire `max_sessions`, `session_idle_min` et la taille
  d'instance ; I5 les lit. Parties (b) et (c) faites le 2026-12-20.
- I9 : la reprise par `Last-Event-ID` sert à chaque quart d'heure (coupure à 15 min mesurée).
- I12 : l'instance tourne encore 16 min après la dernière visite (arrêt entre 16 et 45 min).
- AD-31 et AD-36 : refermer leurs questions ouvertes après les mesures.

## Revue

### Passe 1 (2026-12-20, SHA revu 48ee8a9a, CI absente)

CI absente : branche non poussée (consigne de l'orchestrateur), base origin/main 6b9aa9b8 à jour.
Tests ciblés `tests/test_bench_server.py` (8 tests) et contrôle rapide verts.

- Important, medium (second avis : high) : le battement de 15 s est du trafic, l'essai « connexion inactive 20 min » ne pouvait pas voir la coupure d'inactivité. Corrigé : `GET /events?silent=1` et `sse_load.py --silent`, durée tenue par flux (`held_s_*`). Ramené à medium : outil d'essai, aucune valeur encore écrite.
- Important, medium (second avis) : `Timeout(read=None)`, une connexion morte sans FIN bloquait le client et le run. Corrigé : lecture muette 60 s (`--read-timeout-s`) comptée comme coupure, échéance globale par `asyncio.timeout`.
- Important, medium (second avis) : après redémarrage du stub, la numérotation repartie de zéro passait pour des trous. Corrigé : identifiant d'instance (`X-Instance`, champ `instance`), `restarts` et `instances` comptés à part.
- Important, medium (second avis) : l'essai (b) était réglé à 1 Go / 0,56 vCPU, pas à la cible 2 vCPU / 4 Go. Corrigé : 4096 Mo / 2240 mvCPU, à vérifier par `--help` ; ajout du `timeout` du conteneur (durée maximale d'un flux), qui peut couper un flux malgré le battement.
- Important, medium (second avis) : tous les niveaux dans un processus et base sans l'application web (Mo/séance et `max_sessions` optimistes). Corrigé : un sous-processus par niveau, base mesurée après import de `harness_lab.web.app`.
- Important, medium (second avis : low) : `bench_sessions.run` posait `GROQ_API_KEY` sans la retirer, fuite vers les tests suivants du même processus. Corrigé : environnement rendu tel quel, test ajouté.
- Nit, low (second avis) : pic de RSS non échantillonné pendant les derniers tours. Corrigé.
- Nit, low (second avis) : `threads_per_session` incluait le pool du banc (jusqu'à 64). Corrigé : mesuré avant le pool.
- Nit, low (second avis) : en-tête hop-by-hop `Connection: keep-alive` du stub. Corrigé (retiré).
- Nit, low (second avis) : reprise sans `Last-Event-ID` si aucun événement reçu. Rejeté : rien à reprendre, le serveur repart de l'instant présent.
- Nit, low (second avis) : refus TCP compté comme coupure. Rejeté : compté par type dans `errors` (`ConnectError`), lisible au rapport.
- Nit, low (second avis) : hôte `rg.fr-par.scw.cloud` dans le rapport. Rejeté : hôte public du registre Scaleway, pas un secret.
- Nit, low (relecture) : hypothèses (marge 25 %, barre de 1 s, `session_idle_min` à 15 min) non marquées. Corrigé : marquées « hypothèse, à valider par Anaël ».
- Report : mesures réelles (banc à 10-150 séances sur PC calme, essai Scaleway, sonde PostgreSQL) à faire par Anaël, commandes ci-dessus.
- Complexité : 0 constat (listes de mesures bornées à l'essai, aucun parcours par événement).

### Passe 2 (2026-12-20, SHA revu 22d5b759, CI verte)

CI verte sur bab2faf5 (22d5b759 + correctif ci-dessous, run 50606868645, Ubuntu et Windows). Base origin/main d97d6341 à jour. Relu : `git diff 08513cd2..22d5b759`. Tests ciblés
`tests/test_bench_server.py` lancés trois fois (8 passés, 11,6 à 15,9 s, sans réseau), ruff vert,
`bench_sessions.py` en deux niveaux isolés (N = 1 puis 2, 2 s) : deux sous-processus, JSON relu.

- Important, medium (relecture) : `run_isolated` lit la sortie du sous-processus en UTF-8, mais sous Windows un tube est en cp1252 ; un message d'erreur accentué dans `errors` faisait échouer le décodage (prouvé : `UnicodeDecodeError`, `stdout` à `None`) et perdait le niveau. Corrigé : `PYTHONIOENCODING=utf-8` pour l'enfant, `errors="replace"`.
- Vérifié sans constat : `asyncio.timeout` (Python 3.13, `requires-python ==3.13.*`) annule la lecture en cours et ferme le flux, l'annulation n'est pas prise par `except (HTTPError, OSError)` ; fin de run non comptée comme coupure ; redémarrage : `last_id` remis à zéro au changement d'instance, donc ni faux trou ni faux redémarrage sur une même instance (le compte est par connexion) ; rien dans `src/`, `pyproject.toml`, `uv.lock`.
- Nit, low (relecture) : `run_isolated` n'a pas de test automatique (un sous-processus par niveau coûterait environ 10 s à la suite). Rejeté : vérifié à la main ci-dessus, outil d'essai hors produit.
- Complexité : 0 constat.
