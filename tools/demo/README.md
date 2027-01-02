# GIF et vidéo de démonstration du README

[← Retour à Contribuer](../../CONTRIBUTING.md)

Les scripts de ce dossier régénèrent `docs/assets/harness-lab-demo.gif`,
`docs/assets/harness-lab-demo.mp4` et `docs/assets/atelier.jpg` à partir de la vraie interface.
Sept séquences :

| Prise | Ce qu'elle montre |
|---|---|
| `main` | « LLM nu » puis « Outils natifs » sur « Quelle heure est-il ? », joués avec « Faire cette étape » du parcours guidé, « Scénario suivant », puis le bilan « Dépense » |
| `map` | la carte du harnais de cette conversation |
| `llm` | l'Atelier LLM sur « La capitale de la France est » : Entrée, Transformation, Sortie, jusqu'au token tiré |
| `rag` | la visite guidée de l'Atelier RAG (« Dérouler », sans exécution), l'onglet Référence et une fiche (conformité) |
| `mcp` | l'Atelier MCP connecté au glossaire local (sans réseau) |
| `evaluation` | le premier cas de la page Évaluation, lancé trois fois, les essais côte à côte |
| `security` | la page Sécurité : les trois pièges, le chemin d'un message, une limite |

À refaire quand l'interface change.

## Prérequis

- Windows, pour les polices Segoe UI et Segoe UI Emoji des légendes.
- `ffmpeg` dans le `PATH` (par exemple `winget install Gyan.FFmpeg`, sans droits
  administrateur). À défaut, `compose.py` prend le binaire du paquet `imageio-ffmpeg` : ajoutez
  `--with imageio-ffmpeg` à sa commande `uv run`, rien à installer sur le système.
- Google Chrome installé (Playwright le pilote par le canal `chrome`), ou Microsoft Edge avec
  `--channel msedge` pour `drive.py`.
- Un vrai modèle local, de préférence Qwen3.5-2B (voir
  [l'installation](../../docs/installation.md#le-modèle-local)). Les scripts ne dépendent pas du
  modèle, mais aucune réponse d'un modèle simulé ne doit être publiée.
- Le modèle témoin de l'Atelier LLM (Granite 4.0 350M), installé depuis cet atelier.

## Régénérer

1. Préparez un dossier de données jetable, pour ne pas toucher à vos propres réglages ni à votre
   conversation, avec un `settings.json` réduit à la langue et au modèle :

   ```powershell
   $env:HARNESS_LAB_DATA_DIR = "$env:TEMP\harness-lab-demo"
   New-Item -ItemType Directory -Force $env:HARNESS_LAB_DATA_DIR | Out-Null
   $model = "C:/chemin/complet/Qwen3.5-2B-Q4_K_M.gguf"
   $settings = @{ language = "fr"; selected_model = @{ kind = "file"; ref = $model } }
   [IO.File]::WriteAllText("$env:HARNESS_LAB_DATA_DIR\settings.json", ($settings | ConvertTo-Json))
   ```

   Le modèle témoin se cherche dans le sous-dossier `models` de ce dossier : copiez-y
   `granite-4.0-350m-Q8_0.gguf`, ou installez-le depuis l'Atelier LLM une fois HarnessLab lancé.

2. Lancez HarnessLab sur ce dossier, avec l'extra `greenops` (sans lui, « Dépense » affiche « non
   mesuré » pour un modèle local), sur un port libre (8420, le port par défaut, peut être pris
   par une application déjà ouverte) :

   ```powershell
   $env:BROWSER = "cmd /c rem %s"   # aucun navigateur ne s'ouvre
   uv run --extra greenops harness-lab --port 8431
   ```

   Sur un dossier neuf, ce premier lancement essaie chaque modèle GGUF trouvé sur le poste :
   comptez plusieurs minutes, et attendez que le modèle soit chargé avant l'étape 3.

3. Dans un autre terminal, capturez les écrans (1600 × 900), puis montez dans un dossier d'essai :

   ```powershell
   # Sans ffmpeg dans le PATH, ajoutez `--with imageio-ffmpeg` aux commandes de compose.py.
   $frames = "$env:TEMP\harness-lab-frames"
   uv run --with playwright==1.56.0 python tools/demo/drive.py $frames --base http://127.0.0.1:8431
   uv run --with pillow python tools/demo/compose.py $frames --out "$env:TEMP\harness-lab-essai"
   ```

   Sans Chrome, ajoutez `--channel msedge` à la commande de `drive.py`. `--base` est obligatoire :
   sans lui, une prise risquerait d'écrire dans la séance d'une application déjà ouverte.
   `drive.py` affiche d'abord le modèle chargé (vérifiez que c'est le vôtre), puis le bilan
   « Dépense » : électricité et carbone doivent y avoir une valeur.

4. Regardez le résultat. Le modèle ne répond pas deux fois pareil : si une prise est ratée (le LLM
   nu invente une heure sans que cela se voie, token tiré peu parlant), refaites-la seule en
   nommant la séquence, avec le même `--base` :

   ```powershell
   uv run --with playwright==1.56.0 python tools/demo/drive.py $frames main --base http://127.0.0.1:8431
   ```

   `map` lit la conversation laissée par `main` : rejouez `main` d'abord si le serveur a
   redémarré ; `main` s'arrête de lui-même si le modèle n'appelle pas l'outil. Puis relancez
   `compose.py` sans `--out`, qui écrit dans `docs/assets`.

Les cadres sont mesurés sur chaque capture, et les nombres des étiquettes (tokens de contexte,
tokens des descriptions d'outils, sous-systèmes, logits, noms des onglets) sont lus à l'écran par
`drive.py` ; le nombre de modules et la durée viennent de `content/scenarios.yaml`. Un cadre hors
de la vue est sauté, et `compose.py` le dit.

Le GIF dure environ 70 s et pèse 3 Mo au plus : `compose.py` le réduit à 1120, 1024 ou 960 px de
large selon ce qu'il faut (la vidéo reste en 1280 px). La dernière capture de l'écran principal
après les outils (prise `main`, phase `tools_final`) sert aussi d'illustration au guide,
`docs/assets/atelier.jpg`, en 1280 × 720.

## Texte du README principal

À reporter dans `README.md` avec le nouveau GIF.

Texte de remplacement :

> Démonstration de HarnessLab : le LLM nu ne connaît pas l'heure ; avec la brique Outils, le modèle
> appelle get_datetime et chaque étape s'affiche ; puis le bilan « Dépense », la carte du harnais,
> les ateliers LLM, RAG et MCP, et les pages Évaluation et Sécurité

Légende :

> *Même question, sans puis avec outils, en suivant le parcours guidé : le LLM nu ne peut pas
> connaître l'heure ; avec les outils, il appelle `get_datetime` et chaque étape s'affiche. Puis le
> bilan « Dépense », la carte du harnais, l'Atelier LLM, l'Atelier RAG, l'Atelier MCP, la page
> Évaluation (trois essais côte à côte) et la page Sécurité.*
