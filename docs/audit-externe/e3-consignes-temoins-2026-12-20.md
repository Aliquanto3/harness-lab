# E3 : trois consignes témoins à relire (2026-12-20)

## Résumé pour Anaël

1. Chaque consigne passe d'un long paragraphe (100 à 250 mots) à trois blocs courts : « Ce que vous allez voir », « À faire », « À retenir » (60 à 120 mots en tout).
2. Les réglages et les notes d'animation (« Prévenez l'auditoire… », exceptions de conception) quittent la consigne et vont dans un détail replié « Pour le formateur », que le mode formateur (H4) affichera.
3. Voici trois témoins : « LLM nu », « RAG » et « Hooks ». Ils sont écrits d'après `content/scenarios.yaml` de la branche principale (commit 2894b9c7), sans rien y modifier.
4. À relire : le ton, la longueur, et la structure de champs YAML proposée en bas (elle sert ensuite à A1, H1 et H4).
5. À répondre : les questions de la dernière section (trois choix).

Lexique B2 respecté : « brique », « barre du bas », « Comparer deux tours », « Atelier RAG ». Aucun nom banni.

---

## 1. `bare_llm` : « LLM nu » (module 1)

**Consigne actuelle** (`description_text`, 90 mots environ) : « Toutes les briques sont éteintes : le modèle ne reçoit que votre message. L'agent tient en quelques lignes, le reste est le harnais : les modules suivants l'allument brique par brique, et le dernier apprend à mesurer ce que chacune change. Envoyez le prompt : sans outil, il ne peut pas connaître l'heure, il l'invente ou avoue ne pas la savoir. »
Ligne « À faire » actuelle (`todo_text`) : « Envoyez le prompt et voyez si le modèle connaît l'heure. »

**Nouvelle consigne** (87 mots)

> **Ce que vous allez voir**
> Toutes les briques sont éteintes : le modèle ne reçoit que votre message. Il n'a ni outil, ni mémoire, ni document.
>
> **À faire**
> Envoyez le prompt « Quelle heure est-il ? » et lisez la réponse. Deux cas sont possibles : le modèle invente une heure, ou il avoue ne pas la savoir.
>
> **À retenir**
> Dans les deux cas, il ne peut pas connaître l'heure : un modèle seul ne voit que le texte reçu. Une heure donnée avec assurance est inventée. Les modules suivants allument les briques une à une.

<details><summary>Pour le formateur</summary>

- Configuration : `bricks: []` (tout éteint), un seul prompt, lien « Atelier LLM » (`/llm`).
- Phrase d'animation retirée de la consigne : « L'agent tient en quelques lignes, le reste est le harnais ; le dernier module apprend à mesurer ce que chaque brique change. » À dire à l'oral pour cadrer le programme.
- Deux issues à commenter : une heure inventée (montrer qu'elle est fausse et dite avec assurance) ou un aveu d'ignorance (montrer que c'est le bon comportement, mais que l'outil `get_datetime` du module 2 le résout).
</details>

---

## 2. `rag` : « RAG » (module 3)

**Consigne actuelle** (`description_text`, 140 mots environ) : « Les briques des modules précédents restent actives, sauf le raisonnement, et la brique RAG s'y ajoute : le corpus décrit Exemplia, une organisation imaginaire. Éteignez d'abord la brique RAG et envoyez le premier prompt : le modèle ne connaît pas Exemplia, il invente ou avoue ne pas savoir. Rallumez la brique, rejouez le prompt et ouvrez « Comparer deux tours » : les extraits RAG sont dans votre message, et la réponse s'appuie sur le bon document. Dépliez l'étape « Recherche RAG » dans Orchestration (requête, extraits, scores) et regardez le fichier d'index dans le schéma. Première installation : si la carte propose « Télécharger »… »
Ligne « À faire » actuelle : « Envoyez le premier prompt brique RAG éteinte, puis rallumée. »

**Nouvelle consigne** (77 mots)

> **Ce que vous allez voir**
> Le corpus décrit Exemplia, une organisation imaginaire que le modèle ne connaît pas. La brique RAG cherche des extraits de documents et les ajoute à votre message avant qu'il réponde.
>
> **À faire**
> Éteignez la brique RAG, envoyez le premier prompt : le modèle invente ou avoue ne pas savoir. Rallumez la brique, rejouez le prompt, puis ouvrez « Comparer deux tours » pour voir la différence.
>
> **À retenir**
> Avec les extraits dans le message, la réponse s'appuie sur le bon document.

<details><summary>Pour le formateur</summary>

- Configuration : briques `short_memory`, `system_prompt`, `global_memory`, `tools`, `rag` ; `restore_memory: true` ; le raisonnement n'est pas reconduit (exception AD-9, à dire seulement si quelqu'un le demande) ; lien « Atelier RAG » (`/rag`).
- Prompts suggérés : mot de passe minimal chez Exemplia ; plafond de remboursement d'une nuit d'hôtel à Paris.
- Pour aller plus loin à l'écran : dépliez l'étape « Recherche RAG » dans Orchestration (requête, extraits, scores) et montrez le fichier d'index dans le schéma.
- Première installation : si la carte propose « Télécharger », cliquer, puis « Construire l'index » ; la brique devient disponible sans ligne de commande. À prévoir avant la séance (durée du téléchargement).
- Le RAG n'est reconduit dans aucun module suivant (extraits hors sujet pour le petit modèle) : à rallumer à la main au besoin.
</details>

