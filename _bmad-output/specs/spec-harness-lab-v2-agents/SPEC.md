---
id: SPEC-harness-lab-v2-agents
status: 'réalignée le 2027-01-02, L1, L8, M0, P0, P5, P6 et P7 livrées ; décisions 1 à 13 retenues le 2026-12-20 (recommandations), P8 retirée'
companions:
  - stories.yaml
  - ../spec-harness-lab-v2/decision-model-candidates.md
  - ../spec-harness-lab-evaluer-l-agent/contrat-des-cas.md
  - ../spec-langues/i18n-conventions.md
sources:
  - _bmad-output/planning-artifacts/prds/prd-agentic-harness-training-demo-2026-09-22/prd.md (§ 4.9, § 4.11, § 6, § 7.2, copie de travail du 2026-12-20)
  - _bmad-output/specs/spec-harness-lab-v2/ (SPEC.md, brownfield.md, decision-model-candidates.md ; lu, non modifié)
  - _bmad-output/specs/spec-harness-lab-evaluer-l-agent/ (SPEC.md, brownfield.md)
  - _bmad-output/planning-artifacts/sprint-change-proposal-2026-10-25-evaluer-l-agent.md (§ 4.3 pistes A à E, § 6 D2 et D5)
  - _bmad-output/implementation-artifacts/rapport-run-v1-5.md
  - docs/audit-externe/consolidation-2026-12-19.md (§ 5 I-31 ; E-01, E-08 ; décision 11)
  - _bmad-output/planning-artifacts/architecture/architecture-agentic-harness-training-demo-2026-09-23/ARCHITECTURE-SPINE.md (AD-2, AD-3, AD-8, AD-10, AD-11, AD-12, AD-13, AD-15, AD-20, AD-25, AD-26)
  - _bmad-output/implementation-artifacts/deferred-work.md (modèles de décision : Julia-1, Kev-0.8B, Decision 2.0 Kai ; lot I)
---

> **Contrat canonique.** Ce SPEC et `stories.yaml` disent quoi construire, tester et valider pour les lots L, M et P. Les sources du frontmatter donnent le pourquoi et les mesures déjà faites ; les relire pour le détail d'un banc ou d'une décision passée.
>
> **Lignes citées** relevées sur `main` à `f9398d3c` le 2026-12-20. Le run des lots A à H, en cours, les décale : chercher le symbole nommé (fonction, classe, clé), pas le numéro.

# HarnessLab V2 : agents et choix du modèle (lots L, M, P)

## Réalignement du 2027-01-02

Les fiches ont été relues contre `main` de1f3e4e (v2.11.0, plus le lot V), en supposant la PR #443 fusionnée. Chaque fiche touchée porte un champ `realignment`, qui l'emporte sur son texte d'origine et se transmet avec elle à l'agent. Les numéros de ligne de ce SPEC sont périmés : chercher le symbole nommé. L'ordre de reprise est dans `_bmad-output/implementation-artifacts/run-autonome-j-q-2026-12-20.md`, « Réalignement du 2027-01-02 ».

**Livrées :** L1, P5, P6, P7, les rapports L8 et M0, le banc P0 (sans mesure). **Restent :** L0 (PR #283 ouverte), L2 à L7, L9, L10, M1 à M4, P1 à P4, P9.

- **Panneau des briques** : une ligne par brique et un tiroir (S17), plus de carte dépliée. La ligne porte l'état et ce qui bloque ; les choix, explications et coûts sont dans le tiroir (`app.js`, `brickLine` et `brickDetail`). Partout où ce SPEC dit « la carte » d'une brique, lire « le tiroir ».
- **Parcours guidé** (lot V) : tout scénario porte `do_steps_text` et `guide_steps`, aux mots de `session/guide.py`. Un test l'exige. L7, L10 et M3 ajoutent les mots qui leur manquent.
- **Choix du modèle** : il se fait dans l'en-tête (`static/model-menu.js`, T5). Le sélecteur de cible de L4, L6 et M2 en reprend la présentation.
- **Mesures manquantes, sans attente** : L0 et P0 n'ont pas de mesure décisive. L5 part avec l'échelon `rule` par défaut (85 % sur ses propres prompts, optimiste) ; P1 et P3 partent avec un avertissement « non mesuré ». Une mesure ultérieure ne change qu'un réglage ou un texte.
- **L2 n'attend plus N2** tant que N0 n'est pas mesuré : c'est le cas prévu par la décision 13 quand les deux lots ne sont pas dans le même run. Si N1 et N2 partent d'abord, l'ordre d'origine revient.
- **Image** : L9 est la seule à définir `CloudModel.vision`, `SegmentKind.IMAGE` et les parties image. Le bouton « Joindre une image » (L10) rejoint « + MCP » dans la zone de saisie.
- **Évaluer l'agent** a sa page, `/evaluation` (U7) : P9 s'y réaligne, P3 ajoute `role` au formulaire des cas.

Attend encore Anaël : la réponse sur le transport A2A (M4), la recette de l'incrément 1 et les plafonds sur le PC cible (P9), la confirmation de la décision 5 au vu du rapport L8 (L9, L10).

## Décisions d'entrée (2026-12-20)

1. **Verrou levé.** Le brouillon V2 (`spec-harness-lab-v2/SPEC.md`, « Déclenchement ») interdisait toute story de fonction avant une session pilote et une demande réelle. **Anaël lève ce verrou le 2026-12-20 pour les lots L, M et P.** Il reste valable pour le reste du brouillon (jeu de questions, diagnostic du bon extrait, bascule annoncée, documents propres). L'objectif du brouillon, « modules de formation à vendre », **n'est pas cadré ici** et n'est pas un critère de ces lots.
2. **Une fonction peut marcher seulement en cloud.** Décision d'Anaël du 2026-12-20. Le serveur partagé du lot I est prévu, et en partage d'écran Anaël utilise déjà surtout des modèles cloud pour économiser la RAM. Le local reste valorisé, et la règle « rien ne sort du poste sans le dire » tient toujours : avertissement à confirmer, coût affiché, pictogramme réseau. L'exigence « CPU seulement, 16 Go » ne bloque plus une fonction qui n'a de sens qu'en cloud. Le multi-agent, le routage vers des modèles spécialisés (image comprise) et les sous-agents peuvent viser le cloud d'abord. Une variante locale réduite n'existe que si elle reste pédagogique. Chaque story dit si elle est **locale**, **cloud seulement** ou **les deux** (§ « Local, cloud ou les deux »).
3. **Calendrier.** Le run qui portera cette spec part **après la fin des lots A à H**. Les dépendances vers ces lots sont listées plus bas.

## Why

HarnessLab montre ce qu'un harnais ajoute à un LLM, brique par brique. Trois sujets manquent encore, et le PRD les range en V2 (§ 7.2) :

- **Le choix du modèle.** Le harnais peut choisir le modèle selon la tâche. C'est le premier levier de coût (audit E-08). Un sous-agent peut aussi tourner sur un autre modèle que l'agent principal, par exemple un petit modèle local qui lit et un modèle cloud qui conclut (idée I-31). Aujourd'hui tout tourne sur un seul modèle (AD-11 : « même modèle »).
- **La collaboration entre agents.** Des agents dialoguent, à des coûts qui se multiplient et avec de l'information perdue d'un agent à l'autre. A2A est le protocole qui relie des agents, comme MCP relie un agent à des outils. Le lot G4 en écrit la fiche ; la démonstration vient ici (décision 11 de l'audit).
- **Évaluer l'agent, incrément 2.** Planification, sous-agents à rôles, règles de permission, compaction par paliers et carte du module (pistes A à E du 2026-10-25). L'incrément 1 est livré (1.6.x).

