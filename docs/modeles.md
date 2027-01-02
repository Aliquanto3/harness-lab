# Modèles

[← Retour au README](../README.md)

HarnessLab utilise au choix un petit modèle local (un fichier GGUF), le modèle d'un serveur que
vous avez lancé (Ollama, llama-server) ou un modèle cloud. Pour obtenir le modèle recommandé, voir
[l'installation](installation.md#le-modèle-local).

- [Changer de modèle](#changer-de-modèle), et le [budget mémoire](#budget-mémoire)
- [Fenêtre de contexte](#fenêtre-de-contexte)
- [Utiliser un serveur déjà lancé (Ollama, llama-server)](#utiliser-un-serveur-déjà-lancé-ollama-llama-server)
- [Modèles cloud](#modèles-cloud) : [clé, test et choix](#clé-test-et-choix),
  [particularités des fournisseurs](#particularités-des-fournisseurs),
  [ajouter ou modifier un modèle](#ajouter-ou-modifier-un-modèle)
- [Autres modèles](#autres-modèles) : catégories, modèle actif, téléchargement, fichiers non déclarés

## Changer de modèle

Le modèle se change sans relancer HarnessLab, entre deux tours (pas pendant un tour ni une
validation) :
- **Barre du bas** : le bouton qui porte le nom du modèle actif (avec « Réseau » s'il est distant)
  ouvre un menu. Il liste les fichiers GGUF du poste, les modèles d'un serveur local déjà lancé et les modèles cloud
  déclarés. Un clic sur un modèle local le charge aussitôt ; « Arrêter » rend le modèle précédent.
  Un modèle cloud ouvre d'abord son avertissement, et rien n'est envoyé avant votre accord. Un
  modèle dont la clé manque ouvre la page Modèles, au champ de cette clé.
- **Page Modèles** : cliquez sur une carte, puis « Choisir ce modèle » dans son détail (fichier ou
  modèle servi), ou « Choisir ce modèle… » pour un modèle cloud (qui ouvre d'abord l'avertissement), ou
  « Choisir ce fichier » après un chemin saisi.

**Plusieurs modèles locaux.** Qwen3.5-2B (recommandé), puis Qwen3.5-0.8B et MiniCPM5-2B
(facultatifs, voir [le modèle local](installation.md#le-modèle-local)) peuvent coexister dans `models/`. Sans choix
mémorisé, HarnessLab charge Qwen3.5-2B, sans l'enregistrer ; un choix mémorisé (MiniCPM5 par
exemple) est repris au redémarrage. Avec plusieurs fichiers dont aucun n'est Qwen3.5-2B, le
démarrage attend votre choix.

**Modèles locaux et appels d'outils.** Le lecteur d'appels est choisi d'après le gabarit du
fichier, pas d'après son nom.

| Modèle | Lecteur | Raisonnement | Taille (Q4_K_M) |
|---|---|---|---|
| Qwen3.5-2B | `qwen3_coder` | activable | 1,3 Go |
| Qwen3.5-0.8B | `qwen3_coder` | activable | 0,5 Go |
| MiniCPM5-2B | `minicpm5` | activable | 1,5 Go |
| Granite 4.0 1B | `hermes` (`<tool_call>` JSON) | non | 1,0 Go |
| Granite 4.0 350M | `hermes` (`<tool_call>` JSON) | non | 0,2 Go |

Un gabarit qui annonce `<tool_call>` sans `<function=` reçoit le lecteur `hermes` s'il passe
l'aller-retour : HarnessLab lui fait rendre un appel passé et son résultat, puis vérifie que le
lecteur relit ce même appel. Sinon, le modèle reste sans outils (SmolLM3, Falcon-H1 et Hunyuan
n'affichent pas l'appel passé, ou pas en JSON). Les variantes hybrides Granite 4.0-H passent
l'aller-retour et sont donc reconnues, mais ni proposées par l'installateur ni recommandées.

**Modèles de la Transformation.** Dans l'Atelier LLM, « Essayer avec mon texte » peut lire les
couches de deux modèles plus grands que le témoin, déclarés dans `[[llm_lab.layer_models]]` de
`harness-lab.toml` :

| Modèle (Q4_K_M, Apache-2.0) | Fichier, dans le dossier des modèles | Taille | Mémoire comptée |
|---|---|---|---|
| Granite 4.0 1B | `granite-4.0-1b-Q4_K_M.gguf` | 1,0 Go | 1 400 Mo |
| Granite 4.2 3B | `llm_lab/granite-4.2-3b-Q4_K_M.gguf` | 2,2 Go | 2 700 Mo |

Le premier est aussi le modèle de conversation du tableau ci-dessus : téléchargé depuis l'Atelier
LLM, il rejoint le menu. Le second, sous `llm_lab/`, n'y apparaît jamais.

**Lire le menu.** Chaque ligne porte le logo de l'éditeur (son initiale à défaut), le nom du
modèle, qui le sert et sa taille. Les lignes sont en trois groupes :
- « Sur ce poste » : « Fichier », un fichier GGUF chargé par HarnessLab lui-même (blob Ollama
  compris) ; « Ollama » ou « llama-server », un serveur déjà lancé sur ce poste, processus distinct
  de HarnessLab ;
- « Réseau : le texte sort du poste » : un modèle cloud, avec son fournisseur ;
- « À configurer : clé API manquante » : un modèle cloud sans clé.

Le champ du haut filtre la liste. Au clavier, les flèches, Début et Fin la parcourent sans rien
charger, Entrée choisit et Échap ferme. Un modèle local incompatible
n'y figure pas : la page Modèles le montre, avec sa raison. S'il est actif, la barre le nomme
toujours. Pendant un tour ou un chargement, le menu est bloqué et dit pourquoi. Au bas du menu,
« Gérer les modèles » ouvre la page Modèles : clé API, chemin d'un fichier, et « Chercher d'autres
modèles sur ce PC », qui lit aussi le cache Hugging Face et les dossiers de LM Studio, jamais lus au
lancement.

Dans chaque groupe, les modèles sont rangés par éditeur, puis du plus petit au plus grand ;
la taille en paramètres (« 2 B ») est lue dans l'en-tête du fichier, dans les détails d'Ollama ou
dans le nom. L'éditeur est reconnu par `content/models/publishers.yaml`
(architecture, puis nom) ; un modèle inconnu va dans « Autres éditeurs ».

**Tableau des modèles.** Au bas du menu, « Gérer les modèles » ouvre la page « Modèles »
(`/diagnostic` ; l'ancienne adresse `/models` y redirige). Une carte par modèle, groupée par
éditeur : un même fichier trouvé sous plusieurs sources (le fichier d'Ollama et le modèle
qu'Ollama sert, une copie dans le cache Hugging Face et dans LM Studio…) n'a qu'une carte,
« 2 sources », et un seul « Choisir ce modèle » : son détail propose « Exécuté par HarnessLab » ou
« Exécuté par Ollama ». Une copie de plus de 8 Mo n'est réunie qu'une fois lue en entier, en
arrière-plan ; d'ici là, ou si deux fichiers diffèrent, chacun garde sa carte. Le menu, lui,
garde une ligne par source. Un clic ouvre le détail dans un tiroir. Pour chaque modèle : éditeur, taille
(paramètres et octets), hébergement, fenêtre de contexte que HarnessLab utiliserait, appel d'outils (oui, non, inconnu) et
raisonnement (jamais, toujours, activable ou inconnu), avec la raison. Ces capacités sont lues
comme au chargement, par les mêmes règles que les cartes des briques, sans charger ni sonder le
modèle : l'en-tête du fichier GGUF (lu une fois, puis mémorisé), le gabarit de llama-server, la
déclaration d'un modèle cloud. « Inconnu » veut dire que rien ne permet de le dire avant le
chargement : un modèle Ollama dont le fichier est introuvable, un gabarit sans variable de
raisonnement qui contient `<think>` (le modèle raisonne peut-être de lui-même, HarnessLab ne sait
ni l'allumer ni l'éteindre).

Pendant le chargement, la barre du bas et la Vue humain affichent « Chargement du modèle… » avec
un chronomètre ; l'envoi est désactivé. La conversation est conservée : l'historique est
reconstruit à chaque tour avec le gabarit du nouveau modèle, et « ⋯ › Rejouer le dernier prompt »
le fait jouer par le nouveau modèle. Une ligne « Modèle : … » marque dans la Vue humain le
premier tour d'un autre modèle, et « Comparer deux tours » affiche le modèle de chaque tour. Les briques
qui exigent une capacité absente (appel d'outils, raisonnement) passent indisponibles avec leur
raison, et redeviennent disponibles au retour à un modèle qui l'offre. Un scénario qui en veut
une le signale sous sa consigne, avec la raison : par exemple, la famille Llama (Llama 3.2 via
Ollama) n'a pas de format d'appel d'outils connu de HarnessLab, donc pas d'outils, de MCP, de
skills ni de sous-agent.

Le choix est mémorisé pour les lancements suivants une fois le chargement réussi. Si le nouveau
modèle ne se charge pas (fichier incompatible, erreur), HarnessLab recharge le modèle précédent et
l'explique.

### Budget mémoire

Un seul modèle est en mémoire à la fois : l'ancien est libéré avant le
chargement du nouveau (et avant la sonde d'un fichier jamais chargé). Avant de libérer quoi que
ce soit, HarnessLab estime le coût du nouveau modèle (mémoire mesurée par la sonde, sinon taille
du fichier, plus son cache KV et une marge) et refuse le changement, chiffres à
l'appui, s'il dépasse le budget ; le modèle actif reste alors chargé. La sonde charge le
fichier une fois, dans un processus à part, avec un contexte de la taille de la fenêtre, et lui
fait lire un premier lot de 512 tokens : la mémoire qu'elle mesure comprend ses poids, le cache KV
de toute la fenêtre (llama.cpp le réserve et l'initialise en créant le contexte) et
les tampons de calcul d'un lot. Cela prend quelques dizaines de secondes de plus, une seule fois
par fichier ; un fichier sondé par une version précédente de HarnessLab est mesuré de nouveau au
lancement s'il est le modèle enregistré, sinon quand on le choisit. Une sonde à court de
mémoire ou de temps n'est pas retenue contre le fichier. Avec le budget de 4 Go, Qwen3.5-4B
devrait être refusé : 4,27 Go mesurés après 3 000 tokens lors du test du 2026-09-27 (à vérifier
sur PC avec la nouvelle sonde). Pour l'utiliser malgré tout : fermez des applications,
relevez `budget_mb` (le plafond) et au besoin `budget_ram_ratio`, ou passez en
`budget_mode = "fixed"` avec un `budget_mb` suffisant, puis relancez HarnessLab (le budget est
calculé au lancement).

Le refus dit aussi ce qu'occupe HarnessLab sans le modèle actif : la mémoire mesurée juste avant
la création de son moteur (après la libération du précédent), ou davantage si d'autres
composants se sont chargés depuis (embedding, reranker). Les poids d'un modèle sont projetés en
mémoire depuis le fichier et peuvent être bien moins présents que ce que la sonde a mesuré :
retrancher la mesure de la sonde pouvait donner « 0 Mo », ce que la mesure d'avant le moteur
évite.

**Budget calculé au lancement.** Par défaut (`budget_mode = "dynamic"`), le budget vaut le plus
petit de deux nombres : le plafond (`budget_mb` s'il est écrit ; sinon le plus grand de 4 096 Mo, NFR-2, et de 25 % de la RAM totale du poste, `budget_total_ratio`) et 60 % de la RAM disponible
au lancement (`budget_ram_ratio`). Il est calculé une seule fois, au lancement, puis ne bouge
plus pendant la séance. La ligne « memory » du diagnostic donne la RAM du poste, la RAM
disponible, la part retenue, le plafond et le budget ; chaque refus donne le même budget et son
calcul en bref, par exemple « budget de 4,0 Go (= plafond [memory] budget_mb) » ou « budget de
2,9 Go (= 60 % des 4,9 Go de RAM disponibles au lancement) » ; le diagnostic donne le calcul
complet (« plafond [memory] budget_mb de 4 096 Mo, plus petit que 60 % des 9 600 Mo de RAM
disponibles au lancement (5 760 Mo), sur 16 071 Mo »). Le budget ne descend jamais sous
512 Mo. Quand la RAM
disponible fait descendre le budget sous le plafond, le diagnostic l'avertit (sans bloquer) :
fermez des applications (navigateur, messagerie, visioconférence) puis relancez HarnessLab. Si
la RAM ne peut pas être lue, le budget est le plafond. `budget_mode = "fixed"` garde un budget
fixe de `budget_mb`, quelle que soit la RAM (« valeur fixe » dans le calcul) ; le diagnostic
avertit s'il dépasse la RAM disponible.

« Arrêter » (à droite du champ de message) interrompt un chargement en cours. Pendant la sonde
d'un fichier jamais chargé, il arrête le processus de la sonde aussitôt : rien n'est retenu
contre le fichier, et le modèle précédent revient. Pendant un chargement dans HarnessLab, il
prend effet à la fin de l'étape (libération ou chargement, que llama.cpp ne sait pas
interrompre), puis HarnessLab recharge le modèle précédent. La sonde du diagnostic de lancement,
elle, n'a pas de bouton « Arrêter ». Le budget se règle dans `harness-lab.toml` (ou
`settings.json`) :

```toml
[memory]
budget_mode = "dynamic"  # ou "fixed"
# budget_mb = 4096      # plafond imposé (dynamic) ou valeur (fixed), en Mo, modèle compris
# budget_total_ratio = 0.25  # sans budget_mb : plafond = max(4096 Mo, cette part de la RAM totale ; de 0,1 à 0,5)
budget_ram_ratio = 0.6   # part de la RAM disponible au lancement (de 0,1 à 0,9)
# gpu = "auto"          # "auto" : cherche une carte NVIDIA au lancement ; "off" : l'ignore
load_margin_mb = 256     # marge ajoutée au coût estimé de chaque modèle local
```

**Carte graphique.** Au lancement, HarnessLab cherche une carte NVIDIA (`pynvml` s'il est
installé, sinon `nvidia-smi`, 1,5 s au plus ; rien n'est installé pour cela) et la dit sur la
ligne « memory » du diagnostic : nom, mémoire vidéo totale et libre, ou « Aucune carte graphique
vue ». `[memory] gpu = "off"` l'ignore (rien n'est appelé). Pour l'instant, elle ne change pas
le budget.

## Fenêtre de contexte

La fenêtre de contexte vaut **4 096 tokens par défaut** : les scénarios sont conçus pour elle.
Elle se règle dans la barre du bas, par le bouton « Fenêtre 4 096 ▾ » juste après la jauge, à
**4 096, 8 192 ou 16 384 tokens** (par exemple quand les trois serveurs MCP en lazy loading font
déborder 4 096 tokens après le chargement d'une documentation). Le panneau donne, pour chaque
choix et pour le modèle actif, ce que la fenêtre coûte :
- **le cache KV** en mémoire (la taille d'un token du cache, lue par la sonde ou dans
  l'en-tête du fichier, multipliée par la fenêtre, en f16 : une borne haute) ; « réservé par
  llama-server (-c N), inchangé » pour un modèle de llama-server, « chez le fournisseur, aucune
  mémoire sur ce poste » pour un modèle cloud ;
- **le temps de lecture** d'une fenêtre pleine, au débit mesuré sur le dernier appel local qui a
  lu au moins 64 tokens : une borne basse (le débit baisse quand le contexte s'allonge), signalée
  au-delà des 30 s visées au premier token ; « pas encore mesuré » avant le premier message ;
- **la borne**, quand le modèle ne peut pas prendre toute la fenêtre : son contexte natif, le
  `-c` de llama-server, le quota par minute d'un fournisseur (`tpm`), ou la fenêtre qu'une
  déclaration cloud fixe (`window` : le réglage est alors désactivé) ;
- **le verdict du budget mémoire** : « Tient dans le budget », ou le refus chiffré (ce que
  demanderait le modèle avec cette fenêtre, ce qu'occupe HarnessLab sans lui, le budget et son
  calcul).

« Appliquer », entre deux tours seulement : un modèle local (fichier ou Ollama) est rechargé avec
la nouvelle fenêtre après le contrôle du budget, qui refuse avant de rien libérer ; un modèle de
llama-server est rechargé sans contrôle (sa mémoire est fixée par son `-c`) ; un modèle cloud
prend la fenêtre au tour suivant, sans rechargement. La conversation est gardée ; un échec du
rechargement ou « Arrêter » rend l'ancienne fenêtre. Un choix qui ne change pas la fenêtre
effective (llama-server lancé avec `-c 8192`, à 8 192 puis 16 384) est enregistré sans
rechargement ; une fenêtre plus petite n'est jamais refusée par le budget. Ollama est recompté comme s'il chargeait le
modèle (fichier plus cache à la nouvelle fenêtre, plus la marge), même s'il le tient déjà en
mémoire : il le recharge à son nouveau `num_ctx`. Le choix est mémorisé dans `settings.json`
(`"context": {"window": 8192}`) et repris au lancement suivant ; « Réinitialiser » ne le touche
pas. Sans modèle actif, il est enregistré pour le prochain chargement. Une autre valeur saisie à
la main dans `[context] window` reste lue, mais n'est pas proposée par le panneau.

## Utiliser un serveur déjà lancé (Ollama, llama-server)

HarnessLab peut faire tourner le modèle d'un serveur local que **vous** avez lancé : Ollama ou
llama-server (llama.cpp). HarnessLab ne lance, n'installe ni n'arrête jamais ces serveurs ; il
les interroge sur la boucle locale (`127.0.0.1`, sans proxy), aux ports de `harness-lab.toml` :

```toml
[net.loopback_ports]
ollama = 11434
llama_server = 8080

[model_servers]
connect_timeout_s = 2   # connexion au serveur
read_timeout_s = 300    # lecture de la réponse (le premier appel d'Ollama charge le modèle)
```

Lancez le serveur avant HarnessLab, par exemple `ollama serve`, ou
`llama-server -m C:\modeles\Qwen3.5-2B-Q4_K_M.gguf --port 8080 -np 1 -c 4096`. **Donnez
toujours à llama-server un `-c` égal à la fenêtre choisie** (4 096 par défaut ; 8 192 ou
16 384 si vous l'avez choisie dans « Fenêtre ▾ », voir [Fenêtre de contexte](#fenêtre-de-contexte)) : HarnessLab ne relance
jamais llama-server, et une fenêtre plus grande que son `-c` est bornée à celui-ci. Sans `-c`,
il prend tout le contexte natif du modèle (262 144 tokens pour Qwen3.5) et réserve dès son
lancement la mémoire de ce contexte entier, quelle que soit la longueur des conversations
(5 137 Mo mesurés pour le 2B lors du test du 2026-09-27, pour un fichier de 1,28 Go). Avec
plusieurs emplacements (`-np N`), `-c` est partagé entre eux : gardez `-np 1`. Le diagnostic
signale un contexte trop grand et conseille la commande à relancer. Au diagnostic, chaque
modèle servi apparaît avec l'étiquette « Local », son serveur, son adresse et sa mémoire ;
« Choisir ce modèle » le charge, comme un fichier. Il est aussi dans le menu de la barre du bas,
sous « Sur ce poste » (« Ollama », « llama-server »). Un modèle servi n'est jamais choisi
d'office ; un choix mémorisé est repris au lancement si le serveur le sert encore. Les modèles
« cloud » d'Ollama (`…-cloud`), qui tournent chez ollama.com, ne sont pas listés.

### Obtenir llama-server sans droits d'administrateur (Windows)

HarnessLab n'installe pas
llama-server. Sur un poste sans droits d'administrateur, prenez l'archive CPU officielle de
llama.cpp, `llama-bNNNNN-bin-win-cpu-x64.zip`, publiée sur `github.com/ggml-org/llama.cpp`,
décompressez-la dans votre profil (`%LOCALAPPDATA%\llama.cpp\<version>`, un dossier par
version) et lancez l'exécutable par son chemin complet : rien ne s'installe, rien ne demande
d'élévation. Dans PowerShell (Windows PowerShell 5.1 ou PowerShell 7), ligne par ligne :

```powershell
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12   # PowerShell 5.1
$px = @{}   # erreur 407 : lancez la ligne « Proxy », puis reprenez ici à Invoke-RestMethod
$rels = Invoke-RestMethod -UseBasicParsing @px "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"
$rel = $rels | Where-Object { $_.assets.name -match '^llama-b\d+-bin-win-cpu-x64\.zip$' } | Select-Object -First 1
$asset = $rel.assets | Where-Object name -match '^llama-b\d+-bin-win-cpu-x64\.zip$'
if (-not $asset) { throw "Aucune archive llama-bNNNNN-bin-win-cpu-x64.zip dans les dix dernières releases : prenez le repli b11239." }
$zip = "$env:TEMP\$($asset.name)"; $dest = "$env:LOCALAPPDATA\llama.cpp\$($rel.tag_name)"
Invoke-WebRequest -UseBasicParsing @px $asset.browser_download_url -OutFile $zip
if ($asset.digest) { if (("sha256:" + (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()) -ne $asset.digest) { throw "Empreinte SHA-256 différente de celle publiée par GitHub : archive refusée." } else { "Empreinte SHA-256 vérifiée." } }
Expand-Archive $zip -DestinationPath $dest -Force; Get-ChildItem $dest -Recurse | Unblock-File
$llama = "$dest\llama-server.exe"; & $llama --version
& $llama -m "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf" --port 8080 -np 1 -c 4096
```

La première ligne ne sert qu'à Windows PowerShell 5.1 ; `$asset.name` donne le nom de
l'archive, `& $llama --version` la version. Si le téléchargement se traîne sous PowerShell 5.1,
tapez d'abord `$ProgressPreference = "SilentlyContinue"`. Dans un nouveau terminal, sans rien
retélécharger, retrouvez l'exécutable, puis lancez-le par la dernière ligne du bloc :

```powershell
$llama = Get-ChildItem "$env:LOCALAPPDATA\llama.cpp" -Recurse -Filter llama-server.exe | Sort-Object LastWriteTime | Select-Object -Last 1 -ExpandProperty FullName
```

Ligne « Proxy » (erreur 407 seulement) :

```powershell
$px = @{ Proxy = [System.Net.WebRequest]::GetSystemWebProxy().GetProxy("https://api.github.com"); ProxyUseDefaultCredentials = $true }
```

- **Erreur 407** (le proxy demande vos identifiants) : lancez la ligne « Proxy » ci-dessous. Elle
  calcule le proxy du système (`GetSystemWebProxy().GetProxy(…)`) et fait passer `-Proxy` et
  `-ProxyUseDefaultCredentials` à `Invoke-RestMethod` et à `Invoke-WebRequest` (par `@px`, repli
  compris) ; reprenez ensuite le bloc à `Invoke-RestMethod`.
- **Aucune archive trouvée** : le bloc s'arrête (« Aucune archive … : prenez le repli b11239. »).
- **Intégrité** : quand l'API donne l'empreinte de l'archive (champ `digest`, SHA-256), le bloc
  la compare à `Get-FileHash` et refuse une archive différente. Le repli, sans l'API, ne vérifie
  rien : comparez `(Get-FileHash $zip).Hash` à l'empreinte de la page de la release si elle
  s'ouvre.
- **`Unblock-File`** retire la marque « téléchargé depuis Internet » (Mark of the Web) que
  Windows pose sur les fichiers de l'archive. Si la politique du poste l'interdit, ou si
  SmartScreen ou AppLocker bloque l'exécutable, arrêtez-vous : « non fait (poste) », sans
  contourner.
- Sous macOS ou Linux, prenez l'archive de la même release qui correspond au système.

Si ça bloque encore :
- **API GitHub refusée** (403, ou 407 qui persiste) : si `github.com` reste joignable, prenez la
  version fixe `b11239` (la dernière le 2026-09-28) par son adresse directe :

  ```powershell
  $tag = "b11239"; if (-not $px) { $px = @{} }
  $zip = "$env:TEMP\llama-$tag-bin-win-cpu-x64.zip"; $dest = "$env:LOCALAPPDATA\llama.cpp\$tag"
  Invoke-WebRequest -UseBasicParsing @px "https://github.com/ggml-org/llama.cpp/releases/download/$tag/llama-$tag-bin-win-cpu-x64.zip" -OutFile $zip
  Expand-Archive $zip -DestinationPath $dest -Force; Get-ChildItem $dest -Recurse | Unblock-File
  $llama = "$dest\llama-server.exe"; & $llama --version
  ```

- **GitHub entièrement bloqué** : récupérez la même archive sur un autre réseau ou un autre
  poste, ou auprès de votre formateur, et copiez-la dans `%TEMP%` (partage interne, OneDrive,
  clé USB). Lancez alors les deux premières lignes du bloc de repli, avec `$tag` égal à la
  version de l'archive copiée, sautez `Invoke-WebRequest` et reprenez à `Expand-Archive`.
  Aucune autre source : ni winget, ni Chocolatey, ni installeur.
- **Exécutable bloqué** (AppLocker, SmartScreen, ou « VCRUNTIME140.dll » ou « MSVCP140.dll »
  introuvable) : relevez le message exact et transmettez-le au support, sans contourner le
  blocage. HarnessLab reste utilisable avec son moteur intégré ou avec Ollama.
- Gardez `llama-server.exe` avec ses DLL : ne le copiez pas seul, et ne le décompressez pas dans
  `Program Files`.

### Ce que reçoit le serveur

**Le harnais construit toujours le texte.** Le gabarit de conversation du modèle est appliqué
par HarnessLab, comme pour un fichier : le serveur reçoit le texte déjà rendu, jamais des
messages au format chat. L'échantillonnage est celui du modèle en processus (température 0,7,
`top_p` 0,8, `top_k` 20, sans pénalité de répétition, graine aléatoire), envoyé à chaque appel.
- **llama-server** reçoit les tokens du prompt (`/completion`) et tokenise lui-même
  (`/tokenize`) : la jauge compte exactement ce que lit le modèle. C'est la voie la plus sûre.
  La fenêtre est la plus petite de la fenêtre configurée, du contexte natif et du contexte d'un
  emplacement du serveur : avec plusieurs emplacements (`-np`), llama-server partage `-c`
  entre eux, d'où une fenêtre « serveur » plus petite que `-c`. Lancez-le avec `-np 1`.
- **Ollama** reçoit le texte en mode `raw` (`/api/generate`), avec `num_ctx` égal à la fenêtre
  effective. HarnessLab compte les tokens avec le tokenizer lu dans le fichier GGUF du modèle,
  dans le dossier d'Ollama (`OLLAMA_MODELS`), par llama-cpp-python : un modèle sans GGUF
  lisible y est « incompatible », et un tokenizer que llama-cpp-python ne sait pas lire est
  refusé avec la raison, le modèle précédent restant actif. Qwen3.5 (`qwen3.5:2b`) passe avec un
  Ollama récent (test du 2026-09-27). Avec un Ollama trop ancien pour servir l'architecture
  `qwen35`, le modèle est accepté (seul son tokenizer est lu au choix), puis le premier tour
  échoue : l'erreur dit qu'Ollama ne connaît pas cette architecture et propose de mettre Ollama
  à jour ou de servir ce modèle avec llama-server, et HarnessLab revient aussitôt au modèle
  précédent (enregistré comme choix). Aucune requête légère ne permet de le savoir plus tôt :
  seul un vrai chargement par Ollama révèle le refus. Si Ollama lit plus
  de tokens que le harnais n'en a comptés, ou renvoie un raisonnement séparé (`thinking`), une
  erreur « transparence réduite » l'explique dans le journal ; s'il en lit moins, c'est son
  cache (début du prompt identique à l'appel précédent), noté pour information. Le tour
  continue dans les deux cas.

**Mémoire.** En mode serveur, aucun modèle ne reste chargé dans HarnessLab (seul le tokenizer
d'un modèle Ollama y est ouvert, sans les poids). Le budget `[memory]` compte le modèle servi :
- déjà en mémoire (le modèle de llama-server, un modèle qu'Ollama a déjà chargé) : compté pour
  ce qu'il occupe, jamais refusé, puisque le choisir n'ajoute rien. Pour llama-server, c'est la
  taille de son fichier plus son cache KV pour tout son contexte (`n_ctx`, lu dans
  `/props`), la taille d'un token du cache étant lue dans l'en-tête du fichier GGUF (sans les
  poids, sans llama.cpp) ; si HarnessLab ne peut pas lire ce fichier, le chiffre affiché le dit
  et ne compte que la taille du fichier. Pour Ollama, la mémoire qu'il annonce (`/api/ps`) ;
- pas encore chargé par Ollama : compté pour la taille de son fichier plus son cache KV
  (f16) à la fenêtre, lu dans l'en-tête du fichier (la ligne du diagnostic), plus la
  marge `load_margin_mb` au moment du choix (elle couvre aussi le tokenizer), et refusé,
  chiffres à l'appui, s'il dépasse le budget. Jamais la mémoire mesurée par la sonde de son
  fichier : elle mesure llama-cpp-python dans un processus de HarnessLab (tampons de calcul
  compris), pas Ollama. Par exemple `llama3.2:3b` (2,0 Go) : ≈ 2,3 Go au diagnostic, ≈ 2,6 Go
  avec la marge, sous un budget de 4 096 Mo. Un cache quantifié ou `OLLAMA_NUM_PARALLEL` > 1
  dans Ollama changent sa mémoire réelle (à vérifier sur PC).

En quittant un modèle Ollama (changement de modèle ou fermeture de HarnessLab), HarnessLab demande
à Ollama de le décharger (`keep_alive: 0`), seulement s'il l'a fait charger : un modèle
qu'Ollama avait déjà en mémoire (utilisé par un autre programme) n'est jamais déchargé. Le
schéma d'architecture dessine le modèle servi hors du cadre Harnais, sur le poste de travail :
c'est un processus distinct.

## Modèles cloud

Un modèle cloud compatible OpenAI peut remplacer le SLM local : plus rapide, meilleur avec les
outils, et il montre un vrai appel hors du poste. Les préréglages Groq (`openai/gpt-oss-120b`),
Mistral (`mistral-small-latest`), Gemini (`gemini-3.5-flash-lite`) et Gemma
(`gemma-4-26b-a4b-it`, tous deux sur Google AI Studio) sont déclarés dans `harness-lab.toml` ;
NVIDIA et OpenRouter y figurent en exemples commentés, avec leur avertissement.

### Clé, test et choix

1. **Clé.** Créez une clé API dans la console du fournisseur. Sur la page Modèles, cliquez sur la
   carte du modèle : collez la clé dans son détail (« Enregistrer la clé »). Elle est stockée sur ce poste
   seulement (`api_keys.json` dans le dossier de données), jamais affichée ni tracée, et envoyée au
   seul hôte déclaré. Si l'adresse du fournisseur change, la clé est à ressaisir. Une clé
   enregistrée ou changée ici s'applique tout de suite, y compris au modèle cloud déjà actif dans
   le harnais : inutile de relancer HarnessLab (une variable d'environnement, elle, demande une
   relance, voir ci-dessous).

   **Mistral : un plan d'abord.** Avant le premier appel, activez un plan dans la console
   Mistral, « Experiment » (gratuit) ou payant : sans plan, le compte n'a aucun quota et chaque
   appel répond 429 (« Aucun quota actif sur ce compte »).

   **Google : un modèle sans quota.** Un 429 dont le message porte « limit: 0 » veut dire que
   votre offre ne donne pas accès à ce modèle : attendre ne sert à rien, choisissez-en un autre.
   La liste de Google ne propose que ses modèles de texte, d'après leur nom ; ceux de musique,
   d'image, de vidéo, de mondes, de robotique, de décision et les agents sont laissés de côté. Un
   modèle que vous déclarez vous-même sous un tel nom (`[[cloud.models]]`) reste utilisable, avec
   un avertissement.

   **Ou par variable d'environnement.** Chaque préréglage nomme une variable (`key_env`) :
   `GROQ_API_KEY` pour Groq, `MISTRAL_API_KEY` pour Mistral, `GEMINI_API_KEY` pour Gemini et
   Gemma (même clé), `ANTHROPIC_API_KEY` pour Claude (Haiku et Sonnet, même clé) et
   `OPENAI_API_KEY` pour GPT-6 Luna. Sous Windows, sans droits administrateur :

   ```bat
   setx GROQ_API_KEY votre-clé
   ```

   `setx` n'agit que sur les **nouveaux** terminaux : fermez celui-ci, ouvrez-en un autre, puis
   `uv run harness-lab`. Le détail du modèle indique alors « Clé fournie par la variable
   GROQ_API_KEY » (le nom seul, jamais la valeur). Une clé saisie sur la page Modèles passe avant la
   variable ; une variable vide compte comme absente.

   `setx` enregistre la clé **en clair** dans l'environnement de l'utilisateur
   (`HKCU\Environment`) : tout programme lancé sous votre session peut la lire. Un terminal
   intégré à un éditeur (VS Code, par exemple) ne la voit qu'après le redémarrage complet de
   l'éditeur, pas seulement du terminal.
2. **Tester avant chaque séance.** « Tester » envoie une invite et un outil fixes, sans vos données
   (deux appels au plus), et affiche la réponse, l'appel d'outil reçu et le débit. Les offres
   gratuites et leurs quotas changent souvent : seul ce test prouve que la clé et le préréglage
   fonctionnent le jour J.
3. **Choisir.** « Choisir ce modèle… » affiche l'avertissement « Ce modèle tourne hors de votre
   poste » (ce qui part, ce qu'en fait le fournisseur, ce
   que le harnais ne voit plus) ; « Utiliser ce modèle » le confirme. Le choix est repris aux
   lancements suivants, sans nouvel avertissement. Choisi après le chargement d'un modèle, il le
   remplace sans relance (voir [Changer de modèle](#changer-de-modèle)).

### Particularités des fournisseurs

**Fenêtre de Groq.** Son quota (8 000 tokens par minute, limites de base du plan Developer ; celles du plan gratuit ne sont pas confirmées) limite la fenêtre à 4 000 tokens,
dont 1 536 réservés à la réponse : il reste **2 464 tokens utilisables**. Les scénarios lourds
(MCP en documentation complète, longue conversation) dépassent : passez en lazy loading, videz la
conversation, ou préférez Mistral.

**Gemini (Google AI Studio).** L'offre payante est obligatoire : les conditions de Google
(relues le 2026-09-30) réservent l'offre payante à tout client d'API (site, application ou
service) mis à disposition d'utilisateurs de l'EEE, de Suisse ou du Royaume-Uni, et sur l'offre
payante les contenus ne servent pas à l'entraînement. Ces règles de données s'appliquent aussi
aux utilisateurs de l'EEE sur le quota gratuit. Les prix se vérifient dans la
console (relevé le 2026-09-29 : 0,30 $ / 2,50 $ par million de tokens pour
`gemini-3.5-flash-lite`, sans hausse annoncée ; hausse au 2027-01-01 pour les 3.6 à 3.8 Flash). Le raisonnement s'allume et s'éteint avec la
brique : allumé, `thinking_level` « high » et le texte de la réflexion (entre `<thought>` et
`</thought>`) ; éteint, `reasoning_effort` « minimal ». Gemini 3.x signe une réponse qui appelle
des outils (sur le premier appel seulement quand il y en a plusieurs en parallèle) et refuse un
appel rejoué sans cette signature : HarnessLab la lui renvoie telle quelle, et à lui seul. Si la forme réelle diffère (balises, `minimal` ou `extra_body` refusés), corrigez
l'entrée `gemini` dans `settings.json`, sans toucher au code : les secours sont décrits en
commentaire dans `harness-lab.toml`. `null` n'y retire qu'une clé de premier niveau de
`reasoning.on` ou `reasoning.off` (par exemple `"extra_body": null`) : un `null` plus profond
est envoyé tel quel, et `tags` à `null` rend l'entrée invalide.

**Gemma 4 (Google AI Studio).** `gemma-4-26b-a4b-it` est un modèle ouvert de Google : un MoE de
26 milliards de paramètres au total, 4 milliards actifs par token (le menu et le tableau
lisent « 26B » dans le nom). Il est servi avec la même clé et sur le même hôte que Gemini, mais
seulement sur l'offre gratuite : aucun prix, aucun quota publié, donc aucun coût estimé et
« offre d'essai » dans l'avertissement. Conditions : Google réserve l'offre payante aux clients
d'API mis à disposition d'utilisateurs de l'EEE, et Gemma n'en a pas ; l'entrée vaut pour un
usage personnel de votre clé sur votre poste, pas pour une mise à disposition. Données : la page
tarifaire dit que l'offre gratuite sert à améliorer les produits Google, mais les utilisateurs
de l'EEE ont les règles de l'offre payante, quota gratuit compris, d'où `training = "no"` avec la
nuance dans la note. Relevé sur l'API réelle le 2026-09-30 : 262 144 tokens en entrée, 32 768 en
sortie ; le modèle réfléchit et montre sa pensée par défaut (entre `<thought>` et `</thought>`).
Brique Raisonnement allumée, HarnessLab envoie `include_thoughts` seul (explicite, et distinct du
corps éteint) ; éteinte, `reasoning_effort` « minimal » supprime la réflexion ; `thinking_level`
et `thinking_budget` sont refusés. Les appels d'outils portent la même signature de pensée que
Gemini, rejouée de la même façon. Un 429 vient du quota gratuit, non publié : s'il survient
« par seconde », posez `min_interval_s` dans `settings.json` ; au premier appel de « Tester »,
c'est le quota du compte. Une clé saisie sur la page Modèles est propre à sa ligne : saisissez-la aussi
sur la ligne Gemma, ou posez `GEMINI_API_KEY`, qui sert aux deux préréglages. Secours :
`gemma-4-31b-it` (dense, plus lent), avec son empreinte, dans `settings.json` :
`{"id": "gemma", "model": "gemma-4-31b-it", "impacts": {"provider": "google_genai", "model":
"gemma-4-31b-it"}}`.

**Claude (Anthropic, API Messages).** `claude_haiku` (`claude-haiku-5-5`, 1 000 000 tokens,
0,10 $ / 0,50 $ par million de tokens, 0,50 $ / 2,50 $ au-delà de 100 000 tokens de prompt) et `claude_sonnet` (`claude-sonnet-5`, 1 000 000 tokens,
2 $ / 10 $) passent par l'API native d'Anthropic (`api = "anthropic_messages"`), pas par une
couche compatible OpenAI : elle seule renvoie le raisonnement et accepte les outils avec lui.
Clé : `ANTHROPIC_API_KEY` ou saisie sur la page Modèles (envoyée dans l'en-tête `x-api-key`).
Conditions relevées le 2026-10-03 : les données de l'API ne servent pas à l'entraînement sans
permission expresse et sont supprimées sous 30 jours ; inférence « global » par défaut (ou
« us »), stockage aux États-Unis, pas de résidence dans l'UE. Brique Raisonnement allumée :
Haiku 5.5 (effort « low ») et Sonnet raisonnent en mode adaptatif (le modèle décide s'il
raisonne), raisonnement résumé ; le résumé s'affiche au canal Raisonnement. Les blocs de
raisonnement reçus repartent tels quels, signature comprise, au seul modèle qui les a produits.
HarnessLab réécrivant l'historique par conception (fenêtre, troncature, compression, mémoire,
briques changées), chaque requête demande à Anthropic de jeter un raisonnement devenu invalide
plutôt que de refuser l'appel ; quand il le fait, le journal le dit (« Raisonnement jeté », avec
la cause). Seuls les modèles qui font ce contrôle d'historique (Opus 5.5, Fable 5.1) peuvent
produire cette ligne : avec les préréglages actifs, Haiku 5.5 et Sonnet 5, elle n'apparaît pas.
Aucun réglage d'échantillonnage n'est envoyé à Claude : Haiku 5.5 et Sonnet 5 demandent
d'omettre température, top-p et top-k (l'Atelier LLM les grise avec la raison). Le cache de
prompt d'Anthropic est réglable (désactivé par défaut, 5 minutes ou 1 heure : `claude_cache` de `[cloud]` dans
`harness-lab.toml`, ou, dans le panneau « Fenêtre de contexte », le groupe de trois boutons
« Cache de prompt de Claude »). Opus 5.5 figure en commentaire dans `harness-lab.toml` (son
raisonnement ne s'éteint pas). Un compte sans crédit est refusé avec « le crédit du compte est épuisé » :
ajoutez du crédit dans la console Anthropic (forme de l'erreur lue dans la documentation
d'Anthropic, non mesurée).

**GPT-6 Luna (OpenAI, API Responses).** `openai_luna` (`gpt-6-luna`, 1 050 000 tokens,
0,10 $ / 0,50 $ par million de tokens, cache lu 0,01 $, écrit 0,125 $ ; au-delà de 272 000
tokens d'entrée, cache compris, toute la requête passe à 0,20 $ / 0,75 $, cache lu 0,02 $,
écrit 0,25 $ ; prix du 2026-12-29. OpenAI cite aussi une écriture « 12h » deux fois plus
chère, à demander : HarnessLab ne la demande pas) passe par l'API Responses d'OpenAI
(`api = "openai_responses"`) : par Chat Completions, GPT-6 n'appelle d'outils que raisonnement
éteint et ne renvoie jamais son raisonnement. HarnessLab l'utilise sans état (`store: false`,
jamais `previous_response_id`) : tout l'historique part à chaque appel, comme pour les autres
fournisseurs. Clé : `OPENAI_API_KEY` ou saisie sur la page Modèles (en-tête `Authorization: Bearer`).
Conditions relevées le 2026-10-03 : les données de l'API ne servent pas à l'entraînement par
défaut ; OpenAI garde des journaux de lutte contre les abus jusqu'à 30 jours, même sans
stockage des réponses, et le cache de prompt 24 heures par défaut (`prompt_cache_retention`
relevé sur l'API) ; la résidence dans l'UE demande un projet dédié et l'hôte
`eu.api.openai.com` (non préréglé). Brique Raisonnement allumée : effort « low » et résumé
automatique, affiché au canal Raisonnement ; éteinte : effort « none » (Luna n'a pas
« minimal »). Le raisonnement reçu (items `reasoning` chiffrés) repart tel quel au seul modèle
qui l'a produit. OpenAI peut exiger la vérification de l'organisation (console OpenAI) avant
d'envoyer les résumés de raisonnement : sans elle, le canal Raisonnement reste vide. Température
et top-p (Atelier LLM) ne partent que raisonnement éteint : OpenAI les refuse avec le
raisonnement. Un compte sans crédit est refusé avec « le crédit du compte est épuisé » :
ajoutez du crédit dans la console OpenAI.
GPT-6.1 Sol figure en commentaire dans `harness-lab.toml` (il raisonne toujours).

### Revenir au modèle local

Cliquez sur un fichier GGUF dans le menu des modèles de la barre du bas, ou
cliquez, page Modèles, sur la carte d'un fichier puis sur « Choisir ce modèle » : le modèle local est
rechargé sans relance, conversation gardée.

### Hôtes à autoriser

Sur le réseau de l'entreprise : `api.groq.com`, `api.mistral.ai`,
`generativelanguage.googleapis.com`, `api.anthropic.com` et `api.openai.com` (plus l'hôte de tout modèle ajouté dans `settings.json`).

### Ajouter ou modifier un modèle

Les exemples NVIDIA et OpenRouter de `harness-lab.toml` sont en TOML :
recopiez-en les champs, en JSON, dans `settings.json` (dossier de données, HarnessLab arrêté). Une
entrée nouvelle doit être complète :

```json
{
  "cloud": {
    "models": [
      {
        "id": "openrouter",
        "provider": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "meta-llama/llama-3.3-70b-instruct:free",
        "tools": true,
        "context": 131072,
        "hosting_text": "Selon le fournisseur routé par OpenRouter",
        "training": "yes",
        "notes_text": "Catalogue gratuit instable : vérifiez le nom du modèle avant la séance."
      }
    ]
  }
}
```

Une entrée de même `id` qu'un préréglage le modifie champ par champ (par exemple
`{"id": "groq", "tpm": 6000}`), et `"enabled": false` le masque. Un `settings.json` écrit
avant la version multilingue reste lu : les anciennes clés `hosting_fr`, `notes_fr`, `note_fr`
(de `impacts`) et `label_fr` (de `[rag.embedding]`, `[rag.reranker]` ou `[rag_lab.fastembed]`)
valent `hosting_text`, `notes_text`, `note_text` et `label_text`.

`hosting_text` et `notes_text` sont saisis par l'opérateur, dans `harness-lab.toml` ou
`settings.json`, et affichés tels quels dans l'avertissement et le bandeau du modèle cloud,
dans toutes les langues de l'interface, y compris après un changement de langue en cours de
séance : ils n'ont pas de traduction. Ceux des préréglages sont
en français ; pour une séance en anglais ou en allemand, redéclarez-les dans `settings.json`
dans la langue de la séance (par exemple `{"id": "groq", "hosting_text": "United States (Groq)"}`).

Quatre champs facultatifs :
- `key_env` : nom de la variable d'environnement qui fournit la clé (lettres majuscules,
  chiffres et `_`), jamais la clé elle-même.
- `min_interval_s` : délai minimal, en secondes (au plus 60), entre deux envois au même modèle,
  tour ou « Tester ». Mistral gratuit refuse (429) deux requêtes à moins d'une seconde : son
  préréglage vaut `1`. Si des 429 « par seconde » persistent, augmentez-le, par exemple
  `{"id": "mistral", "min_interval_s": 1.5}`. L'attente n'entre pas dans les durées affichées, et
  un appel refusé n'est jamais réessayé. Un 429 au premier appel de « Tester », premier envoi
  de la séance, ne vient pas de l'espacement : le quota du compte est épuisé, et
  `min_interval_s` n'y peut rien. Lisez d'abord le message du fournisseur dans le journal
  (capacité saturée ou quota), puis vérifiez le quota dans la console Mistral.
- `sampling` (Atelier LLM) : les réglages d'échantillonnage que le modèle accepte, parmi
  `"temperature"` et `"top_p"` (les deux champs de l'API compatible OpenAI) ; vide par défaut :
  le fournisseur garde les siens. Les préréglages Groq et Mistral déclarent les deux. Seul l'Atelier
  LLM les envoie ; les tours de l'atelier n'envoient aucun réglage, et top-k et min-p ne
  partent jamais chez un fournisseur.
- `pricing` (voir [FinOps](guide.md#finops-coût-estimé-des-appels-cloud)) : les prix du modèle, par exemple
  `"pricing": {"input_usd_per_mtok": 0.15, "output_usd_per_mtok": 0.6, "checked": "2026-09-29"}`.
- `impacts` (voir [GreenOps](guide.md#greenops-empreinte-estimée-des-appels-au-modèle)) : le modèle tel qu'EcoLogits le connaît, par exemple
  `"impacts": {"provider": "mistralai", "model": "mistral-small-latest", "zone": "FRA"}`.

## Autres modèles

Le Harnais ne se sert pas que d'un modèle de conversation. D'autres petits modèles travaillent en
coulisses : ils cherchent des extraits, les classent, filtrent les messages. La page Modèles les
range dans l'onglet « Autres modèles » (l'autre onglet, « LLM », garde les modèles de
conversation). Une ligne de l'onglet LLM y renvoie, avec le nombre de modèles spécialisés.

### Les catégories

Chaque modèle a sa carte : sa taille, son hébergement et son état (« Actif », « Disponible »,
« À télécharger », « Téléchargement en cours » ou « Indisponible », avec la raison). Son nom ouvre
un tiroir de détail : son rôle, qui s'en sert, sa mémoire et sa licence. Les cartes sont rangées en cinq catégories :
- **Embedding** (vectorisation) : transforme un texte en nombres pour retrouver les extraits
  proches. Il sert à la recherche (RAG, la recherche dans les documents avant de répondre).
- **Reranking** (second tri) : relit chaque extrait trouvé avec la question et les remet dans
  l'ordre de leur utilité.
- **Décision** : juge si un extrait répond à la question. Il sert à deux choix : quelle voie
  prendre (le routeur) et si la réponse s'appuie bien sur les extraits (le contrôle
  d'ancrage), tous deux dans le mode System One du Harnais (le mode qui décide avec de petits modèles). Un petit classifieur local, ou
  l'API de décision d'OpenRouter, hors du poste. Elle emploie la clé OpenRouter enregistrée sur sa
  carte ou dans l'onglet LLM (c'est la même), sinon la variable `OPENROUTER_API_KEY`, sinon, sous Windows, la même variable dans le
  registre de l'utilisateur.
- **Garde-fous** : repère les consignes cachées dans un texte (injections de prompt), les
  propos toxiques et les données personnelles.
- **Compression** : raccourcit un résultat d'outil par des règles, sans charger de modèle.

Trois filtres réduisent la liste : « Catégorie » (avec le nombre de modèles de chacune),
« Hébergement » (« Local » ou « Réseau ») et « Téléchargement » (« Téléchargés » ou
« À télécharger »). Sans résultat, la page dit « Aucun modèle ne correspond à ces filtres. ».

### Le modèle actif et ses conséquences

Pour le **reranking**, un modèle présent sur le disque et pas encore actif porte le bouton
« Rendre actif ». Un clic ne change rien tout de suite : la carte dit d'abord ce qui change (« Le
prochain tour avec reranking passera par ce modèle. Rien à refaire. »), puis « Confirmer » ou
« Annuler ». Le changement est possible seulement au repos, pas pendant un tour ni un chargement.
Ensuite :
- HarnessLab contrôle d'abord le disque (le fichier est-il là ?), et refuse s'il manque.
- Pour la mémoire, le budget est vérifié dès le clic, avant tout changement, qu'un modèle de
  reranking soit déjà chargé ou non. S'il ne suffit pas, HarnessLab refuse, chiffres à l'appui, et
  rien n'est enregistré : le modèle d'avant reste le choix. Avec un modèle déjà chargé, le calcul
  compte un remplacement (sa place est rendue) ; sans modèle chargé (reranking éteint, ou rien de
  chargé pour l'instant), il compte un ajout.
- Si le nouveau modèle ne se charge pas (budget ou fichier inutilisable), le retour en arrière
  n'existe que si un ancien modèle était chargé : il resert alors, et l'erreur le dit. Sinon, le
  choix reste enregistré, la carte affiche l'erreur et le reranking ne tourne pas : choisissez
  un autre modèle.
- Si le choix ne peut pas être enregistré, le modèle sert pour la séance seulement, et la carte le
  dit.
- Le choix est mémorisé dans `settings.json` (clé `active_models`) et passe avant la configuration
  (`[rag.reranker]` de `harness-lab.toml`). Si le modèle choisi n'existe plus au lancement suivant,
  le modèle de `[rag.reranker]` sert à sa place, avec un avertissement sur sa carte. Sans
  `[rag.reranker]` dans la configuration, aucun modèle ne le remplace et il n'y a pas
  d'avertissement : le reranking ne tourne pas.
- L'Atelier RAG garde son propre choix de reranking : « Rendre actif » ne le change pas.

Le budget mémoire est celui de [Budget mémoire](#budget-mémoire) (`budget_mb` et les réglages
voisins de `[memory]`).

**Décision : pas de bouton.** Aucun tour du Harnais ne passe par un modèle de décision pour
l'instant (seul l'Atelier RAG s'en sert, par `[rag_lab.decision.classifier]`). Il n'y a donc rien à
rendre actif : la carte le dit. Les garde-fous et la compression n'ont pas non plus de bouton.
Pour l'**embedding**, un modèle présent sur le disque porte aussi « Rendre actif ». Les vecteurs
d'un autre modèle ne valent pas ceux de l'index : la brique RAG reste indisponible jusqu'à la reconstruction de
l'index (« {model} est désormais l'embedding de la brique RAG. Reconstruisez l'index pour la rendre
disponible. »). Si l'index de ce modèle est déjà construit, la carte le dit (son index est déjà
construit) et rien n'est à refaire. L'index du modèle de `[rag.embedding]` n'est jamais écrasé : les
autres modèles ont leur propre fichier dans le dossier de données.

### Un embedding cloud pour la brique RAG

Trois cartes d'embedding sont hébergées hors du poste : `mistral-embed`, `gemini-embedding-001` et
`text-embedding-3-small`, déclarées en `[[cloud.embeddings]]` dans `harness-lab.toml`, avec leur prix. Elles servent à
la brique RAG seulement ; l'Atelier RAG les montre grisées.
- **La clé** est celle du fournisseur, saisie dans l'onglet LLM. Sans elle, la carte est indisponible
  et le dit.
- **Ce qui part** : à la construction de l'index, les extraits des documents ouverts à tous ; ensuite,
  chaque question posée avec la brique RAG. Un avertissement le dit avant « Rendre actif », et avant
  chaque construction ou reconstruction de l'index. Il ne vaut que pour ce qu'il montre : si le modèle,
  la langue ou le corpus a changé entre-temps, rien ne part et il est à relire.
- **Ce qui ne part pas** : les documents réservés aux RH. Ils ne sont pas indexés, la recherche ne les
  trouve donc pas ; le tiroir de la brique RAG en donne le nombre. Seule
  l'audience compte : un document de thème RH ouvert à tous (l'accord de télétravail) part.
- **Jamais de relais local.** Sans clé, avec une clé refusée ou au plafond de dépense
  (`max_session_usd`), la recherche est indisponible, avec la raison. L'index reste sur le disque et
  ressert dès que la cause disparaît. Un embedding cloud choisi puis désactivé ou retiré de la
  configuration arrête aussi la recherche, jusqu'à ce que vous choisissiez un autre modèle. Après une panne du réseau, la question suivante réessaie.
- **Un index par déclaration** : changer l'adresse, le modèle ou `passage_prefix` d'une entrée, ou son
  fournisseur, demande de reconstruire l'index.
- **La dépense** s'ajoute au total de la séance, et le plafond est vérifié avant chaque envoi. Une
  construction arrêtée ou en échec peut avoir coûté : le tiroir de la brique RAG donne la somme.

### Télécharger un modèle

Un modèle « À télécharger » a un bouton « Télécharger » sur sa carte, et « Arrêter » pendant le
téléchargement. Un seul téléchargement à la fois : les autres boutons sont grisés (« Un
téléchargement est déjà en cours. »). Si le téléchargement échoue, le détail est dans le journal
des événements, en bas d'Orchestration.

En tête de l'onglet, « Tout télécharger » prend les modèles un par un, après avoir écrit leur nombre
et la taille totale, et après avoir vérifié la place pour le tout. La page dit où elle en est (par exemple 2 sur 4), un échec
n'arrête pas la suite et il est nommé à la fin ; « Arrêter » efface le fichier en cours (la page le dit avant le clic), les
suivants ne partent pas et les modèles finis restent. Ne sont pas compris, avec leur raison
écrite : un modèle sous licence à accepter, un modèle dont un extra manque, et le classifieur de
décision local quand une clé OpenRouter est enregistrée.

### Tout installer

Au premier lancement, s'il manque un composant (un [extra](installation.md#extras-optionnels)) ou un
modèle, la page Modèles ouvre la fenêtre « Tout installer ». Elle liste ce qui manque avec les tailles, et
rien ne part avant un clic. « Plus tard » ou Échap la ferme pour de bon ; le bouton « Tout installer »
de la page la rouvre à tout moment. Fenêtre fermée, l'installation continue, et une ligne à côté de ce
bouton dit où elle en est.

HarnessLab installe d'abord les composants, un par un, puis les modèles : Qwen3.5-2B si aucun modèle
de conversation n'est utilisable sur ce poste, le modèle témoin de l'Atelier LLM, puis ceux de
l'onglet Autres modèles. La place est vérifiée avant le départ. Un échec n'arrête pas la suite : le bilan le nomme et
propose « Réessayer ». Pendant l'installation, vous pouvez parcourir les pages, mais ni envoyer de
message ni changer de modèle. « Arrêter » attend la fin du composant en cours ; pendant un modèle, il
agit tout de suite et le fichier entamé est à reprendre depuis le début. Un composant n'a pas de
pourcentage : une barre animée et la durée écoulée montrent que l'installation continue.

Ne sont pas compris, avec leur raison écrite : un modèle sous licence à accepter, le classifieur de
décision local quand une clé OpenRouter est enregistrée, et les deux plus grands modèles de l'Atelier
LLM (1,0 et 2,2 Go), à télécharger depuis cet atelier.

### Un même téléchargement partout

Ce sont les mêmes boutons que dans les cartes du Harnais (brique RAG et son reranking, mode
Composer de l'onglet 1, Construire, dans l'Atelier RAG, carte Garde-fous) : ils appellent le même téléchargement et montrent le
même état. Chacun a un lien « Voir dans Autres modèles », qui ouvre l'onglet sur la carte du
modèle. Un modèle qui ne se télécharge pas depuis la page (par exemple un modèle de la bibliothèque fastembed, à
copier à la main) le dit sur sa carte, et un modèle qui demande une clé ou un jeton le dit aussi.

### Un modèle trouvé sur le disque

Un fichier peut se trouver dans le dossier des modèles sans que rien ne le décrive. Il est alors
listé dans la section repliée intitulée Trouvés sur le disque, non déclarés, avec son rôle lu dans
l'en-tête du fichier (Embedding, Reranking ou Encodeur, un modèle qui lit un texte sans en
écrire) et sa taille. Seuls ces trois rôles sont listés : un modèle de conversation déposé là
n'apparaît pas. HarnessLab ne s'en sert pas
tant qu'il n'est pas déclaré : pour l'utiliser, ajoutez sa description à `harness-lab.toml` (ou demandez à
votre formateur). Pour un modèle de reranking, ajoutez une entrée `[[rag_lab.rerankers]]` à la
suite de celles qui existent ; pour un embedding, `[[rag_lab.embeddings]]`. Ne la mettez pas
dans `[rag.reranker]` ni `[rag.embedding]` : ces tables n'ont qu'un modèle, celui de la brique, et
y mettre un fichier le remplace. Une fois déclaré, il a sa carte et peut être rendu actif (reranking).
