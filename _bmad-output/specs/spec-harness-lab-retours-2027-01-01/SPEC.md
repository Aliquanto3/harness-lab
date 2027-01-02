# Lot V : retours d'Anaël du 2027-01-01

Retours sur la 2.11.0. Constats lus dans `main` 823da3e8 et vérifiés dans l'application avec le faux modèle quand c'est écrit « vu ». `static/` = `src/harness_lab/web/static/`.
Registre des 30 demandes : `docs/retours-2027-01-01/retours.md`. Maquettes : [maquettes-lot-v.html](maquettes-lot-v.html).

## Décisions d'Anaël (2027-01-01)

| N° | Question | Choix |
|---|---|---|
| D1 | Étapes guidées : tous les scénarios, ou le tronc commun d'abord | Tous (33), en trois stories |
| D2 | Maquettes du bilan, de la barre du haut et de l'évaluation | Validées ; « Économisé… » quitte la barre pour le bilan |
| D3 | MCP : « Stateless / Introduction » ou « Stateless / Handshake » | « Stateless / Handshake » |

## Audits

### Bilan de la séance (vu)
1. **Tout est en gras.** `.bar-flyout` hérite de la police de `.site-nav` (Sora, 600) ; `.bar-flyout-note` ne change que la taille.
2. **Sora n'est livrée qu'en 600** (`fonts.css`). Un chiffre écrit en Sora sort donc en gras, même avec `font-weight: 400`. Un texte courant ou un chiffre de tableau doit prendre Atkinson Hyperlegible.
3. **Les mêmes chiffres sont écrits deux fois** : dans le tableau, puis en phrase (`detailSentence`).
4. **Les explications de méthode passent avant les résultats** : jusqu'à cinq paragraphes entre le tableau et les économies.
5. « Sans optimisation » est défini même quand ses barres sont masquées.
6. Le cache empile deux listes identiques au lieu de deux colonnes.

### Barre du haut (vu à 1280, 1440 et 1920 px)
1. La clé à molette de « Modèles » se lit comme un crayon. C'est le seul onglet à pictogramme.
2. Sept onglets de même poids, sans groupe.
3. « Dépense » et ses montants ont la même police, la même graisse et la même couleur.
4. « économisé… » est coupé à 1280 px.
5. « Activité » et « Glossaire » n'ont pas de pictogramme ; « Affichage » emploie des caractères (◐, ▾). « FR » se lit comme la suite du mot.

### Appel au modèle dans Orchestration
`.number` s'applique à toute la phrase : libellés et chiffres sortent en Sora 600. Cela concerne « Répond » et « Appelle le modèle » (`callBody`).

## Stories

### V1. « Scénario suivant » toujours atteignable (S)
Cause (vue) : dernière étape de `bare_llm` en `done_when: manual`, sans `action`.
- **Given** « LLM nu », **When** on ne fait que cliquer « Faire cette étape » deux fois, **Then** à l'étape 3 sur 3 le bouton « Scénario suivant : Mémoire courte » et « La conversation sera vidée. » sont visibles, avec la consigne de lecture.
- **When** on le clique, **Then** l'étape est cochée, puis même effet que la flèche.
- **Given** une étape à lire qui n'est pas la dernière, **Then** un bouton « C'est lu, étape suivante » la valide.
- **Then** aucun scénario guidé n'a d'étape sans bouton, sauf une décision laissée exprès à l'apprenant (V8). Un test le vérifie sur `scenarios.yaml`.
- E2E : parcourir les quatre scénarios du module 1 **par clics seulement**, sans `/api/intentions/guide_mark`. À 1440, 390 px et en projection, le bouton répond à `elementFromPoint` et la conversation garde 138 px.

### V2. Icônes en couleur et tableau resserré (M)
Composant commun `footprint-table.js`, `pages.css`, `tokens.css`, `icons.svg`.
- **Then** cinq couleurs, partout les mêmes (tableaux, `footprintLines`, en-tête de tour, coûts du RAG, Évaluation, Atelier LLM) :

| Mesure | Clair | Sombre |
|---|---|---|
| Durée, gris | `#4F5A68` | `#A3ADBA` |
| Coût, violet | `#8A3FA0` | `#D3A4E6` |
| Électricité, jaune | trait `#9A6B00`, fond `#FFD84D` | `#F0D27A` |
| Carbone, vert | `#1B7043` | `#8CC7A0` |
| Eau, bleu | `#1769C2` | `#8DB0F7` |

  Contraste calculé des traits : 4,1:1 au moins sur les fonds de l'application. Un jaune vif seul serait illisible sur blanc, d'où le trait foncé. Le fond passe par une variable CSS lue par le symbole : la tester avec `icons.svg` externe. Jetons à ajouter aussi à `DESIGN.md` (`test_web_tokens.py`).
