---
title: 'S13 : « Installer » dans l''application, sans ligne de commande'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Un composant facultatif absent s'installe par « Installer (n Mo) » là où il manque. Plus aucune commande `uv sync` à l'écran.

## Réalisation

- `extras.py` : liste fermée et tailles (`EXTRAS_MB`), `run_install(extra)` (liste d'arguments, `uv sync --extra X --inexact --locked --no-install-project`, 600 s), `safe_output` (mots de passe et jetons masqués, puis fin de sortie seulement).
- `AppSession.install_extra` : nom hors liste refusé sans rien lancer, une installation à la fois (état `download`, `download_target = extra:<nom>`, sans « Arrêter »). `POST /api/intentions/install_extra`, même contrôle d'origine que les autres intentions.
- Un message de composant absent porte son extra (`missing_extra`) ; la charge utile porte l'offre (`install` : libellé, fin de la dernière tentative) pour la brique, la variante Headroom, l'option de l'Atelier RAG, l'export OTLP, et `greenops_install` pour l'empreinte d'un appel local (`impact_install`).
- `install-hint.js` rend le bouton, la progression et l'échec. La ligne d'une brique dit aussi un téléchargement ou une installation en cours ou en échec, tiroir fermé.
- README et `docs/installation.md` : le téléchargement manuel de Qwen est vérifié (révision et SHA-256 d'`install.ps1`). `docs/guide.md` dit que ses commandes ne visent que `.venv`.

## Vérification

- `tests/test_guardrails_install.py`, `tests/test_b5b_install_command.py`.
- E2E : `compression --no-headroom` et `rag_lab --no-rag-alt` cliquent sur « Installer » avec un `uv` de remplacement (`harness_lab_e2e.py`), aucune installation réelle.

## Reports

- Page Modèles, onglet « Autres modèles » : la raison n'a plus de commande, mais pas de bouton (S20 touche `other-models.js`).
- Empreintes de l'Atelier LLM et de l'Atelier RAG : la raison seule, le bouton est sur l'écran Harnais.
- Un import cassé découvert à l'usage (et non juste après « Installer ») garde « demandez à votre formateur ».

## Revue

### Passe 1 (2026-12-29, SHA revu de40e723, CI en cours : ubuntu 1 et 2, windows 1 verts)

- Important, medium, second avis 1 : succès jugé par `find_spec`. Corrigé : `extras.load_error` importe les modules dans un processus neuf ; sinon le composant est grisé avec la cause et « Installer » reste offert (FAISS et LanceDB jugés séparément).
- Important, medium, second avis 2 : `uv` survivait à la fermeture. Corrigé : `run_program` laisse 3 s puis tue, `AppSession.close` attend sa fin.
- Important, medium, revue : un `uv sync` coupé pendant la copie laisse des paquets à moitié écrits qu'uv tient pour installés (mesuré : 9 paquets sur 25, dont 2 sans METADATA). Corrigé : témoin `.harness-lab-install-<extra>` dans l'environnement, composant grisé au lancement suivant, `--reinstall-package` pour les paquets sans INSTALLER. Coupure puis reprise rejouées pour de vrai avec `rag-alt` et `compression`.
- Important, low, second avis 8 : l'écran ne disait pas d'où vient le téléchargement. Corrigé (`source_text`, PyPI, et GitHub pour les garde-fous).
- Nit, second avis 3 : `uv` cherché par son nom nu. Corrigé (`uv_program`, chemin entier, jamais le dossier courant).
- Nit, second avis 4 et 5 : `TOKENIZERS_*` masqué, mot de passe de proxy contenant « / » non masqué. Corrigés.
- Nit, second avis 6 : `missing_fr` simulé dans deux tests. Corrigé (`find_spec` simulé) ; `run_program` reste simulé, c'est la frontière avec un programme externe. Un test lance et arrête un vrai processus.
- Nit, second avis 7 : reste de `command=` dans `other_models.py`. Corrigé, `install_command` retiré.
- Vérifié, sans défaut : `--inexact` garde les autres extras et un paquet hors du verrou ; extra déjà chargé : uv ne touche à rien, et une réinstallation forcée d'un `.pyd` chargé réussit sous Windows.
- Pre-existing, low : à 390 px, la page Harnais et l'Atelier RAG défilent en largeur (en-tête des volets, schéma d'architecture), en français comme en allemand, et de la même largeur une fois les éléments de S13 masqués (727 et 737 px, 625 px). Le tiroir de la brique tient. Pas corrigé ici.
- Complexité : 0 constat.

### Passe 2 (2026-12-29, SHA revu 7b2a185c, CI en cours ; passe limitée aux correctifs de la passe 1)

- Important, medium, revue : pour la compression, `import headroom` est paresseux et ne charge aucune bibliothèque native ; un `headroom._core` ou un `tiktoken` bloqué passait l'essai, puis la brique échouait. Corrigé (`MODULES["compression"]`), test qui compare à ce que charge une vraie compression (sauté sans l'extra).
- Vérifié, sans défaut : essai d'import avec le même interpréteur et l'environnement de l'application (variables hors ligne comprises), sans fenêtre, borné à 180 s (mesuré : moins de 5 s par extra), aucune connexion hors boucle locale observée ; fermeture bornée (3 s puis arrêt du seul processus lancé, attente de 5 s au plus) ; `--reinstall-package` ne vise que des paquets sans INSTALLER ; clés fr, en et de identiques.
- Nit, low : `uv` est tué seul, pas sa descendance (le verrou n'a aucun paquet à construire depuis les sources). Pas corrigé.
- Nit, low : après une réinstallation par la commande, ou dans une seconde instance ouverte pendant l'installation, le composant reste grisé jusqu'à un clic sur « Installer » (qui retire le témoin) ou, pour la seconde instance, un relancement. Pas corrigé.
- Nit, low : un témoin impossible à retirer fait dire « échec » à une installation réussie. Pas corrigé.
- Complexité : 0 constat.
