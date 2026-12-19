---
title: 'E2 : démarrer sans attendre le test des modèles locaux'
type: 'bugfix'
created: '2026-12-19'
status: 'review'
route: ''
review_loop_iteration: 0
---

# E2 — Démarrer sans attendre le test des modèles locaux

Retour de recette du 2026-12-19. Le choix enregistré est le modèle cloud Mistral. Pourtant, le harnais reste « Diagnostic de démarrage en cours » tant que les 30 fichiers locaux ne sont pas testés, puis attend encore le contrôle réseau, jusqu'à 3 s.

## Constat dans le code
- `cli._run_diagnostic_then_boot` appelle `DiagnosticSession.run()`, puis `hand_to(app_session, result, launch=True)`.
- `run()` enchaîne `check_memory`, `check_model`, `check_network` et `check_port`.
- `_check_model_locked` appelle `_discover(..., report_progress=True)`, qui fait la découverte **et** les tests, avant même de regarder `selected_cloud`, `selected_server` ou `selected_model_path`.
- `check_model` tient `self._lock` pendant tous les tests. `select_model`, `select_server`, `select_cloud` et `search_more` prennent ce même verrou.

## Objectif
Quand le choix enregistré peut être repris sans tester d'autres fichiers, le harnais démarre tout de suite. La découverte complète, les tests des fichiers et le contrôle réseau continuent ensuite en arrière-plan.

## Comportement attendu
1. `run()` fait d'abord `check_memory` et `check_port`, puis une **décision rapide** :
   - **choix cloud enregistré** valide (`_saved_cloud()` sans raison) : remis tout de suite, sans aucune découverte ;
   - **choix fichier enregistré** : remis tout de suite si le fichier existe, si `probe.probed_entry` et `probe.measured` sont vrais et s'il n'a pas d'échec retenu ;
   - **choix serveur enregistré** : remis tout de suite s'il figure dans une découverte **sans test** (la liste Ollama ou llama-server est locale et rapide) et qu'il n'est pas spécialisé.
   - Dans ces trois cas, `run()` renvoie un `DiagnosticResult(ready=True, …)` avec les candidats connus à ce moment, éventuellement vides. Le contrôle « model » est émis comme aujourd'hui.
2. Sinon (premier lancement, aucun choix, ou choix qui demande un test), le comportement reste celui d'aujourd'hui : les tests passent avant la décision, puis le contrôle réseau.
3. Après `hand_to`, une **phase de fond** sur le même fil :
   - la découverte complète et les tests restants, avec `diagnostic_progress` comme aujourd'hui, pour que la page Modèles garde sa barre ;
   - puis `check_network`.
   - `last_result.candidates` est rafraîchi sans changer `ready`, le modèle choisi ni `blocking_checks`, comme le fait déjà `search_more`.
4. Pendant la phase de fond, un changement de modèle par l'interface (`select_*`, `search_more`) **n'attend pas** la fin de tous les tests :
   - les tests se font hors de `self._lock` ;
   - le verrou ne sert qu'à publier les résultats ;
   - un fichier choisi pendant la phase de fond est testé par son propre chemin de sélection, comme aujourd'hui.
   - Un même fichier ne doit pas finir « incompatible » à tort parce que deux tests se croisent. S'il est testé deux fois en parallèle, c'est acceptable ; le dire en commentaire.
5. `_open_browser` reçoit le résultat plus tôt : il ouvre `/` dès qu'il est prêt.

## Contraintes (ne bougent pas)
- AD-16 : aucune exception ne tue le fil ; une erreur de la phase de fond passe par `_handle_unexpected` sans changer le modèle remis.
- AD-21 : aucun appel réseau pour reprendre un choix cloud.
- Le cache des tests (`probed_models`, `failed_probes` dans settings.json) et ses règles restent les mêmes : un échec transitoire n'est jamais retenu.
- Ordre et contenu des événements `diagnostic_check` : seul l'ordre change (le réseau après le modèle, le port avant). Aucun texte nouveau, sauf s'il est indispensable ; dans ce cas, en fr, en et de.
- Pas de changement du front, sauf si la page Modèles cesse de se rafraîchir à la fin des tests de fond. Dans ce cas, réutiliser le mécanisme existant de `diagnostic_progress`.

