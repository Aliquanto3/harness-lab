# Retours d'Anaël du 2026-12-29 : constats, propositions, décisions

Maquettes : `maquettes.html` (même dossier). Statut : maquettes validées le 2026-12-29. Stories : `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/` (lot S, 37 stories). Aucun code de l'application modifié.

## Décisions d'Anaël (2026-12-29)

1. **Transformation** : variantes A, B et C refusées. On n'y comprenait ni ce que fait une couche, ni les couleurs des tokens, ni pourquoi la valeur lue change. Maquette refaite en cinq pas, jugée bien plus claire le même jour ; Anaël demande alors un pas 1 compréhensible, un film des couches et un bloc « Pour aller plus loin ». Version en six pas validée le même jour (« Écris les stories »).
2. **Modèle témoin** : Granite 4 350M imposé dans « Dans le modèle » ; le modèle actif sert dans « Autour du modèle ».
3. **Installation** : complète par défaut, avec repli automatique sur la version de base.
4. **Briques et modèles** : même tiroir à droite, résumé au survol.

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

- 3Blue1Brown, chapitres 5 à 7, version texte : une fiche (vecteur) par token ; l'attention y ajoute ce qui vient des autres tokens, le calcul suivant y ajoute autre chose sans consulter personne ; seule la dernière fiche sert à prédire. https://www.3blue1brown.com/lessons/attention et https://www.3blue1brown.com/lessons/mlp
- Stanford, Jurafsky et Martin, chapitre 7 (août 2026) : la fiche est la somme du départ et de tout ce que les couches ont ajouté ; dans les couches basses elle représente le token courant, dans les couches hautes plutôt le suivant. https://web.stanford.edu/~jurafsky/slp3/7.pdf
- Stanford CS224N : l'attention seule ne fait que des moyennes, d'où le second calcul. https://web.stanford.edu/class/cs224n/
- GuppyLM (signalé par Anaël) : objet minuscule, une idée à la fois. Ni la page du projet ni les textes du notebook n'expliquent l'intérieur d'une couche. https://github.com/arman-bd/guppylm

## Mesures de la nouvelle Transformation

Granite 4 350M, « La capitale de [pays] est la ville de », couche 27 sur 28. Script : `essai-cacher-un-mot.txt`.

| Pays | Lu avant la couche | Après avoir regardé | Après avoir calculé | Sortie réelle | Sortie si le pays est caché à la couche 27 |
|---|---|---|---|---|---|
| France | London 49 % | Paris 99 % | Paris 99 % | Paris 77 % | Paris 25 % |
| Italie | London 47 % | Florence 28 % | Rome 51 % | Rome 18 % | Paris 11 % |
| Espagne | London 71 % | Madrid 91 % | Madrid 86 % | Madrid 66 % | « N » 15 % |

- Cacher le pays à une autre couche laisse la réponse à 9 points près (Espagne, couche 17 : 66 % à 58 %).
- « Cacher » veut dire : mettre à zéro l'attention du dernier token vers ce mot, puis ramener le reste à 100 %.
- Le premier token reçoit 72 à 74 % de l'attention à cette couche. Il est laissé de côté dans le dessin, et la page le dit.

- Ressemblance (cosinus) avec la fiche de départ de « Paris » : France 0,47, London 0,43, Rome 0,30, city 0,22, bread 0,05, dog 0,01.
- Sources du bloc replié : https://arxiv.org/abs/1409.0473, https://arxiv.org/abs/1706.03762, https://arxiv.org/abs/2010.11929, https://openai.com/index/chatgpt/

## Propositions

