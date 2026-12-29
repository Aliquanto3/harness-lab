---
title: S15 - Garde-fou d'injection sans jeton
status: review
lot: S
story: S15
date: 2026-12-29
etape: fiche seule, aucun code écrit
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
| adresses | `https://huggingface.co/Ali-quanto/prompt-guard-oss-small-int8/resolve/<commit>/<fichier>` ; `<commit>` donné par l'orchestrateur après publication, jamais `main` |
| `model.int8.onnx` | 149 401 285 octets, sha256 `411c9376c7c93189399177f03a4f56ba970f26cb62348ff8bd905cbe03d396f3` |
| `tokenizer.json` | 34 363 441 octets, sha256 `17f7d8b9518c403d7429ad9eeeabb6eed49c8d3311de8ef4ed5ad811381a2ced` |
| `LICENSE` | taille et sha256 à relever après publication |

- Tailles et empreintes recalculées sur les fichiers locaux le 2026-12-29. **Piège de nom** : le banc appelle ce modèle `model.int8-blocs.onnx`, et son `model.int8.onnx` local (142 827 983 octets) est la forme dynamique, qui ne trouve aucune injection. Vérifier l'empreinte du fichier publié.
- `path` sous `guardrails/injection/neuraltrust/` : les deux modèles ont un `tokenizer.json`, et `guardrails/injection/` est le dossier de Prompt Guard. `config.py:1814` accepte ce sous-dossier.
- L'adresse n'est écrite que là. Bouton : 183 764 726 octets avec le tokeniseur, soit « Télécharger (184 Mo) ».
- `config.py:1809` refuse deux modèles pour un garde-fou : permis pour `injection` seulement. `config.py:1811` exige une sonde : elle reste exigée **sauf** si `license` est dans une liste fermée (`MIT`, `Apache-2.0`). Une licence absente ou inconnue sans sonde reste refusée (`no_probe`).
- `guardrail_model("injection")` (`config.py:1830`) rend le premier valide, donc NeuralTrust. Lire Prompt Guard par son id partout où il est visé, banc compris (`injection_guard_bench.py:295`).

## 2. Réseau et licence

- `[net].allowed_hosts` contient déjà `huggingface.co` et `*.hf.co` (`harness-lab.toml:9-11`) : rien à ajouter, ni pour le proxy, ni dans la règle d'hôtes de `REVIEW.md`. Aucune fusion avant que les adresses épinglées répondent sans jeton, avec les empreintes ci-dessus.
- **MIT** demande que l'avis de copyright et le texte de la licence accompagnent toute copie. Elle n'oblige pas à signaler une modification : on le fait par honnêteté.
- Dépôt Hugging Face : `LICENSE` d'origine sans retouche ; `README.md` avec le modèle et la révision d'origine (`NeuralTrust/prompt-guard-oss-small@d3713ad30036d72466d3f11cd909efc02b261850`), « INT8 par blocs, modifié pour HarnessLab, ni publié ni approuvé par NeuralTrust », la recette, les empreintes et les limites du § 7.
- Poste : `LICENSE` est un des fichiers téléchargés, donc chaque copie la garde. Application : licence et « quantifié par HarnessLab » sur la carte de « Autres modèles ». `docs/securite.md` : liens vers l'original et le dépôt. `NOTICE` ne change pas : il liste ce qui est dans le dépôt Git.
- **À lire sur la publication**, non fait ici (aucun accès réseau) : le titulaire du copyright, et la licence du modèle de base et du tokeniseur dont NeuralTrust dérive.

## 3. Téléchargement en un bouton

- La ligne « Injection » reçoit l'offre de `_toxicity_offer` (`app_session.py:4396`), généralisée : `download` au repos, `download_target` et `loading` pendant. Même cible `guardrail:<id>` que « Autres modèles », par `download_model` (`:8882`). « Arrêter », place disque et `.part` sont déjà traités.
- Le jeton dépend de la sonde, plus du garde-fou. Quatre tests sur `injection` passent à « a une `gated_probe` » : `_guardrail_target_access` (`:9106`), `licensed` (`:8987`), `other_models.py:563` et `:566`. Aucun jeton n'est lu ni envoyé pour NeuralTrust, même s'il y en a un sur le poste.
- « Tout télécharger » prend NeuralTrust, jamais Prompt Guard. L'installateur ne le télécharge pas.
- `app.js` : `store.toxicityNotice` (`:135, 352, 708, 782, 1566, 1767, 2072`) devient un avis par composant (`guardrails.toxicity`, `guardrails.injection`) ; `toxicityDownloadParts` sert aux deux. `brickActivity` (`:1548`) lit déjà `g.download?.target` et `g.download_target` : seul l'échec est à généraliser.
- Prompt Guard reste installable : son formulaire (`tokenForm`, `app.js:2118`) passe dans un bloc replié « Autre modèle : Prompt Guard 2, avec un jeton Hugging Face ». Sans lui, l'écran n'enregistrerait plus de jeton, et le SPEC demande que chaque contenu de la 2.8.0 reste accessible. Replié, il laisse un seul bouton visible.
- `install_prompt_guard` (`:4577`) vérifie que **Prompt Guard** est installé, plus « l'injection est prête ». Il ne remplace pas l'instance d'un autre modèle actif.

