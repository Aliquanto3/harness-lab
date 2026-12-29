# Retours d'Anaël du 2026-12-29 : constats, propositions, décisions

Maquettes : `maquettes.html` (même dossier). Statut : décisions en attente d'Anaël, aucun code de l'application modifié.

## Constats vérifiés

- **Transformation.** `llm.js` affirme que le moteur n'expose ni l'attention ni les états cachés. C'est inexact : `llama-cpp-python` 0.3.35, déjà embarqué, accepte un rappel `cb_eval`. Essai avec Granite 4 350M BF16 sur le PC de développement (4 fils) : prédiction lue à chacune des 28 couches et attention du dernier token, soit 0,06 à 0,19 s de calcul puis environ 0,5 s de lecture. La couche 28 redonne la sortie réelle du moteur, à moins d'un point près. Script : `essai-couches.txt`.
- **Génération avec Granite 350M.** 20 à 27 tokens/s, environ 750 Mo de mémoire en BF16. À remesurer sur le PC cible, en Q8 (378 Mo sur le disque).
- **« Découper en tokens ».** Le découpage a lieu, mais l'affichage reste sur le pas « Texte », où les tokens sont masqués.
- **Limite de 2 000 caractères.** Présente dans le champ (`maxlength`) et côté serveur, écrite nulle part.
- **Clé OpenRouter.** La clé saisie dans l'onglet LLM va dans `api_keys.json`. `rag/decision.py:read_key` ne lit que la variable d'environnement et le registre : l'API de décision ne la voit pas. Bug, lu dans le code.
- **Injection de prompt.** Le jeton Hugging Face est un choix de HarnessLab, pour faire accepter la licence de Meta ; la copie ONNX utilisée se télécharge sans jeton. Le modèle 22M est surtout anglophone.
- **Noms de modèles Ollama.** Certaines cartes affichent le nom interne du fichier (« Source », « 2B_dequant_qat_it_hf », un condensat) au lieu du nom Ollama.
- **Premier lancement.** Avec 20 modèles Ollama, le diagnostic teste chaque modèle pendant plusieurs minutes, briques indisponibles.

## Pédagogie : sources

- Transformer Explainer (CHI 2026, 90 participants) : meilleurs résultats au quiz qu'un article ou une vidéo (p = 0,021 dans les deux cas). Principes repris : suivre les tokens, texte de l'utilisateur, vrai modèle, détails à la demande. https://arxiv.org/abs/2408.04619
- PatchLens (prépublication 2026) : lecture couche par couche pour non-experts. Il faut une phrase dont la suite est un seul token prévisible, et la limite de l'outil écrite à côté du résultat. Le test de connaissances n'a pas départagé les deux outils. https://arxiv.org/abs/2611.28487
- Deux avis externes en ligne de commande (Mistral Vibe, Antigravity) : même classement, couche par couche > mot suivi > zoom d'architecture.

## Propositions

1. **Briques** : ligne compacte (interrupteur et nom), résumé au survol, détail dans un tiroir à droite avec flèches.
2. **Atelier LLM** en deux sous-onglets : « Dans le modèle » (Entrée, Transformation, Sortie, Génération, un seul texte, modèle témoin) et « Autour du modèle » (charger, lire le prompt, raisonner, imposer le format, avec le modèle actif).
3. **Transformation** : variante A, « l'ascenseur des couches ».
4. **Génération** : réglages A et B côte à côte, candidats toujours visibles au survol.
5. **Raisonnement** : retiré de Génération, traité seul dans « Autour du modèle », en deux colonnes (sans, avec).
6. **Modèles** : grands onglets, tiroir commun avec les briques, chemin replié, marche à suivre pour les prix, « Tout télécharger », clé OpenRouter partagée.
7. **Installation** : installation complète par défaut, repli automatique sur l'installation de base si un téléchargement échoue ; plus aucune ligne de commande affichée.
8. **Garde-fou d'injection** : essai de `NeuralTrust/prompt-guard-oss-small` (MIT, sans jeton, français déclaré, ONNX de 563 Mo à quantifier), comparé à Prompt Guard 2 sur nos exemples avant tout remplacement. Sa fiche exclut les instructions cachées dans des documents : à vérifier pour l'atelier RAG.

## Limites de l'essai des couches

- La lecture intermédiaire est une sonde, pas une réponse du modèle.
- Avec un texte libre en français, Granite 350M donne souvent une suite faible. Des phrases d'exemple choisies restent nécessaires.
- Essai fait sur un seul modèle, d'architecture dense. L'écran serait donc lié au modèle témoin.
- Le rappel passe par une interface bas niveau du moteur : version à garder figée, test à prévoir.
