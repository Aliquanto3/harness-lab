---
title: 'L3 : sous-agent sur un autre modèle (séance, intention et schéma)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

Le sous-agent tourne sur le même modèle que l'agent principal (défaut), sur un modèle cloud déclaré avec clé, ou sur un modèle local quand l'agent principal est cloud. Le serveur calcule les choix et leurs raisons ; l'écran est L4. Fiche L3 de `spec-harness-lab-v2-agents`, contrat § 1 à 4, et points reçus de la revue de L2.

## Comportement

| Point | Règle |
|---|---|
| Intention | `POST /api/intentions/subagent_model {target_id, confirmed}`, classe (b), en `idle` seulement. Refus 409 `{detail, reason}`, `reason` étant la dernière partie de la clé (`unconfirmed`, `no_key`, `two_local`…), `memory`, `unavailable` ou `busy` (hors `idle`) ; cible inconnue : 404. Rien ne change après un refus |
| Confirmation | Gardée dans la séance, par modèle ; choisir ce modèle comme modèle principal (`acknowledged`) vaut confirmation. Contrôlée au choix et à chaque délégation |
| Réglage | `[subagent] model = "same"`, remplacé par `subagent.model` de `settings.json`, écrit au choix (après chargement réussi pour un modèle local) |
| Modèle local | Chargé au choix, dans le créneau génératif, sur le thread de travail, en `model_load` ; budget contrôlé avant, refus chiffré. Ses `model_load_*` portent `brick = subagent`. Rechargé quand un modèle cloud en remplace un autre. Si un second modèle local échoue ou est arrêté, le premier est rechargé (`restored`, `cancelled`) ; à défaut, il reste la cible, non chargé : raison dans `note_text`, délégation refusée, rien n'est envoyé |
| Agent principal local | La cible locale revient à « même modèle », raison dans `note_text` de la brique. Le choix est mis de côté : il redevient la cible, et se recharge, quand l'agent principal repasse sur un modèle cloud, sauf autre choix entre-temps |
| Cible indisponible | La délégation échoue avec sa raison, sans repli. Un réglage illisible ou un modèle disparu reste la cible, avec la raison `unknown` |
| Réinitialisation | Retour au réglage (`settings.json`, sinon `harness-lab.toml`), pas à « même modèle » d'office. Comme pour l'agent principal, le modèle cloud encore en service n'est pas confirmé de nouveau ; celui que la réinitialisation ramène à la place d'un autre l'est |
| Relecture | La cible cloud est relue dans la configuration à chaque usage ; `/api/state` et les routes de clé, de prix et de liste renvoient `bricks_changed` si un choix change |
| Trace | `subagent_started.model` (absent = même modèle) ; l'export OTel reçoit un span `invoke_agent` par sous-agent, à son modèle, parent de ses appels (ils n'étaient pas exportés) ; nœud `core.model_sub` selon l'hébergement de la cible |
| Exécution de cas d'agent | Garde la cible de la séance ; `Run.subagent_model` l'enregistre |

## Écart assumé

