# Installation détaillée

[← Retour au README](../README.md)

HarnessLab s'installe sans droits administrateur, depuis le dépôt Git ou une archive zip. La
cible est un PC Windows professionnel ; macOS et Linux suivent la même procédure, à quelques
commandes près.

- [Prérequis](#prérequis)
- [Derrière un proxy d'entreprise](#derrière-un-proxy-dentreprise)
- [Installeur en une commande](#installeur-en-une-commande)
- [Windows](#windows)
- [macOS et Linux](#macos-et-linux)
- [Le modèle local](#le-modèle-local)
- [Modèles du RAG](#modèles-du-rag)
- [Premier lancement et diagnostic](#premier-lancement-et-diagnostic)
- [Mise à jour](#mise-à-jour)
- [Extras optionnels](#extras-optionnels)

## Prérequis

- Le dépôt public HarnessLab et Git, ou une archive zip de HarnessLab (téléchargée depuis
  le dépôt, ou remise par votre formateur sur un partage interne).
- [`uv`](https://docs.astral.sh/uv/) installé pour l'utilisateur courant (aucun droit
  administrateur requis). `uv run` télécharge lui-même Python 3.13 (dans le profil utilisateur,
  sans élévation) et synchronise les dépendances depuis `uv.lock`.
- Windows 10 ou 11 **x64** (pas Windows sur ARM : le moteur `llama-cpp-python` n'y est pas
  publié), Linux ou macOS sur puce Apple (voir [macOS et Linux](#macos-et-linux)).
- Environ 4 Go d'espace disque libre pour l'installation complète (HarnessLab, Python, dépendances,
  extras, modèle Qwen et modèle témoin), 2,5 Go pour la version légère ; 4,5 Go avec les modèles du
  RAG, 6 Go avec en plus les modèles de l'Atelier RAG (deux d'embedding, un de reranking).
- Pas de carte graphique nécessaire. Le modèle recommandé occupe environ 2 Go de RAM (mesuré sur
  le PC cible) ; comme le [budget mémoire](modeles.md#budget-mémoire) en retient 60 % de la RAM
  disponible au lancement, comptez environ 4 Go de RAM libre (fermez Teams ou le navigateur au
  besoin). Les modèles de l'Atelier RAG se chargent le temps d'une exécution, en plus : environ
  1 Go chacun pour Qwen3-Reranker 0.6B (937 Mo) et Qwen3-Embedding 0.6B (1 055 Mo), mesurés sur
  le PC de développement ; le budget refuse, chiffres à l'appui, ce qui ne tient pas.
- Sur un réseau d'entreprise, les réglages de
  [Derrière un proxy d'entreprise](#derrière-un-proxy-dentreprise), avant toute commande.

## Derrière un proxy d'entreprise

- `UV_SYSTEM_CERTS=1` pour utiliser les certificats du système.
- `UV_PYTHON_INSTALL_MIRROR=<miroir>` si `releases.astral.sh` est bloqué pour le téléchargement
  de Python.
- Domaines à autoriser : `astral.sh` et `releases.astral.sh` (script d'installation de `uv`,
  `uv` lui-même et Python), PyPI (`pypi.org`, `files.pythonhosted.org`), `abetlen.github.io`
  (index de `llama-cpp-python`), `github.com` et ses domaines de téléchargement,
  dont `raw.githubusercontent.com` (installeur en une commande), `codeload.github.com`
  (archive zip ou tar.gz de HarnessLab quand Git manque) et les hôtes des releases GitHub,
  `objects.githubusercontent.com` et `release-assets.githubusercontent.com` (roue CPU de
  `llama-cpp-python`, nécessaire à la base), `huggingface.co` et `*.hf.co`.
- **Sans accès aux releases GitHub, un poste neuf ne peut pas installer HarnessLab** : la base
  elle-même en dépend (`llama-cpp-python`), et l'installeur s'arrête. Faites autoriser ces hôtes, ou
  faites la première installation sur un réseau ouvert : ensuite, HarnessLab se relance sans eux.
- Pour l'extra `guardrails` (modèle spaCy français) et pour llama-server, facultatif (voir [Obtenir llama-server sans droits d'administrateur](modeles.md#obtenir-llama-server-sans-droits-dadministrateur-windows)) :
  `api.github.com`, et les mêmes hôtes des releases GitHub.
- Pour l'Atelier MCP, serveur GitHub (connexion par code, device flow) : `github.com` (déjà
  listé ci-dessus) et `api.githubcopilot.com` (serveur MCP distant de GitHub). Voir
  [Sécurité, garde-fous et FinOps visible](securite.md#connexion-à-github).
- Pour les options cloud de la couche de décision System One de l'atelier (facultatif, avec
  une clé `OPENROUTER_API_KEY`) : `openrouter.ai`.
- Pendant les séances, selon les briques utilisées : les modèles cloud (voir
  [Hôtes à autoriser](modeles.md#hôtes-à-autoriser)) et les serveurs MCP publics,
  `learn.microsoft.com` et `mcp.data.gouv.fr` (voir le
  [programme de formation](guide.md#programme-de-formation)).

Si le proxy n'est pas détecté, indiquez-le aussi : `$env:HTTPS_PROXY = "http://proxy:port"`.
Dans PowerShell, `$env:UV_SYSTEM_CERTS = "1"` ne vaut que pour le terminal en cours ;
`setx UV_SYSTEM_CERTS 1` enregistre la variable pour les terminaux ouverts ensuite (pas pour
celui-ci). Il en va de même pour `UV_PYTHON_INSTALL_MIRROR`.

Ces réglages de proxy concernent l'installation (via `uv`), pas HarnessLab lui-même : une fois
lancée, l'application ne peut sortir que vers les hôtes de sa propre liste blanche
(`harness-lab.toml`, section `[net] allowed_hosts`). Pour autoriser un hôte supplémentaire (par
exemple un miroir interne de modèles), ajoutez-le dans `settings.json`, dans le dossier de
données (`%LOCALAPPDATA%\HarnessLab` sous Windows, `~/.local/share/harness-lab` ailleurs) :

```json
{ "net": { "allowed_hosts": ["mon-miroir-interne.exemple.com"] } }
```

Ce fichier surcharge `harness-lab.toml` sans le modifier ; les hôtes en boucle locale
(`127.0.0.1`, `localhost`) et les hôtes de proxy détectés sont toujours autorisés.

## Ouvrir PowerShell

Les commandes Windows de cette page se tapent dans PowerShell, pas dans l'invite de commandes
(CMD). Aucun droit administrateur n'est nécessaire.

1. Appuyez sur la touche Windows, tapez `PowerShell`, puis choisissez « Windows PowerShell » et
   appuyez sur Entrée. N'utilisez pas « Exécuter en tant qu'administrateur ». Sous Windows 11,
   vous pouvez aussi faire un clic droit sur le bouton Démarrer, puis choisir « Terminal ».
2. Vérifiez l'invite : elle doit commencer par `PS`, par exemple `PS C:\Users\vous>`. Si elle
   commence par `C:\` sans `PS`, vous êtes dans CMD : tapez `powershell`, puis Entrée.
3. Collez la commande avec Ctrl+V ou un clic droit, puis appuyez sur Entrée.

Pour ouvrir PowerShell directement dans un dossier, par exemple un clone de HarnessLab, ouvrez ce
dossier dans l'Explorateur, tapez `powershell` dans la barre d'adresse, puis Entrée.

## Installeur en une commande

`install.ps1` (Windows), `install.bat` (double-clic ou CMD, qui délègue à `install.ps1`) et
`install.sh` (macOS, Linux) font en une seule commande ce que fait tout le pas à pas ci-dessous :
installer `uv` s'il manque, récupérer HarnessLab, installer la base, déposer le modèle Qwen,
ajouter tous les [extras](#extras-optionnels) et le modèle témoin de l'atelier LLM
(`granite-4.0-350m-Q8_0.gguf`, 378 Mo, vérifié par SHA-256), puis lancer `uv run harness-lab`. Lancé depuis un clone ou un zip décompressé (le dossier du script contient
`pyproject.toml`), il installe sur place ; lancé depuis le web (`irm … | iex`, `curl … | bash`),
il récupère HarnessLab dans `Documents\HarnessLab` ou `~/Documents/HarnessLab`. Idempotent :
relancer la même commande plus tard rouvre HarnessLab sans retélécharger ce qui est déjà en
place. Voir la [commande du README](../README.md#installation-sous-windows) ; sous macOS ou
Linux, dans un terminal (avec `bash`, pas `sh`) :

```bash
curl -fsSL https://raw.githubusercontent.com/Aliquanto3/harness-lab/main/install.sh | bash
```

**Si un composant échoue.** Les extras s'installent d'abord tous ensemble ; en cas d'échec,
l'installeur les essaie un par un et garde ceux qui réussissent. Un extra ou le modèle témoin en
échec n'empêche ni les autres ni le lancement : la fin de l'installation nomme ce qui manque, que
l'application proposera d'installer. Seul l'échec de la base ou de Qwen (ou d'un modèle demandé par `-Models`) arrête
l'installeur ; la base échoue sur un poste neuf [sans accès aux releases GitHub](#derrière-un-proxy-dentreprise).
La place libre est vérifiée avant les téléchargements : trop juste pour l'installation complète,
l'installeur saute ce qui ne tient pas et le nomme ; trop juste pour la base et Qwen, il s'arrête.

**Version légère.** `-Minimal` (PowerShell, `install.bat`), `--minimal` (bash) ou
`HARNESS_LAB_MINIMAL=1` (partout) n'installe que la base et Qwen, sans extra ni modèle témoin.
Exemples : `.\install.ps1 -Minimal` ; `curl -fsSL <url de install.sh> | bash -s -- --minimal`.
Sur une installation complète, l'option ne retire rien.

Surcharges utiles pour un cas particulier : `-InstallDir`/`-DataDir` (PowerShell) ou
`HARNESS_LAB_INSTALL_DIR`/`HARNESS_LAB_DATA_DIR` (bash) changent les dossiers ; `-DryRun`/
`HARNESS_LAB_DRY_RUN=1` affiche les dossiers résolus sans rien installer ni télécharger ;
`-NoLaunch`/`HARNESS_LAB_NO_LAUNCH=1` installe tout sans ouvrir l'application à la fin. Les options
PowerShell se passent à `.\install.ps1` ou à `install.bat` depuis un clone (par exemple
`.\install.ps1 -DryRun`) ; `irm … | iex` n'en transmet aucune, utilisez alors
`& ([scriptblock]::Create((irm <url de install.ps1>))) -DryRun`. Côté bash, les variables se
placent devant `bash` : `curl -fsSL <url de install.sh> | HARNESS_LAB_DRY_RUN=1 bash`.

**Modèles locaux facultatifs.** `-Models id1,id2` (PowerShell) ou `HARNESS_LAB_MODELS=id1,id2` (bash,
et PowerShell sous `irm … | iex`) télécharge en plus les modèles choisis, à côté de Qwen3.5-2B,
avec le même schéma idempotent (`.part`, puis renommage) et une vérification d'empreinte SHA-256
(un fichier non conforme est supprimé et l'installeur s'arrête). Sans l'option, seuls
Qwen3.5-2B et le modèle témoin sont téléchargés (`granite-4.0-350m`, en Q4_K_M, est un autre
fichier que le témoin, en Q8_0). Un identifiant inconnu arrête l'installeur avant tout
téléchargement ; `-Models list` (ou `HARNESS_LAB_MODELS=list`) affiche la table et s'arrête.

| Identifiant | Fichier | Taille | Licence |
|---|---|---|---|
| `qwen3.5-0.8b` | `Qwen3.5-0.8B-Q4_K_M.gguf` | 0,5 Go | Apache-2.0 |
| `minicpm5` | `MiniCPM5-2B-Q4_K_M.gguf` | 1,5 Go | Apache-2.0 |
| `granite-4.0-350m` | `granite-4.0-350m-Q4_K_M.gguf` | 0,2 Go | Apache-2.0 |
| `granite-4.0-1b` | `granite-4.0-1b-Q4_K_M.gguf` | 1,0 Go | Apache-2.0 |

Exemples : `.\install.ps1 -Models qwen3.5-0.8b` ; `curl -fsSL <url de install.sh> |
HARNESS_LAB_MODELS=qwen3.5-0.8b bash`. `-WithMiniCPM` et `HARNESS_LAB_WITH_MINICPM=1` restent des
alias de `minicpm5`. Voir [Le modèle local](#le-modèle-local).

Si l'installeur échoue (politique du poste, proxy), suivez le pas à pas manuel ci-dessous.

## Windows

Dans PowerShell (pas CMD), installez d'abord `uv` dans votre profil, puis fermez et rouvrez
le terminal pour que la commande `uv` soit reconnue :

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Dans le nouveau terminal PowerShell (pas CMD), récupérez HarnessLab, déposez le modèle (1,28 Go), puis lancez :

```powershell
git clone <adresse-du-dépôt>
cd <dossier-cloné>

New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\HarnessLab\models" | Out-Null
$ProgressPreference = "SilentlyContinue"   # sinon PowerShell 5.1 télécharge très lentement
$qwen = "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"
Invoke-WebRequest -UseBasicParsing "https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf" -OutFile "$qwen.part"
# Le fichier n'est gardé que si son empreinte est la bonne.
if ((Get-FileHash "$qwen.part" -Algorithm SHA256).Hash -eq "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223") { Move-Item -Force "$qwen.part" $qwen }
else { Remove-Item "$qwen.part"; Write-Error "Qwen incomplet ou modifié : recommencez le téléchargement." }

uv run harness-lab
```

Si le téléchargement du modèle échoue derrière le proxy (erreur 407 notamment), prenez
[le fichier](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf)
avec le navigateur et copiez-le dans `%LOCALAPPDATA%\HarnessLab\models`. Vérifiez-le ensuite :
`(Get-FileHash "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf").Hash` doit donner
`AAF42C8B7C3CAB2BF3D69C355048D4A0EE9973D48F16C731C0520EE914699223`.

Au premier clone, Git vous demande de vous authentifier auprès de l'hébergeur du dépôt. Avec
l'archive zip, décompressez-la, ouvrez un terminal dans le dossier obtenu, puis lancez
`uv run harness-lab`.

Placez HarnessLab hors de OneDrive et des lecteurs réseau, par exemple dans
`%USERPROFILE%\harness-lab` : son environnement Python compte des milliers de fichiers. Lancez
les commandes depuis le dossier qui contient `pyproject.toml` (une archive zip décompressée
par l'Explorateur ajoute souvent un niveau de dossier).

Le premier `uv run harness-lab` télécharge plusieurs centaines de Mo et prend quelques minutes.
Pour arrêter HarnessLab, faites Ctrl+C dans le terminal (ou fermez-le) ; pour le relancer,
retapez `uv run harness-lab` dans le même dossier. Si le port 8420 est pris, choisissez-en un
autre : `uv run harness-lab --port 8421`.

Si la politique du poste refuse le script d'installation de `uv`, utilisez l'une des autres
méthodes de la [documentation d'uv](https://docs.astral.sh/uv/getting-started/installation/)
(archive autonome à décompresser dans le profil, par exemple). Si le poste bloque l'exécution
de programmes depuis le profil utilisateur (AppLocker, WDAC), `uv`, Python et HarnessLab ne
peuvent pas tourner : demandez une exception pour eux à votre service informatique, sans
contourner le blocage.

## macOS et Linux

La procédure est la même ; seules l'installation de `uv` et le dossier de données changent :

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"   # uv dans ce terminal, sans le rouvrir
git clone <adresse-du-dépôt> && cd <dossier-cloné>
mkdir -p ~/.local/share/harness-lab/models
qwen=~/.local/share/harness-lab/models/Qwen3.5-2B-Q4_K_M.gguf
curl -fL -o "$qwen.part" \
  https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf
# Gardé seulement si l'empreinte est la bonne (macOS : shasum -a 256 -c - à la place de sha256sum -c -).
echo "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223  $qwen.part" | sha256sum -c - && mv "$qwen.part" "$qwen"
uv run harness-lab
```

- **Dossier de données** : `~/.local/share/harness-lab` (sous macOS aussi), au lieu de
  `%LOCALAPPDATA%\HarnessLab`.
- **Linux** : x86_64 et ARM64 ; c'est la plateforme des tests de bout en bout du projet.
- **macOS** : puces Apple seulement (le moteur `llama-cpp-python` n'est publié que pour
  `arm64`), et non vérifié sur un vrai poste à ce jour.
- **Le reste de la documentation** donne les commandes en PowerShell : remplacez
  `%LOCALAPPDATA%\HarnessLab` par `~/.local/share/harness-lab`, `$env:NOM = "valeur"` par
  `export NOM=valeur` dans le terminal, et `setx NOM valeur` par cette même ligne dans votre
  profil de shell.

## Le modèle local

Le modèle recommandé est **Qwen3.5-2B en Q4_K_M** (GGUF amont publié par unsloth, licence
Apache-2.0), validé sur le PC cible. HarnessLab ne le télécharge pas : copiez le fichier `.gguf`
dans le dossier `models/` du dossier de données (`%LOCALAPPDATA%\HarnessLab\models` sous
Windows, `~/.local/share/harness-lab/models` ailleurs), ou indiquez son chemin sur la page Modèles.
Un blob GGUF d'Ollama choisi comme un fichier peut être refusé par llama-cpp-python 0.3.35
(fichier incompatible, raison expliquée, modèle précédent gardé) : préférez le fichier amont.
Servi par Ollama lui-même, le même modèle fonctionne avec un Ollama récent (`qwen3.5:2b` au test
du 2026-09-27), ou par llama-server (voir [Utiliser un serveur déjà lancé](modeles.md#utiliser-un-serveur-déjà-lancé-ollama-llama-server)).

**MiniCPM5-2B, modèle local facultatif.** `MiniCPM5-2B-Q4_K_M.gguf` (OpenBMB, licence Apache-2.0,
1,5 Go), entraîné à l'appel d'outils : il offre les briques Outils, MCP, Skills et sous-agents,
comme Qwen3.5-2B. HarnessLab le reconnaît à son gabarit de conversation. Les installateurs le
téléchargent avec `-Models minicpm5` (ou `-WithMiniCPM`, `HARNESS_LAB_WITH_MINICPM=1`) ; à la main, depuis la révision
épinglée ([le fichier](https://huggingface.co/openbmb/MiniCPM5-2B-GGUF/resolve/2079a22f3beaa4e306449978533478fe0522f4b3/MiniCPM5-2B-Q4_K_M.gguf)). Qwen3.5-2B reste le modèle recommandé : avec les deux fichiers
dans `models/` et sans choix mémorisé, HarnessLab charge Qwen3.5-2B, sans enregistrer ce choix.

**Qwen3.5-0.8B, modèle local facultatif.** `Qwen3.5-0.8B-Q4_K_M.gguf` (Unsloth, licence Apache-2.0,
0,5 Go), de la même famille que Qwen3.5-2B, donc avec le même gabarit : les briques Outils, MCP,
Skills et sous-agents fonctionnent, avec une qualité plus faible. Les installateurs le
téléchargent avec `-Models qwen3.5-0.8b` ou `HARNESS_LAB_MODELS=qwen3.5-0.8b` ; à la main, depuis la
révision épinglée ([le fichier](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/resolve/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0/Qwen3.5-0.8B-Q4_K_M.gguf)).

**Granite 4.0 Nano, modèles locaux facultatifs.** `granite-4.0-350m` (0,2 Go) et `granite-4.0-1b`
(1,0 Go), d'IBM, licence Apache-2.0, en Q4_K_M. Ils écrivent leurs appels d'outils en JSON
`<tool_call>` (lecteur `hermes`) et ne raisonnent pas. Installation par `-Models granite-4.0-1b` ou
`HARNESS_LAB_MODELS=granite-4.0-1b` ; à la main, depuis la révision épinglée
([350M](https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q4_K_M.gguf),
[1B](https://huggingface.co/ibm-granite/granite-4.0-1b-GGUF/resolve/b27c2fe3f211b7f44e80fa620177aea371099aaa/granite-4.0-1b-Q4_K_M.gguf)).

Sans modèle local, HarnessLab fonctionne aussi avec un modèle cloud : collez une clé API au
diagnostic (voir [Modèles cloud](modeles.md#modèles-cloud)).

## Modèles du RAG

La brique RAG (et l'Atelier RAG) utilise deux petits modèles GGUF, distincts du modèle de
conversation et jamais proposés comme tel ; l'Atelier RAG en propose deux de plus pour son
étape Embedding et un pour son étape Reranking. Chacun est nommé dans une seule section de
`harness-lab.toml`, qui donne aussi son adresse de téléchargement et son sha256 :

| Rôle | Fichier | Taille | Section | Dossier |
|---|---|---|---|---|
| Embedding (obligatoire pour le RAG) | `granite-embedding-107m-multilingual-Q8_0.gguf` (IBM, Apache-2.0) | 121 Mo | `[rag.embedding]` | `models/embedding/` |
| Reranking (facultatif, case « Reranking ») | `bge-reranker-v2-m3-Q4_K_M.gguf` (BAAI, Apache-2.0) | 438 Mo | `[rag.reranker]` | `models/reranker/` |
| Embedding de l'Atelier RAG (facultatif) | `multilingual-e5-small-q8_0.gguf` (intfloat, MIT) | 132 Mo | `[[rag_lab.embeddings]]` | `models/embedding/` |
| Embedding de l'Atelier RAG (facultatif) | `Qwen3-Embedding-0.6B-Q8_0.gguf` (Qwen, Apache-2.0) | 639 Mo | `[[rag_lab.embeddings]]` | `models/embedding/` |
| Reranking de l'Atelier RAG (facultatif) | `qwen3-reranker-0.6b-q8_0.gguf` (Qwen, Apache-2.0) | 639 Mo | `[[rag_lab.rerankers]]` | `models/reranker/` |

Les dossiers sont relatifs au dossier `models/` du dossier de données
(`%LOCALAPPDATA%\HarnessLab\models\embedding\` sous Windows,
`~/.local/share/harness-lab/models/embedding/` ailleurs ; de même pour `reranker\`).

**Les télécharger.** Depuis la carte RAG de l'Atelier Harnais, sans ligne de commande :
« Télécharger le modèle d'embedding », puis, dans la sous-option « Reranking », « Télécharger
le modèle de reranking ». HarnessLab vérifie la taille et le sha256 de chaque fichier.

**Les modèles d'embedding de l'Atelier RAG** (multilingual-e5-small, Qwen3-Embedding 0.6B) sont
des options de son étape Embedding, à côté de celui de la brique. Pour les télécharger, ouvrez
l'Atelier RAG (lien « RAG » de la barre de navigation), onglet « 1 Construire » : dans la colonne ARCHITECTURE, la tuile
Embedding model affiche, dans les deux modes, « N modèles à télécharger » (les modèles absents de
l'étape, celui de la brique compris : 2 sur une installation neuve où il est déjà là) ; son clic
passe en mode Composer et choisit la ligne Embedding de la séquence, où chaque modèle absent a
son bouton « Télécharger (≈ taille) » (taille et sha256 vérifiés). En mode Composer, ces boutons
sont visibles sans rien choisir. Sinon, téléchargez-les à la main (adresses `url` des entrées
`[[rag_lab.embeddings]]` de `harness-lab.toml`) et copiez-les sous ces noms exacts dans
`models/embedding/`. Sans son fichier, l'option est grisée, la raison nomme le fichier attendu ;
HarnessLab vérifie son sha256 au chargement. **Le modèle de reranking de l'Atelier RAG**
(Qwen3-Reranker 0.6B) se télécharge de même : « N modèles à télécharger » sous la tuile
Reranker (celui de la brique compris s'il manque), puis le bouton de la ligne Reranking. Une chaîne sans étape Reranking (préréglages « RAG dense », « RAG hybride ») n'a ni
tuile ni ligne Reranking : au pied du groupe MODÈLES, une phrase dit d'ajouter l'étape, et son
clic la propose dans « Ajouter un composant ». Le fichier peut aussi se placer à la main, sous
son nom exact, dans `models/reranker/` (adresse `url` de l'entrée `[[rag_lab.rerankers]]`).

**Hors ligne, ou derrière un proxy qui bloque Hugging Face.** Téléchargez les fichiers sur un
autre poste (adresses `url` des sections `[rag.embedding]` et `[rag.reranker]` de
`harness-lab.toml`, et, pour l'Atelier RAG, des entrées `[[rag_lab.embeddings]]` et
`[[rag_lab.rerankers]]`), copiez-les sous ces noms exacts dans `models/embedding/` et
`models/reranker/`, puis cliquez de nouveau sur la carte RAG ou rechargez l'Atelier RAG (ou
relancez HarnessLab).

**Les index.** Les index du corpus sont livrés avec le dépôt, un par langue :
`data/rag_index.sqlite` (français), `data/rag_index.en.sqlite` et `data/rag_index.de.sqlite`.
Il n'y a rien à construire sur une installation neuve : seul le modèle d'embedding manque. Pour
reconstruire un index (après un changement de `[rag.embedding]`, de `[rag] chunk_max_chars` ou
du corpus), utilisez « Construire l'index » sur la carte RAG, ou le script, une langue à la fois :

```bash
uv run python scripts/build_rag_index.py --download --lang fr   # télécharge d'abord l'embedding
uv run python scripts/build_rag_index.py --lang en
uv run python scripts/build_rag_index.py --lang de
```

`--download` ne prend que le modèle d'embedding (le reranker n'entre pas dans l'index) ;
`--model C:\chemin\modele.gguf` désigne un fichier copié ailleurs (le même que celui de
`[rag.embedding]`). Détails : [Brique RAG, corpus et index](guide.md#brique-rag-corpus-et-index).

**Pour l'Atelier RAG seulement :**

- FAISS et LanceDB, deux bases vectorielles de plus : `uv sync --extra rag-alt --inexact` (≈ 390 Mo,
  voir [Extras optionnels](#extras-optionnels)) ;
- fastembed, un second modèle d'embedding, est **facultatif** et n'est pas livré : voir
  [FAISS et LanceDB](guide.md#faiss-et-lancedb-extra-rag-alt) pour l'ajouter sur un poste.

## Premier lancement et diagnostic

Au lancement, HarnessLab vérifie la mémoire disponible, la présence d'un modèle GGUF, l'accès
réseau et la disponibilité du port — chaque résultat s'affiche en français dans le terminal et
sur la page Modèles. Pour ce test de présence, seuls le dossier des modèles, les chemins
explicites (dont le modèle enregistré dans `settings.json`) et Ollama (un appel à son serveur
local et son dossier `~/.ollama/models`) sont lus. Le cache Hugging Face et LM Studio ne sont
pas parcourus au démarrage : cela évite qu'une installation chargée de modèles fige le premier
lancement. Pour les ajouter, cliquez sur « Chercher d'autres modèles sur ce PC », à côté du titre
« Modèles locaux détectés » de la page Modèles : la recherche liste les fichiers trouvés sans les
tester, et le fichier que vous choisissez est testé à ce moment-là. Si aucun modèle n'est
trouvé, la page Modèles propose de saisir le chemin d'un fichier `.gguf` à la main
(partage, clé USB, cache Hugging Face, LM Studio). Avec plusieurs modèles utilisables,
cliquez sur la carte de celui que vous voulez, puis sur « Choisir ce modèle », puis ouvrez l'Atelier
Harnais par le lien « Harnais » de la barre de navigation. Pour la suite (l'interface, les
scénarios, les ateliers), voir le [guide d'utilisation](guide.md).

### Page ouverte au lancement

- Au premier lancement sur le poste, le navigateur s'ouvre sur la page Modèles
  (`http://127.0.0.1:8420/diagnostic`) au bout d'une seconde, pour voir défiler les vérifications.
- Aux lancements suivants, il s'ouvre une fois les vérifications terminées : sur l'interface principale
  (`/`) si tout est prêt, sinon sur la page Modèles. Si les vérifications durent plus de 30 s, la
  page Modèles s'ouvre.
- Si HarnessLab tourne déjà, la commande ouvre l'interface principale quand l'instance est prête,
  sinon la page Modèles.
- La page Modèles reste accessible par « Gérer les modèles », dans le menu des modèles de la barre du bas, et par le lien
  « 🛠️ Modèles » de la barre de navigation, en haut de chaque page.

### Premier lancement long sur un poste qui a beaucoup de modèles

Au démarrage, la page Modèles teste chaque fichier GGUF lu (dossier des modèles, chemins
explicites, Ollama), chacun dans un processus à part ; ceux qu'ajoute « Chercher d'autres
modèles sur ce PC » ne sont testés qu'au moment où vous en choisissez un. Sur un poste qui a beaucoup
de modèles Ollama, comptez une dizaine de minutes (18 modèles le 2026-10-02) ; la page dit
« n modèles testés sur N ». Les résultats sont gardés dans
`settings.json` : les lancements suivants ne refont pas ces tests (sauf pour un fichier modifié).

## Mise à jour

**Avec l'installeur** : `git pull` (ou un nouveau zip), puis relancez `install.bat`, `install.ps1`
ou `install.sh` depuis ce dossier. Il met à jour la base et les extras, ajoute ce qui manque, garde
vos réglages et vos modèles, et ne retélécharge rien de déjà présent.

**À la main** : `git pull` (ou un nouveau zip), puis `uv run harness-lab`, qui resynchronise la base
sur `uv.lock` et garde les extras sans les mettre à jour. Pour eux, lancez d'abord
`uv sync --all-extras --inexact`, ou `uv sync --inexact` avec les vôtres : sans `--inexact`, un
`uv sync` qui omet un extra le désinstalle.

## Extras optionnels

Certaines briques et certains ateliers demandent des dépendances supplémentaires. L'installeur en une commande
les ajoute toutes, sauf en version légère ; `uv run harness-lab` seul ne les installe pas. Les
commandes ci-dessous valent pour une installation à la main (l'installeur garde son environnement
dans le dossier de données : relancez-le plutôt). Ajoutez-les depuis le dossier de HarnessLab, HarnessLab arrêté, puis
relancez-le. `--inexact` garde les extras déjà installés : sans lui, la commande désinstallerait
ceux qu'elle ne nomme pas.

Dans l'application, aucune commande n'est nécessaire : un composant absent a son bouton
**Installer (n Mo)** là où il manque (brique Compression ou Garde-fous, option de l'Atelier RAG,
export OTLP, empreinte d'un appel local). « Tout installer », sur la page Modèles, prend tous les
composants et tous les modèles manquants d'un coup :
[Tout installer](modeles.md#tout-installer). À la main :

```bash
uv sync --extra compression --extra rag-alt --extra greenops --inexact
uv sync --all-extras --inexact   # ou tous d'un coup (environ 1,3 Go)
```

| Extra | Ce qu'il active | Taille | Détails |
|---|---|---|---|
| `compression` | La brique Compression (Headroom) | ≈ 285 Mo | [Compression du contexte](guide.md#compression-du-contexte-headroom) |
| `rag-alt` | FAISS et LanceDB dans l'Atelier RAG | ≈ 390 Mo | [FAISS et LanceDB](guide.md#faiss-et-lancedb-extra-rag-alt) |
| `greenops` | L'empreinte des modèles locaux (CodeCarbon) | ≈ 150 Mo | [GreenOps](guide.md#greenops-empreinte-estimée-des-appels-au-modèle) |
| `guardrails` | La brique Garde-fous (toxicité ONNX, Presidio et spaCy français) ; les modèles de toxicité (≈ 140 Mo) et d'injection (≈ 184 Mo) se téléchargent ensuite depuis Hugging Face, par leur bouton « Télécharger » | ≈ 500 Mo | Le modèle spaCy `fr_core_news_sm` vient des releases GitHub de spaCy : autoriser `github.com`, `objects.githubusercontent.com` et `release-assets.githubusercontent.com` derrière un proxy |
| `decision` | Le classifieur local de System One (ONNX), sans Presidio ni spaCy | ≈ 100 Mo (déjà compris dans `guardrails`) | |
| `otel` | L'export OpenTelemetry (OTLP) de l'arbre d'une exécution | moins de 5 Mo | |

Le bouton **Installer** lance `uv sync --extra <extra> --inexact --locked --no-install-project`
dans l'environnement de HarnessLab, pour les seuls extras de ce tableau, un à la fois, et dit que
l'installation est en cours, y compris tiroir fermé. Il ne s'interrompt pas (pas de bouton
« Arrêter » : un `uv sync` coupé en route laisserait l'environnement à moitié installé). Si
l'installation réussit, HarnessLab vérifie que le composant se charge ; il s'utilise alors sans
relancer HarnessLab, sauf message contraire. Fermer HarnessLab pendant l'installation arrête `uv`
au bout de 3 s : au lancement suivant, le composant est grisé et « Installer » termine le travail.
Sans réseau, l'écran dit que l'installation a échoué, montre la fin de la sortie d'uv (mots de
passe du proxy masqués) et le composant reste grisé.

**Garde-fou injection** : une fois l'extra `guardrails` installé, la brique Garde-fous propose
« Télécharger (184 Mo) » à la ligne « Injection de prompt ». Le modèle, NeuralTrust Prompt Guard OSS
small (licence MIT, ONNX quantifié par HarnessLab, sans torch), ne demande ni compte, ni jeton, ni
licence à accepter. HarnessLab n'envoie aucun jeton pour ce téléchargement, même s'il en a un.
Choisissez ensuite « Bloquer » ou « Signaler ». L'installeur ne télécharge pas ce modèle ; « Tout
télécharger » (page Modèles, onglet Autres modèles) le prend. Mémoire : environ 400 Mo au
chargement, puis 290 Mo.

Derrière un proxy, le téléchargement passe par `huggingface.co` puis par ses serveurs de fichiers
sous `*.hf.co` (par exemple `cas-bridge.xethub.hf.co`), déjà dans la liste blanche de HarnessLab : le
proxy doit autoriser les deux.

**Autre modèle d'injection : Prompt Guard 2, de Meta** (≈ 80 Mo, repris de
`gravitee-io/Llama-Prompt-Guard-2-22M-onnx`), sous licence Llama 4 Community. Dans la brique
Garde-fous, dépliez « Autre modèle : Prompt Guard 2, avec un jeton Hugging Face » : créez un compte
sur [huggingface.co](https://huggingface.co), acceptez la licence sur la fiche de
`meta-llama/Llama-Prompt-Guard-2-22M`, générez un jeton d'accès (lecture suffit), cochez « J'ai
accepté la licence Llama 4 Community sur Hugging Face », collez le jeton et cliquez sur
**Installer**. Avant tout téléchargement, HarnessLab demande avec ce jeton un petit fichier du
dépôt officiel de Meta (`config.json`, sans les poids) : si Hugging Face refuse l'accès (licence
non acceptée par ce compte, ou jeton invalide), rien n'est téléchargé. Tant qu'il sert, la brique
affiche « Built with Llama », comme l'exige la licence. Le jeton est enregistré hors du dépôt
(`<dossier de données HarnessLab>/hf_token.json`). Il n'apparaît jamais dans
le journal, la trace ni les journaux.

Pour retirer le jeton, supprimez ce fichier (et la variable `HF_TOKEN`, si vous l'avez définie : elle
sert à défaut du fichier). **Prompt Guard 2 ne se charge plus sans jeton**, même si ses fichiers
restent sur le poste ; s'il est déjà chargé, il sert jusqu'à sa libération. La brique le dit et propose
deux solutions : remettre le jeton, ou utiliser NeuralTrust, qui n'en demande pas. Tant que vous n'avez
fait ni l'un ni l'autre, et si NeuralTrust n'est pas téléchargé, les injections ne sont pas contrôlées.

Si NeuralTrust servait déjà, installer Prompt Guard 2 ne le remplace pas : « Rendre actif » puis « Confirmer », dans
Autres modèles, change de modèle, dans les deux sens. Un poste qui avait déjà Prompt Guard 2 le garde
actif après la mise à jour.