## Critères d'acceptation
- **Étant donné** un choix cloud enregistré valide et des fichiers locaux jamais testés, **quand** `run()` est appelé, **alors** il renvoie `ready=True` avec le modèle cloud avant tout test de fichier (test : un `_probe_candidate` factice qui compte ses appels et en fait 0 avant le retour), et les tests se font dans la phase de fond.
- **Étant donné** un fichier enregistré déjà mesuré, **quand** `run()` est appelé, **alors** il est remis sans tester les autres fichiers.
- **Étant donné** aucun choix enregistré, **quand** `run()` est appelé, **alors** le comportement et les résultats d'aujourd'hui restent identiques (tests existants verts).
- **Étant donné** une phase de fond en cours (test factice bloqué sur un `threading.Event`), **quand** `select_cloud` ou `select_model` d'un fichier déjà mesuré est appelé, **alors** l'appel revient sans attendre la fin de la phase.
- **Étant donné** une phase de fond terminée, **alors** `last_result.candidates` contient tous les candidats, et `ready` comme le modèle remis sont inchangés.

## Tests à réaligner
- `tests/test_cli_diagnostic.py` et `tests/test_cli_launch.py` (ordre des contrôles, `_run_diagnostic_then_boot`).
- Tests du diagnostic qui supposent `run()` complet au retour.
- E2E : scénario `diagnostic` (`tools/e2e/run_e2e.py`), si l'ordre des contrôles y est vérifié.

