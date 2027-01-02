# HarnessLab

HarnessLab rend visible, brique par brique, ce qu'un harnais agentique ajoute à un LLM nu :
raisonnement, mémoire, prompt système, outils, RAG, MCP, skills, hooks, sous-agent,
compression du contexte et cache. Démonstrateur pédagogique local, qui tourne sur CPU, sans GPU ;
interface en français, en anglais et en allemand.

![Démonstration de HarnessLab : le LLM nu ne connaît pas l'heure ; avec la brique Outils, le modèle appelle get_datetime et chaque étape s'affiche ; puis le bilan « Dépense », la carte du harnais, les ateliers LLM, RAG et MCP, et les pages Évaluation et Sécurité](docs/assets/harness-lab-demo.gif)

*Même question, sans puis avec outils, en suivant le parcours guidé : le LLM nu ne peut pas connaître l'heure ; avec les outils, il appelle `get_datetime` et chaque étape s'affiche. Puis le bilan « Dépense », la carte du harnais, l'Atelier LLM, l'Atelier RAG, l'Atelier MCP, la page Évaluation (trois essais côte à côte) et la page Sécurité. [Version vidéo (MP4)](docs/assets/harness-lab-demo.mp4). [Captures de l'interface précédente, en clair et en sombre](docs/media/charte-v2/).*

## Comment ça marche

Un LLM seul ne fait que prolonger un texte. Le **harnais** est le programme qui l'entoure : à
chaque message, il assemble le contexte (prompt système, mémoire, descriptions d'outils,
extraits de documents…), appelle le modèle, exécute les outils que celui-ci demande et lui
en réinjecte les résultats, jusqu'à la réponse. HarnessLab montre cette boucle pendant qu'elle tourne :

- **Des briques à allumer une à une**, au fil d'un programme guidé de onze modules (8 h), du LLM nu à la carte du harnais :
  chaque scénario allume ses briques, donne sa consigne et propose ses prompts.
- **Quatre volets synchronisés** : ce que voit l'utilisateur, ce que lit vraiment le modèle (en
  tokens), ce que fait le harnais pas à pas, et où tourne chaque pièce (sur le poste ou non).
  Une **carte du harnais** range les briques dans les sept sous-systèmes d'un harnais ; la barre du bas montre le cache
  du dernier appel (lu, écrit, non mis en cache) et le bouton « Dépense », en haut, le coût de la séance.
- **Trois ateliers pour regarder à l'intérieur** : l'Atelier LLM (texte, tokens, couches,
  probabilités, token tiré), l'Atelier RAG (cinq onglets : Découvrir, Construire,
  Comparer les exécutions, Évaluer, Référence ; du RAG classique aux architectures sans index, à
  PageIndex, RAPTOR, GraphRAG ou au LLM wiki, avec coûts et fiches de
  conformité ; ses attaques sont dans la page Sécurité) et l'Atelier MCP (les messages JSON-RPC du protocole).
- **Un petit modèle local** (Qwen3.5-2B, 1,3 Go), sans droits administrateur, ou un modèle cloud.

## Installation sous Windows

