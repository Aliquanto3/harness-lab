---
title: 'S2 : fichier témoin et mesures de la Transformation'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Choisir, par la mesure, le fichier du modèle témoin de l'atelier LLM et enregistrer les valeurs que S9 et S10 afficheront.

## Réalisation

- `scripts/record_llm_transformation.py` : télécharge les trois fichiers (révision épinglée, sha256), mesure chacun dans son processus, applique la règle du SPEC (`judge`, `choose`), puis écrit les deux fichiers ou aucun.
- `content/llm_transformation.json` : mesures de Q8_0, le fichier retenu.
- `[llm_lab.witness]` dans `harness-lab.toml`, entre deux marques que le script remplace. `load_path` est à la racine du dossier des modèles, comme les modèles de l'installateur.
- `config.py` inchangé : une table inconnue ne gêne pas le chargement.

Chiffres et forme du JSON : `rapport-temoin-transformation.md`.

## Vérification

`tests/test_llm_transformation.py`, sans modèle : document livré, refus de `validate`, bornes de la règle, rien d'écrit en cas d'échec, déclaration.

## Reports

- S3 : lecture stricte de `[llm_lab.witness]`, à lire depuis `harness-lab.toml` seul (`settings.json` peut encore la surcharger). `LocalModelSpec` ne convient pas telle quelle : elle exige `backend` et `max_tokens`.
- S12 : la table de l'installateur propose Q4_K_M ; le témoin est Q8_0, un autre fichier.
- S9 : textes de la maquette à surveiller, listés dans le rapport.
- Lancement du script sous Linux ou macOS non essayé.

## Revue

### Passe 1 (2026-12-29, SHA revu 70af736c, CI verte)

Script relancé deux fois en entier avec les trois GGUF : JSON et déclaration identiques à ceux livrés, mêmes sorties, mêmes refus de Q4_K_M, Q8_0 retenu.

- Important, medium, second avis, corrigé : `conclude` écrivait le JSON puis le TOML ; un échec du second laissait deux fichiers en désaccord. `write_both` prépare les deux à côté, les met en place, et rend son ancien contenu au premier si le second échoue. Test ajouté. Une coupure du processus entre les deux remplacements reste possible ; relancer le script la répare.
- Nit, low, revue, corrigé : la mémoire du rapport ne se reproduit pas (Q8_0 : 467 Mo annoncés, 541 à 570 relevés). Fourchettes écrites ; la règle de choix n'utilise pas ce chiffre. S3 : partir du haut.
- Nit, low, second avis, corrigé dans le rapport : BF16 et Q4_K_M absents du dépôt. Le JSON ne décrit que le fichier retenu, par contrat ; la commande de vérification est maintenant écrite, et les chiffres du rapport se reproduisent.
- Second avis, low, rejeté : `config.load_config()` ne lit pas le `settings.json` du poste, car `_isolated_data_dir` (`tests/conftest.py`, automatique) isole le dossier de données de chaque test.
- Second avis, low, rejeté : numpy vient de `llama-cpp-python`, dépendance directe, et `src/` l'importe déjà ainsi ; aucune dépendance à ajouter dans ce lot.
- Arrondi à 8 bits, vérifié, sans défaut : il reproduit la multiplication du moteur (Q4_K_M : écart maximal de 1,35 point sans, 0,00002 avec). Il ne touche ni les sorties réelles ni les réponses « pays caché », lues dans le moteur.
- JSON pour S9 et S10, vérifié, sans défaut : toutes les valeurs des six pas de la maquette y sont. Il reste à la page des opérations d'affichage : retirer le premier token et ramener le reste à 100 %, additionner les morceaux du pays, soustraire deux fiches.
- Complexité : 0 constat.
