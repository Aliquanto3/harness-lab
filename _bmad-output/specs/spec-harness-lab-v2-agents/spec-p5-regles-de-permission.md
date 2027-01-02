---
title: P5 - Règles de permission, H1 et H5 en table refuser, autoriser, demander
status: review
lot: P
story: P5
date: 2026-12-21
---

# P5 - Règles de permission (fiche avant code, point de contrôle)

## Objectif
Les décisions de H1 (fichier confidentiel) et H5 (validation réseau) viennent d'une table `Outil(motif)` lue dans la carte Hooks ; l'apprenant ajoute ou retire une règle pour la séance seulement (décision 7 (a)). `hook_decided` nomme la règle. Sans ajout, le comportement est celui d'aujourd'hui.

## Règle et évaluation (`src/harness_lab/permissions.py`, pur, sans I/O)
- `Rule(rule_id, effect: deny|allow|ask, tool, pattern, added=False)` ; `tool` = nom exact d'un outil natif, ou `*` (tous les outils du même périmètre). Texte : « Refuser read_file(confidentiel/**) », verbe traduit, motif jamais traduit.
- `evaluate(rules, tool, subject) -> (effect, rule | None)` : groupe refuser d'abord, puis autoriser, puis demander ; dans chaque groupe, première règle qui correspond, dans l'ordre de la table. Refuser l'emporte donc toujours.
- Aucune règle ne correspond : outil de chemin, autoriser (H1 actuel, « allowed ») ; outil réseau, **demander** (retirer une règle ne doit jamais ouvrir le réseau). Décision `rule_id = None`, texte « par défaut ».
- Périmètres : outil `reads_local_path` jugé par H1, outil `network` jugé par H5. Une règle sur un autre outil (MCP, `delegate`...) est refusée avec sa raison. `ask` n'est valable que sur un outil réseau (il faut l'aperçu). Les interrupteurs H1 et H5 gardent leur sens : H1 éteint, aucune règle de chemin n'est jouée.
- Sujet comparé, calculé par le hook (pas par `evaluate`) :
  - chemin : `demo_relative(path)` actuel, donc après `resolve()` (`..` et liens suivis jusqu'à la cible réelle, chemin absolu, lecteur ou UNC rejeté avant tout accès), en `/`, comparé en casefold. Glob par segment : `*` et `?` dans un segment, `**` sur plusieurs segments. `confidentiel/**` couvre aussi le dossier lui-même (comme H1).
  - réseau : `host(url)` de l'aperçu (parseur de `httpx`, minuscules, punycode, sans port ni identifiants) puis `/chemin`. Motif `hôte[/glob]` : `fr.wikipedia.org/*`, `*.wikipedia.org`, `*`. `fr.wikipedia.org.evil.com` et `evil.com/fr.wikipedia.org` ne correspondent pas.
  - argument absent, non texte, hors dossier, aperçu en `ToolError` : aucun sujet ; H1 ne décide rien (comme aujourd'hui), H5 ne décide rien (comme aujourd'hui).
- Motif mal formé, refusé avec sa raison écrite : vide, absolu, `..`, `\` (normalisé avant contrôle ? voir Q3), plus de 200 caractères, caractères de contrôle, schéma (`https://`) dans un motif réseau.

## H1 et H5 après P5
`guard` et `ask` restent les fonctions de `DEMO_HOOKS` (mêmes ids, mêmes points) ; elles lisent la table dans `HookContext.permission_rules` (nouveau champ, défaut = règles fournies) et appellent `evaluate`. `block` reprend `hooks.h1.blocked`, `ask_human` reprend `hooks.h5.ask` et l'aperçu ; `allow` d'une règle réseau ne demande rien. Règles fournies : `Refuser read_file(confidentiel/**)` et `Demander *(*)` (réseau). Preuve d'inchangé : `test_hooks.py` sans retouche des attentes (seulement `rule_text` en plus), `test_agent_cases_provided.py` (`h1_bloque_confidentiel`, `h5_refuse_sans_rappel` au faux moteur), `test_security_page.py`, `test_security_landmarks.py`.

## « Demander »
Inchangé : l'apprenant répond dans le panneau de validation H5 (`_await_human`) ; pas de délai (AD-13), arrêt du tour = `cancelled`, refus = rien n'est envoyé. « Autoriser et ne plus demander » garde son sens (tour en cours).

## Où vit la table
- Règles fournies dans `content/permissions.yaml` (règles + textes fr) ; surcouches `content/i18n/{en,de}/permissions.yaml` pour les textes seulement (verbes, aide, raisons). Pas de `harness-lab.toml`, pas de `settings.json` (décision 7).
- Table invalide (YAML illisible, règle mal formée) : jamais d'exception au démarrage ; repli sur la constante `PROVIDED_RULES` de `permissions.py`, raison écrite au journal (`logging.warning`) et sur la carte (`BrickOption.note_text` ou équivalent). Un test garde le YAML égal à la constante.
- Table de la séance dans `AppSession` (`_permission_rules`), rendue aux règles fournies par la réinitialisation ; prise au tour suivant (le tour en cours garde sa copie).
- `POST /api/intentions/permission_rule {op: add|remove, rule: {effect, tool, pattern} | rule_id}` : classe (a) ; 422 `{reason_text}` si mal formée, doublon ou plus de 20 règles ajoutées ; `remove` d'une règle fournie refusé (Q1).

## Événements (contrat L1, aucun nouveau kind)
`hook_decided.rule_id` / `rule_text` remplis quand une règle décide, `None` par défaut. `BrickState.permission_rules: list[PermissionRuleRow]` pour la brique `hooks`, dans l'ordre refuser, autoriser, demander. Rien d'autre au catalogue.

## Carte Hooks (`static/permissions.js`, accroche dans `app.js`)
Tableau en trois groupes titrés, chaque ligne avec son texte et, si ajoutée, un bouton « Retirer » ; formulaire effet, outil (liste fermée des outils des deux périmètres), motif ; raison de refus affichée en clair sous le champ ; phrase « Règles de la séance : la réinitialisation rend les règles fournies ». Le journal affiche la règle qui a décidé.

## Textes
Clés sous `hooks.permissions.*` (`messages.yaml`) et `permissions.*` (`ui.yaml`), fr, en (Deny/Allow/Ask), de (Ablehnen/Erlauben/Nachfragen) ; glossaire si « règle de permission » y entre.

## Tests
- `tests/test_permissions.py` : ordre des groupes, première règle par groupe, défauts (chemin, réseau), casse, `**` et dossier lui-même, `..` et absolu refusés, lien vers `confidentiel/` (`tmp_path`, saut si le lien est refusé par l'OS), argument absent, hôtes piégés, port, punycode, motif mal formé et sa raison exacte, YAML = constante, YAML invalide = repli.
- Garde-fous : `test_hooks`, `test_security_page`, `test_security_landmarks`, `test_bricks`, `test_net_guard`, `test_agent_cases_provided`, textes (`test_i18n`...). Intention et réinitialisation dans un test de session ou `test_web` existant.
- E2E : `hooks`, `h5`, `security_page`, `security_module` (+ ajout et retrait d'une règle dans `s_hooks`).

## Fichiers
`permissions.py` (neuf), `hooks.py`, `session/app_session.py`, `web/app.py`, `static/permissions.js` (neuf), `app.js` (accroche), `content/permissions.yaml` + surcouches, `messages.yaml`/`ui.yaml` + surcouches, `tests/test_permissions.py`, `tools/e2e/run_e2e.py`, `changes/P5.md`.

## Questions ouvertes
1. Les règles fournies peuvent-elles être retirées dans la séance ? Proposé : non (sinon H1 disparaît d'un clic ; éteindre H1 existe déjà).
2. Défaut réseau sans règle = demander (proposé) ou autoriser ?
3. Motifs : glob par segment avec `**` (proposé) ou `fnmatch` simple ; `\` normalisé en `/` ou refusé ?
4. `Refuser` sur un outil réseau (bloquer un hôte sans demander) : permis (proposé), ce qui fait bloquer H5.
5. Garder `ask` limité au réseau, ou permettre « Demander read_file(...) » (il faudrait un aperçu de lecture) ?
6. Les règles s'appliquent-elles aux sous-agents (`sub{n}`) ? Proposé : oui, même table, comme H1 et H5 aujourd'hui.

## Décisions de relecture (orchestrateur, 2026-12-21)
1. Motifs : `**` traverse les segments, `*` non ; un motif réseau sans `/` vaut l'hôte seul (tous ses chemins) ; casefold des deux côtés ; `\` refusé à la saisie avec sa raison (pas normalisé).
2. Confidentiel : `read_file("")`, `confidentiel/..` et le message « fichier absent » ne nomment plus aucun fichier qu'une règle de refus couvre (défaut antérieur corrigé ici).
3. Redirections : la décision s'applique à chaque saut ; un « Autoriser » sur un hôte ne laisse pas passer sans validation un saut vers un autre hôte. La liste `[net]` (et celle de `fetch_page`) reste en dessous de tout.
4. Un outil réseau sans aperçu est refusé dès sa déclaration (`ToolSpec`), pour que « réseau = demander » tienne toujours.
5. Une règle fournie qui vise un outil inexistant ou le mauvais périmètre est signalée (raison écrite, repli sur `PROVIDED_RULES`).
6. Le tour reçoit le tuple figé des règles dans `build_turn_state`, jamais une lecture en direct.
7. `host()` vide : `ask_human`, jamais `allow`.
8. Pas de mock de module interne : le dossier de démonstration (lien vers `confidentiel/`) et le fichier de la table passent par un paramètre.
9. Refus réseau : texte propre à H5 (`hooks.h5.denied`), fr, en, de.
10. Motif saisi rendu en `textContent` partout (carte, journal).
- Q1 : non, une règle fournie ne se retire pas (l'interrupteur de H1 existe). **Choix produit à faire confirmer par Anaël.** Q2 : demander. Q3 : voir 1. Q4 : oui, avec le texte de H5. Q5 : « demander » reste limité au réseau. Q6 : oui, sous-agents couverts (test).

## Réalisation (écarts à la fiche ci-dessus)
- **`hôte/*` final** : pour que l'acceptation 2 (`fetch_page(fr.wikipedia.org/*)`) marche telle qu'écrite avec des pages `/wiki/X`, un `*` qui termine le chemin d'un motif réseau couvre tout le reste du chemin (comme `/**`). Ailleurs, `*` reste dans son segment. Seule exception à la décision 1 : à confirmer.
- `*` à la place de l'outil vise les outils réseau seulement ; une règle de chemin nomme son outil (`read_file`).
- Le port n'est pas comparé (`fr.wikipedia.org` couvre `:8443`) : les listes d'hôtes restent le plancher.
- `content/permissions.yaml` ne porte que les règles, sans texte visible : pas de surcouche en, de. Les verbes, défauts et raisons vivent dans `messages.yaml` (`hooks.permissions.*`) et la carte dans `ui.yaml` (`main.permissions.*`).
- Saisie : un seul champ `Outil(motif)` et un choix d'effet ; l'intention prend `{op: add, effect, rule: "fetch_page(…)"}` ou `{op: remove, rule: <rule_id>}` ; 422 avec la raison en clair, 404 pour un identifiant inconnu.
- Sans règle, `rule_id` vaut `None`, mais `rule_text` porte le défaut écrit (« Aucune règle : demander (par défaut) »).
- Saut de redirection : refuser l'arrête ; demander l'arrête vers un autre hôte que celui de la requête (personne ne peut répondre au milieu d'un appel) et le laisse passer sur le même hôte ; autoriser le laisse passer. Jugé seulement avec H5 actif ; les serveurs MCP publics ne sont pas concernés (leur client suit ses propres sauts).
- Masquage du listing : seulement avec H1 actif dans l'appel (H1 éteint, le dossier se lit, il se liste).
- « Annuler » d'une réinitialisation rend aussi les règles ajoutées (`undo.ATTRS`).
- Les cas d'agent et les scénarios gardent la table de la séance ; seule la réinitialisation rend les règles fournies.

## Reports
- Le test du lien symbolique se saute sous Windows sans droit de création de liens ; il joue sous Linux et macOS en CI.
- Rejouer les sauts de redirection d'un serveur MCP public par les règles : hors périmètre.

## Revue

### Passe 1 (2026-12-21, SHA revu 19fd2f71, CI absente)
Branche rebasée sur origin/main (1111eba9), sans conflit ; 2 commits conservés. CI de branche : déclenchée par les PR seulement, aucune PR ouverte (état « absente » ; le test du lien symbolique tourne dans la matrice `ubuntu-latest` dès la PR).
- Important, medium, second avis n° 5 : corrigé. Un outil MCP public (réseau, avec aperçu) entrait dans le périmètre « network » : une règle `search(api.github.com)` était acceptée et `Autoriser *(*)` laissait partir un appel MCP (GitHub, jeton compris) sans validation, alors que la fiche refuse les règles sur MCP. `_permission_scopes` écarte les outils MCP et H5 demande toujours pour eux, comme avant P5 (`test_an_mcp_tool_always_asks_whatever_the_rules`).
- Rejeté (contradiction de la fiche tranchée), medium, second avis n° 1 : sur main, un saut de redirection vers un autre hôte listé partait sans validation. L'objectif dit « comportement d'aujourd'hui », la décision 3 et la réalisation disent « refusé vers un autre hôte ». Choix le plus sûr retenu : avec les règles fournies, un saut vers un autre hôte que celui validé dans l'aperçu est refusé (H5 actif seulement ; même hôte, il passe). Écart assumé à « comportement d'aujourd'hui », figé par `test_an_approval_does_not_carry_a_redirect_to_another_listed_host`.
- Nit, low, second avis n° 2 : corrigé. `_match_segments` en retour arrière exponentiel (8 `**`, 24 segments : 4,8 s) ; remplacé par une programmation dynamique, `**` consécutifs fusionnés (`test_many_double_stars_are_matched_in_bounded_time`, moins de 1 s, ici quelques ms).
- Nit, low, second avis n° 3 : corrigé. `httpx.URL(...).host` lève une erreur IDNA (sous-classe de `ValueError`) au décodage de `xn--a.com` : `network_subject` rend `None`, `hooks.host` rend l'adresse brute, `check_page_url` refuse l'adresse (avant : exception non prévue dans H5 et l'aperçu de `fetch_page`, en partie antérieure à P5).
- Nit, low, second avis n° 4 : corrigé (texte). Limite de conception : un motif réseau compare l'hôte et le chemin, sans la requête ; un refus de page est contourné par une autre adresse de la même page (`/w/index.php?title=…`, `;a`, redirection interne). Écrit sur la carte (`main.permissions.network`, fr, en, de) : pour écarter un site, refuser l'hôte entier ; les listes `[net]` restent la vraie barrière.
- Nit, low, second avis n° 6 : corrigé. Une règle de plus de 400 caractères donnait un 422 de pydantic (« HTTP 422 » à l'écran) ; la borne de l'intention passe à 4000 et `parse_rule` refuse au-delà de 400 caractères avec la raison « Motif trop long » (`test_a_rule_text_beyond_the_bound_is_refused_with_its_reason`).
- Rejeté, low, second avis n° 7 : le test du lien symbolique n'est sauté que sur `OSError` ; la matrice CI comprend `ubuntu-latest`, où la création de lien réussit : il y joue.
- Non tranchés ici (points d'Anaël) : Q1 (règle fournie non retirable) et l'exception du `*` final d'un chemin réseau.
- Tests de la passe : 11 fichiers ciblés (445 réussis, 1 sauté : le lien symbolique sous Windows), garde-fous de textes et `test_mcp*` (verts après correction des guillemets en, de) ; E2E `hooks`, `h5`, `security_page`, `security_module` : verts, `security_module` rejoué une fois (échec ponctuel de la page Sécurité « deux sur trois », vert au second passage, hors des fichiers de P5) ; captures restaurées.

### Passe 2 (2026-12-21, SHA revu 9786e476, CI absente)
Passe ciblée sur les correctifs de la passe 1 ; aucune PR de CI de branche pour ce SHA (état « absente »). Aucun défaut Important.
- Vérifié, outils MCP : `_permission_scopes` écarte `is_mcp` (local et public) ; H5 demande toujours pour eux (`hooks.ask`), `parse_rule` refuse `search(...)` et une règle `*` ou `fetch_page(*)` ne les atteint pas (`test_an_mcp_tool_always_asks_whatever_the_rules`). Les seuls outils réseau avec aperçu hors MCP restent dans le périmètre.
- Vérifié, `_match_segments` : comparé à l'ancienne version récursive sur 20000 cas tirés au hasard (`**`, `*`, `?`, `a*`, 0 à 5 segments) : résultats identiques ; `**` traverse, `*` reste dans un segment, `*` final réseau devenu `**` ; borne de temps testée.
- Vérifié, hôte IDNA invalide : `network_subject` rend `None`, H5 demande même avec `Autoriser fetch_page(*)` (`test_an_invalid_idna_host_has_no_subject`).
- Vérifié, règle trop longue : refusée avec « Motif trop long : 200 caractères au plus. » ; redirection vers un autre hôte refusée et figée (`test_an_approval_does_not_carry_a_redirect_to_another_listed_host`).
- Nit, low : une règle de plus de 4000 caractères (borne pydantic de l'intention) donne encore un 422 brut. Non corrigé : hors usage de l'interface (le champ de saisie est borné bien avant), aucune conséquence de sécurité.
- Tests : 8 fichiers ciblés, 488 réussis, 1 sauté (lien symbolique sous Windows). Pas d'E2E (front inchangé).
