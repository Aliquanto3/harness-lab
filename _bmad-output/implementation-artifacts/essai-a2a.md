---
story: M0
status: review
date: 2026-12-20
---

# Essai M0 : A2A 1.0, forme d'un message et transport

Écrit le 2026-12-20. Aucune clé, aucun modèle, aucun appel vers un service distant : le serveur et le client A2A
de l'essai tournent sur 127.0.0.1. Les seules requêtes sortantes ont lu des sources publiques (spécification,
PyPI, GitHub) et téléchargé le SDK dans un environnement jetable (`uv run --frozen --no-sync --with`). Rien
n'est ajouté à `pyproject.toml` ni à `uv.lock`.

## Ce qu'Anaël doit décider

Deux choses.

**1. Vrai transport A2A (M4) ?** C'est la décision 24 de `decisions-specs-2026-12-20.md`, numérotée 10 dans le
`SPEC.md` du lot M. Faut-il qu'un agent de l'équipe tourne derrière un vrai serveur A2A sur la boucle locale ?

Options du `SPEC.md` (décision 10), reprises telles quelles :

- **(a) Décider après l'essai M0**, qui dit si le SDK officiel est sous licence compatible, s'installe sans
  compilation et parle A2A 1.0. L'essai répond oui aux trois (sections suivantes). Choisir (a) revient donc
  maintenant à faire M4. Deux façons de la faire :
  - (a1) **avec le SDK officiel `a2a-sdk` 1.4.1, dans un extra facultatif `a2a`** (comme `rag-alt`) : 8 paquets
    ajoutés, environ 9 Mo, tous en Python pur, licences Apache-2.0, MIT et BSD. La conformité est celle de
    l'implémentation de référence.
  - (a2) **avec un petit serveur maison** (Starlette ou FastAPI, déjà présents) : `SendMessage` et la carte d'agent
    seulement, en JSON-RPC. Aucune dépendance, mais plus de garantie de conformité ; un contrôle par
    `uv run --with a2a-sdk` resterait possible hors CI.
  - Dans les deux cas : une story M de plus, un serveur à arrêter proprement (AD-21 ; l'essai le fait tourner
    dans un fil du même processus, pas dans un processus enfant), et la garde d'AD-15 côté client. Sur ce dernier
    point, l'essai montre que le client du SDK accepte un `httpx2.AsyncClient` (type annoté de
    `ClientConfig.httpx_client` dans `a2a-sdk` 1.4.1) : le client de `net/factory.create_async_client` passe tel
    quel et l'échange réussit (étape 5 du script). `net/factory.create_client`, en revanche, ne convient pas : il
    rend un `httpx.Client` synchrone. Ce client asynchrone n'est pas limité à la boucle locale : il laisse aussi
    passer les hôtes de `allowed_hosts`. Pour tenir le critère de M4 (« les requêtes A2A ne quittent pas la
    boucle locale »), il faudrait une variante asynchrone de `create_loopback_client` (même client httpx2, sans
    proxy, avec le crochet `_loopback_only`) : une quinzaine de lignes et un test dans `net/factory.py`.
- **(b) Pas de transport dans ces lots.** M1 à M3 montrent chaque relais au format A2A, sans réseau. Rien à
  installer. La forme montrée est juste : le gabarit ci-dessous a été accepté tel quel par le serveur du SDK
  officiel. L'apprenant ne voit ni la découverte par carte d'agent, ni le cycle de vie d'une tâche en direct.
- **(c) Le faire d'office.** Même travail que (a), sans le point de contrôle : la dépendance serait ajoutée sans
  l'accord d'Anaël, ce que le `SPEC.md` exclut. Sans objet maintenant que l'essai est fait.

**Recommandation, sur les faits de l'essai : (b) pour ce run.** Les conditions techniques de (a) sont remplies,
mais le gain pédagogique du transport est faible à côté du relais déjà montré au format A2A, et le lot M arrive en
dernière vague. Si M4 est voulue plus tard, prendre (a1) plutôt que (a2) : l'intérêt de montrer A2A, c'est le
protocole réel.