- **Then** la couleur n'est jamais seule : le nom de la mesure reste écrit.
- **Then** les valeurs sont en Atkinson, chiffres alignés ; seuls les en-têtes de colonne sont en gras.
- **Given** un écran de 1920 px, **Then** le tableau prend la largeur de son contenu et 32 px au plus séparent deux colonnes, mesurés entre la fin du plus long texte et le début du suivant. Concerne Génération, Lecture, Raisonnement, Format et Évaluation ; le bilan garde la largeur de sa fenêtre.
- **Then** à 390 px, disposition actuelle conservée.

### V3. Bilan de la séance (M, après V2)
- **Then** l'ordre est celui de la maquette : tableau, appels non mesurés avec « Installer », économies, cache en deux colonnes, « Comment ces chiffres sont calculés » (replié), plafond et remise à zéro.
- **Then** le panneau prend la police de texte ; gras réservé aux titres et au résultat des économies.
- **Then** aucun chiffre n'est répété en phrase ; la phrase complète reste dans l'infobulle du bouton.
- **Given** aucune économie, **Then** une seule phrase, sans définition de « Sans optimisation ».
- **Given** un total partiel ou qui mêle cloud et local, **Then** le signe « * » et son explication restent visibles sans déplier.
- **Then** rien ne se perd : « Où part l'argent » (si un appel est chiffré), temps évité en local, écriture à 1 h, prix inconnus, surcoût du cache.

### V4. Barre du haut et menu « Affichage » (M, après V3)
- **Given** une conversation non vide, **When** « Affichage » s'ouvre, **Then** la raison du blocage tient dans la boîte, sur sa propre ligne, en trois langues, à 390 px et en projection. Cause (vue) : `.display-menu-panel { white-space: nowrap }` s'applique à `.d1-reason`.
- **Then** « Modèles » n'a plus de pictogramme ; deux filets séparent ateliers, contrôles (Sécurité, Évaluation) et Modèles.
- **Then** « Dépense » est en texte doux, les montants en encre foncée avec les icônes coût et carbone de V2. Ils restent dans le bouton, qui ouvre le bilan.
- **Then** la pastille « économisé… » quitte la barre ; le bilan la donne.
- **Then** Activité, Glossaire et Affichage ont chacun un pictogramme du jeu (`test_pictograms`) ; « FR » est dans une pastille.
- Changer la barre dans les sept pages. E2E avec les vrais textes les plus longs, pendant un tour, de 360 à 1920 px, trois langues, projection.

### V5. Orchestration : chiffres d'un appel (S, après V2)
- **Given** « Répond » ou « Appelle le modèle » déplié, **Then** un tableau commun : lu, écrit (avec le débit), durée, coût, électricité, carbone, eau si elle est donnée.
- **Then** seuls les titres sont en gras. « ≈ », « non mesuré », « Installer », les lignes de cache et la raison d'arrêt restent.
- **Then** même traitement pour le résultat du sous-agent. Les autres `token-counter number` (durée d'un outil, d'une connexion) passent en texte normal.
- Réaligner `priced_estimate` et les E2E qui lisent `.token-counter`.

### V6. Contexte LLM et Compression (S)
- **Given** un long contexte, **When** on défile, **Then** « Lecture simple », « Lecture groupée », « Texte exact » et « Corps JSON » restent en haut du volet, sur fond opaque ; les onglets du sous-agent restent avec eux. `.ctx-view-mode` est dans `pane-body` : compenser sa marge intérieure.
- **When** on change de lecture en bas du volet, **Then** le focus reste sur le bouton.
- **Given** « Comparer les variantes », **Then** les titres sont « Surprise » et « Résumé ». `compression_compare.py:89` lit `variants.names` ; lire `variants.titles`. Faire le tour des autres usages de `names` en tête de phrase ou de titre, en trois langues.
- **Given** un résumé trop long, **Then** le message ne montre plus de nom de classe (`failed: … ({kind} : {cause})`) ni de double ponctuation.
- **Then** la limite du résumé suit la taille du texte (au plus ses propres tokens, dans la fenêtre du modèle) au lieu des 256 de la compaction (`compaction_max_tokens`, inchangé pour elle) : un résultat plus long que le texte est déjà rejeté.