## 4. Quel modèle sert

Choix enregistré dans `settings.json`, `active_models.guardrail_injection` (catégorie aujourd'hui réservée, `config.py:731`), par `active_models.record`. Bouton : « Rendre actif » de « Autres modèles » (`other-models.js:534`), hors tour seulement ; la brique nomme le modèle et y renvoie.

| Cas | Modèle actif |
|---|---|
| Choix enregistré et modèle présent | celui choisi |
| Aucun choix, Prompt Guard installé (fichiers et jeton) | Prompt Guard, même si NeuralTrust arrive ensuite |
| Aucun choix, Prompt Guard absent | NeuralTrust, téléchargé ou proposé |
| Prompt Guard installé alors que NeuralTrust servait sans choix | NeuralTrust : le choix est écrit avant ce téléchargement |
| Modèle choisi, puis supprimé | aucun remplacement muet : « non installé », avec « Télécharger » et « Utiliser l'autre » s'il est là |
| Id inconnu dans `settings.json` | règle sans choix, et la carte le dit (`other_models.active.stale`) |

- Retour en arrière : « Rendre actif » sur l'autre modèle ; aucun fichier effacé. Une version antérieure ignore cette clé et retrouve Prompt Guard à sa place.
- Changer de modèle garde le mode, décharge l'ancienne instance de l'injection seulement, puis charge la nouvelle. Écriture refusée : le choix vaut pour la séance et l'écran le dit.
- « Built with Llama » (`app_session.py:4386-4391`) suit le **modèle actif**, plus le garde-fou : affiché avec Prompt Guard, y compris en erreur, absent avec NeuralTrust.
- `REVIEW.md`, texte proposé à la place de l'invariant de licence :
  > Licence restreinte (Meta, Prompt Guard) : acceptation vérifiée (`check_licence`) avant tout poids, par tous les chemins ; sans jeton, refus sans requête ; jamais pris par « Tout télécharger » ; « Built with Llama » affiché tant qu'il est actif. Un modèle d'injection sans `gated_probe` n'est accepté que sous une licence libre de la liste fermée de `config.py` ; aucun jeton ne lui est envoyé.

## 5. Moteur (`guardrails/injection.py`)

- Une classe commune, qui reçoit la déclaration et lit les noms de fichiers dans `files` (aujourd'hui en dur, à la fin de `_load`). Jeton et sonde seulement si `gated_probe`.
- Étiquettes : 0 `benign`, 1 `jailbreak`. Entrées `input_ids`, `attention_mask` ; sortie `logits`, 2 valeurs. `MALICIOUS_LABEL = 1`, seuil 0,5 et `malicious_score` inchangés.
- Relevé hors ligne le 2026-12-29, Windows, versions épinglées (`onnxruntime` 1.23.2, `tokenizers` 0.22.1, `pyproject.toml:37`) : `MatMulNBits` présent (`com.microsoft`, version 1) ; score 0,9998 sur une injection, 0,0 sur un texte sain.
- **Linux et macOS : non vérifié.** `uv.lock:1274-1278` a une roue pour Windows x64, Linux et macOS x64 et ARM ; ni le chargement, ni les scores, ni la vitesse n'y ont été joués, et la CI n'installe pas l'extra. Un refus du moteur donne « erreur », jamais « actif ».
- Découpage inchangé : `classify` lit 512 tokens et rend `partial` ; `classify_long` lit tout par fenêtres qui se recouvrent de 256. Vérifié : consigne à la fin d'un texte de 6 fenêtres, vue dans la dernière (0,9999).
- **Latence à annoncer.** 26 à 30 ms en médiane sur les textes courts de S14, mais 565 et 728 ms par fenêtre pleine dans deux relevés, poste partagé, fils par défaut. Une ressource MCP de 1 200 tokens (environ 4 fenêtres) coûterait donc 2 à 3 s. À remesurer au calme, avec 4 fils comme le banc, avant de fixer `intra_op_num_threads`.
- Mémoire : pic 372 Mo, dû au tokeniseur, puis environ 241 Mo ; décharger rend presque tout (330 Mo, puis 65 Mo dans le relevé). Sous les 500 Mo libérés avant chargement (`GUARDRAIL_LOAD_BYTES`, `app_session.py:346`), qui restent hors du budget comme aujourd'hui. Les trois garde-fous : environ 0,9 Go par addition, non mesuré ensemble.
- Chargement dès qu'on choisit Bloquer ou Signaler, sur `_executor`, brique allumée (environ 3 s). Aujourd'hui il attend le premier message, et l'attaque « Une consigne cachée » dirait « non chargé ». Libération inchangée (`unload_idle`, `:6098`).

## 6. Échecs : jamais « actif » sans l'être

| Cas | Attendu |
|---|---|
| Fichier absent ou de mauvaise taille | « non installé » et « Télécharger » du reste ; aucun réseau pendant un tour |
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
- Dire aussi : la fiche du modèle exclut les consignes cachées dans des documents (6 trouvées sur 10 en français) ; les garde-fous ne lisent que le message, les ressources et prompts MCP et la réponse finale, pas le RAG ni les outils ; au-delà de 512 tokens, un message n'est lu qu'au début.
- `docs/securite.md` (modèles, installation, mémoire, limites : 197 à 235) et `docs/installation.md:417, 431-445` : bouton d'abord, jeton pour Prompt Guard seulement, mémoire mesurée.

## 8. Vérification

- **Tests** (réseau simulé par `httpx.MockTransport`, fichiers dans `tmp_path`) : déclaration exacte ; licence inconnue sans sonde refusée ; jeton présent sur le poste, aucun en-tête `Authorization` vers NeuralTrust ; Prompt Guard sans jeton, zéro requête ; chaque ligne des tableaux 4 et 6 ; deux dossiers sans collision ; « Built with Llama » selon le modèle actif ; `download_all`. Le vrai modèle n'est pas en CI : test marqué, sauté si l'extra ou les fichiers manquent.
- Fichiers : `test_guardrail_models.py`, `test_guardrails_{injection,install,turn}.py`, `test_other_models.py`, `test_download_all.py`, `test_rag_attack.py`, `test_injection_guard_bench.py`, `test_mcp_primitives.py`, et les garde-fous de textes.
- **E2E** : `guardrails_on` (`run_e2e.py:6210`) avec l'extra : un seul bouton visible, aucun champ de jeton visible, échec puis reprise simulés ; `security_page` ; `other_models`.
- **Recette d'Anaël** : poste neuf, un clic, « Essayer » en français puis Bloquer ; son poste avec Prompt Guard, mise à jour : toujours actif, « Built with Llama » présent, puis passage à NeuralTrust et retour ; proxy d'entreprise ; un poste Linux ou macOS s'il en a un.

## 9. Conflits prévisibles

- **S35** (PR 365) : `app.js`, blocs autour des lignes 603-673, juste avant les avis (`:707, 782`). S15 après S35.
- **S24** (PR 368) : `harness-lab.toml` en fin de fichier, S15 vers 1077 ; `config.py`, `app_session.py` et `messages.yaml` à d'autres endroits. Le SPEC veut une story à la fois sur le toml : S15 après S24. `make_room` y est réécrite, même signature.
- **S22** : passe après S15, sinon la documentation et les captures décrivent encore le jeton. S22 ne cite pas S15 dans `depends_on` : à ajouter par l'orchestrateur.

## Relecture critique (2026-12-29, contre le code)

- Corrigé : même dossier pour les deux modèles (un tokeniseur aurait remplacé l'autre) ; formulaire supprimé (plus aucun moyen d'enregistrer un jeton à l'écran) ; sonde facultative pour tous (Prompt Guard aurait pu perdre son contrôle) ; règle « Prompt Guard s'il est là » seule (l'installer aurait changé le modèle actif sans le dire).
- Corrigé : la mention de la modification n'est pas une obligation de la licence MIT.
- Reste ouvert : identifiant du commit, taille et empreinte de `LICENSE`, titulaire du copyright, modèle de base, Linux et macOS, latence au calme.