1. **Briques** : ligne compacte (interrupteur et nom), résumé au survol, détail dans un tiroir à droite avec flèches.
2. **Atelier LLM** en deux sous-onglets : « Dans le modèle » (Entrée, Transformation, Sortie, Génération, un seul texte, modèle témoin) et « Autour du modèle » (charger, lire le prompt, raisonner, imposer le format, avec le modèle actif).
3. **Transformation** en six pas : des fiches (ressemblances mesurées entre mots, sans suite de nombres) ; regarder ; calculer ; 28 fois ; le test (cacher un mot) ; le film (56 gestes, pause, pas à pas, trois vitesses, ralenti aux couches 25 et 27). Le second geste s'appelle « calculer », pour ne pas le confondre avec le modèle Transformer. Bloc replié « Pour aller plus loin » : vrais noms, attention dès 2014, article de Google en juin 2017, ChatGPT le 30 novembre 2022, usages hors texte. Aucun token coloré. L'épaisseur du trait est la seule grandeur dessinée sur la phrase.
4. **Génération** : la réponse sur top-k, top-p et min-p dit où les trouver (bouton « Complet ») ; réglages A et B côte à côte, candidats toujours visibles au survol.
5. **Raisonnement** : retiré de Génération, traité seul dans « Autour du modèle », en deux colonnes (sans, avec).
6. **Modèles** : une seule carte par fichier, même s'il est vu à la fois en GGUF et dans Ollama, avec le choix du programme qui l'exécute dans le détail ; grands onglets, tiroir commun avec les briques, chemin replié, marche à suivre pour les prix, « Tout télécharger », clé OpenRouter partagée.
7. **Installation** : installation complète par défaut, repli automatique sur l'installation de base si un téléchargement échoue ; plus aucune ligne de commande affichée.
8. **Garde-fou d'injection** : essai de `NeuralTrust/prompt-guard-oss-small` (MIT, sans jeton, français déclaré, ONNX de 563 Mo à quantifier), comparé à Prompt Guard 2 sur nos exemples avant tout remplacement. Sa fiche exclut les instructions cachées dans des documents : à vérifier pour l'atelier RAG.

## Limites de l'essai des couches

- La lecture intermédiaire est une sonde, pas une réponse du modèle.
- Avec un texte libre en français, Granite 350M donne souvent une suite faible. Des phrases d'exemple choisies restent nécessaires.
- Essai fait sur un seul modèle, d'architecture dense. L'écran serait donc lié au modèle témoin.
- Le rappel passe par une interface bas niveau du moteur : version à garder figée, test à prévoir.

---

# Deuxième partie : S11, RAG, MCP, Sécurité

Maquettes : `maquettes-rag-mcp-securite.html`. Statut : **validées par Anaël le 2026-12-29**. Stories : S11 et S23 à S37.

## Décisions d'Anaël

- **S11 acceptée** : calcul sur le texte de l'apprenant, Granite 350M par défaut, plus quelques modèles un peu plus gros et meilleurs en français, selon la mémoire du PC.
- **Maquettes validées** : « C'est beaucoup mieux ! »
- **« Attaquer »** passe dans Sécurité.
- **Bouton « + MCP »** dans Harnais : oui.
- **Téléchargement** de Granite 4.2 3B et Ministral 3 3B, pour les mesurer dans S24 : oui.

## Constats vérifiés (v2.8.0)