FR-43 reprend un choix mémorisé sans avertissement. Ici, une cible cloud reprise d'un réglage attend une confirmation dans la séance : la délégation échoue avec `unconfirmed` d'ici là (consigne de l'orchestrateur, « aucun contenu vers le cloud sans confirmation dans la séance »).

## Reports

- L4 : sélecteur, avertissement, nom du modèle dans Orchestration et au schéma ; textes « même modèle » de `content/bricks/subagent.yaml` et `main.arch.sub_robot`.
- Fenêtre d'un sous-agent local : celle réglée à son chargement ; un changement de fenêtre sous un agent principal cloud ne le recharge pas.
- `trace/tree.py` ne lit que l'atelier RAG, sans sous-agent : rien à y changer.

## Tests

`tests/test_subagent_target.py` : faux moteur local, adaptateurs cloud réels sur `httpx.MockTransport`.

## Revue

### Passe 1 (2027-01-02, SHA revu 5a0c1389, CI verte)

- Important · medium · second avis 1 · corrigé : un second modèle local en échec ou arrêté laissait le premier choisi mais déchargé. Le premier est rechargé dans le budget (`restored`, `cancelled`) ; à défaut, retour à « même modèle », la raison disant que la lecture part vers le modèle cloud de l'agent principal. Quatre tests.
- Important · medium · second avis 2 · corrigé : règle de l'agent principal, un modèle cloud encore en service après « Réinitialiser » n'est pas confirmé de nouveau, tout passage à un autre modèle cloud l'est. Le sous-agent ne la suivait pas quand la réinitialisation ramenait un modèle confirmé plus tôt (choix suivant non enregistré) ; la confirmation est maintenant redemandée. Un test.
- Nit · low · second avis 3 · corrigé : le 409 hors `idle` porte `reason: "busy"`.
- Nit · low · second avis 4 · rejeté : `target_id` nomme le modèle confirmé, et la configuration d'un identifiant ne change pas pendant la séance ; un onglet périmé ne peut pas confirmer un autre modèle que celui affiché. `consent_id` n'est pas nécessaire à L4 tant que l'avertissement ne montre que le modèle.
- Nit · low · second avis 5 · corrigé en partie : l'échec d'écriture du réglage vient d'un vrai `settings.json` illisible, plus d'un double de `config.merge_setting`. Restent `local_candidates` et `probe_local` (points d'injection de la séance) et un `_subagent_setting` posé à la main.
- Nit · low · revue · corrigé : l'export OTel avec `capture_content` n'était pas testé. Vérifié : texte du sous-agent sous son propre span, jamais dans la réponse du tour ; tokens sur les seuls spans `chat`, aucun coût exporté.
- Nit · low · revue · reporté (L4) : `llm.js` et la barre du haut traitent les `model_load_*` du sous-agent (`brick = subagent`) comme ceux de l'agent principal, et un refus propre au sous-agent (`no_tools`) s'affiche comme un échec de chargement sur la page Modèles.
- Nit · low · revue · conservé : quand l'agent principal passe d'un modèle cloud à un autre et que le modèle local du sous-agent ne se recharge pas, la cible reste, avec sa raison, et la délégation échoue. Revenir à « même modèle » enverrait au cloud ce que l'apprenant gardait sur le poste.
- Changement du modèle principal pendant une délégation : refusé hors `idle`, comme celui du sous-agent ; la cible est lue une fois au début de la délégation. Aucun défaut.
- Complexité : 0 constat (choix calculés en 1,2 ms pour 11 modèles cloud).

### Passe 2 (2027-01-02, SHA revu 022354d4, CI verte)

Règle de l'orchestrateur : un modèle local choisi pour le sous-agent ne devient jamais de lui-même le modèle cloud de l'agent principal. Ni la fiche ni une décision écrite ne dit le contraire ; la fiche ne demande « même modèle » que sous un agent principal local.

- Important · medium · orchestrateur · corrigé : B en échec ou arrêté et A non rechargé, la cible repassait à « même modèle », donc au cloud. A reste la cible, avec sa raison ; la délégation échoue, rien n'est envoyé. Un test par cas (échec, arrêt, budget, passage d'un cloud à un autre).
- Important · medium · revue · corrigé : cloud, puis local, puis cloud de nouveau, la cible restait « même modèle » et le sous-agent lisait dans le cloud, même lors du retour automatique E119, sans aucun clic. Le choix local mis de côté est repris. Quatre tests.
- Nit · low · revue · corrigé : « Annuler » après « Réinitialiser » laissait la raison d'une autre cible ; la raison et le choix mis de côté sont restaurés avec la cible.
- Nit · low · revue · corrigé : `test_a_failed_local_sub_agent_never_reloads_the_main_model` construisait mal `UnsupportedArchitecture` et levait un `TypeError` ; il exerce maintenant le refus d'architecture.
- Rechargement de A (passe 1) : mémoire rendue avant, budget contrôlé, événements `model_load_*` appariés, état `idle` en fin. Aucun défaut.
- Confirmation cloud : redemandée quand « Réinitialiser » ramène un autre modèle, échec d'enregistrement compris. « Annuler » rend le choix confirmé juste avant dans la séance, sans nouvel avertissement : conservé, la confirmation vaut pour la séance.
- Fusion de `main` : bases de `AppSession` sans nom commun entre `CloudRag` et `SubagentModel`, route de clé appelant les deux mises à jour, aucun envoi d'embedding par le chargement du sous-agent. Aucun défaut.
- Complexité : 0 constat.

### Passe 3 (2027-01-02, SHA revu d6a742fc, fusion de `main` sur 0253a992 ; CI verte sur 022354d4, en file sur 0253a992)

Delta 022354d4..0253a992, choix local mis de côté.

- Important · low · revue · corrigé : le modèle local de l'agent principal, choisi par son nom (`local:…`) pour le sous-agent, était enregistré comme « même modèle » et effaçait le choix mis de côté ; le sous-agent lisait ensuite dans le cloud dès que l'agent principal y passait. Il est maintenant gardé comme choix local mis de côté, et dans `settings.json`. Atteignable par l'API seulement : ce modèle n'est pas dans `target_choices`. Un test.
- Nit · low · revue · reporté (L4) : le modèle mis de côté n'est pas un champ de la carte ; `target_id` vaut `active` et `note_text` dit le retour, sans dire que le choix local reviendra. Choisir « même modèle » l'efface : L4 doit laisser ce choix cliquable quand il est déjà coché.
- Nit · low · revue · conservé : si le retour automatique E119 échoue, aucun modèle n'est actif, mais `note_text` dit encore que l'agent principal est local. Aucune délégation possible ; le choix revient au modèle cloud suivant.
- Nit · low · revue · conservé : « Réinitialiser » propose « Annuler » quand seule la raison d'un rechargement manqué a changé.
- Vérifié sans défaut, en exécutant : sept changements de modèle de suite, scénario, réinitialisation et annulation, annulation refusée après E119, modèle servi disparu, retour E119 en échec, budget dépassé. Sans cible choisie, `_follow_main_model` ne fait rien.
- Complexité : 0 constat.
