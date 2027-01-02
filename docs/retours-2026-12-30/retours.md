# Retours d'Anaël du 30 décembre 2026 (HarnessLab 2.9.0)

Première partie de la recette ; le cahier du lot S n'est pas encore passé en entier. Maquette : `maquettes.html`.

## Constats vérifiés le 2026-12-30 (main 2f435800)

| # | Retour | Cause trouvée |
|---|---|---|
| 1 | Harnais : la légende de couleurs ne sert pas à l'ouverture | `.brick-card` éteinte est grise (`app.css:2514`). De plus, `--color-discipline-harness-soft` vaut `#ECF0F5`, comme `--color-discipline-neutral-soft`, depuis la charte 2.1 (2d566e20) : une brique harness allumée a le fond d'une brique éteinte, en clair comme en sombre. |
| 2 | Tiroir : bandeau de titre en couleur, avec l'interrupteur | Le bandeau de `detail-drawer.js` n'a ni discipline ni emplacement pour un contrôle. |
| 3 | Mémoire courte, Outils, MCP : colonne de texte très étroite | `markParentOff` (`app.js:1787`) insère « Activez la brique… » dans la ligne flex de chaque option ; `.brick-option-name` (`flex: 1`) n'a plus de place. La même phrase est répétée à chaque ligne. |
| 4 | Prompt système et Mémoire globale : une seconde fenêtre s'ouvre à gauche | `edit-drawer` et `memory-drawer` (`index.html:129` et `:145`) datent d'avant le tiroir de droite. |
| 5 | Tiroir : texte sans titres ni gras | `explanation_text` n'accepte que des paragraphes et des listes (`bricks/contract.py:86`). RAG : environ 650 mots d'affilée. |
| 6 | Il faut cliquer « Charger » après avoir choisi un modèle | Choix d'origine : au clavier, un `<select>` natif émet `change` à chaque flèche. Un `<select>` n'affiche pas non plus de logo de façon portable. |
| 7 | LLM, étape 1 : erreur sans action | Le bouton de téléchargement n'existe qu'à l'étape 3 (`#witness-box`, `llm.html:250`). |
| 8 | RAG, Référence : pas de flèches, écran trop blanc | Voir l'audit ci-dessous. |
| 9 | MCP : les colonnes sont remplies à toutes les étapes | `buildColumns` (`mcp.js:1964`) lit le résultat final de la connexion, sans regarder l'étape affichée. |
| 10 | Lyria se choisit comme un LLM | `_OTHER_NAME` (`models/cloud_catalog.py:54`) écarte les modèles non textuels par leur nom et ne connaît pas « lyria ». Sur ce poste, 42 modèles Google passent pour du texte, dont `lyria-*`, `*nano-banana*`, `genie-4` et `gemini-robotics-*`. |
| 11 | Message d'erreur trompeur | Google répond 429 avec « limit: 0 » : l'offre n'a aucun quota pour ce modèle. HarnessLab lit « per minute » et conseille d'attendre et de réduire le contexte, ce qui ne peut pas aider. |

## Audit de RAG, Référence

58 fiches : 39 composants, 12 architectures, 7 états de l'art.

1. La grille ne donne que des noms. « FAISS » ou « CAG » ne dit pas à quoi l'élément sert.
2. Aucune couleur ni repère de famille, alors que les autres onglets en ont.
3. Des étiquettes anglaises sont affichées telles quelles en français (« Grounding check », « Strategy router », « Passage filter »).
4. Le bandeau juridique occupe le haut de la grille, alors qu'il ne concerne que la partie conformité des architectures.
5. Fiche : tous les blocs ont le même poids. L'essentiel ne ressort pas.
6. « À utiliser / à éviter » et « construction / mise à jour / requête » sont des phrases à la suite, alors que ce sont des comparaisons.
7. « Pas encore mesuré » occupe un bloc entier sur 45 des 51 fiches de composant et d'architecture.
8. Le tableau de conformité double la hauteur de la fiche (2 025 px pour CAG, dans une fenêtre de 918 px).
9. Pas de passage d'une fiche à l'autre.