- **RAG, étapes « 8/8 ».** `playFrames` (`rag.js`) ne donne au pas-à-pas que les étapes déjà atteintes ; le total affiché est donc leur nombre. La visite sans exécution affiche bien 10.
- **RAG, cache de Claude.** `window-picker.js` sert au Harnais et au RAG et dessine toujours ce réglage, quel que soit le modèle actif.
- **RAG, barres d'Évaluer.** Bug : `.rag-eval-bar-fill` est un `span` en ligne, `width` et `height` n'ont pas d'effet. Largeur mesurée : 0 px, pour des valeurs de 44 à 88 %. Toutes les barres sont vides.
- **RAG, données d'Évaluer.** Le jeu est écrit à la main (`provenance: constructed`), aucun modèle n'a été lancé, et la référence est une proposition (`annotated_by: draft`) qu'Anaël doit encore valider.
- **Longueur à 1366 × 768.** Construire 3,5 écrans et 1 091 mots ; Attaquer 5,5 et 1 909 ; Évaluer 9,6 et 3 676 ; Référence 4,4 (58 fiches) ; Sécurité 3,6 et 1 035.
- **MCP.** La brique MCP du Harnais ne donne que les outils. Ressources et prompts n'existent que dans l'atelier. Seul le glossaire local en propose (une ressource, un prompt).
- **Sécurité.** « Le document piégé » est dans Harnais, catégorie 6 (Sécurité), premier scénario.
- **Journal de sécurité.** Il ne note pas les blocages des hooks H1 et H5 (seul le journal d'audit les a). Après « Le document piégé », il reste donc vide : S37.
- **Garde-fou d'injection.** Il ne lit que les 512 premiers tokens d'un texte. Une ressource MCP jointe devra être contrôlée par morceaux : S34.

## S11 : modèles essayés

PC de développement, CPU, 4 fils, llama-cpp-python 0.3.35. Script : `essai-plusieurs-modeles.txt`. Notes : slm-quality-bench 0.6.1, sans raisonnement, sur 100. Le débit est mesuré avec la lecture active.

| Modèle | Note globale | Rédaction en français | Fichier | Débit | Ce qu'on peut lire |
|---|---|---|---|---|---|
| Granite 4 350M (BF16) | 25 | 41 | 675 Mo | 34 à 41 tokens/s | Tout : 28 couches, « regarder » et « calculer » |
| Qwen3.5 0.8B (Q8) | 37 | 60 | 774 Mo | 31 à 33 | Chaque couche, mais l'attention sur 6 couches sur 24 seulement |
| Gemma 3 1B (Q4) | non notée | non notée | 777 Mo | 28 à 30 | Les 26 couches et leur attention ; dernière lecture à corriger (jusqu'à 19 points d'écart) |
| MiniCPM5 2B (Q4) | 61 | 69 | 1 488 Mo | 18 | Tout : 42 couches, « regarder » et « calculer » |
| LFM3 1.7B | 51 | 80 | 1,1 Go | — | Rien : le moteur embarqué ne le charge pas |

- **Qwen3.5 0.8B** écrit mieux que Granite 350M, mais il boucle vite en texte brut, et trois couches sur quatre n'ont pas d'attention à montrer. Le film « regarder, calculer » y serait faux.
- **MiniCPM5 2B** est le meilleur candidat mesuré : lecture complète et bonne note. La réponse n'apparaît qu'à la 42e et dernière couche, ce qui rend le film moins parlant.
- **Mémoire.** Pic du script : 1,7 Go (Granite) à 4,1 Go (MiniCPM5), car la table des mots est dépliée en entier. La lecture finale devra l'éviter.
- **Pas encore mesurés, à télécharger** : Granite 4.0 1B (1,0 Go, même famille que le témoin, déjà connu de l'installateur), Granite 4.2 3B (rédaction 84, 2,4 Go) et Ministral 3 3B (rédaction 87, 2,6 Go).

## Propositions

1. **RAG, onglet « 0 Découvrir »** : le modèle seul contre le modèle avec les documents, les 27 fichiers lisibles d'un clic, puis Indexing et Retrieval en deux phrases.
2. **RAG, Construire** : « Étape 8 sur 10, en cours », total fixe dès le départ, une phrase sur l'étape.
3. **RAG, Comparer** : textes dictés par Anaël, onglets de couleur repris dans le texte, « Dernière exécution » au lieu de « Courante », avertissement si les deux colonnes montrent la même exécution.
4. **RAG, Attaquer** : déplacé dans Sécurité, une attaque à la fois, sans puis avec protection.
5. **RAG, Évaluer** : l'apprenant note lui-même une réponse, puis compare avec les juges ; trois mesures en barres ; le reste replié.
6. **RAG, Référence** : grille de sept familles, filtre, fiche en fenêtre superposée.
7. **MCP, trois fenêtres** : Se connecter ; Les échanges ; Ce que le harnais voit (outils, ressources, prompts, à essayer d'un clic). « Architecture » et « Révision du protocole » repliées dans la première.
8. **Harnais** : bouton « + MCP » près de la saisie, pour joindre une ressource ou remplir un prompt.
9. **Sécurité, cinq sous-onglets** : Piéger l'agent, Piéger le RAG, Les protections, Le journal, Limites et loi (frise horizontale). Un encadré « À faire / À retenir » ouvre chaque exercice.