**2. Valider le gabarit du champ `team_message.a2a`** (section « Gabarit » plus bas), dont M1 partira. Points à
trancher : le relais est-il montré comme la requête JSON-RPC complète (proposé) ou seulement le `Message` ? Les
identifiants sont-ils lisibles et stables (proposé : `t1-r1-redacteur`) ou des UUID ? Un identifiant stable se
répète d'une séance à l'autre (chaque séance recommence à `t1`) : sans réseau (M1 à M3), c'est sans effet ; avec
un serveur A2A qui garderait ses tâches entre deux séances (M4), il faudrait le rendre unique (préfixe de séance
ou UUID).

## Version d'A2A (vérifiée)

| Fait | Source | Date |
|---|---|---|
| La version courante du protocole est **1.0**. La spécification 1.0.0 est sortie le 2026-03-12, le correctif 1.0.1 le 2026-05-28. Le numéro de correctif ne compte pas dans la négociation : on annonce `1.0`. | [Versions du dépôt a2aproject/A2A](https://github.com/a2aproject/A2A/releases) (dates `published_at` relues par `gh api repos/a2aproject/A2A/releases`) ; spécification § 3.6 | lu le 2026-12-20 |
| La spécification en ligne annonce « Latest Released Version 1.0.0 », versions précédentes 0.3.0, 0.2.6, 0.1.0. | [a2a-protocol.org/latest/specification](https://a2a-protocol.org/latest/specification/) | lu le 2026-12-20 |
| Projet hébergé par la Linux Foundation, cartes d'agent signées en 1.0. Repris de la fiche G4, **non relu ici** (communiqué non ouvert pendant l'essai). | [Communiqué Linux Foundation](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year), cité par G4 | date du communiqué (2026-04-09) non vérifiée |

L'audit (E-01) disait 1.0 : c'est confirmé.

## Forme des objets (spécification 1.0.1)

Source unique de cette section : `specification/a2a.proto` et `docs/specification.md` au tag
[v1.0.1](https://github.com/a2aproject/A2A/tree/v1.0.1), publié le 2026-05-28 et lu le 2026-12-20. Le `.proto` fait
foi. En JSON, les champs sont en camelCase et les énumérations gardent leur nom en majuscules (§ 5.5).

- **Carte d'agent** (`AgentCard`, § 4.4.1, servie à `/.well-known/agent-card.json`, § 8.2). Champs obligatoires :
  `name`, `description`, `supportedInterfaces` (chacune avec `url`, `protocolBinding` (`JSONRPC`, `GRPC` ou
  `HTTP+JSON`) et `protocolVersion` (`"1.0"`)), `version`, `capabilities`, `defaultInputModes`,
  `defaultOutputModes`, `skills` (`id`, `name`, `description`, `tags`). Facultatifs : `provider`,
  `securitySchemes`, `signatures` (JWS), `iconUrl`.
- **Message** (§ 4.1.4) : un tour de communication. Champs obligatoires : `messageId` (créé par l'émetteur),
  `role` et `parts`. Facultatifs : `contextId`, `taskId`, `metadata`, `extensions`, `referenceTaskIds`.
  Le `role` vaut `ROLE_USER` (du client vers le serveur) ou `ROLE_AGENT` (du serveur vers le client).
- **Part** (§ 4.1.6) : une seule des quatre formes `text`, `raw` (octets en base64), `url` ou `data` (JSON), avec
  `mediaType`, `filename` et `metadata` en option. La 1.0 n'a plus de champ `kind` : c'était la forme 0.3.
- **Tâche** (`Task`, § 4.1.1) : unité de travail créée par le serveur. Elle a `id`, `contextId`, `status`
  (`state`, `message`, `timestamp`), `artifacts`, `history` et `metadata`. Ses états : `SUBMITTED`, `WORKING`,
  `COMPLETED`, `FAILED`, `CANCELED`, `INPUT_REQUIRED`, `REJECTED` et `AUTH_REQUIRED`, tous préfixés `TASK_STATE_`.
- **Artefact** (§ 4.1.7) : un résultat de tâche, avec `artifactId` (obligatoire), `name`, `description`, `parts`
  (au moins une) et `metadata`. La spécification (§ 3.7) le dit : un message sert à communiquer, un artefact porte
  le résultat. Le résultat d'une tâche *devrait* revenir en artefact, pas en message.
- **Transport JSON-RPC** (§ 9) : JSON-RPC 2.0 sur HTTP. Les méthodes sont en PascalCase (`SendMessage`,
  `SendStreamingMessage`, `GetTask`, `CancelTask`…). Ce ne sont plus les `message/send` de la 0.3. Le client
  envoie l'en-tête `A2A-Version: 1.0` (§ 3.6.1) ; un serveur qui ne le reçoit pas suppose la version 0.3.
  `SendMessage` renvoie soit `{"task": …}`, soit `{"message": …}`.
- **Adresse** : en production, l'`url` d'une interface doit être en HTTPS (commentaire d'`AgentInterface`). Sur la
  boucle locale, l'essai sert du HTTP simple : à dire dans le texte si M4 se fait.

**Différence avec MCP** (annexe B de la spécification, fiche G4 « A2A et MCP »). MCP relie un agent à des outils et
à des données : l'outil est transparent, décrit par son schéma, et le modèle choisit l'appel. A2A relie des agents
qui restent opaques les uns pour les autres : on leur confie une tâche, sans voir leur mémoire, leurs outils ni
leur logique. Les deux protocoles se complètent : un agent serveur A2A peut utiliser MCP pour ses outils. Pour
HarnessLab, il y a une différence de plus : un message A2A ne dit pas qui parle à qui. Le destinataire, c'est
l'adresse du serveur appelé, et l'émetteur est toujours le « client » (`ROLE_USER`).

## SDK Python officiel (vérifié)

| Question | Réponse | Source, date |
|---|---|---|
| Paquet, version | `a2a-sdk` **1.4.1**, publié le 2026-12-08 (relu par `gh api repos/a2aproject/a2a-python/releases`) ; dépôt [a2aproject/a2a-python](https://github.com/a2aproject/a2a-python). Implémente la spécification 1.0 (client et serveur, JSON-RPC, REST et gRPC) et garde une compatibilité 0.3. | [PyPI](https://pypi.org/project/a2a-sdk/1.4.1/), README du tag v1.4.1, lus le 2026-12-20 |
| Licence | **Apache-2.0** (`License-Expression` de PyPI, licence du dépôt GitHub). | idem |
| Roue précompilée | **Oui** : `a2a_sdk-1.4.1-py3-none-any.whl`, en Python pur. | PyPI, 2026-12-20 |
| Installation sans compilation sous Windows | **Oui, vérifié.** `uv pip install --no-build "a2a-sdk[http-server]==1.4.1"` dans un venv jetable (CPython 3.13.15, Windows 11) : 30 paquets, tous en roues, 1,5 s. | essai du 2026-12-20 |
| Python requis | `>=3.10` (le projet tourne en 3.13). | PyPI |
| Ce qu'il ajoute au projet | Avec `uv run --with` dans le projet, la résolution garde les versions de `uv.lock` (httpx 0.28.1, starlette 1.7.0, sse-starlette 3.4.11, protobuf 7.36.2, pydantic 2.13.5, cryptography 44.0.3). **8 paquets nouveaux**, tous en Python pur (`py3-none-any`, un en `py2-none-any`) : `a2a-sdk` (Apache-2.0), `google-api-core`, `google-auth`, `googleapis-common-protos`, `proto-plus` (Apache-2.0), `json-rpc` (MIT), `pyasn1`, `pyasn1-modules` (BSD). Environ 9 Mo installés. | essai du 2026-12-20 |

## Essai sur la boucle locale (vérifié)

Script : `_bmad-output/implementation-artifacts/essai-a2a-boucle-locale.py`, hors produit, sans modèle. Il lance un
agent « Relecteur » scripté (Starlette et uvicorn, déjà dans le projet) sur 127.0.0.1, sur un port libre. Le
client lit sa carte, puis envoie le gabarit ci-dessous écrit à la main, sans le SDK. Il envoie ensuite un message
par le client du SDK, en lui passant un `httpx.AsyncClient` fourni par l'appelant (`trust_env=False` : un
`HTTP_PROXY` de bureau ne doit jamais recevoir `127.0.0.1`), puis un dernier sur le client de
`net/factory.create_async_client`. Les échanges du premier client sont relevés tels qu'ils passent sur le fil.

Commande (depuis la racine du dépôt, résultat du 2026-12-20 : `"ok": true`, code 0, rejouée sans
`OPENROUTER_API_KEY` dans l'environnement) :

```
uv run --frozen --no-sync --no-build --with "a2a-sdk[http-server]==1.4.1" python _bmad-output/implementation-artifacts/essai-a2a-boucle-locale.py
```

Constats :
- La carte est servie à `/.well-known/agent-card.json`, et `protocolVersion` vaut `"1.0"`.
- Le gabarit écrit à la main est accepté. La réponse est `{"result": {"task": …}}`, avec
  `state: TASK_STATE_COMPLETED`, le même `contextId`, l'artefact `relecture` et le message reçu dans `history`.
- Le client du SDK envoie `"method": "SendMessage"` et `configuration: {}`. Si on ne lui donne pas de
  `contextId`, c'est le serveur qui en crée un.
- Le client du SDK prend le client qu'on lui passe (`ClientConfig(httpx_client=…)`), `httpx.AsyncClient` ou
  `httpx2.AsyncClient`. Celui de `net/factory.create_async_client` (httpx2) fonctionne : l'échange aboutit à
  `TASK_STATE_COMPLETED`. Il n'est pas limité à la boucle locale ; ce qu'il faudrait pour M4 est dit dans
  l'option (a) plus haut. `net/factory.create_client`, synchrone, ne convient pas.
- **Piège** : `metadata` est un `google.protobuf.Struct`, et tout nombre y revient en flottant (`round: 1` est
  relu `1.0`). Le gabarit ne met donc pas de nombre à relire dans `metadata`.
- Mesures, prises sur le poste de développement : import du SDK, de Starlette et d'uvicorn en
  1,9 à 2,1 s à froid sur trois lancements, mémoire résidente de 66 à 68 Mio pour tout le processus d'essai (81 Mio
  depuis que l'étape 5 importe aussi `harness_lab`). Ces chiffres ne valent pas pour le PC cible.

## Gabarit du champ `team_message.a2a` (à valider)

Ce que M1 remplit pour chaque relais (`a2a_message` dans `team.py`) et que M2 affiche dans « Voir au format A2A ».
C'est la requête JSON-RPC `SendMessage` que l'émetteur (le harnais, au nom de `from_agent`) enverrait à l'agent
`to_agent`. L'en-tête `A2A-Version: 1.0` ne fait pas partie du corps : M2 peut l'afficher sur une ligne au-dessus.

```json
{
  "jsonrpc": "2.0",
  "id": "t1-r1-redacteur",
  "method": "SendMessage",
  "params": {
    "message": {
      "messageId": "t1-r1-redacteur",
      "contextId": "t1",
      "role": "ROLE_USER",
      "parts": [{"text": "<texte reçu, déjà coupé à handoff_max_tokens>", "mediaType": "text/plain"}],
      "metadata": {"harnessLab": {"from": "redacteur", "to": "relecteur"}}
    },
    "configuration": {"acceptedOutputModes": ["text/plain"]}
  }
}
```

Règles de remplissage :
- `id` et `messageId` valent `"{team_id}-r{round}-{from_agent}"`. Ils sont lisibles et stables pour les tests.
  La spécification demande un identifiant unique, et donne l'UUID en exemple sans l'imposer.
- `contextId` vaut `team_id` : un dialogue d'équipe forme un seul contexte A2A (§ 3.4.1).
- `role` vaut toujours `ROLE_USER` : chaque relais est une requête du harnais vers l'agent suivant. La réponse
  de cet agent serait une tâche avec un artefact. Elle n'est pas dans le gabarit : son texte est le relais suivant.
- `parts[0].text` reprend exactement `team_message.text`, c'est-à-dire le texte reçu, coupé s'il le faut. Pas de
  champ `kind`, qui était la forme 0.3.
- `metadata.harnessLab` ne contient que des chaînes (voir le piège du `Struct`). Le tour, les tokens et la coupe
  restent dans `team_message` lui-même.
- `a2a` vaut `None` si Anaël refuse l'affichage A2A. M2 masque alors le repli.

Ce gabarit exact, avec `t1`, `t1-r1-redacteur` et un texte de 42 caractères, a été envoyé au serveur du SDK : il est
accepté, et le serveur garde `messageId` et `contextId` tels quels. Une variante a aussi été essayée, avec des UUID
et une `metadata` plus riche (tour, tokens, coupe) : elle est acceptée aussi. Les deux sont dans le script.

## Non vérifié

- Le flux (`SendStreamingMessage`, SSE), le transport REST, gRPC et la signature des cartes : non essayés, inutiles
  pour M1 à M3.
- Le comportement sur le PC cible (16 Go), sous macOS et sous Linux : non essayé. Les roues étant en Python pur,
  aucun écart n'est attendu.
- La tenue d'AD-21 (aucun processus enfant ne survit) pour un serveur A2A : l'essai lance le serveur dans un fil
  du même processus, pas dans un processus enfant. C'est à concevoir dans M4 si elle est retenue.
- Le chiffre de 150 organisations et l'adoption chez les fournisseurs cloud : repris de la fiche G4, non relus ici.

## À rejouer par Anaël

Rien n'est obligatoire. Pour voir l'échange sur le fil, lancer la commande de l'essai ci-dessus (1 à 2 minutes au
premier lancement, le temps de télécharger les paquets dans le cache de uv). Avec `--frozen --no-sync`, elle ne
touche ni à `.venv` ni à `uv.lock` : le SDK ne va que dans le cache de uv.

## Revue

### Passe 1 (2026-12-20, SHA revu 5607e086, CI absente : branche non poussée, essai hors CI rejoué en local)
- Important · medium · second avis · corrigé · « M4 passerait `net/factory.create_client` sous AD-15 » était faux (client synchrone). Vérifié : `ClientConfig.httpx_client` de `a2a-sdk` 1.4.1 accepte `httpx.AsyncClient | httpx2.AsyncClient`, et le client de `create_async_client` fait aboutir un `SendMessage` (étape 5 ajoutée au script). Le rapport dit ce qui manque pour le critère de M4 : une variante asynchrone de `create_loopback_client` (limitée à la boucle locale), une quinzaine de lignes et un test.
- Important · medium · second avis · corrigé · clients httpx de l'essai sans `trust_env=False` : ajouté au client de l'essai ; celui de la fabrique l'a déjà.
- Important · medium · second avis · corrigé · « ne touche ni à `.venv` ni à `uv.lock` » : commande passée à `uv run --frozen --no-sync --no-build --with …` (script, rapport, docstring) ; rejouée sans `OPENROUTER_API_KEY`, `"ok": true`, arbre propre ensuite.
- Important · medium · second avis · corrigé · options de la décision 10 réétiquetées : reprises exactement du `SPEC.md` (a, b, c), variantes SDK en extra et serveur maison en sous-points (a1, a2) de (a) ; recommandation (b) inchangée, motivée sur les faits de l'essai.
- Nit · low · second avis · corrigé · dates : sorties 1.0.0, 1.0.1 et `a2a-sdk` 1.4.1 relues par `gh api …/releases` (identiques) ; la ligne Linux Foundation, reprise de G4, est marquée « non relu ici, date non vérifiée ».
- Nit · low · second avis · corrigé · `messageId` déterministe : risque noté au point 2 de la décision (sans effet sans réseau ; à rendre unique si un serveur garde ses tâches entre séances, M4).
- Nit · low · second avis · rejeté · sections de la spécification « sans source ni date » : la section « Forme des objets » cite le tag v1.0.1 et la date de lecture ; les numéros (§ 3.4.1, 3.6, 3.6.1, 3.7, 4.1.1, 4.1.4, 4.1.6, 4.1.7, 4.4.1, 5.5, 8.2, 9, annexe B) ont été recontrôlés sur `docs/specification.md` au tag v1.0.1.
- Nit · low · second avis · rejeté · `cut` et `tokens` absents du gabarit : M2 montre la coupe et les tokens sur la ligne du relais (« coupé à N tokens »), hors du repli A2A, et le texte de `parts` est déjà le texte coupé ; les mettre dans `metadata` les ferait relire en flottants (piège du `Struct`).
