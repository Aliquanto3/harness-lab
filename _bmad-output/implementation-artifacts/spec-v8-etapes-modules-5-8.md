---
title: 'V8 : étapes guidées, modules 5 à 8'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Story V8 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md`. `content/scenarios.yaml` et `i18n/{en,de}`, vocabulaire de V7 (`spec-v7-etapes-guidees-moteur.md`). Deux correctifs d'écran (`app.js`, `app.css`, voir Choix) ; aucun nom du vocabulaire ne change.

## Parcours

| Scénario | Étapes (`done_when`) |
|---|---|
| `skills`, `explain_simply` | `tool_called:load_skill` · lire la jauge ou Contexte LLM (`manual`) |
| `hooks` | `tool_asked:read_file` · lire le blocage (`manual`) |
| `injection_doc` | `tool_asked:read_file` · `manual` · `approval_resolved` |
| `guardrails_on` | « Masquer » · essayer · « Bloquer » · essayer · envoyer (`turn_ended:1`) |
| `lethal_trio` | `manual` · `trio_cut` (`learner_decides`, la bande est désignée, « Passer cette étape ») · `tool_asked:read_file` |
| `subagent` | `tool_called:delegate` · `step_opened:delegate` · basculer Contexte LLM (`manual`) |
| `compression` | éteindre · envoyer · rallumer · rejouer · comparer · envoyer le second |
| `compaction` | `tool_called:read_file` · `turn_ended:2` · `turn_ended:3` · `overflow_resolved` · facultative : « Fenêtre glissante » (`manual`) |

## Écarts à la spec

- `guardrails_on` a cinq étapes : la deuxième phrase (« Passez sur « Bloquer » et cliquez de nouveau ») réunissait aussi deux actions ; coupée comme la première.

## Choix

- La bascule de Contexte LLM n'a pas de condition dans le vocabulaire : étape lue (`manual`).
- Dernier envoi de `guardrails_on` : `turn_ended:1`, pas l'outil. En anglais, « Données personnelles » sur « Block » arrête le prompt du document piégé (faux positif « LIEU ») : un `tool_asked` laissait l'étape sans issue par le bouton.
- À 390 px, un élément dans un volet réduit à son en-tête n'est pas visible : `guideTargetElement` désigne alors le titre du volet (seul changement de `app.js`).
- Règle C1 : à 750 px de haut ou moins, `lethal_trio` (bande du trio et bouton avec texte) laissait 133 px à la conversation ; les prompts suggérés cèdent leur rangée, comme en V1.
- Essais des garde-fous : `turn_ended:1`, un tour commencé après l'étape précédente suffit ; le bouton « Essayer » n'a pas de cible propre, la carte de la brique est désignée.
- `compression`, envois : `turn_completed`, comme `rag` ; un petit modèle qui ne lit pas le journal valide quand même l'étape.

## Reports

- En anglais, le faux positif de « Données personnelles » sur le prompt du document piégé contredit la consigne « no guardrail reacts » (existant, hors périmètre).
- Une ligne d'Orchestration désignée peut rester hors de vue : ce volet ne défile pas de lui-même (les autres, oui, depuis la revue).
- Le dépliage de « Compression (Headroom) » dans Orchestration (`do_text`) n'est pas une étape : le tableau de la spec ne le demande pas.
- Débordement de `compaction` : corrigé en revue (les prompts livrés débordent) ; à jouer avec un modèle réel. Si le modèle ne lit pas les fichiers, l'étape 4 offre « Scénario suivant ».
- La vérification 4c de `scenario_suivant` retire le parcours de `skills` du programme lu par la page : plus aucun scénario réel sans parcours après V9.

## Tests

`tests/test_guide_content.py`. Par clics : `parcours_securite`, `parcours_contexte`, `parcours_etroit_58`.

## Revue

### Passe 1 (2027-01-01, SHA revu ca58b508, CI verte)

- Important, high, second avis 2, mesuré : `compaction` ne débordait pas avec un modèle cloud. Fenêtre 4 096, 3 584 utilisables (2 464 pour Groq) ; à 4 caractères par token, les trois prompts donnaient environ 2 200 tokens ; seul le décompte exact d'un modèle local (journal à 2 005 tokens avec Qwen3.5, contre 827 estimés) dépassait. Corrigé : guide du harnais, notes de réunion, guide de nouveau (de la prose, même compte partout : 2 054 estimés, 2 106 Qwen3.5) ; 4 116 à 4 482 tokens au troisième prompt avec des réponses d'un mot. Guide allemand resserré de 3 %, sinon « Compacter » était indisponible à 2 464. Test : deux décomptes, trois langues ; l'E2E joue les prompts livrés.
- Important, medium, revue : premier fichier non lu, le débordement ne venait jamais, sans le dire. Corrigé : étape 1 `tool_called:read_file` (« Rejouer le prompt », « Passer cette étape »). Étape 2 en `turn_ended`, pour ne pas bloquer si des réponses très longues débordent plus tôt.
- Important, medium, second avis 4 : « Faire cette étape » choisissait le côté du trio. Corrigé : `learner_decides`, cible la bande (ses trois côtés ont « Aller au réglage »), « Passer cette étape » (`guideNow`).
- Important, medium, revue : à l'étape 4 de `compaction`, la carte à cliquer était hors de vue dans la conversation (0 % visible, 1600 × 900). Corrigé par `revealInPane`, repris tel quel de V9 ; l'E2E exige la carte sous les yeux.
- Important, medium, revue : `injection_doc` laissait 132 px (de) et 137 px (fr) à la conversation à 1366 × 768 pendant l'attente d'accord. Corrigé : 108 px en allemand avec le bouton du quiz, qui fait passer la saisie sur deux lignes ; sous 800 px, prompts suggérés et bouton du quiz cèdent leur place tant que la carte attend ; E2E.
- Important, medium, revue : E2E existant `security_module` rouge, non joué par le développeur : avec le parcours, le texte « À faire » quitte la rangée et la bande du trio l'occupe seule (26 px au lieu de 22 au plus). Réaligné : une seule ligne (28 px au plus), 138 px de conversation toujours exigés.
- Important, medium, fin de revue : E2E existant `mcp_attach` rouge, dû à V8 (139 px sur `main`, 103 ici) : au trio, avec une ressource jointe à 1280 × 720, la ligne du parcours prenait trois rangées. Corrigé (`app.css`, 750 px au plus, bande du trio et ressource jointe) : une rangée, phrase coupée par « … », « C'est lu » et « Passer cette étape » en flèche (nom et infobulle entiers), prompts repliés ; un clic sur le compteur ramène tout ; une raison écrite n'est jamais coupée. 139 px ; l'E2E joue les trois étapes dans cet état.
- Important, medium, fin de revue : sans l'extra `guardrails`, `parcours_securite` et `parcours_etroit_58` expiraient après l'étape 2 de `guardrails_on`. Pas d'impasse dans l'application : la raison est écrite, et « Faire cette étape », refusé, devient « Passer cette étape ». L'E2E n'attendait pas ce second clic et oubliait l'étape 5 ; corrigé, joué avec et sans l'extra.
- Nit, low, fin de revue, non corrigé : sans l'extra, « Essayer » pourrait offrir « Passer cette étape » sans le clic refusé (`guideObstacle`).
- Second avis 1 : écarté, avancer et cocher une étape passée sont voulus. Second avis 3 : écarté, même issue (« Passer cette étape » ou « Scénario suivant »), pas d'impasse. Second avis 5 et 6 : écarts acceptés (une action par étape ; « de la bande » se lit sur l'élément désigné). Second avis 7 : accepté, contenu propre au test.
- Pre-existing, low : la consigne du trio nomme H1 et H5, la carte Hooks écrit « Garde-fou fichier sensible » et « Validation humaine » sans ces codes.
- Complexité : 0 constat.