### V7. Étapes guidées : moteur et modules 2 à 4 (L, après V1)
Pourquoi il n'y en a pas : H1 (décembre) n'a fait que le module 1 et a noté le reste « report ». Aucune story ne l'a repris.
Vocabulaire à ajouter dans `session/guide.py` et `app.js` (un test lit les deux) :

| Type | Ajouts |
|---|---|
| Conditions de la séance | `brick_on:x`, `tool_called:nom`, `approval_resolved`, `overflow_resolved`, `conversation_cleared`, `eval_run_ended:n` |
| Conditions de la page | `step_opened:type`, `drawer_opened:brique`, `map_opened`, `spend_opened` |
| Cibles | les mêmes éléments, plus `hooks_band`, `approval`, `page:/evaluation` |
| Actions | `brick_on`, `clear`, `open_step`, `open_drawer`, `open_map`, `open_spend`, `open_page` |

- **Given** une étape `tool_called`, **When** le tour finit sans cet outil, **Then** la ligne le dit et le bouton devient « Rejouer le prompt ».
- **Given** une étape « Videz la conversation », **When** c'est fait, **Then** le parcours continue. Aujourd'hui, vider le relance au début (`_guide_restart`).
- **Given** une brique à installer ou un réseau absent, **Then** la raison est écrite et l'étape reste cochable.
- **Then** une consigne par étape, 12 mots au plus, en trois langues, fidèle au « À faire » du scénario. Le mot « facultatif » quand l'étape l'est.

| Scénario | Étapes |
|---|---|
| `native_tools` | envoyer le prompt (`tool_called:get_datetime`) · déplier l'outil · lire le résultat réinjecté |
| `global_memory` | envoyer le premier (`tool_called:remember`) · vider · envoyer le second · ouvrir la carte Mémoire globale |
| `agent_loop` | envoyer (`tool_called:calculator`) · compter les appels dans Orchestration |
| `network_tools` | envoyer (`tool_called:public_holidays`) · ouvrir les données sortantes |
| `rag` | éteindre RAG · envoyer · rallumer · rejouer · comparer deux tours |
| `rag_agentic` | envoyer le premier · éteindre RAG et Mémoire courte · cocher l'outil · envoyer le second · comparer |
| `mcp_full` | envoyer (`tool_called:local__define_term`) · lire la place prise dans Contexte LLM |
| `mcp_lazy` | envoyer (`tool_called:local__define_term`) · déplier le chargement de la documentation · envoyer le second |

### V8. Étapes guidées : modules 5 à 8 (M, après V7)

| Scénario | Étapes |
|---|---|
| `skills` | envoyer (`tool_called:load_skill`) · lire la jauge |
| `explain_simply` | envoyer (`tool_called:load_skill`) · trouver le skill dans Contexte LLM |
| `hooks` | envoyer (`tool_called:read_file`) · lire le blocage dans « Points d'accroche » |
| `injection_doc` | ses trois phrases actuelles ; la dernière par `approval_resolved` |
| `guardrails_on` | ses trois phrases actuelles, la première coupée en deux |
| `lethal_trio` | ses trois phrases actuelles |
| `subagent` | envoyer (`tool_called:delegate`) · déplier la délégation · basculer Contexte LLM |
| `compression` | éteindre · envoyer · rallumer · rejouer · comparer · envoyer le second |
| `compaction` | envoyer les trois prompts · choisir « Compacter » (`overflow_resolved`) · facultatif : refaire avec « Fenêtre glissante » |

- **Then** jamais de bouton qui accepte ou refuse à la place de l'apprenant (H5, débordement) : l'étape désigne la carte.

### V9. Étapes guidées : cache, évaluation, conclusion, métiers, annexes (M, après V8 et V13)
Seize scénarios : `cache_read`, `cache_prefix`, `cache_claude`, `eval_fail`, `eval_case`, `eval_suite`, `eval_compare`, `harness_map`, `data_flows`, `soc`, `iam`, `sovereignty`, `rag_rerank`, `caveman`, `cache_expiry`, `cache_bilan`.
- **Then** chacun reprend son « À faire », une action par étape.
- **Given** un scénario d'évaluation, **Then** la ligne d'étape s'affiche aussi sur la page Évaluation et mène au scénario suivant.
- **Given** `cache_claude` sans clé, **Then** la première étape dit ce qui manque et « Scénario suivant » reste offert.
- **Then** les 37 scénarios ont un parcours ; un test l'exige pour tout nouveau scénario.

