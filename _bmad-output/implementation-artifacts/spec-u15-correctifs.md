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

## Revue

### Passe 1 (2026-12-31, SHA revu dbd0009d, CI verte)

Branche à jour de `origin/main` (aucun commit d'écart).

| Constat | Étiquette, gravité | Source | Suite |
|---|---|---|---|
| Glossaire ouvert sous 840 px : « Annuler » recouvert pendant ses dix secondes | Important, medium | second avis 1 | Corrigé : le bandeau passe au-dessus du glossaire. Les menus de la barre n'ont pas le défaut : en ouvrir un ferme le glossaire (`floating.js`). E2E à 390 et 800 px |
| Vue humain en mode focus : conversation de 0 px à 360 px, de 40 px à 390 px (1 px en projection), champ de message coupé à 360 px en projection | Important, medium | relecteur, second avis 6 | Corrigé sous 768 px : le volet grandit avec son contenu (139 px de conversation au moins), la page défile jusqu'à la barre. E2E à 360, 390 et 767 px, normal et projection |
| `/rag#build` avant le catalogue : cadres vides et boutons sans effet | Important, low | second avis 3 | Corrigé : « Chargement… » seul dans l'onglet affiché. Le second rendu existait avant la story et ne coûte rien de visible : non modifié |
| « Tout installer » : durée fausse après une veille ; minuterie sans fin si la lecture de l'état échoue | Important, low | second avis 4, relecteur | Corrigé : état relu au retour sur la page et après un trou de plus de 5 s ; minuterie arrêtée à la fin et sur échec, avec un nouvel essai toutes les 3 s. Fenêtre fermée, elle continue exprès : la page annonce les minutes |
| E2E `_setup_activity` : fenêtre de 50 à 59 s | Nit, low | second avis 7 | Corrigé : la réponse simulée avance comme celle du serveur, marge de 20 s |
| `s_glossary` : page Évaluation absente de la liste | Nit, low | revue de U7 | Corrigé |
| Page Évaluation ouverte pendant une exécution, `GET /state` en échec : ni étape 2 ni annonce de fin | Pre-existing, low | revue de U7 | Corrigé à la demande de l'orchestrateur, avec E2E |
| Glossaire au-dessus de la barre de 768 à 839 px | Nit, low | second avis 2 | Rejeté : voulu, la barre du haut y prend deux lignes |
| `monotonic()` lu hors verrou | Nit, low | second avis 5 | Rejeté : le départ est lu sous le verrou, l'écart n'est pas observable |
| Horloge remplacée dans `test_setup.py` | Nit, low | second avis 8 | Rejeté : l'horloge est une frontière externe, les valeurs attendues sont en dur |
| Hors mode focus, à 360 et 390 px, Vue humain large de 27 à 60 px, champ de message hors de la fenêtre | Pre-existing, medium | relecteur | Reporté : disposition empilée, déjà dans « Reports » |

Complexité : aucun constat.

Proposé pour REVIEW.md : « Panneau flottant ou `z-index` changé : vérifier à 390 et 800 px que « Annuler » (`#d2-undo`) reste cliquable par-dessus ; barre qui change de hauteur : mesurer la conversation et le champ de message à 360 px, projection comprise. »

### Passe 2 (2026-12-31, SHA revu 2f8ea40e, CI verte)

Relu : `dbd0009d..2f8ea40e`. Branche à jour de `origin/main`.

| Constat | Étiquette, gravité | Source | Suite |
|---|---|---|---|
| `/rag#build`, catalogue en échec : « Chargement… » restait sous « Atelier RAG indisponible (…) : rechargez la page. » | Important, low | relecteur | Corrigé : le message reste seul ; la page redemande toujours le catalogue et s'affiche au premier succès. E2E `projection_pages` |
| Sous 768 px, Vue humain en mode focus : la conversation grandit au lieu de défiler, elle ne suit donc plus seule la réponse pendant un tour | Nit, low | relecteur (lu dans le code, non joué) | Reporté : avec la disposition empilée |
| « Tout installer » : le nouvel essai après un échec de lecture n'a pas de test | Nit, low | relecteur | Non ajouté : lu dans le code, une seule minuterie et un seul essai en attente |

Complexité : aucun constat.

## Revue de la PR 418 (total de « Dépense » coupé de 1401 à 1496 px)

### Passe 1 (2026-12-31, SHA revu 6ee35004, CI verte)

`origin/main` (f2a8b1d8) fusionnée avant la revue, sans conflit.

| Constat | Étiquette, gravité | Source | Suite |
|---|---|---|---|
| Après un vrai refus d'outil, coût et carbone encore coupés en allemand (« 2 Ablehnungen »), par exemple à 840 et 1280 px. Le contrôle de la PR écrivait « 12 » à la place du vrai texte | Important, medium | relecteur (E2E `ui_language` joué après `h5`) | Corrigé : la pastille garde son chiffre, son mot va dans le nom et l'infobulle de 840 à 1399 px (1839 px en projection) ; barre resserrée jusqu'à 1680 px (2000 px en projection). Le contrôle passe par le code de la page (`writeLogCount`), avec 12 refus |
| En projection, « Affichage » réduit à son symbole de 1440 à 1840 px et « Glossaire » de 1360 à 1439 px, alors que les mots tiennent à côté de « Dépense » | Important, medium | second avis 6, mesure du relecteur | Corrigé : « Affichage » dès 1440 px, « Glossaire » dès 1360 px (1280 px en allemand). « (partiel) » cède jusqu'à 1699 px (1609 avant). E2E à 1280, 1366, 1440, 1536, 1600 et 1920 px, en échec sur l'ancien CSS |
| Atelier LLM en projection, de 1000 à 1032 px : le tableau du tirage sort de sa colonne (32 px à 1000 px) sans faire défiler la page | Important, low | relecteur | Corrigé : règle étendue jusqu'à 1039 px. E2E, en échec sur l'ancien CSS |
| Aucun contrôle pendant un tour avec « Dépense » affichée hors volet lié (REVIEW.md) | Important, medium | second avis 3 | Corrigé : `raisons_grisees` à 840, 911, 1000, 1280, 1366, 1440, 1536, 1600 et 1920 px, trois langues, normal et projection |
| `bar_footprint` échoue après `barre_du_bas` : fenêtre laissée à 1280 px, où « (partiel) » s'efface maintenant | Important, low | relecteur | Corrigé : le scénario fixe sa fenêtre à 1600 px |
| « Glossaire » réduit à « ? » de 1220 à 1279 px en mode normal, lisible avant la PR | Nit, low | relecteur | Corrigé |
| Fragment : 970 px annoncés, 999 dans le CSS | Nit, low | second avis 2 | Corrigé : 1039 px des deux côtés |
| Commentaires de `pages.css` périmés (1400 px, « en allemand ») | Nit, low | second avis 5 et 6 | Corrigé |
| Tirage sous ses réglages sans contrôle | Nit, low | second avis 1 | Écarté pour le défilement : `ui_language` passe sur `/llm` à 901, 911 et 940 px, où la page défile de 69, 59 et 30 px sans la règle. Complété par le contrôle de la colonne |
| Durée du contrôle ajouté à `ui_language` | Nit, low | second avis 4 | Mesurée : environ 18 s par langue et par mode, soit 1 min 45 s ; ramenée à 13 s, soit 1 min 20 s, en ne gardant que le total le plus long avec 12 refus. Tous les seuils restent contrôlés |
| « Dépense » absente (avant le premier appel) : les mots restent réduits sous les mêmes seuils, alors qu'ils tiennent dès 911 px | Pre-existing, low | relecteur | Reporté : il faudrait des seuils liés à la présence du bouton |

Sous 840 px : positions de chaque élément de la barre identiques à `origin/main` à 360, 390, 639, 640, 700, 767, 768, 800 et 839 px (trois langues, normal et projection), mesurées après les correctifs.

Complexité : aucun constat.

Proposé pour REVIEW.md : « Barre du haut : la mesurer avec de vrais textes (« 2 refus », le plus long en allemand), jamais un texte écrit par le test ; un mot ne cède la place à son symbole que là où il ne tient pas, à 1280, 1366, 1440 et 1920 px. »
