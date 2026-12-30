---
title: S22 - Documentation et cahier de recette du lot
status: review
lot: S
story: S22
date: 2026-12-30
---

# S22 - Documentation et cahier de recette du lot

Story : entrée `S22` de `stories.yaml`. Première passe.

## Fait

- `docs/guide.md`, `docs/modeles.md`, `docs/installation.md`, `README.md`, `docs/guide-testeur.md` : gestes de la page Modèles (la carte s'ouvre, le choix et la clé sont dans le détail), « Dernière exécution », Transformation et sous-onglets du parcours testeur.
- `content/rag_lab.yaml` (fr, en, de) : les fiches FAISS et LanceDB ne parlent plus d'une commande à lancer, mais du bouton « Installer ».
- `docs/recette/cahier-recette-lot-s-2026-12-29.html` : 45 cas, au moins un par ligne de la table de correspondance, ceux qui demandent une clé, un PC de 16 Go, un proxy ou un Mac en tête ; mesure du modèle témoin par `measure_cost` de `scripts/record_llm_transformation.py`.

## Deuxième passe (2026-12-30)

- Cahier joué à l'écran (1366 × 768, français) sur données temporaires, vrais modèles locaux et pile E2E ; cas corrigés ; H-7 et L-6 écrits, prérequis de S-5 précisé. Téléchargement réel de NeuralTrust joué une fois (184 Mo, sans jeton).
- Guide : « Entrée / Sortie » ; « Rendre actif » puis « Confirmer » (installation, sécurité).
- « Referenzmodell » en allemand ; sans modèle choisi, `/llm` renvoie à la page Modèles (fr, en, de).
- Capture `docs/assets/atelier.jpg` refaite (Granite 4.0 1B, scénario « Outils natifs »).

## Reste

- GIF et vidéo du README : écrans d'avant le lot S. `tools/demo` demande Qwen3.5-2B, absent des modèles autorisés, et `compose.py` écrit ses nombres en dur.
- Lecteur neuf non informaticien : lancé par l'orchestrateur.

## Reports

- `scripts/new_recette_run.py` ne copie que `cahier-tests-chrome.html` : le cahier du lot s'ouvre directement, sans ce script.