### V10. Atelier LLM, Transformation (S)
- **Then** « Mon texte » a un fond vert clair (`--color-ok-soft`), choisi ou non ; l'état choisi garde son contour bleu.
- **Then** « Ralenti : lisez ce qui se passe ici » et le cadre du texte désigné ont le même fond jaune clair (`--color-accent-soft`).
- **Then** en vitesse Normal, un geste de couche clé dure 9 s au lieu de 5 (`HOLD_MS.key`), soit 18 s par couche : le film passe d'environ 46 à 62 s. Lent et Rapide gardent leurs facteurs (2,2 et 0,4).
- **Then** Lent, Normal et Rapide portent une, deux et trois flèches (`icon("play")`), masquées au lecteur d'écran.

### V11. Atelier LLM, Sortie et Génération (S, après V2)
- **Given** un texte qui finit en bout de ligne, **When** on tire un token, **Then** son cadre passe entier à la ligne, espace comprise. Cause : `.llm-sofar-token.is-last` est en ligne ; `inline-block`, `white-space: pre`, largeur bornée. Tester aussi un token long et un retour à la ligne.
- **Given** les réglages A et B, **Then** « Les réglages A sont ceux de l'étape 3… » passe au-dessus des deux colonnes : les lignes « T … » et les textes s'alignent au pixel, en trois langues. Préféré à une ligne vide dans B, qui se décalerait selon la largeur.

### V12. MCP : choix du protocole (S)
- **Then** les boutons disent « Stateless (2026-07-28) » et « Handshake (avant) » dans les trois langues (D3).
- **Then** en dessous, en gris : « Le protocole MCP a évolué en juillet 2026. Choisissez la version, puis connectez-vous au glossaire ci-dessus : la différence se voit dans « Les échanges ». » Visible avant tout clic. Le choix ne vaut que pour le glossaire, pas pour les serveurs publics.
- **Then** le message « prochaine connexion » de U12 reste. Les autres textes de la page emploient les mêmes mots.
- **Then** « Lazy loading (chargement à la demande) » : terme anglais d'abord dans `mcp.yaml:18`, `ui.yaml:2091` et `quiz.yaml:80`.

### V13. Évaluation : mode d'emploi et réponses lisibles (L)
Constat (vu) : les textes existent à l'étape 2, mais coupés à 300 caractères (résultats d'outil à 160), sans mise en forme. Le « Journal complet » est coupé lui aussi. Rien ne dit par où commencer.
- **Given** aucune exécution, **Then** un encadré dit quoi faire : « 1. Cliquez « Lancer 3 fois » sur ce cas. 2. Comparez les trois réponses. 3. Changez le modèle ou le prompt, relancez, comparez. » Il propose ce premier clic et disparaît ensuite.
- **Given** des essais finis, **Then** « Les réponses » s'affiche au-dessus du tableau des règles : une colonne par essai, chaque étape entière (demande et arguments, résultat de l'outil, réflexion repliée, réponse).
- **Then** « Mis en forme » (Markdown, `markdown.js`, sans HTML brut) ou « Texte brut », pour toutes les colonnes.
- **Then** la règle non respectée est écrite à l'étape fautive, pas par la seule couleur.
- **Given** l'étape 3, **When** on ouvre un cas, **Then** ses réponses « Avant » et « Après » sont côte à côte.
- Serveur : `GET /api/agent_eval/runs/{id}/transcript?case_id=…`, sans coupe, depuis les enveloppes en mémoire (jamais sur disque). Exécution oubliée : le dire. Texte très long : défilement dans sa case.
- « Journal complet » devient « Journal technique ».
- À 390 px : essais l'un sous l'autre.

### V14. Recette par preuves (S, en dernier)
- **Then** chaque ligne du registre a sa preuve : une capture prise après des clics réels, dans la situation de la capture d'Anaël (même écran, thème, état).
- **Then** un agent qui n'a pas codé relit le message d'origine, et non la spec, puis confirme ou rouvre chaque ligne.
- **Then** la version n'est pas proposée tant qu'une ligne est « à faire » ; un report est soumis à Anaël par son numéro.
- À ajouter à `REVIEW.md` (après la fusion de la PR 421) :
  - un E2E atteint l'état testé par l'écran, jamais par l'API qui le force ;
  - un texte corrigé l'est à tous ses endroits d'affichage (`git grep` de la clé **et** du mot) ;
  - une énumération du demandeur donne un critère par élément ;
  - un « report » devient une story ou une question, jamais une simple note.

