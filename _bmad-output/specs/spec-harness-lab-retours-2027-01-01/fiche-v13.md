# Fiche V13 : Évaluation, mode d'emploi et réponses lisibles

Complète la section V13 de `SPEC.md` (critères d'acceptation) et la maquette, partie 5. Base : `main` 1439c8d0.

## But
Anaël : « Que suis-je supposé faire dans cet onglet ? » et « comment je peux faire pour voir le texte de chacun des runs afin de comparer les comportements en regardant les résultats bruts (avec mise en forme) ? ». À la fin, un débutant sait quoi cliquer en premier, et lit les textes entiers des essais côte à côte.

## Ce qui existe
- `agent_eval/side_by_side.py` : `steps_of(envelopes, lang)` donne les étapes, coupées (`ANSWER_MAX`, `RESULT_MAX`, `ARGUMENTS_MAX`, `MESSAGE_MAX`) ; `_mark_faults` pose la règle non respectée sur l'étape fautive ; `side_by_side` aligne les essais.
- `session/agent_eval_runner.py` : enveloppes de chaque essai en mémoire, oubliées par `_evict` ; `trace()` et `side_by_side()` à imiter pour les erreurs.
- `web/agent_eval_api.py` : routes `/runs/{id}/trace` et `/runs/{id}/side_by_side`.
- `static/evaluation-case.js` (`triesBlock`, `journals`), `evaluation-compare.js`, `evaluation.js` (`readShown`, `readTraces`, `draw`, `results`, `folds`), `evaluation-ui.js` ; `markdown.js` (`renderMarkdown`, sans HTML brut).

## Serveur
- Nouveau module `agent_eval/transcript.py`, fonction pure : `transcript(run_id, result, envelopes, lang) -> Transcript`.
- `Transcript { run_id, case_id, prompt, trials: [TrialTranscript] }`, `TrialTranscript { trial, status, reason_text, forgotten: bool, steps: [TranscriptStep] }`, `TranscriptStep { actor: model|subagent|harness, kind: ask|answer|result|error|notice, title_text, tool?, arguments?, text, reasoning?, faults: [str] }`.
- Aucune coupe. Mêmes étapes, même ordre et mêmes fautes que `side_by_side` : factoriser la lecture des enveloppes (une seule règle pour décider d'une étape), ne pas recopier `steps_of`. Un test compare les deux sur un même essai.
- Un appel qui contient du texte **et** des appels d'outils montre les deux (`steps_of` laisse aujourd'hui tomber ce texte).
- La réflexion vient du champ de l'enveloppe qui la porte ; absente, pas de ligne.
- Route `GET /runs/{run_id}/transcript?case_id=…` : 404 `unknown_run`, 404 `unknown_case`. Enveloppes oubliées : 200 avec `forgotten: true`, et l'écran le dit.
- Jamais sur disque, jamais dans un log. Aucun secret : mêmes données que la trace existante, à vérifier par un test.

## Écran
- Étape 2, cas avec essais finis, de haut en bas : titre et résumé, « Les réponses », puis le tableau actuel (étapes alignées et règles), le coût, les volets repliés.
- « Les réponses » : la demande une fois, puis une colonne par essai (en-tête « Essai 1 » et son état). Dans chaque étape, le libellé (« Le modèle demande », « Le harnais rend », « Le modèle répond »), puis le texte. Demande d'outil et résultat : texte à chasse fixe ; réponse : Markdown.
- Bascule « Mis en forme » / « Texte brut » (`aria-pressed`) pour toutes les colonnes ; le choix tient quand on change de cas. En « Texte brut », la réponse est le texte exact du modèle.
- Règle non respectée : phrase à l'étape fautive avec pictogramme, jamais la seule couleur.
- Texte très long : défilement dans sa case (`tabindex="0"`, région nommée), la page ne s'allonge pas sans fin et rien n'est coupé.
- La page se redessine pendant un run : bascule, réflexion dépliée, position de défilement et focus gardés.
- Étape 3 : un cas s'ouvre sur ses réponses « Avant » et « Après » côte à côte, même composant ; si l'exécution a 3 essais, un choix d'essai par côté (le premier par défaut).
- Encadré de départ tant qu'aucune exécution n'existe : les trois phrases de la spec, et un bouton qui fait ce premier clic (`launch(cas, 3)`). Sans modèle choisi, il dit quoi faire à la place, avec le lien vers Modèles. Il disparaît au premier lancement.
- « Journal complet » devient « Journal technique » partout (`git grep`), trois langues.
- 390 px : essais l'un sous l'autre, sans défilement horizontal de la page.

## Ne bouge pas
Le calcul des verdicts, l'alignement et `/side_by_side` ; la mémoire seule ; la garde 409 pendant un run ; `footprint-table.js` (V2 le modifie en parallèle).

## Tests
- Unitaires : texte de plus de 300 caractères rendu entier, texte avec appel d'outil, réflexion, sous-agent, essai non joué, essai en erreur, enveloppes oubliées, faute sur la bonne étape, `<script>` dans une réponse rendu en texte.
- `test_agent_eval_api.py`, `test_agent_eval_side_by_side.py`, `test_agent_eval_ui.py`, et les garde-fous des consignes.
- E2E (`agent_eval`, `evaluation_page`), par clics seulement : page neuve, encadré, clic, trois réponses entières, bascule, faute à son étape, étape 3 côte à côte, 390 px, clair, sombre, projection.