Pour Windows 10 ou 11 x64, sans droits administrateur ; prévoyez 4 Go de disque (6 Go avec
tous les modèles du RAG, 2,5 Go en version légère) et 4 Go de RAM libre. Sous macOS ou Linux, ou si une étape bloque
(proxy, politique du poste), suivez [l'installation détaillée](docs/installation.md).

**Une seule commande**, dans PowerShell (pas CMD) : touche Windows, tapez `PowerShell`, Entrée, puis collez la
commande ([Ouvrir PowerShell](docs/installation.md#ouvrir-powershell)). Elle installe `uv` si besoin, récupère HarnessLab dans `Documents\HarnessLab`, dépose le modèle Qwen (1,3 Go), les composants facultatifs (1,3 Go) et le modèle témoin de l'atelier LLM (378 Mo), puis lance l'appli ;
relancée plus tard, elle rouvre HarnessLab sans rien retélécharger. Un composant qui échoue est nommé à la fin et n'empêche pas le lancement. **Sur un réseau
d'entreprise**, tapez d'abord `$env:UV_SYSTEM_CERTS = "1"` dans ce même terminal et faites
autoriser les domaines de [Derrière un proxy d'entreprise](docs/installation.md#derrière-un-proxy-dentreprise) :

```powershell
irm https://raw.githubusercontent.com/Aliquanto3/harness-lab/main/install.ps1 | iex
```

Depuis un clone ou un zip décompressé, double-cliquez plutôt sur `install.bat` : il installe sur place. Version légère (la base et Qwen seulement) : `install.bat -Minimal`, ou `$env:HARNESS_LAB_MINIMAL = "1"` avant la commande ci-dessus.

Au premier lancement, la page Modèles (adresse `/diagnostic`) s'ouvre sans scanner tout le poste : seuls le
dossier des modèles, les chemins explicites et Ollama sont lus. Si plusieurs modèles sont
trouvés, cliquez sur la carte Qwen3.5-2B, puis sur « Choisir ce modèle » et sur le lien « Harnais ».
Pour y ajouter des modèles déjà téléchargés ailleurs (cache Hugging Face, LM Studio), cliquez sur
« Chercher d'autres modèles sur ce PC », sur cette même page.

**Si vous préférez les étapes à la main**, ou si l'installeur échoue : dans PowerShell (pas CMD),
installez `uv`, récupérez HarnessLab, puis déposez le modèle Qwen (1,28 Go), hors du dossier cloné :

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
git clone https://github.com/Aliquanto3/harness-lab.git; cd harness-lab
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\HarnessLab\models" | Out-Null
$ProgressPreference = "SilentlyContinue"; $qwen = "$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"
Invoke-WebRequest -UseBasicParsing "https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf" -OutFile "$qwen.part"
if ((Get-FileHash "$qwen.part" -Algorithm SHA256).Hash -eq "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223") { Move-Item -Force "$qwen.part" $qwen } else { Remove-Item "$qwen.part"; Write-Error "Qwen incomplet ou modifié : recommencez le téléchargement." }
uv run harness-lab
```

En cas d'échec du téléchargement, prenez [le fichier](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf) avec le navigateur, puis vérifiez que `Get-FileHash` donne `AAF42C8B7C3CAB2BF3D69C355048D4A0EE9973D48F16C731C0520EE914699223`. Détails, extras et macOS/Linux : [installation détaillée](docs/installation.md#windows).

**Modèles du RAG.** Les modèles d'embedding et de reranking (121 à 639 Mo) se téléchargent depuis
l'interface : carte RAG de l'Atelier Harnais pour la brique RAG, bouton « Télécharger » de
l'Atelier RAG pour ses composants. [Détails et copie à la main](docs/installation.md#modèles-du-rag).

**Pour commencer**, choisissez le scénario « LLM nu » en bas à gauche et suivez sa consigne ;
le [programme de formation](docs/guide.md#programme-de-formation) enchaîne les modules. Ctrl+C
arrête HarnessLab. Mise à jour : `git pull` (ou un nouveau zip), puis [relancez l'installeur](docs/installation.md#mise-à-jour).

## Utiliser un modèle cloud (clé API)

Facultatif : le modèle local suffit pour toute la formation. Préréglages : Groq, Mistral, Gemini, Gemma,
Claude (cache de prompt à activer, désactivé par défaut) et GPT-6 Luna. Sur la page Modèles, ouvrez la carte du
modèle et collez la clé du fournisseur (« Enregistrer la clé », prise en compte sans relancer), puis « Tester », « Choisir ce modèle… »
et « Utiliser ce modèle ». La clé reste sur ce poste, n'est jamais affichée ni tracée et ne part que vers l'hôte du fournisseur. Plans gratuits, proxy et conditions : [Modèles cloud](docs/modeles.md#modèles-cloud).

## Aller plus loin

| Document | Contenu |
|---|---|
| [Installation détaillée](docs/installation.md) | Installeur, pas à pas manuel Windows/macOS/Linux, premier lancement, proxy, mise à jour, extras |
| [Guide d'utilisation](docs/guide.md) | L'interface, le programme de formation (et son préliminaire facultatif « Qu'est-ce qu'un LLM ? »), les ateliers, le RAG, la compression, le cache, FinOps et GreenOps |
| [Modèles](docs/modeles.md) | Changer de modèle, fenêtre de contexte, Ollama et llama-server, modèles cloud |
| [Sécurité](docs/securite.md) | Page Sécurité, autorisations MCP, connexion GitHub, garde-fous, FinOps visible |
| [Contribuer](CONTRIBUTING.md) | Environnement de développement, conventions, tests, ajout de scénarios |

## Licence

HarnessLab est distribué sous [licence Apache 2.0](LICENSE) : vous pouvez le réutiliser, le
modifier et l'intégrer à vos propres formations, à condition de conserver le fichier
[NOTICE](NOTICE) et de citer « HarnessLab, par Anaël Yahi » avec un lien vers ce dépôt.
