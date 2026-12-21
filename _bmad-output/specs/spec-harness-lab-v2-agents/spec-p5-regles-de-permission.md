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