## Ordre

1. V1, V6, V10, V12 et V13 en parallèle avec V2 (V1 et V6 touchent `app.js`, zones disjointes).
2. V3, V5 et V11 après V2, puis V4.
3. V7, V8, puis V9 (après V13).
4. Parcours E2E complet, V14, version 2.12.0. Cette recette complète celle des lots T et U. Les lots J à Q ensuite.

V3, V4, V7 et V13 : chaîne complète, avec une courte fiche.

## Contraintes

Celles du lot U et de `REVIEW.md` : trois langues dans la même story, clair, sombre et projection, 390 px, pas de dépendance nouvelle, fragment `changes/<ID>.md`, un E2E par nouvel élément visuel.

## V16. Défauts d'écran vus par le juge des preuves (S)

status: review

Source : `preuves/jugement.md`, « Demandes oubliées » et « Autres défauts vus ».

- **Then** dans le bilan, chaque note a son signe ; un décompte partiel du cache est écrit une fois, la cellule porte son renvoi, entendu « partiel ».
- **Then** « 1 appel sur 3 » au singulier.
- **Then** le cadre du guidage ne recouvre aucun texte et n'est pas rogné (mesuré par `parcours_outils`, `parcours_rag_mcp`, `parcours_etroit`).
- **Then** une étape dont la brique (`needs`) est indisponible ne donne que la raison et « Passer cette étape ».
- **Then** le texte du choix de version MCP nomme les serveurs non concernés.
- **Then** marge dans les prompts sur plusieurs lignes, espace avant « · », texte coupé d'un essai signalé.
- Report : les deux listes 1-2-3 de la page Évaluation, les icônes des mesures (V15).

### Revue de V16

#### Passe 1 (2027-01-02, SHA revu c69c198b, CI verte)

- **Important**, medium, revue : sans index RAG (ou sans les extras garde-fous et compression), `parcours_v9` attendait 45 s la phrase que V16 remplace par la raison, et échouait ; les attentes de `_v8_walk` étaient périmées aussi. Corrigé (`run_e2e.py`).
- **Important**, medium, second avis 1 : avec des appels sans mesure, le total de la barre ne porte que « † » et aucun chiffre ne portait « § ». Le bilan n'a pas de total (cloud et local y sont séparés) ; le nom accessible dit bien les deux. « †§ » ne tient pas (allemand, 840 px : 798 px pour 790). Corrigé : la phrase, qui nomme ce total, perd alors son signe.
- **Important**, medium, second avis 2 : reranker absent, pas d'impasse (« Passer cette étape » venait après un clic refusé), mais deux consignes contradictoires. Corrigé : « Passer cette étape » d'emblée quand la ligne à déplier n'existe pas.
- **Important**, medium, revue : à 1280 × 720, le cadre sur le compteur d'étapes (prompts masqués) recouvrait la raison ; en projection, celui de l'interrupteur était rogné et celui des volets, de « Dépense », du cache et des liens de pages touchait ses voisins. Corrigé.
- **Nit**, low, second avis 4 : confirmé, la ligne d'une brique perdait 8 px sous le cadre, et le cadre d'un titre mordait sur son sous-titre. Corrigé. Le contrôle E2E ne voyait pas un cadre intérieur élargi par sa marge : corrigé aussi.
- **Nit**, low, second avis 5 : confirmé. Le texte dit de choisir la version et de comparer « Les échanges », quatre lignes à 1366 × 768 dans les trois langues, sans défilement ajouté.
- Rejeté, low, second avis 3 : rendu vérifié en clair et en sombre, pas d'ombre sur un texte court ni sur un texte lu jusqu'au bout.
- Rejeté, low, second avis 6 : l'espace vient de `innerText` autour du texte masqué, pas de l'écran ; une étape `None` est contrôlée par le numéro et la phrase de la suivante.
- Complexité : aucun constat (neuf signes de cache pour huit cellules au plus).

Proposé pour REVIEW.md : « Ligne du parcours guidé changée : jouer `parcours_v9`, `parcours_contexte` et `parcours_securite` sans index ni extras, et le cadre à 1280 × 720, normal et projection. »