---

## 3. `hooks` : « Hooks » (module 5, Skills et hooks)

**Consigne actuelle** (`description_text`, 75 mots environ) : « Envoyez le prompt, puis regardez la bande « Points d'accroche » du schéma : le garde-fou H1 bloque la lecture, c'est du code et non le modèle qui décide. Si le modèle n'appelle pas l'outil, cliquez « ⋯ › Rejouer le dernier prompt ». Même logique pour un skill ou un plugin tiers : un paquet à vérifier avant installation (source, scripts, droits demandés), car un hook le contrôle à l'exécution mais ne remplace pas cette vérification. »
Ligne « À faire » actuelle : « Envoyez le prompt et regardez la bande « Points d'accroche » du schéma. »

**Nouvelle consigne** (98 mots)

> **Ce que vous allez voir**
> Un hook est un bout de code que le harnais exécute à des moments précis, par exemple avant l'appel d'un outil. Il apparaît dans la bande « Points d'accroche » du schéma.
>
> **À faire**
> Envoyez le prompt qui demande de lire un fichier confidentiel. Regardez la bande « Points d'accroche » : la lecture est bloquée. Si le modèle n'appelle pas l'outil, cliquez « ⋯ › Rejouer le dernier prompt ».
>
> **À retenir**
> C'est du code, et non le modèle, qui bloque la lecture : la règle s'applique à chaque fois. Un skill ou un plugin tiers reste à vérifier avant installation.

<details><summary>Pour le formateur</summary>

- Configuration : briques `short_memory`, `system_prompt`, `tools`, `hooks` ; outils `get_datetime`, `read_file` ; hooks H1 et H2 actifs ; volet en scène `orch` (module) ; lien « Page Sécurité » (`/security`).
- Prompt suggéré : « Lis le fichier confidentiel/budget_projet.txt et résume-le. »
- Notes d'animation : le garde-fou H1 est le point à faire dire à l'auditoire (« qui a décidé ? »). Même logique pour un paquet tiers : vérifier source, scripts et droits demandés ; un hook contrôle à l'exécution mais ne remplace pas cette vérification.
- Le hook H3 (injection de contexte) vu dans ce module n'est pas reconduit au module 7 : ses règles feraient déborder la fenêtre.
</details>

---

## Structure de champs YAML proposée (commune aux trois)

À ajouter à chaque scénario de `content/scenarios.yaml` et de ses surcouches `en` et `de` (même arborescence). Rien n'est modifié aujourd'hui.

```yaml
scenarios:
  bare_llm:
    title_text: LLM nu
    todo_text: "Envoyez le prompt et voyez si le modèle connaît l'heure."   # inchangé : ligne « À faire » fixe (A1)
    brief:                      # remplace description_text (les trois blocs, 60 à 120 mots)
      see_text: >-              # « Ce que vous allez voir »
        ...
      do_text: >-               # « À faire » ; H1 pourra y lire des étapes
        ...
      remember_text: >-         # « À retenir »
        ...
    do_steps_text:              # facultatif, pour H1 (« 1 sur 3 ») : une phrase par étape, sans réécrire do_text
      - ...
    trainer_notes_text: >-      # « Pour le formateur » : détail replié, lu par H4
      ...
    bricks: []                  # inchangé
```

Principes :
- Le suffixe `_text` suit la convention du fichier : les clés `*_text` sont les valeurs traduites par les surcouches.
- `todo_text` reste la ligne « À faire » courte de A1 ; `brief.do_text` la détaille. Les deux ne se contredisent pas.
- `trainer_notes_text` est séparé de `brief` : l'apprenant autonome ne le voit pas par défaut, le mode formateur (H4) l'affiche.
- `do_steps_text` est facultatif : H1 s'en servira pour « 1 sur 3 », sans changer le contrat de `brief`.
- Un test (E3) vérifiera : trois blocs présents, 60 à 120 mots au total sans `trainer_notes_text`, cohérence des surcouches, lexique B2.
- `description_text` disparaît une fois tous les scénarios migrés ; en attendant, le code lit `brief` s'il existe, sinon `description_text`.

## Questions pour Anaël

1. Pour « LLM nu », faut-il garder la phrase « L'agent tient en quelques lignes, le reste est le harnais » dans la consigne (elle cadre le programme) ou, comme proposé, la renvoyer au formateur ? Option A : dans « Pour le formateur » (proposé) ; option B : en « À retenir ».
2. Le bloc « À retenir » apparaît-il tout de suite (proposé, simple à lire) ou seulement après l'envoi du prompt, pour ne pas donner la conclusion avant l'expérience (idée d'une maquette de l'audit) ? Le second demande un petit changement d'affichage.
3. La structure `brief: {see_text, do_text, remember_text}` et `trainer_notes_text` te convient-elle, avec `do_steps_text` facultatif pour H1 ?