## Réalisation (2026-12-19)
- `run()` : mémoire, port, puis `_resume_saved` (décision rapide sous le verrou) ; sinon `check_model` puis `check_network` comme avant.
- `finish_launch()` (public), appelée par `cli._run_diagnostic_then_boot` après `hand_to` : découverte (`_discover(..., plan_only=…)`), tests hors du verrou, publication sous le verrou (`dataclasses.replace` du dernier résultat, seuls les candidats changent), dernier `diagnostic_progress{total, total}` après la publication, puis `check_network`.
- `DiagnosticSession.searching` : vrai pendant la phase de fond ; `/api/diagnostic.searching` le reprend, la page Modèles garde sa barre.
- Front (une ligne, `diagnostic.html`) : un `diagnostic_progress` final (`done >= total`) relit `/api/diagnostic`. Sans elle, la page ne voyait pas les candidats publiés (elle ne relit qu'au contrôle « model »).
- Croisement d'un test de fond et du test d'un fichier choisi pendant la phase : le fichier peut être testé deux fois ; à la publication, un succès enregistré entre-temps (`probe.measured`) l'emporte sur l'échec du fond, et un échec trouvé entre-temps est gardé (comme `search_more`).

## Reports
- Un plantage natif d'un test causé par le chargement simultané du même fichier (double test) reste retenu comme échec (`failed_probes`), comme avant E2 pour tout plantage natif.
- Deux écritures simultanées de `probed_models` (test de fond et test d'un choix) peuvent perdre une entrée : le fichier est alors retesté au lancement suivant.

## Revue

### Passe 1 (2026-12-19, SHA revu eacb7f59, CI absente : branche non poussée, consigne de l'orchestrateur)
Base `origin/main` bd780094 à jour, rebase inutile. Tests ciblés (4 fichiers) verts, contrôle rapide vert ; le test `model` (vrai GGUF) n'est pas joué.
- **Important**, medium, second avis n° 1, corrigé : la phase de fond testait les autres fichiers pendant le chargement du modèle local remis (`hand_to` rend la main tout de suite). Sur 16 Go, un test pouvait finir en « transitoire mémoire » et marquer le fichier incompatible à tort, ou gêner le chargement du modèle choisi. Correctif en deux parties. D'abord, `finish_launch` attend la fin du chargement local de lancement (`_launch_boot`, ni pour le cloud ni pour un serveur seul). Ensuite, pendant la phase de fond (marqueur propre au fil, `threading.local`), un résultat transitoire laisse le fichier « found », sans test ni erreur : il sera testé au moment où on le choisira. Ailleurs, rien ne change. Tests : `test_a_transient_background_probe_leaves_the_file_found`, `test_the_background_search_waits_for_a_local_launch_load[file|cloud]`.
- **Pre-existing**, low, second avis n° 2, reporté : `search_more` reconstruit `DiagnosticResult` sans `model_path`, `cloud_model`, `server` ni `hot`. C'était déjà le cas après chaque lancement. Seuls `ready`, `blocking_checks` et `candidates` de `last_result` sont lus (`/api/diagnostic`), donc il n'y a pas d'effet visible ; `_search_in_background` (`replace`) n'ajoute pas de perte.
- **Nit**, low, second avis n° 3, rejeté : `_resume_saved_locked` fait une découverte sans test sous `self._lock`, au démarrage. Avant E2, la découverte **et** tous les tests se faisaient sous ce verrou : c'est strictement mieux.
- **Nit**, low, second avis n° 4, rejeté : un candidat « found » non testé après une erreur de fond est l'état que laisse déjà `search_more`. La sélection le teste (`probe_path`).
- **Nit**, low, second avis n° 5, corrigé : `cli._run_diagnostic_then_boot` appelle `finish_launch` dans un `finally`, ce qui remet `searching` à faux même si `hand_to` lève.
- **Nit**, low, second avis n° 6, rejeté : le scénario E2E simule son propre flux de contrôles, et le front ne dépend pas de leur ordre. Attendre la phase de fond avant le contrôle réseau est conforme à la spec.
- **Nit**, low, revue, reporté : le pic de mémoire (`rss_bytes`) d'un test de fond est mesuré à côté du modèle chargé. Sous pression mémoire, Windows peut réduire l'ensemble de travail et sous-estimer ce pic. À vérifier en recette sur le PC de 16 Go : comparer `probed_models[...].rss_bytes` d'un même fichier testé au lancement (avant E2) et en phase de fond.
- Complexité : 0 constat (`_merged` en O(n) par dictionnaire, une seule publication).

### Passe 2 (2026-12-19, SHA revu 4cc66778, CI verte)
Relu : le correctif 4cc66778 seul (`git diff eacb7f59..HEAD`). Base `origin/main` à jour. CI run 50475508922 verte, tests ciblés verts (179, trois fichiers). Mutants tués : le garde `_background.on` retiré fait échouer `test_a_transient_background_probe_leaves_the_file_found`, l'attente `boot.result()` retirée fait échouer `test_the_background_search_waits_for_a_local_launch_load[file]`.
- Attente du chargement, examinée, aucun constat : le futur vient de l'exécuteur à un fil, et `_boot`/`_load` se termine toujours (`ok`, `restored`, `cancelled` sur « Arrêter », ou `error`). L'exception, `CancelledError` comprise si `close` annule le futur avant qu'il démarre, est avalée. Pendant `model_load`, un changement de modèle à chaud est refusé (`switch_model` : `state != "idle"`), et `_launch_boot` n'est écrit que par `hand_to(launch=True)`, sur le fil du CLI.
- Marqueur `threading.local`, examiné, aucun constat : il est posé et retiré (`finally`) sur le seul fil de `_run_diagnostic_then_boot`. Les sélections (`probe_path`, `select_*`) passent par d'autres fils (requêtes HTTP, worker de session) et gardent donc le comportement d'avant E2.
- **Nit**, low, revue, rejeté : l'attente n'a pas de délai maximal. Un chargement llama.cpp bloqué bloquerait déjà toute l'application ; un délai ferait revenir la course mémoire que le correctif supprime.
- Complexité : 0 constat.