Contre-indicateur **SM-C2** : chaque story doit montrer à l'apprenant ce que le harnais ajoute (Vue harnais, Journal, schéma d'architecture, coût). Une fonction qui ne se voit pas dans ces volets n'a pas sa place ici.

## Ce que voit l'apprenant

| Lot | Question de l'apprenant | Ce que le harnais montre, et où |
|---|---|---|
| L | « Pourquoi ce modèle-là ? Combien aurait coûté l'autre ? » | Étape « Routage » dans Orchestration : la décision, qui l'a prise (règle écrite, classifieur, API de décision, juge), **où vit la règle**, le modèle retenu et le coût estimé de l'autre. Le schéma dessine le sous-agent sur son propre modèle, dans la zone réseau s'il est cloud. Orchestration dit combien de tokens sont restés sur le poste et combien sont partis. |
| M | « Deux agents valent-ils mieux qu'un ? » | Étape « Équipe » : qui parle à qui, à chaque tour, avec les tokens de chaque agent, le total comparé à un agent seul, et ce que chaque agent a reçu (message coupé, information perdue). Message montré aussi au format A2A. |
| P | « Comment l'agent s'organise-t-il, et qui l'en empêche ? » | Liste de tâches cochée en direct ; sous-agents à rôles avec leur brief et un rapport refusé quand il est vide ; table de permissions qui dit quelle règle a décidé ; jauge à paliers qui libère des tokens sans appel au modèle ; carte qui montre ce qu'ajoute le module. |

## Périmètre

Un lot = un epic. Identifiants `L0` à `L10`, `M0` à `M4`, `P0` à `P9` (aucun dans `sprint-status.yaml` au 2026-12-20).

### Lot L : routage et choix du modèle selon la tâche

- **intent :** Le harnais choisit, tour par tour, le modèle qui joue, et le sous-agent peut tourner sur un autre modèle que l'agent principal. L'apprenant voit la décision, la règle qui l'a prise et son coût.
- **success :**
  - Avec la brique Routage, une question simple part vers le modèle léger, une question complexe vers le modèle fort. Orchestration nomme l'auteur de la décision et l'endroit où vit sa règle, et donne le coût estimé de l'option écartée, marqué « ≈ ».
  - Agent principal sur un modèle cloud, sous-agent sur le modèle local : le guide (≈ 2 000 tokens) est lu sur le poste. Orchestration dit que seuls les tokens du résultat partent chez le fournisseur.
  - Deux modèles génératifs locaux ne sont jamais chargés ensemble. L'option qui le demanderait est grisée, et sa raison est écrite (D1).
  - Un modèle de vision déclaré reçoit une image de démonstration jointe au message ; sans modèle de vision, l'option est grisée avec sa raison.
- **stories :** L0 (banc), L1 ★ (contrats), L2 ★ (cible de modèle par appel), L3 et L4 (sous-agent sur un autre modèle), L5 et L6 (routeur), L7 (contenus), L8 (essai images), L9 et L10 (image).

### Lot M : agents qui collaborent

- **intent :** Une équipe d'agents à rôles, orchestrée par le harnais, dialogue sur plusieurs tours. L'apprenant voit ce que coûte la collaboration et ce qui se perd entre agents. Il voit aussi la forme qu'aurait le même échange entre agents indépendants (A2A).
- **success :**
  - Un tour « Équipe » affiche les tokens et le coût de chaque agent, leur total, et ce que chaque agent a reçu des autres, avec la mention « coupé » quand le harnais a tronqué un message.
  - Chaque passage de relais se lit aussi au format d'un message A2A, si l'essai M0 le retient.
  - Sans modèle cloud, l'équipe tourne en version réduite : deux agents, deux tours, sur le modèle actif (décision 4).
- **stories :** M0 (essai A2A), M1 ★ (moteur), M2 (vue), M3 (contenus), M4 (agent distant par A2A, sous condition).

### Lot P : Évaluer l'agent, incrément 2

