---
title: 'U15 : correctifs reportés du lot U'
type: 'bugfix'
created: '2026-12-31'
status: 'review'
---

# U15. Correctifs reportés du lot U (partie)

Source : message de l'orchestrateur (pas de section de SPEC). Hors périmètre : `llm.*` (U9, U10) et la page Évaluation (U7).

| Point | Cause | Correctif |
|---|---|---|
| 1. Glossaire à 390 px | `.glossary-panel` (z-index 20) placé 64 px sous le haut de la fenêtre ; la barre du haut (z-index 40) y prend jusqu'à 158 px | Sous 840 px, le panneau passe au-dessus de la barre (z-index 41), quelle que soit sa hauteur. La barre ne change pas. Les fenêtres `dialog.js`, la carte du harnais et les raccourcis sont des `<dialog>` modaux, déjà au-dessus |
| 2. Barre du bas à 390 px | barre sur une ligne de 694 px ; raisons et message posés en absolu au même endroit | Sous 768 px : la barre (et le bandeau des volets hors scène, en projection) passe à la ligne (jauge, scénario et voisins, puis volets, modèle, réinitialisation) ; raisons et message deviennent des lignes de la barre. En mode focus, les volets gardent leur hauteur d'avant : la page défile vers le bas (environ 100 px) jusqu'à la barre |
| 3. « Tout installer » | `uv` ne donne pas de pourcentage, rien ne bougeait | `GET /api/setup` donne `elapsed_s` pendant un composant ; la page compte ensuite seule. Barre animée (rayures fixes en mouvement réduit), durée chaque seconde (`role="timer"`), annonce au lecteur d'écran une fois par minute |
| 4. « Tout télécharger » | l'effet d'« Arrêter » n'était dit nulle part | Phrase à côté du bouton de départ, puis à côté d'« Arrêter », reliée par `aria-describedby` ; fr, en, de |
| 5. `ReopenedStream` | deux `while` sans fin | Attente bornée à 20 s, puis `TimeoutError` ; test de la borne |
| 6. `/rag#build` | défaut réel : l'adresse et les clics sur les onglets n'étaient lus qu'après la réponse de `/api/rag_lab`. Le contrôle, qui regarde après 0,5 s, échoue si cette première réponse tarde | L'onglet de l'adresse et les clics agissent dès le chargement ; le contenu se dessine à l'arrivée du catalogue. Contrôle d'origine inchangé, plus un E2E qui retient la réponse |

## Contrôles resserrés
- `_long_gauge_sentence`, 390 px : seuils de 140 et 60 px remplacés par toutes les commandes entières, le nom du modèle lisible et aucun défilement, dans les trois langues.
- `fits` de `scenario_suivant` et panneau `+ MCP` à 390 px : largeur absolue de la page, plus de comparaison avec et sans le bouton.

## Vérifié
- `/rag#build` avec `/api/rag_lab` retenu : Découvrir affiché avant le correctif, Construire après. `projection_pages` passait sur ce poste avant le correctif : l'échec dépend de la vitesse de cette réponse.
- E2E : `glossary`, `setup_screen`, `projection_pages`, `other_models`, `h5`, `linked_view`, `barre_du_bas`, `scenario_suivant`, `effacement_annulable`, `mcp_attach`. `linked_view` a échoué une fois sur deux passages (opacité lue pendant la transition de 150 ms, poste chargé).

## Reports
- À 390 px, les cinq volets restent côte à côte : ceux de droite ont environ 37 px et leurs boutons sont coupés. « Volets ▾ », atteignable maintenant, permet d'en masquer. Une disposition empilée serait une story à part.
- `McpWeb.hold` (`tests/test_mcp.py`) a la même forme de boucle sans borne ; hors demande, non modifié.
