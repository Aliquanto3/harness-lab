---
title: 'U6 : Tout installer dès le début'
type: 'feature'
created: '2026-12-31'
status: 'review'
---

# U6. Tout installer dès le début

Source : `_bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md`, section U6 et décision D2. Risque : écrit dans l'environnement Python et télécharge plusieurs Go. Dépend de U4 (onglet Modèles).

## Existant à réemployer
- `extras.EXTRAS_MB` (six extras, liste fermée), `extras.run_install` (un `uv sync --inexact`, marqueur d'interruption, `InstallStopped`), `load_error`.
- `AppSession.install_extra` / `_run_install_extra` (un extra, état `download`, sans « Arrêter »), `_extra_missing`, `_install_offer`.
- `AppSession.download_all` / `_run_download_all` et `session/download_batch.py` : file des modèles, licences exclues, espace disque, arrêt. Son registre ne contient ni le modèle témoin (`llm_witness`), ni les modèles plus grands de l'Atelier LLM (`llm_layers:<id>`), ni aucun modèle de conversation.
- `DiagnosticSession.first_launch()` : consommé une seule fois par `cli.py`, qui ouvre alors `/diagnostic`, c'est-à-dire la page Modèles (`/models` y redirige). Il écrit `diagnostic_shown` avant que la page s'affiche.
- État de la session : sans modèle prêt, elle reste en `diagnostic` (`no_model_ready`), alors que `_enter_rag_job` exige `idle` et que `_run_install_extra` et `_end_download` finissent toujours en `idle`.

## Comportement
1. **Inventaire** `GET /api/setup` : extras manquants (nom, Mo), modèles à prendre (nom, taille), exclus avec leur raison (licence à accepter, rôle servi par le cloud…), total des extras et des modèles, espace libre, plus la progression ou le dernier bilan. Aucun appel réseau, aucun chargement. Un modèle bloqué seulement par un extra manquant (garde-fous, classifieur de décision) est compté parmi les modèles à prendre, avec cet extra : `download_batch.plan` le classe aujourd'hui « exclu », ce qui sous-estimerait le total annoncé et le contrôle de place.
2. **Écran** : sur la page `/diagnostic`, s'ouvre au premier lancement s'il manque quelque chose et qu'aucun choix n'a été enregistré. « Tout installer (n Go) » ou « Plus tard » ; la source des téléchargements est dite avant le clic. Sources : PyPI, GitHub (modèle spaCy des garde-fous), Hugging Face. Il se ferme librement et ne vole pas le focus. Il dit avant le clic que, pendant l'installation, on peut naviguer mais ni envoyer de message ni changer de modèle (état `download`).
3. **Choix gardé** : clé `setup_seen` dans `settings.json`, par l'applicateur unique. `first_launch()` écrit `setup_seen: false` juste avant `diagnostic_shown` ; les deux boutons et la fermeture écrivent `true` ; l'affichage n'écrit rien. Écran automatique seulement si la valeur est `false` : page fermée sans choix, il revient au lancement suivant ; clé absente (poste déjà utilisé avant cette version), pas d'écran, un simple accès depuis Modèles. Sans `false`, les deux cas seraient indiscernables, `diagnostic_shown` étant déjà écrit. Réglages illisibles ou écriture refusée : le premier lancement et le choix sont gardés en mémoire pour la séance, l'écran peut revenir, le fichier n'est pas réécrit.
4. **Accès permanent** : bouton « Tout installer » dans l'onglet Modèles, même écran.
5. **Exécution** `POST /api/intentions/install_all` : un seul travail, état `download` du début à la fin, sans repasser par `idle` entre deux étapes (sortir la fin d'état de `_run_install_extra` et `_run_download_all`). Accepté en `idle`, et en `diagnostic` une fois le diagnostic de lancement fini sans modèle ; il rend l'état et la raison trouvés au départ (`diagnostic` compris, sinon `select_model` change de voie). Pendant ce diagnostic : bouton grisé avec sa raison, car `_boot` écraserait l'état. Extras d'abord : `run_install` accepte une liste, la valide en entier, puis lance un `uv sync` par extra et rend un résultat par extra ; un échec n'arrête pas les autres. `install_extra` garde son comportement. Chaque extra passe par `load_error`, `_install_usable` ou `_install_unusable`, comme aujourd'hui. Puis l'inventaire des modèles est **recalculé** (un extra posé en débloque) et la file existante continue.
6. **Progression** : « Composant 2 sur 4 : … » puis « Modèle 3 sur 7 : … », annoncée au lecteur d'écran par étape, pas à chaque pourcentage ; relue après rechargement de la page. `session_state` (`trace/catalog.py`) porte la phase, le rang et le nombre : `download_batch` n'existe que pour les modèles et sa clé est une carte d'« Autres modèles », que `other-models.js` interprète. Pas de pourcentage pour un extra (`UV_NO_PROGRESS`).
7. **Arrêter** : pendant un extra, l'arrêt prend effet après cet extra (le bouton le dit) et rien d'autre ne part ; le jeton d'arrêt n'est jamais `_install_stop`, réservé à la fermeture, qui tuerait `uv` ; pendant un modèle, tout de suite, `.part` conservé.
8. **Bilan** : installés, extras échoués avec leur cause (déjà nettoyée par `safe_output`), modèles échoués par leur nom et un renvoi au journal des événements (leur cause peut citer un dossier ou une adresse), extras installés mais bloqués (`broken`), exclus, redémarrage nécessaire (`restart_needed`) s'il y a lieu, et « Réessayer » pour ce qui manque encore, sauf ce qui n'attend qu'un redémarrage. Gardé jusqu'au prochain `install_all` : `_enter_rag_job` efface celui de la file à chaque autre travail.

## Règles
- Jamais de requête sans clic. Modèle à licence (`gated`) : jamais dans la file, signalé avec le lien vers sa carte. Aucun jeton lu.
- Pas assez de place pour tout : refus avant le premier octet, avec besoin et espace libre (extras compris). Deux volumes à contrôler, l'environnement (`sys.prefix`) et `models_dir()`, additionnés s'ils sont le même ; place illisible : pas de refus, comme aujourd'hui. Contrôle des modèles refait après le recalcul.
- Un seul travail à la fois : hors des deux états du point 5, refus avec sa raison.
- Noms d'extras hors de `EXTRAS_MB` : `KeyError` avant tout lancement. Routes protégées par le contrôle d'origine existant.
- Modèle de conversation : l'application n'en télécharge aucun en tant que tel. Qwen3.5-2B vient d'`install.ps1` ou `install.sh`, ou d'une copie à la main (`docs/installation.md`). Absent, l'écran le signale en premier et renvoie à ce moyen ou au choix d'un modèle sur la page, sans promettre de l'installer.
- `uv` introuvable ou environnement en lecture seule : échec écrit par extra, les modèles suivent quand même (sauf ceux que l'extra devait débloquer, alors exclus avec leur raison).
- Windows : ne synchroniser que les extras manquants. `onnxruntime` et `tokenizers` sont communs à `guardrails` et `decision` : si l'un est chargé et que `uv` doit le remplacer (version changée, `--reinstall-package` après une coupure), le fichier verrouillé fait échouer l'extra. Le bilan garde alors la cause et conseille de relancer HarnessLab puis « Réessayer ».
- `--inexact`, `--locked` et `--no-install-project` restent sur chaque `uv sync` : aucun extra retiré, `uv.lock` et le lanceur intacts.
- Fermeture de HarnessLab : `InstallStopped` arrête toute la file (ni extra suivant, ni modèle), marqueur gardé ; le fil est `_install_thread`, que `close` attend.

## Tests
Inventaire (rien ne manque, tout manque, licence exclue, cloud, modèle débloqué par un extra) ; départ en `diagnostic` sans modèle et retour au même état, refus pendant le diagnostic de lancement ; ordre extras puis modèles et recalcul ; échec d'un extra au milieu ; disque plein (un volume, deux volumes) ; arrêt dans chaque phase ; fermeture ; seconde demande refusée ; `setup_seen` (deux boutons, fermeture, page fermée sans choix, poste ancien, fichier illisible) ; aucune requête avant le clic ; origine refusée. E2E : écran, « Plus tard », progression, bilan avec échec, accès depuis Modèles, 390 px, clavier, trois langues. `uv` et le réseau toujours simulés.

## Décisions d'Anaël (2026-12-31), qui priment sur ce qui précède
- « Tout installer » prend aussi le modèle de conversation Qwen3.5-2B (1,3 Go) : cible de téléchargement épinglée (révision, taille, sha256), mêmes valeurs que l'installateur, avec un test qui compare les deux. Un modèle de conversation déjà présent et utilisable : ne pas le prendre. Une fois posé, il devient utilisable sans relancer si la session sait le charger, sinon l'écran dit quoi faire.
- Il prend aussi le témoin de l'Atelier LLM (378 Mo). Les deux plus grands (1,0 et 2,2 Go) restent à télécharger depuis l'Atelier : l'écran le signale.
- « Tout télécharger » (onglet Modèles) ne change pas.
- **CodeCarbon** (extra `greenops`, 150 Mo) fait partie de « Tout installer » (rappel d'Anaël du 2026-12-31, qui a dû l'installer à la main depuis l'application). L'écran nomme chaque composant par ce qu'il apporte (« CodeCarbon : l'empreinte des modèles locaux »), pas seulement par « GreenOps ». Test dédié : `greenops` absent → listé, installé par la file, puis un appel local est mesuré sans relancer HarnessLab.

## Réalisé et écarts

| Point | Choix |
|---|---|
| File | `session/setup.py` (`SetupQueue`), à part d'`app_session.py` ; état `download` d'un bout à l'autre |
| `run_install` | inchangé ; `extras.run_installs` à côté : liste validée en entier, puis un résultat par extra |
| Écran | fenêtre commune `dialog.js`, donc modale : à l'ouverture elle prend le focus (écart au point 2), mais ne s'ouvre seule que si rien sur la page ne l'a. Rien de replié dedans (`trapTab` ignore `summary`) |
| Fenêtre fermée | une ligne à côté du bouton « Tout installer » dit la progression, un bilan non lu ou ce qui manque ; la fenêtre ne se rouvre pas seule en cours de travail |
| Reprise après redémarrage du diagnostic | la raison de `session_state` déclenche une nouvelle lecture, sinon le bouton restait grisé |
| Qwen3.5-2B | `[setup.chat_model]` d'`harness-lab.toml`, comparé à l'installateur par un test ; posé, il paraît dans la liste et se choisit d'un clic, sans relancer. Un modèle cloud actif ne dispense pas de le prendre |

## Reports

- « `.part` conservé » (point 7) : `download_files` efface le fichier entamé et n'a pas de reprise ; laissé tel quel, la documentation le dit.
- La langue ne se change qu'à l'état `idle` : avant le premier choix de modèle, la fenêtre reste dans la langue des réglages. Règle antérieure.
- `trapTab` (`floating.js`) ne compte pas `summary` : contourné ici, à corriger à part.

## Revue

### Passe 1 (2026-12-31, SHA revu e6e95cac, CI verte)

U4 fusionné dans `main` : `git merge origin/main` sans conflit avant les correctifs.

- Important, high, relecteur, corrigé : `_run_install_all` appelait `_error` sans son troisième argument. Une erreur imprévue tuait le fil et la session restait en `download` jusqu'au redémarrage. Test : `test_an_unforeseen_error_is_never_told_as_a_success`.
- Important, medium, relecteur, corrigé : même appel fautif dans `_download_items` (déjà présent dans « Tout télécharger », file commune). Une erreur imprévue sur un modèle arrêtait la suite. Test : `test_an_unforeseen_failure_of_a_model_does_not_stop_the_next_ones`.
- Important, medium, relecteur, corrigé : après une erreur imprévue, le bilan ne disait que les réussites. Il a maintenant une ligne d'échec (`setup.report.crashed`).
- Important, medium, relecteur, corrigé : rien à l'écran ne disait qu'« Arrêter » efface le fichier en cours. C'est dit avant le clic et dans le bilan, fr/en/de.
- Nit, low, relecteur, corrigé : « Ouvrir » d'un modèle non compris rechargeait la page, et la fenêtre du premier lancement se rouvrait sur la carte visée. Pas d'ouverture seule sur un lien `?cible=` ou `#cle=`. E2E `setup_screen`.
- Nit, low, relecteur, corrigé : « Arrêt demandé… » n'était pas annoncé au lecteur d'écran.
- Second avis 1, medium, en partie : `uv_program` n'est plus remplacé (`UV` et `PATH` vidés). Le reste est une frontière système (`uv`, disque, volume, écriture du fichier, version d'un paquet, CodeCarbon) : gardé.
- Second avis 2, Nit, low, corrigé : attentes des tests bornées à 10 s.
- Second avis 3, rejeté : la fiche parle du bilan de « Tout télécharger », qu'un autre travail efface ; celui de « Tout installer » doit rester (point 8, `test_the_outcome_outlives_another_job`).
- Second avis 4, Nit, low, corrigé : `_mcp_lab_stop` n'agit qu'à l'état `mcp_lab`, donc hors de la file ; il ne restait qu'une course très brève. L'arrêt n'est annoncé que si le jeton de la file est armé. Test ajouté.
- Second avis 5, rejeté : `guardrails` est à la fois l'extra et l'identifiant de la brique dans `_bricks`.
- Nit, low, relecteur, corrigé : fermeture pendant un modèle non testée. Test ajouté.
- Nit, low, relecteur, reporté : pendant un composant (jusqu'à 10 min), l'écran n'a aucun signe d'activité ni durée indicative.
- Complexité : 0 constat (inventaire relu à chaque étape, pas à chaque pourcentage).

### Passe 2 (2026-12-31, SHA revu 022785ff, CI en cours au moment de la revue)

Limitée aux correctifs de la passe 1 (051f94de). `origin/main` (U3) fusionné sans conflit. Aucun constat Important, aucun code d'application changé.

- Vérifié : tous les appels à `_error` de `src/` (relevé par `ast`) ont leurs trois arguments ; plus aucun appel fautif.
- Vérifié : une erreur provoquée dans la remise en état (relecture du RAG, schéma, chargement de Headroom) laisse l'état `diagnostic` et sa raison revenus, « Arrêter » désarmé et le bilan lisible.
- Vérifié : bilans après erreur imprévue, arrêt et réussite partielle ; course d'« Arrêter » ; textes fr/en/de sur le fichier effacé. Le correctif de `_error` et celui de la course, retirés un par un, font échouer leur test.
- Nit, low, relecteur, corrigé : trois cas sans test. `test_refused_while_an_extra_is_being_installed`, `test_refused_while_download_all_runs`, `test_a_disk_that_fills_up_midway_fails_that_model_only`.
- Pre-existing, low, relecteur, reporté : une erreur autre que `RuntimeError` dans la relecture qui suit le retour de l'état (`_end_download`) finit le fil sans trace au journal ; Headroom peut alors attendre le prochain lancement. Rien ne reste bloqué.
- Pre-existing, low, relecteur, reporté : « Arrêter » de « Tout télécharger » ne dit pas que le fichier en cours est effacé.
- Complexité : 0 constat.

À essayer pour de vrai (`uv` et réseau toujours simulés ici) : les six `uv sync` sur un poste sans extra, extra déjà chargé par Windows, premier tour avec CodeCarbon puis Qwen sans relancer, arrêt et fermeture pendant un gros fichier.

Proposé pour REVIEW.md : « Branche `except` d'un fil de travail : la faire échouer pour de vrai dans un test ; l'état revient et le bilan dit l'échec. »
