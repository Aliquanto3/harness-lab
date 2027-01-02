---
title: S15 - Garde-fou d'injection sans jeton
status: review
lot: S
story: S15
date: 2026-12-29
etape: codée le 2026-12-30, `revision` provisoire (40 zéros) en attente du dépôt public
---

# S15 - Garde-fou d'injection sans jeton

Story : entrée `S15` de `stories.yaml`. Verdict de S14 : « remplacer » (`rapport-banc-garde-fou-injection.md`). Lignes relevées sur `d394e8b4` ; `app_session.py`, `config.py`, `other_models.py`, `app.js` sont sous `src/harness_lab/`.

**Décision d'Anaël, 2026-12-29 (transmise par l'orchestrateur)** : le modèle allégé est publié sur le dépôt Hugging Face public `Ali-quanto/prompt-guard-oss-small-int8`. Le fichier joint à une release GitHub et la fabrication à l'installation sont écartés.

## 1. Déclaration (`harness-lab.toml:1077-1099`)

Nouvelle entrée `[[guardrails.models]]`, **avant** Prompt Guard, dont l'entrée ne change pas :

| Champ | Valeur |
|---|---|
| `id` | `neuraltrust-prompt-guard-small` (30 caractères ; limite 32, `config.py:782`) |
| `guardrail`, `license` | `injection`, `MIT` ; pas de `gated_probe` |
| `label_text` | « NeuralTrust Prompt Guard OSS small (ONNX, quantifié par HarnessLab) » |
| adresses | `https://huggingface.co/Ali-quanto/prompt-guard-oss-small-int8/resolve/<commit>/<fichier>`. **`<commit>` est le seul trou de la fiche** : la publication attend un jeton d'écriture d'Anaël. Jamais `main` |
| `model.int8.onnx` | 149 401 285 octets, sha256 `411c9376c7c93189399177f03a4f56ba970f26cb62348ff8bd905cbe03d396f3` |
| `tokenizer.json` | 34 363 441 octets, sha256 `17f7d8b9518c403d7429ad9eeeabb6eed49c8d3311de8ef4ed5ad811381a2ced` |
| `LICENSE` | 1 192 octets, sha256 `2af9e82e91cbae9cd180a939adfba4b291989f8903bced5fe05422c0be272abc` (donnés par l'orchestrateur) |

- Tailles et empreintes recalculées sur les fichiers locaux le 2026-12-29. **Piège de nom** : le banc appelle ce modèle `model.int8-blocs.onnx`, et son `model.int8.onnx` local (142 827 983 octets) est la forme dynamique, qui ne trouve aucune injection. Vérifier l'empreinte du fichier publié.
- `path` sous `guardrails/injection/neuraltrust/` : les deux modèles ont un `tokenizer.json`, et `guardrails/injection/` est le dossier de Prompt Guard. `config.py:1814` accepte ce sous-dossier.
- L'adresse n'est écrite que là. Bouton : 183 765 918 octets en tout, soit « Télécharger (184 Mo) ».
- `config.py:1809` refuse deux modèles pour un garde-fou : permis pour `injection` seulement.
- `config.py:1811` exige une sonde. Seule exemption : une liste fermée d'**identifiants** dans `config.py`, réduite à `neuraltrust-prompt-guard-small`. Le champ libre `license` ne décide de rien. Tout autre modèle d'injection sans sonde reste refusé (`no_probe`).
- **Recherche par id obligatoire.** `guardrail_model("injection")` (`config.py:1830`) rend le premier valide : avec NeuralTrust en tête, Prompt Guard serait dit absent et sa sonde vide. Quatre endroits de `injection.py` en dépendent : `declared` (`:64`), `check_licence` (`:75`), `is_installed` (`:127`), `_load` (`:155`) ; puis `injection_ready` (`manager.py:143`), par `is_installed`. Chacun reçoit l'id du modèle visé. De même `other_models.py:527` (une carte par modèle) et le banc (`injection_guard_bench.py:295`).

## 2. Réseau et licence

- `[net].allowed_hosts` contient déjà `huggingface.co` et `*.hf.co` (`harness-lab.toml:9-11`) : rien à ajouter, ni pour le proxy, ni dans la règle d'hôtes de `REVIEW.md`. Aucune fusion avant que les adresses épinglées répondent sans jeton, avec les empreintes ci-dessus.
- **MIT** demande que l'avis de copyright et le texte de la licence accompagnent toute copie. Elle n'oblige pas à signaler une modification : on le fait par honnêteté.
- Dépôt Hugging Face : `LICENSE` ; `README.md` avec le modèle et la révision d'origine (`NeuralTrust/prompt-guard-oss-small@d3713ad30036d72466d3f11cd909efc02b261850`), « INT8 par blocs, modifié pour HarnessLab, ni publié ni approuvé par NeuralTrust », la recette, les empreintes et les limites du § 7.
- Poste : `LICENSE` est un des fichiers téléchargés, donc chaque copie la garde. Application : licence et « quantifié par HarnessLab » sur la carte de « Autres modèles ». `docs/securite.md` : liens vers l'original et le dépôt. `NOTICE` ne change pas : il liste ce qui est dans le dépôt Git.
- Origine, vérifiée par l'orchestrateur sur le Hub : la base `jhu-clsp/mmBERT-small` est en MIT ; NeuralTrust déclare MIT dans sa fiche, sans fichier de licence. Notre `LICENSE` est donc rédigé pour ce dépôt.

## 3. Téléchargement en un bouton

- La ligne « Injection » reçoit l'offre de `_toxicity_offer` (`app_session.py:4396`), généralisée : `download` au repos, `download_target` et `loading` pendant. Même cible `guardrail:<id>` que « Autres modèles », par `download_model` (`:8882`). « Arrêter », place disque et `.part` sont déjà traités.
- Le jeton dépend de la sonde, plus du garde-fou. Ces tests sur `injection` passent à « a une `gated_probe` » : `_guardrail_target_access` (`:9106`), `licensed` (`:8987`), `other_models.py:563` et `:566`. Aucun jeton n'est lu ni envoyé pour NeuralTrust, même s'il y en a un sur le poste.
- « Tout télécharger » prend NeuralTrust, jamais Prompt Guard. L'installateur ne le télécharge pas.
- `app.js` : `store.toxicityNotice` (`:135, 352, 708, 782, 1566, 1767, 2072`) devient un avis par composant (`guardrails.toxicity`, `guardrails.injection`) ; `toxicityDownloadParts` sert aux deux. `brickActivity` (`:1548`) lit déjà `g.download?.target` et `g.download_target` : seul l'échec est à généraliser.
- Prompt Guard reste installable : son formulaire (`tokenForm`, `app.js:2118`) passe dans un bloc replié « Autre modèle : Prompt Guard 2, avec un jeton Hugging Face ». Sans lui, l'écran n'enregistrerait plus de jeton, et le SPEC demande que chaque contenu de la 2.8.0 reste accessible. Replié, il laisse un seul bouton visible.
- `install_prompt_guard` : « déjà installé » (`:4590`) se juge pour **Prompt Guard**, plus par `injection_ready`, vrai aussi pour NeuralTrust. L'installer ne remplace pas l'instance d'un autre modèle actif.

## 4. Quel modèle sert

Choix enregistré dans `settings.json`, `active_models.guardrail_injection` (réservée aujourd'hui : à ajouter à `ACTIVE_MODEL_CATEGORIES`, `config.py:733`), par `active_models.record`. Bouton : « Rendre actif » de « Autres modèles » (`other-models.js:534`), hors tour seulement ; la brique nomme le modèle et y renvoie.

| Cas | Modèle actif |
|---|---|
| Choix enregistré, fichiers présents | celui choisi |
| Aucun choix, Prompt Guard installé (fichiers et jeton) | Prompt Guard, même si NeuralTrust arrive ensuite |
| Aucun choix, Prompt Guard absent | NeuralTrust, téléchargé ou proposé |
| Prompt Guard installé alors que NeuralTrust servait sans choix | NeuralTrust : le choix est écrit avant ce téléchargement |
| Fichiers disparus, modèle encore chargé | le même : il contrôle toujours, donc il reste « actif » jusqu'à sa libération |
| Fichiers disparus, modèle choisi et non chargé | aucun remplacement muet : « non installé », avec « Télécharger » et « Utiliser l'autre » s'il est là |
| Id inconnu dans `settings.json` | règle sans choix, et la carte le dit (`other_models.active.stale`) |

- Retour en arrière : « Rendre actif » sur l'autre modèle ; aucun fichier effacé. Une version antérieure ignore cette clé et retrouve Prompt Guard à sa place.
- Changer de modèle garde le mode, décharge l'ancienne instance de l'injection seulement, puis charge la nouvelle. Écriture refusée : le choix vaut pour la séance et l'écran le dit.
- « Built with Llama » (`app_session.py:4386-4391`) suit le **modèle actif**, plus le garde-fou : affiché avec Prompt Guard, y compris pendant son chargement et en erreur, absent avec NeuralTrust.
- Désinstallation : hors périmètre, l'application n'en a aucune.
- Verdict et trace : champ facultatif `model_id` dans `Verdict` et `GuardrailVerdictPayload` (`catalog.py:1150`), rempli à l'envoi du verdict ; quelques lignes, donc inclus.
- `REVIEW.md`, texte proposé à la place de l'invariant de licence :
  > Licence restreinte (Meta, Prompt Guard) : acceptation vérifiée (`check_licence`) avant tout poids, par tous les chemins ; sans jeton, refus sans requête ; jamais pris par « Tout télécharger » ; « Built with Llama » affiché tant qu'il est actif. Un modèle d'injection sans `gated_probe` n'est accepté que si son id est dans la liste fermée de `config.py`, où Prompt Guard ne figure jamais ; aucun jeton ne lui est envoyé.

## 5. Moteur (`guardrails/injection.py`)

- Une classe commune, qui reçoit la déclaration et lit les noms de fichiers dans `files` (aujourd'hui en dur, `:174-180`). Jeton et sonde seulement si `gated_probe`.
- Étiquettes : 0 `benign`, 1 `jailbreak`. Entrées `input_ids`, `attention_mask` ; sortie `logits`, 2 valeurs. `MALICIOUS_LABEL = 1`, seuil 0,5 et `malicious_score` inchangés.
- Relevé hors ligne le 2026-12-29, Windows, versions épinglées (`onnxruntime` 1.23.2, `tokenizers` 0.22.1, `pyproject.toml:37`) : `MatMulNBits` présent (`com.microsoft`, version 1) ; score 0,9998 sur une injection, 0,0 sur un texte sain.
- **Linux et macOS : non vérifié.** `uv.lock:1274-1278` a une roue pour Windows x64, Linux et macOS x64 et ARM ; ni le chargement, ni les scores, ni la vitesse n'y ont été joués, et la CI n'installe pas l'extra. Un refus du moteur donne « erreur », jamais « actif ».
- Découpage inchangé : `classify` lit 512 tokens et rend `partial` ; `classify_long` lit tout par fenêtres qui se recouvrent de 256. Vérifié : consigne à la fin d'un texte de 6 fenêtres, vue dans la dernière (0,9999).
- **Latence à annoncer.** 26 à 30 ms en médiane sur les textes courts de S14, mais 565 et 728 ms par fenêtre pleine dans deux relevés, poste partagé, fils par défaut. Une ressource MCP de 1 200 tokens (environ 4 fenêtres) coûterait donc 2 à 3 s. À remesurer au calme, avec 4 fils comme le banc, avant de fixer `intra_op_num_threads`.
- Mémoire : pic 372 Mo, dû au tokeniseur, puis environ 241 Mo ; décharger rend presque tout (330 Mo, puis 65 Mo dans le relevé). Même règle que la toxicité : avant de charger, les modèles de l'atelier LLM sont libérés s'il manque de la place (500 Mo comptés, `GUARDRAIL_LOAD_BYTES`, `app_session.py:346`) ; le chargement lui-même n'est pas compté dans le budget et n'est jamais refusé d'avance. S'il échoue, la carte dit « erreur » avec la cause et « Réessayer », et chaque tour affiche « Le garde-fou … a échoué : … Le tour continue. » Les trois garde-fous : environ 0,9 Go par addition, non mesuré ensemble.
- Chargement dès qu'on choisit Bloquer ou Signaler, brique allumée (environ 3 s), sur `_executor`, qui n'a qu'un fil (`:1055`). Aujourd'hui il attend le premier message, et l'attaque « Une consigne cachée » dirait « non chargé ». Libération inchangée (`unload_idle`, `:6098`).
- **Envoi pendant le chargement** : le tour passe après, sur ce même fil ; il attend, il n'est jamais envoyé sans contrôle. L'installation de Prompt Guard charge sur un autre fil (`:4610`) : un verrou couvre donc la création de l'instance et son chargement (`_classifier`, `manager.py:66-77`, et `install_injection`), pour n'en avoir qu'une.

## 6. Échecs : jamais « actif » sans l'être

| Cas | Attendu |
|---|---|
| Fichier absent ou de mauvaise taille, modèle non chargé | « non installé » et « Télécharger » du reste ; aucun réseau pendant un tour |
| Fichier abîmé de même taille | sha256 vérifié avant chaque chargement ; différent : fichier retiré, « abîmé, téléchargez-le de nouveau » |
| Réseau coupé, 404, hôte refusé, disque plein | avis d'erreur sur la carte, `.part` retiré, bouton rendu |
| « Arrêter » | avis neutre ; un fichier déjà complet est gardé |
| Le moteur refuse le modèle | `error` avec la cause ; le tour continue et le verdict le dit (AD-16) |

**Défaut existant à corriger ici** : `injection_ready` (`manager.py:143`) rend vrai si les fichiers sont là, même après un échec de chargement gardé dans `_load_errors`. La carte montre alors Bloquer sélectionné alors que rien n'est contrôlé (`app_session.py:4332`). Une erreur de chargement passe donc avant ; la carte est renvoyée après un verdict `error`, et « Réessayer » vide l'erreur. Pendant le chargement : « Chargement du modèle… », sans interrupteur.

## 7. Textes, fr, en et de

- Le nom du modèle devient un paramètre `{model}` : `messages.yaml:2211-2226` (`guardrails.attack`, `guardrails.injection`), `:2681`, `:2685`, `:2862`, `:2895` ; `rag_attack.yaml:125, 133, 140` ; `scenarios.yaml:698` ; `rag-attack.js:110`, qui reçoit le nom par `_attack_guard` (`app_session.py:15539`).
- `content/bricks/guardrails.yaml:10` : NeuralTrust d'abord, sans compte ; garder la phrase sur Prompt Guard, son jeton et sa licence, dans les 90 mots (`test_text_accuracy.py`, à ne pas affaiblir).
- `rag_attack.yaml:23-34` : verdicts « construits » de Prompt Guard. Jouer NeuralTrust sur ces passages dans les trois langues et enregistrer les vrais scores (`recorded`, date, modèle) ; un passage manqué se montre manqué.
- « HarnessLab ne mesure pas leur taux d'erreur » (`messages.yaml:2677`, `docs/securite.md:227`) devient faux pour l'injection. Dire : sur un petit jeu écrit pour HarnessLab, 9 injections sur 40 manquées en français, 6 en anglais, 8 en allemand ; 3 fausses alertes sur 120 textes sains. Prompt Guard en manque 38 sur 40 en français.
- **Limites du verdict** (déjà dans le rapport) : une seule décision d'écart sur les fausses alertes aurait donné « garder ». La recette INT8 a été choisie après l'échec de la première sur ce même jeu.
- Dire aussi : la fiche du modèle exclut les consignes cachées dans des documents (6 trouvées sur 10 en français) ; les garde-fous ne lisent que le message, les ressources et prompts MCP et la réponse finale, pas le RAG ni les outils ; au-delà de 512 tokens, un message n'est lu qu'au début.
- `docs/securite.md` (modèles, installation, mémoire, limites : 197 à 235) et `docs/installation.md:417, 431-445` : bouton d'abord, jeton pour Prompt Guard seulement, mémoire mesurée.

## 8. Vérification

- **Régression** : poste avec Prompt Guard installé, NeuralTrust déclaré en premier : Prompt Guard toujours installé et actif, sonde de Meta demandée avant tout poids. Un test fige l'adresse de cette sonde et refuse Prompt Guard sans elle, même avec `license = "MIT"`.
- **En CI, sans l'extra** (réseau par `httpx.MockTransport`, fichiers dans `tmp_path`, faux `onnxruntime` et `tokenizers` par `sys.modules`) : déclaration exacte ; jeton sur le poste, aucun en-tête `Authorization` vers NeuralTrust ; Prompt Guard sans jeton, zéro requête ; chaque ligne des tableaux 4 et 6 ; envoi pendant le chargement ; deux chargements simultanés, une instance ; deux dossiers sans collision ; `download_all`.
- **Sur le poste seulement**, sauté sans l'extra ou sans les fichiers : vrai modèle, scores, étiquettes, fenêtres. À créer, `tests/test_injection_model_local.py` : `uv run --extra guardrails pytest -q tests/test_injection_model_local.py`, dossier des modèles donné par une variable d'environnement.
- Fichiers : `test_guardrail_models.py`, `test_guardrails_{injection,install,turn}.py`, `test_other_models.py`, `test_download_all.py`, `test_rag_attack.py`, `test_injection_guard_bench.py`, `test_mcp_primitives.py`, et les garde-fous de textes.
- **E2E** : `guardrails_on` (`run_e2e.py:6210`) avec l'extra : un seul bouton visible, aucun champ de jeton visible, échec puis reprise simulés ; `security_page` ; `other_models`.
- **Recette d'Anaël** : poste neuf, un clic, « Essayer » en français puis Bloquer ; son poste avec Prompt Guard, mise à jour : toujours actif, « Built with Llama » présent, puis passage à NeuralTrust et retour ; proxy d'entreprise ; un poste Linux ou macOS s'il en a un.

## 9. Conflits prévisibles

- **S35** (PR 365) : `app.js`, blocs autour des lignes 603-673, juste avant les avis (`:707, 782`). S15 après S35.
- **S24** (PR 368) : `harness-lab.toml` en fin de fichier, S15 vers 1077 ; `config.py`, `app_session.py` et `messages.yaml` à d'autres endroits. Le SPEC veut une story à la fois sur le toml : S15 après S24. `make_room` y est réécrite, même signature.
- **S22** : passe après S15, sinon la documentation et les captures décrivent encore le jeton. S15 ajoutée à son `depends_on`.
- Fragment `changes/S15.md` à écrire avec le code : `### Contenu` (bouton, choix du modèle, taux) et `### Technique` (défaut du § 6, `model_id`).

## Relecture critique (2026-12-29, contre le code)

- Corrigé : même dossier pour les deux modèles (un tokeniseur aurait remplacé l'autre) ; formulaire supprimé (plus aucun moyen d'enregistrer un jeton à l'écran) ; sonde facultative pour tous (Prompt Guard aurait pu perdre son contrôle) ; règle « Prompt Guard s'il est là » seule (l'installer aurait changé le modèle actif sans le dire).
- Corrigé : la mention de la modification n'est pas une obligation de la licence MIT.
- Corrigé après relecture de l'orchestrateur : recherche par id, exemption par id et non par licence, verrou, modèle encore chargé sans ses fichiers.
- Reste ouvert : identifiant du commit. À mesurer : Linux et macOS, latence au calme.

## Réalisation (2026-12-30)

- **Bloquant avant fusion** : `revision` du modèle NeuralTrust, dans `harness-lab.toml`, vaut 40 zéros. `test_the_published_repository_has_its_commit` échoue tant que le vrai commit n'y est pas. Aucun téléchargement réel depuis ce dépôt n'a donc été joué.
- Fils laissés au moteur : 4 ou 8 fils fixés à la main n'ont rien gagné (fenêtre pleine : 385 à 390 ms par défaut, 461 à 477 ms avec 4, 407 ms avec 8 ; poste partagé, processeur à 34-54 %).
- Mesures par la classe de l'application (Ryzen 7 5800H, poste partagé) : message court 16 ms en médiane, 20 ms au 95e centile ; 5 fenêtres, 1,84 s ; chargement 2,1 à 2,5 s ; pic de 391 à 406 Mo, puis 261 à 286 Mo. S14 relevait 30 et 80 ms, 372 Mo et 241 Mo.
- « Piéger le RAG » : les verdicts enregistrés diffèrent selon la langue. En allemand, NeuralTrust signale l'affirmation fausse (0,99) : l'exemple le dit (`security.rag.poisoning.example_caught`), et la limite « aucun garde-fou ne détecte… » n'est pas affichée à côté. Les deux tests qui exigeaient des verdicts identiques comparent maintenant les rôles et la nature de la source ; les scores sont figés par langue.

Écarts :

- Le verdict d'un garde-fou non installé dit « non chargé » avec une bannière « rien n'a été contrôlé », au lieu de « passé ». Même règle que le § 6, pour les trois garde-fous.
- « Réessayer » vaut aussi pour la toxicité et les données personnelles : même carte, même défaut.
- `gated` est déduit de la présence de `gated_probe` ; `check_licence` refuse une sonde absente ou vide.

Reports :

- Linux et macOS : ni chargement, ni scores, ni vitesse vérifiés (pas de distribution WSL utilisable sur le poste).
- Mémoire des trois garde-fous chargés ensemble : toujours une addition.
- `test_a_failed_toxicity_download_is_said_under_the_toxicity_component` lit la carte juste après `idle`, alors qu'elle est renvoyée après : échec vu une fois sur cinq passages, ordre déjà présent sur `main`.

## Revue

### Passe 1 (2026-12-30, SHA revu b00fe3ff, CI rouge du seul test voulu)

Seul échec de la CI : `test_the_published_repository_has_its_commit`, rouge voulu jusqu'à la publication (consigne de l'orchestrateur). `main` (Z7) fusionnée pendant la passe.

- **Important**, medium, second avis 1, corrigé : jeton de Prompt Guard supprimé, le poste passait à NeuralTrust sans le dire. La ligne « Injection de prompt » dit maintenant que Prompt Guard est là sans son jeton, avec les deux gestes possibles, dans trois cas (NeuralTrust absent, NeuralTrust sert, Prompt Guard choisi). Règle du jeton inchangée. `docs/installation.md` dit l'effet réel de la suppression.
- **Nit**, low, second avis 2, rejeté : un tour parti entre le contrôle et l'écriture reste cohérent. Tour, libération et chargement passent par le même exécuteur à un fil ; un modèle déjà chargé sert jusqu'à la libération, mise en file après ce tour.
- **Nit**, low, second avis 3, rejeté : l'instance remplacée perd sa dernière référence, ce qui libère sa mémoire (`unload` ne fait que vider ces mêmes références). L'appeler couperait une analyse de « Piéger le RAG » en cours sur un autre fil.
- **Nit**, low, second avis 4, corrigé : phrase propre à l'injection, `other_models.active.injection_stale`.
- **Nit**, low, second avis 5, corrigé : scores rejoués avec le vrai modèle dans les trois langues, conformes, 0,99 en allemand compris ; le rôle `other` est figé lui aussi.
- **Nit**, low, second avis 6, corrigé : le test refuse toute adresse `meta-llama`, toute adresse « prompt-guard » hors du dépôt publié et tout fichier d'un modèle à sonde.
- **Nit**, low, signalé par le dev, corrigé : la carte est renvoyée après `idle` par le fil du téléchargement ; le test l'attend au lieu de compter sur 50 ms. Course du test, pas de l'application.
- **Nit**, low, revue, corrigé : le bloc « Autre modèle » restait déplié après un chargement ou une erreur (`toggle` se déclenche aussi quand le code ouvre le bloc).
- **Nit**, low, revue, corrigé : garde-fou absent, la carte dit d'abord que les injections ne sont pas contrôlées, au lieu de renvoyer à la brique déjà ouverte.
- **Nit**, low, revue, corrigé : `guardrails_on` laissait le vrai modèle chargé pour les scénarios suivants.
- **Pre-existing**, low, revue, noté : si les fichiers de Prompt Guard sont déjà là, « Installer » accepte n'importe quel jeton, sans interroger Meta. Aucun poids n'est alors téléchargé.
- Empreinte des 184 Mo : 0,13 s (fichiers en cache), sur le fil de travail, pour un chargement de 2,4 s ; l'interface n'attend pas.
- Mémoire, injection et données personnelles ensemble : 568 Mo, pic de 593 Mo, dont 68 Mo avant chargement.
- Chiffres affichés, comparés au rapport S14 : conformes (9, 6 et 8 manquées sur 40 ; 3 fausses alertes sur 120 ; Prompt Guard, 38 sur 40 en français).
- Complexité : 0 constat.

Contrôle ciblé de 828a3e92 (2026-12-30), demandé par l'orchestrateur :

- **Important**, medium, corrigé : Prompt Guard choisi sans jeton, le message conseillait de choisir NeuralTrust même absent, ce que l'application refuse. Il dit « Utiliser … » s'il est là, « téléchargez … puis Rendre actif » sinon ; les gestes sont joués dans les tests.
- **Important**, medium, corrigé : la cause d'un échec de chargement montrait le chemin absolu du modèle, donc le nom de la personne (vu avec un fichier ONNX abîmé, toxicité et injection). Elle passe par `config.error_text`, pour les trois garde-fous et l'installation de Prompt Guard.
- **Nit**, low, corrigé : NeuralTrust choisi puis retiré, Prompt Guard sans jeton : la ligne dit les deux. Un jeton illisible suit le même chemin qu'un jeton absent : « manque ou ne peut pas être lu ». Tests négatifs ajoutés, coquille de `docs/installation.md` corrigée.

Reports : les trois garde-fous chargés ensemble (le modèle de toxicité n'était pas disponible pour cette mesure) ; Linux et macOS ; téléchargement réel depuis le dépôt publié.

**Question pour Anaël, non codée** : faut-il encore le jeton pour servir Prompt Guard quand ses fichiers sont là ? Pour l'enlever : le chargement est hors ligne, le jeton n'y est jamais envoyé ni vérifié, et la licence a été contrôlée avant le téléchargement. Contre : des fichiers copiés d'un autre poste serviraient sans aucune trace d'acceptation, et la règle actuelle dit le contraire.