- **intent :** Les quatre briques de l'incrément 2 (planification, sous-agents à rôles, règles de permission, compaction par paliers) et la carte du module, chacune avec un cas d'agent ou un geste visible.
- **success :**
  - Sur une tâche en plusieurs étapes, l'agent écrit sa liste de tâches avant d'agir. La liste se coche dans la Vue humain, et un cas fourni le vérifie (`tool_called` avec `before`).
  - Le parent délègue à « explorateur » puis à « relecteur » avec deux briefs distincts. Un rapport vide est refusé, relancé une fois, puis compté en échec.
  - La brique Hooks affiche la table des règles, refuser puis autoriser puis demander. Chaque décision nomme la règle qui l'a prise.
  - À 60 %, la jauge propose de retirer les anciens résultats d'outils, sans appel au modèle, et en montre le gain en tokens et la perte du cache. À 80 %, elle propose le résumé en sections.
- **stories :** P0 (banc), P1 et P2 (planification), P3 et P4 (rôles), P5 (permissions), P6 et P7 (paliers) et P9 (module et cas).

## Local, cloud ou les deux

| Story | Où elle marche | Raison écrite quand l'option est grisée en local (fr, à traduire en et de) |
|---|---|---|
| L0, P0 | les deux (banc hors produit) | — |
| L1, L2 | sans objet (contrat, socle) | — |
| L3, L4 | les deux | Local + autre local : « Ce poste ne garde qu'un modèle local à la fois. Choisissez un modèle cloud pour le sous-agent, ou le même modèle. » |
| L5, L6, L7 | les deux, avec au moins une cible cloud | Sans modèle cloud utilisable : « Le routage choisit entre deux modèles, et ce poste n'en charge qu'un en local. Ajoutez une clé cloud sur la page Modèles pour router entre le modèle local et un modèle cloud. » |
| L8, L9, L10 | cloud seulement | « Aucun modèle de vision ne tient dans le budget mémoire de ce poste. Choisissez un modèle cloud qui lit les images (page Modèles). » |
| M0 | sans objet (essai) | — |
| M1, M2, M3 | les deux, local réduit (décision 4) | Au-delà de deux agents ou de deux tours en local : « En local, l'équipe est limitée à deux agents et deux tours (environ N min sur ce processeur). Choisissez des modèles cloud pour une équipe plus grande. » |
| M4 | les deux (sous condition) | — |
| P1 à P4, P9 | les deux | — (en local, avertissement si le banc P0 montre que le petit modèle appelle rarement l'outil) |
| P5 | local | — |
| P6, P7 | les deux (palier 1 sans modèle) | — |

Une raison s'écrit avec `setUnavailable` (`web/static/reasons.js`, D1). Elle vient du serveur, jamais d'une règle du front, pour que le serveur partagé du lot I la calcule pour chaque apprenant.

## Préparer le serveur partagé (lot I) sans le construire

Le lot I n'est pas implémenté ici. Ces règles évitent de le compliquer :

- **Clés côté serveur.** Toute clé se lit par `config.cloud_key(entry)` (`config.py:2163`, seul lecteur, AD-20). Tout moteur cloud se crée par la fabrique de la session (`self._cloud_factory`, `app_session.py:876`, qui appelle `create_cloud_engine`, `models/cloud_api.py:27`). Aucune clé ne part vers le front, ni dans une réponse d'API, ni dans le journal. L'API de décision lit d'abord la clé enregistrée pour le fournisseur OpenRouter (`config.provider_saved_key`, depuis S1), puis la variable `OPENROUTER_API_KEY` (`rag/decision.py`, `read_key`). L5 passe par cette lecture, sans en ajouter une.
- **Budget global.** Tout appel cloud des nouvelles fonctions (sous-agent sur un autre modèle, juge ou API de décision du routeur, agents de l'équipe) passe par `run_call` (`models/cloud_base.py:1189`). Les appels de l'API de décision passent par `CappedApi` (`rag/decision.py:542`). Le plafond est contrôlé avant l'envoi, et la dépense rejoint le registre unique (`record_spend`, `cloud_base.py:662`). **Aucun second compteur.** Les stories lisent la dépense par `session_spend()` (`cloud_base.py:706`) ou `_finops_spent()` (`app_session.py:11745`), jamais `_spend` directement. Dette connue du lot I : `_spend` est un état du module (`cloud_base.py:535`), donc unique pour tout le processus. Il devra devenir un compte par apprenant plus un compte global.
- **État par apprenant.** Tout nouvel état vit dans l'instance `AppSession` : cible du sous-agent, table du routeur, équipe en cours, liste de tâches, règles de permission modifiées, choix de compaction. Jamais dans une variable de module, un attribut de classe ou un singleton. Un réglage gardé d'un lancement à l'autre passe par `config.save_setting` (`config.py:1948`), seul écrivain de `settings.json`, que le lot I redirigera par apprenant.
- **Sans modèle local.** Les fonctions « les deux » doivent marcher sans aucun modèle local chargé (serveur partagé en cloud seulement). Les tests le vérifient avec un faux moteur cloud seul.
- **Moteurs auxiliaires.** Les moteurs cloud créés pour une cible autre que le modèle actif (L2) appartiennent à la séance. Ils se ferment à la réinitialisation, au changement de langue, au changement de modèle et à la fermeture de la séance.

## Contrats partagés (décidés ici, à envoyer aux agents en cours)

### 1. Cible de modèle (L2)

Nouveau module `src/harness_lab/session/targets.py` :

```python
TargetKind = Literal["active", "cloud", "local"]

@dataclass(frozen=True)
class ModelTarget:
    target_id: str          # "active" | "cloud:{entry.id}" | "local:{ref}" (ref d'ActiveModel)
    kind: TargetKind
    entry: CloudModel | None = None   # kind == "cloud"

ACTIVE = ModelTarget("active", "active")
def parse_target(cfg: Config, target_id: str) -> ModelTarget  # ValueError si inconnu
```

Dans `AppSession` : `_target_engine(target) -> tuple[Engine, Capabilities, CloudModel | None]`, `_target_model(target) -> ActiveModel`, `_target_available(target) -> tuple[bool, Message | None]`, `_close_aux_engines()`, dictionnaire `_aux_engines: dict[str, Engine]`. `_render(…, target=ACTIVE)` et `_call_model(…, target=ACTIVE)` prennent la cible ; `_SubContext` gagne `target: ModelTarget = ACTIVE` ; `TurnState` gagne `target: ModelTarget = ACTIVE` (routage, L5). Raisons d'indisponibilité, clés `session.targets.unavailable.*` : `no_key`, `disabled`, `two_local`, `no_tools`, `no_vision`, `budget`, `unconfirmed`.

### 2. Événements (L1, `trace/catalog.py`, champs facultatifs pour relire les anciens journaux)

| Événement ou champ | Forme | Story qui émet |
|---|---|---|
| `SubagentStartedPayload` + `model: ActiveModel \| None = None` | `None` = même modèle que l'agent principal | L3 |
| `SubagentStartedPayload` + `role_id: str \| None`, `role_text: str \| None`, `team_id: str \| None` | rôle du catalogue ; équipe qui l'a lancé | P3, M1 |
| `route_decided` (`RouteDecidedPayload`) | `{tier: rule\|classifier\|decision_api\|judge, author: rule\|classifier\|decision_api\|judge, labels: list[str], verdict, probability: float\|None, threshold: float\|None, below: bool, note: str\|None, rule_text, chosen: ActiveModel, alternative: ActiveModel\|None, alternative_cost_usd: float\|None, decision_ms, decision_cost_usd: float\|None, phase_label}`, contexte `main`, étape `{turn}.route`, avant le premier `model_call_started` | L5 |
| `team_started` (`TeamStartedPayload`) | `{team_id, task, agents: [{agent_id, role_text, model: ActiveModel\|None}], max_rounds, phase_label}` | M1 |
| `team_message` (`TeamMessagePayload`) | `{team_id, round, from_agent, to_agent, text, tokens, cut: bool, a2a: dict\|None}` | M1 |
| `team_ended` (`TeamEndedPayload`) | `{team_id, status: completed\|limit\|error\|cancelled, rounds, result, per_agent: [{agent_id, calls, input_tokens, output_tokens, cost_in_usd, cost_out_usd}], duration_ms}` | M1 |
| `todo_updated` (`TodoUpdatedPayload`) | `{items: [{id: int, text, status: pending\|in_progress\|done}]}` | P1 |
| `HookDecidedPayload` + `rule_id: str \| None`, `rule_text: str \| None` | la règle de permission qui a décidé | P5 |
| `CompactionChoice.strategy` et `HistoryCompactedPayload.strategy` + `"clear_tool_results"` | retrait des anciens résultats d'outils, sans appel au modèle | P6 |
| `ContextWindowPayload` + `clear_ratio: float \| None = None` | premier palier de la jauge | P6 |
| `BrickState` + `target_choices: list[TargetChoice] \| None`, `target_id: str \| None` ; `TargetChoice = {target_id, label_text, hosting: local\|network, available, reason_text, price_text}` | choix de modèle sur une carte de brique (sous-agent, routage, rôles de l'équipe) | L3, L5, M1 |
| Ajoutés en revue de L1 (facultatifs) : `TeamEndedPayload.reason_text`, `TeamAgent.role_id`, `SubagentEndedPayload.report_retries: int = 0` et `report_refused_text`, `CompactionChoice.saved_tokens`, `BrickOption.note_text`, `BrickState.target_ids: dict[str, str]`, `route_tiers: list[RouteTierChoice{tier, label_text, where_text, available, reason_text}]`, `route_tier`, `agent_roles: list[AgentRoleCard{role_id, label_text, description_text, tools}]`, `permission_rules: list[PermissionRuleRow{rule_id, rule_text, effect: deny\|allow\|ask, added}]` | raison d'arrêt de l'équipe ; relance du rapport d'un rôle ; gain du retrait ; avertissement d'une sous-option ; cibles léger, fort et par rôle ; échelons du routage ; rôles du catalogue ; table de permissions | M1, P3, P6, P1, L5, M1, P3/P4, P5 |

Aucun nouvel état de `SessionState` : l'équipe et le routage tournent dans l'état `turn`. Le registre `PAYLOAD_MODELS` (`catalog.py:2282`) reçoit les nouveaux `kind` dans L1. L'enveloppe ne change pas (AD-2).

### 3. Configuration (`harness-lab.toml`, commentée en français)

- `[subagent] model = "same"` (L3) : cible du sous-agent ; le choix de l'interface va dans `settings.json`.
- `[routing]` (L5) : `tier`, `threshold`, `cascade`, `light`, `strong` (identifiants de cible), échelon `rule` par défaut, tant qu'aucune mesure sur des prompts neufs n'en justifie un autre.
- `[team]` (M1) : `max_rounds = 2`, `local_max_agents = 2`, `local_max_rounds = 2`, `handoff_max_tokens = 400`.
- `[context] clear_ratio = 0.6` (P6) ; `near_limit_ratio` (0,8) reste le second palier.
- `[[cloud.models]]` + `vision: bool = False` (L9).

### 4. Intentions (`web/app.py`, classes d'AD-3)

- `POST /api/intentions/subagent_model {target_id, confirmed}` : classe (b). Une cible cloud jamais confirmée dans la séance est refusée (409, raison `unconfirmed`) tant que `confirmed` est faux (FR-43).
- `POST /api/intentions/routing {light, strong, tier}` : classe (a) pour `tier`, classe (b) pour une cible (même règle de confirmation).
- `POST /api/intentions/team {roles: [{role_id, target_id}]}` : classe (b).
- `POST /api/intentions/permission_rule {op: add|remove, rule}` : classe (a), pris en compte au tour suivant.
- `POST /api/intentions/compact` existante (`app.py:1753`) : accepte `clear_tool_results`.

### 5. Contenus

- **Catalogue d'agents unique** `content/agents/{role}.md` (P3), surcouches `content/i18n/{en,de}/agents/`. Frontmatter : `id`, `label_text`, `description_text`, `tools`, `report_requires_tool`. Corps : prompt système du rôle. Lu par `src/harness_lab/agents.py` (P3), servi aux sous-agents à rôles (P3) et à l'équipe (M1). Rôles fournis : `explorer` (explorateur), `reviewer` (relecteur), `writer` (rédacteur).
- `content/routing.yaml` (L5) : étiquettes `light` et `strong`, texte des critères de chaque échelon, phrase « où vit la règle ».
- `content/bricks/routing.yaml`, `content/bricks/team.yaml` (L7, M3) ; `content/permissions.yaml` (P5) ; images de démonstration `content/demo_files/images/` (L10), avec un texte de remplacement par langue.
- Nouveaux scénarios dans la liste `transverse` (hors décompte du programme), sauf ceux de P9, qui font du module « Sous-agent » le module « Planifier et déléguer » (décision 12).

### 6. Catalogue des vérifications d'agent

P3 ajoute à `subagent_called` un champ facultatif `role` (`agent_eval/cases.py:76`). C'est le seul élargissement du catalogue fermé (`contrat-des-cas.md`), décidé par cette spec. P3 met `contrat-des-cas.md` à jour. La vérification « planifie avant d'agir » utilise `tool_called` avec `before` (`cases.py:46`), sans nouveau type.

### 7. Interface

- Le nouveau code de front va dans un module à part, importé par `app.js`, comme `agent-eval.js` : `static/targets.js` (L4, choix de cible réutilisé par L6 et M2), `static/routing.js` (L6), `static/team.js` (M2), `static/todos.js` (P2), `static/permissions.js` (P5). `app.js` (7 619 lignes) ne reçoit que les points d'accroche.
- Choisir une cible cloud affiche l'avertissement cloud existant (`cloud-warning`, `openCloudWarning` dans `app.js`), à confirmer une fois par modèle et par séance. Un choix mémorisé est repris sans le réafficher (FR-43). La barre haute signale le réseau dès qu'une cible active est cloud.
- Aucune fenêtre modale sur la zone de démonstration, aucune information au seul survol (règles du lot A à H).

## Contraintes

- Invariants V1 (`ARCHITECTURE-SPINE.md`) : événements et enveloppe (AD-2), un seul écrivain (AD-3), **un seul modèle génératif local** (AD-8 ; un modèle cloud ne coûte rien en mémoire), bornes de boucle (AD-10, y compris pour l'équipe et les rôles), sorties réseau tracées (AD-15), clés hors dépôt (AD-20), méta-outils (AD-25), API cloud par adaptateur (AD-26). Les corps `openai_chat` restent identiques à l'octet (`tests/fixtures/openai_chat_bodies.json`).
- AD-11 change : « même modèle » devient « même modèle par défaut ». L2 réécrit la règle dans la spine (une ligne), dans la même PR.
- Un modèle supplémentaire en local (classifieur du routeur, modèle local d'un sous-agent quand l'agent principal est cloud) passe par le `LoadRegistry` et son budget (AD-8). Son refus est chiffré. Aucun modèle n'est ajouté sans mesure : verdicts de L0 et de `decision-model-candidates.md`.
- Pas de nouvelle dépendance Python ou JS sans accord d'Anaël (le SDK A2A de M4 en est une). L'extra `decision` (onnxruntime, tokenizers) existe déjà.
- Textes en français, surcouches `content/i18n/{en,de}/`, mêmes clés, dans la même story (`config.content_file`). Nouveaux scénarios au format des lots A à H : `todo_text` (A1), consigne en trois blocs (E3), étapes du parcours guidé (H1).
- Fait externe (prix, version d'A2A, capacité de vision d'un modèle) : relu à sa source au moment de la story, date de consultation écrite.
- Un banc ou un essai qui dépense en cloud respecte le plafond de la décision 6 et journalise chaque appel.
- Les sélecteurs E2E existants restent valides, ou la story réaligne les scénarios qu'elle casse et les nomme dans son rapport. E2E par tranches de 4 à 6 scénarios, jamais deux suites à la fois.

## Non-objectifs

- Les modules de formation à vendre et les slides récap (brouillon V2, non cadré).
- Le serveur partagé, l'authentification, les comptes et les budgets par apprenant (lot I) : seulement les règles de préparation ci-dessus.
- Deux modèles génératifs locaux chargés ensemble, ou un routage entre deux modèles locaux.
- La génération d'images ; l'import d'images ou de fichiers de l'apprenant (images de démonstration seulement).
- Un framework multi-agents (CrewAI ou autre, PRD § 6) ; des agents qui tournent en parallèle (tout reste séquentiel, AD-24).
- Les modes de permission (« plan », « auto ») : seules les règles entrent (décision 7).
- Épingler un modèle dans un cas d'agent ; juger une réponse par un LLM dans la régression.
- Le serveur local au format chat, LFM3 et le RAG avancé : spec `spec-harness-lab-v2-modeles-donnees` (lots N et Q).

## Fichiers partagés et vagues

Fichiers partagés par plusieurs stories (deux stories qui en touchent un ne vont pas dans la même vague, sauf mention) :

- `src/harness_lab/session/app_session.py` : L2, L3, L5, L9, M1, P1, P3, P5, P6 (régions distinctes : rendu et appel, `_delegate`, début de tour, méta-outils, compaction). Exception admise : deux stories dans des régions disjointes peuvent partager une vague, avec rebasage avant la revue.
- `src/harness_lab/trace/catalog.py` : L1 seulement (contrat posé d'un coup) ; toute autre story qui le touche le justifie dans son rapport.
- `src/harness_lab/web/static/app.js` (écran Harnais) : L4, L6, L10, M2, P2, P4, P5, P7. **Au plus une par vague.**
- `content/ui.yaml`, `content/messages.yaml` et surcouches : toutes les stories d'interface (sections distinctes).
- `content/scenarios.yaml` et surcouches : L7, M3, P9 ; `content/agent_cases.yaml` : P9.
- `src/harness_lab/bricks/registry.py` : L5, L6, M1.
- `src/harness_lab/web/app.py` : L3, L5, M1, P5, P6. `harness-lab.toml` : L3, L5, L9, M1, P6. `src/harness_lab/rag/decision.py` : L5 en lecture seule (partagé avec le lot Q de la spec modèles-données).
- `tools/e2e/run_e2e.py` : ajout de scénarios en fin de liste.

| Vague | Stories en parallèle | Après |
|---|---|---|
| V0 | L1 ★ · L0 (mixte) · P0 (mixte) · M0 | lots A à H finis |
| V1 | L2 ★ · P5 · L8 | L2 ← L1 ; P5 ← L1 |
| V2 | L3 · P1 · P6 | L3 ← L2 ; P1 ← L1, P0 ; P6 ← L1 |
| V3 | L4 · L5 · P3 | L4 ← L3 ; L5 ← L2, L0 ; P3 ← L3, P0 |
| V4 | P2 · M1 ★ · L9 | P2 ← P1 ; M1 ← M0, L3, P3 ; L9 ← L8, L5 |
| V5 | L6 · M4 | L6 ← L5, L4 ; M4 ← M0, M1, décision 10 |
| V6 | P4 | P4 ← P3, L4 |
| V7 | M2 · L7 | M2 ← M1, L4 ; L7 ← L4, L6, G4 |
| V8 | P7 · M3 | P7 ← P6 ; M3 ← M2, G4 |
| V9 | L10 · P9 (mixte) | L10 ← L9, L6 ; P9 ← P2, P4, P7, recette de l'incrément 1 |

Si les lots N et Q de la spec modèles-données sont dans le même run : L2 ← N2 (décision 13), et aucune story de cette spec qui touche `app_session.py` ne partage une vague avec N2, Q1, Q3, Q4 ou Q6 dans la même région.

Conseil pour `run-autonome.md` : au plus 3 stories en développement à la fois, dont une seule avec des E2E (PC de 16 Go). Stories pivot : L1, L2, M1.

## Dépendances

**Vers les lots A à H** (tous finis avant ce run) :
- D1 (`reasons.js`, raisons écrites des options grisées) : toutes les options grisées de cette spec.
- A1 (`todo_text`), E3 (consigne en trois blocs), H1 (étapes du parcours guidé) : format des scénarios de L7, M3, P9.
- E (module Sécurité, ordre du programme) : numéros et durée des modules que P9 modifie ; P9 relit le programme livré.
- G3 (préréglage Claude Haiku 5.5 et prix à jour) : modèle cloud bon marché du juge de L0, du routage et de l'équipe.
- G4 (fiches A2A et MCP, choix du modèle et effort, coût par tâche réussie) : L7 et M3 renvoient à ces fiches, sans les réécrire ; M0 part des faits que G4 a relus.
- G6 (traces OpenTelemetry du tour) : L3 et M1 réalignent `tests/test_turn_otel.py` si le modèle d'un sous-agent change `gen_ai.request.model`.
- C1 à C3 (en-tête, barre, projection) : les nouvelles étapes d'Orchestration tiennent à 1 280 × 720 et en projection.
- G7 (placement d'un skill) et G5 (sorties structurées) : sans lien direct ; G5 fournit la grammaire du juge local de L5 (`models/engine.py:534`).

**Vers la spec `spec-harness-lab-v2-modeles-donnees` (lots N et Q, rédigée en parallèle)** :
- **N2 (choisir la voie d'un modèle servi) et L2 (cible de modèle par appel) réécrivent tous deux la lecture de `self._cloud`** dans le rendu chat et l'appel (`app_session.py:4909-4940`, environ 80 usages), et N2 ajoute `ActiveModel.mode`. Ils ne vont jamais dans la même vague. Ordre conseillé : N2 puis L2 (décision 13). L2 garde la règle de N2 : clé, avertissement, coût et mémoire nulle dépendent de « modèle cloud », jamais du seul format chat. L1 ne touche pas `ActiveModel.mode`.
- N, serveur local au format chat : si N2 est livrée avant L2, L2 accepte un modèle local servi au format chat comme cible de type `local`, sans sortie réseau ni clé.
- Q3 (autoriser l'envoi de mes documents à un fournisseur cloud) : un sous-agent (L3), un juge du routeur (L5) ou un agent de l'équipe (M1) sur une cible cloud qui lirait un document de l'apprenant passe par la garde de Q3 (`_docs_cloud_allowed`). Si Q3 n'est pas livrée, ces cibles ne lisent que le corpus fictif, comme aujourd'hui.
- K7 (spec « idées en réserve », carte qui se remplit) : couvre la carte du module ; P8 retirée (décision 9).
- N, LFM3 : P0 l'ajoute aux candidats locaux du banc de planification s'il est utilisable à ce moment.
- Q, RAG avancé (self-RAG : décider de chercher ou non) : partage `rag/decision.py`. L5 n'en change aucune signature ; si Q le modifie, L5 rebase.

## Success signal

- En formation, le formateur joue « Sous-agent sur un autre modèle ». Le guide est lu par le modèle local ; Orchestration montre les tokens restés sur le poste et ceux partis chez le fournisseur, avec le coût de la délégation.
- Le même prompt, brique Routage allumée, part tantôt vers le modèle léger, tantôt vers le fort. Les participants disent où vit la règle de chaque échelon (dans le texte des critères, dans les poids, dans le prompt).
- Un tour d'équipe montre que deux agents sur deux tours coûtent plus de deux fois un agent seul, et ce que le relecteur n'a pas reçu.
- Le module « Planifier et déléguer » se joue avec ses cas d'agent, et un cas échoue quand l'agent agit avant d'écrire son plan.
- Chaque lot livré a son numéro de version, son tag et sa release.

## Décisions à trancher

**Retenues par Anaël le 2026-12-20 : toutes les recommandations ci-dessous** (`_bmad-output/planning-artifacts/decisions-specs-2026-12-20.md`).

Les stories sont écrites selon la recommandation de chaque décision. Une réponse courte suffit (« 1 ok ; 3 option B »).

**1. Faut-il attendre la recette de l'incrément 1 avant le lot P ?**
*Contexte.* Évaluer l'agent (1.6.x) est livré, mais Anaël n'a pas encore mesuré sur le PC cible les plafonds des 8 cas fournis (`measure_cases.py --runs 3`), ni fait les 5 tests manuels du rapport V1.5. Le lot P ajoute des cas et des briques au même module.
*Options.* (a) Attendre la recette pour tout le lot P : le lot P part en dernier, ou pas du tout dans ce run. (b) Ne pas attendre : un défaut trouvé plus tard touchera des stories déjà fusionnées. (c) Faire la recette avant le run (environ 1 h sur le PC cible) ; si elle n'est pas faite, seul P9 l'attend.
*Recommandation.* **(c).** P1 à P7 ne dépendent pas des plafonds mesurés, mais P9 ajoute des cas dont les plafonds doivent être mesurés de la même façon. La recette coûte une heure et évite de bâtir sur un module non vérifié. P9 porte la dépendance (« recette de l'incrément 1 ») et passe en « attente humaine » si elle manque.

**2. Dans quel ordre faire les trois lots ?**
*Contexte.* L2 (cible de modèle par appel) sert le sous-agent sur un autre modèle, le routeur et l'équipe. Le catalogue d'agents de P3 sert l'équipe. Le lot M est le plus incertain : essai A2A, coût des dialogues.
*Options.* (a) L, puis P, puis M, à la file : simple, mais plus long. (b) Les trois entrelacés par vagues, socle L d'abord, M en dernier. (c) M d'abord, le sujet le plus visible : il manquerait son socle (L2, P3).
*Recommandation.* **(b)**, selon le tableau des vagues : les bancs et l'essai A2A en V0, le socle L1 et L2 ensuite, P5 et P6 en parallèle dès V1, puisqu'ils ne dépendent pas du routage, et M1 en V4 quand L3 et P3 sont là.

**3. Où vit l'équipe d'agents ?**
*Contexte.* Le Harnais montre déjà les contextes de sous-agent (`sub{n}`), leur coût et un second robot dans le schéma. Une nouvelle page d'atelier demanderait une septième entrée dans la barre de navigation, copiée en dur dans chaque page, et le mode projection sur sept pages (lot C).
*Options.* (a) Une brique « Équipe d'agents » dans le Harnais, qui réutilise les contextes, le journal, la Vue harnais et le coût. (b) Une page « Atelier Agents », avec un diagramme de séquence comme l'atelier MCP : plus lisible pour un long dialogue, mais une page de plus à maintenir en trois langues. (c) Un onglet de l'atelier MCP : mélange deux protocoles dans un atelier qui n'en montre qu'un.
*Recommandation.* **(a).** Elle coûte deux à trois stories de moins et garde la leçon au même endroit : c'est le harnais qui organise la collaboration. M1 à M3 sont écrites ainsi.

**4. L'équipe d'agents doit-elle tourner en local ?**
*Contexte.* Deux agents sur deux tours font au moins quatre appels au modèle, soit une à deux minutes sur le processeur du PC cible.
*Options.* (a) Cloud seulement, option grisée en local avec sa raison. (b) Les deux : en local, deux agents et deux tours sur le modèle actif ; en cloud, jusqu'à trois agents, chacun sur son modèle. (c) Les deux, sans limite.
*Recommandation.* **(b).** La multiplication des tokens se voit déjà avec deux agents, et l'apprenant sans clé garde la démonstration. La limite évite un tour de cinq minutes.

**5. L'image entre-t-elle dans le routage ?**
*Contexte.* Le PRD range « modèle de décision, image » en V2. Le brouillon V2 avait écarté le modèle d'image (« trop lourd, aucune audience visée »), avant la décision cloud du 2026-12-20. Aucun modèle de vision ne tient dans le budget local. L'image demande trois stories (L8 à L10), dont une grosse : format pivot à parties multiples, traducteurs des trois API, segment « image » dans la jauge.
*Options.* (a) Garder la compréhension d'image (l'agent lit une image de démonstration), en cloud seulement et en fin de lot, après l'essai L8. (b) La retirer de ces lots (−3 stories, −1 L). (c) Ajouter la génération d'image.
*Recommandation.* **(a)**, avec un point de contrôle après L8. La leçon tient : le harnais route vers un modèle spécialisé quand l'entrée l'exige, et montre ce qu'une image coûte en tokens. Sans réponse, L8 à L10 restent en fin de run et se retirent sans toucher au reste. La génération n'apprend rien sur le harnais.

**6. Le run peut-il dépenser sur tes clés cloud pour les bancs et les essais ?**
*Contexte.* L0 (juge cloud, API de décision) et P0 (planification sur un modèle cloud) mesurent des modèles cloud ; L8 peut faire un appel de vérification. Le run tourne sans toi.
*Options.* (a) Oui, avec un plafond de 2 $ pour tout le run, chaque appel journalisé. (b) Non : la partie cloud des bancs passe en « attente humaine », et seule la partie locale et au faux moteur tourne.
*Recommandation.* **(a).** Les bancs coûtent quelques centimes (20 prompts, prix Haiku 5.5). Sans ces mesures, L5 et P1 ne choisissent pas leur valeur par défaut.

**7. Règles de permission (piste C) : lever le non-objectif V1.4 « modes de permission » ?**
*Contexte.* Les hooks H1 (fichier confidentiel) et H5 (validation avant tout outil réseau) sont du code. La piste C les écrit en table `Outil(motif)`, dans l'ordre refuser, autoriser, demander, comme les harnais de code.
*Options.* (a) Règles seulement, lisibles dans la brique Hooks et modifiables dans la séance, non enregistrées : la réinitialisation rend les règles fournies. (b) Règles enregistrées d'un lancement à l'autre. (c) Règles et modes (« plan », « auto »).
*Recommandation.* **(a).** On montre le mécanisme sans risque qu'une règle oubliée ouvre le réseau à la séance suivante. Les modes restent exclus.

**8. Compaction par paliers (piste D) : lever le non-objectif V1.4 « retrait des anciens résultats d'outils » ?**
*Contexte.* Retirer les anciens résultats d'outils libère des tokens sans appel au modèle, mais casse le préfixe en cache (leçon du module Cache).
*Options.* (a) Oui, proposé dans « Compacter ▾ » ; automatique à 60 % seulement si l'apprenant coche l'option, décochée par défaut. (b) Oui, automatique par défaut. (c) Non.
*Recommandation.* **(a).** Le geste reste visible, et la perte du cache se lit dans la jauge du cache.

**9. Carte du module (P8) et carte qui se remplit (K7, spec « idées en réserve ») ?**
*Contexte.* La piste E (« la carte du harnais met en évidence ce qu'ajoute le module courant ») est voisine de l'idée I-21. La spec `spec-harness-lab-idees-reserve-2026-12`, écrite en parallèle, l'a prise en story K7. Dans K7, une brique apparaît sur la carte quand son premier module est fait, et chaque brique porte `first_module`. P8 et K7 touchent tous deux la carte (`app.js`) et le payload des briques.
*Options.* (a) Garder P8 comme petite extension de K7 : la mention « ajouté par ce module » se lit dans `first_module`, après K7. (b) Retirer P8 : K7 suffit, la carte montre déjà ce qui arrive module par module. (c) Les deux, chacun avec son propre champ : un doublon.
*Recommandation.* **(b).** K7 porte déjà la leçon « ce que le module ajoute ». P8 n'ajouterait qu'un marquage du module courant, de peu de valeur au regard de SM-C2. P8 est écrite selon (a), en dernière vague, avec K7 comme dépendance, pour être retirée sans rien toucher si (b) est retenue.

**10. Un vrai transport A2A (M4) ?**
*Contexte.* M1 à M3 montrent chaque relais au format d'un message A2A, sans réseau, dans le processus. M4 ferait tourner un agent derrière un serveur A2A local sur la boucle locale, comme le serveur MCP du glossaire.
*Options.* (a) Décider après l'essai M0, qui dit si le SDK officiel est sous licence compatible, s'installe sans compilation et parle A2A 1.0. (b) Pas de transport dans ces lots. (c) Le faire d'office.
*Recommandation.* **(a).** M4 ajoute une dépendance (accord d'Anaël) et un processus enfant. Son intérêt pédagogique, voir le protocole sur le fil comme dans l'atelier MCP, n'est réel que si l'essai le confirme.

**11. Le routage mérite-t-il une brique de plus (SM-C2) ?**
*Contexte.* Le panneau compte douze briques. SM-C2 met en garde contre l'ajout de briques pour paraître complet.
*Options.* (a) Une brique « Routage », éteinte par défaut, avec sa carte, son nœud de schéma et son étape d'Orchestration. (b) Un réglage « Modèle : automatique » dans la barre haute, sans carte : moins visible, et il n'explique pas où vit la règle.
*Recommandation.* **(a).** Le choix du modèle selon la tâche est un vrai levier du harnais (E-08), et la brique porte la leçon « où vit la règle ».

**12. Où vont les nouveaux scénarios dans le programme ?**
*Contexte.* Un module dure de 30 à 60 min (`scenarios.py:64`). Le programme passe déjà à neuf modules et 7 h 45, et le lot E le retouche.
*Options.* (a) Les scénarios de L et M dans la liste `transverse`, hors décompte, comme approfondissements ; P9 fait du module « Sous-agent » (45 min) le module « Planifier et déléguer » (60 min), selon la proposition du 2026-10-25. (b) Un module « Choisir le modèle » de plus (+45 min). (c) Tout en transverse, programme inchangé.
*Recommandation.* **(a).** Le programme ne gagne que 15 min, et la planification rejoint le module de délégation, comme prévu en octobre.

**13. Qui passe d'abord : N2 (modèle servi au format chat) ou L2 (cible de modèle par appel) ?**
*Contexte.* Les deux stories modifient la même région du rendu chat et de l'appel au modèle, et toutes deux en séparent « format chat » et « modèle cloud ». Elles appartiennent à deux specs écrites en parallèle.
*Options.* (a) N2 puis L2 : L2 part d'un rendu déjà séparé du cloud et ajoute la cible. (b) L2 puis N2 : N2 hérite des cibles. (c) Une seule story fusionnée : très grosse, et à cheval sur deux specs.
*Recommandation.* **(a).** N2 est plus étroite (un modèle à la fois) et clarifie d'abord ce qui est propre au cloud ; L2 s'appuie dessus. Si les lots N et L ne sont pas dans le même run, la question tombe : le second rebase sur le premier.

## Open Questions

- Version d'A2A à citer : 1.0 selon l'audit (E-01), à confirmer à la source par G4 puis par M0.
- Kev-0.8B (`deferred-work.md`, repéré et non mesuré) : L0 l'ajoute aux candidats si sa carte le permet (licence, type de modèle de décision).
- Julia-1 (retenu par le banc, mais accord sous le taux de base) : L0 réécrit les critères en options courtes et distinctes (entrée ouverte de `deferred-work.md`) avant de le juger de nouveau.
- Le prix des images chez chaque fournisseur déclaré : relu par L8.

## Risques

- **Régression du tour principal (L2).** Le rendu et l'appel au modèle sont le chemin le plus utilisé. Parade : corps figés à l'octet, suite complète en CI, aucun changement de comportement sans cible.
- **Contexte d'un autre modèle mal compté.** Fenêtre, réserve et estimation des tokens diffèrent d'un modèle à l'autre. Parade : la jauge du sous-agent prend la fenêtre de sa cible ; test dédié.
- **Accord faible des routeurs en français** (relevés du 2026-10-03). Parade : L0 juge aussi un juge cloud et une règle écrite. La brique montre la décision et son auteur, jamais une promesse de justesse.
- **Coût de l'équipe en cloud.** Parade : bornes `[team]`, plafond de séance vérifié avant chaque appel, coût par agent affiché.
- **Conflits dans `app_session.py` (15 519 lignes) et `app.js`.** Parade : contrats posés en V0, code de front dans des modules à part, une seule story d'écran Harnais par vague.
- **Petit modèle qui ne planifie pas ou ne délègue pas.** Parade : banc P0 d'abord. Un échec local reste un matériau pédagogique, dit par un avertissement, jamais caché.
