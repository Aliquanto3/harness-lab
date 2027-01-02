# Sécurité, garde-fous et FinOps visible

[← Retour au README](../README.md)

Ce document décrit ce que HarnessLab contrôle, refuse et journalise (V1.1, vague 2). Il
s'adresse à un RSSI ou à un testeur non développeur. Pour l'interface générale, voir le
[guide d'utilisation](guide.md). Pour l'installation et le proxy, voir
[l'installation détaillée](installation.md).

Quelques mots utilisés ici :

- **Outil MCP** : une action que le modèle peut demander au harnais (lire un glossaire, créer
  un fichier, lire des alertes GitHub…). MCP est le protocole qui relie le harnais à ces outils.
- **Vue humain** et **Orchestration** : deux volets de l'écran principal. La Vue humain montre
  chaque échange pas à pas ; l'Orchestration détaille chaque appel au modèle. (L'Atelier MCP a son
  propre volet nommé « Séquence », décrit dans le [guide d'utilisation](guide.md#atelier-mcp).)
- **Token** : un morceau de mot. Les modèles comptent leur lecture et leur écriture en tokens,
  et les fournisseurs cloud facturent au token.

- [Page Sécurité et bouton Activité](#page-sécurité-et-bouton-activité)
- [Autorisations des outils MCP](#autorisations-des-outils-mcp)
- [Connexion à GitHub](#connexion-à-github)
- [Garde-fous (toxicité, données personnelles, injection)](#garde-fous-toxicité-données-personnelles-injection)
- [Ce que le harnais ne protège pas](#ce-que-le-harnais-ne-protège-pas)

## Page Sécurité et bouton Activité

L'onglet **Sécurité** de la barre de navigation (`/security`, entre MCP et Modèles) est
fait pour un RSSI. Il ne règle rien : les réglages restent dans l'Atelier MCP et dans la brique
Garde-fous. La page a des sous-onglets, chacun avec son adresse. Tous, sauf
« Limites et loi », s'ouvrent sur un encadré « À faire / À retenir ».

**Piéger l'agent** (`/security#agent`)

- **Les scénarios à jouer** : les trois scénarios de la catégorie 6 (Sécurité) du programme, avec
  leur chemin dans l'écran Harnais et un bouton qui y lance le scénario
  (`/?scenario=injection_doc`). Au retour, chaque ligne dit « Pas encore joué », « Joué, rien
  bloqué » ou ce qui a été bloqué, et par quelle règle, pour toute la séance. Un envoi que seule la
  démonstration a retenu n'est jamais compté comme bloqué : la ligne ajoute, bloqué ou non par
  ailleurs, qu'en vrai il serait parti.
- **Quatre cartes-questions**, calculées sur la séance en cours (aucun chiffre figé) :
  - « Quels outils peuvent écrire ? » : le nombre d'outils d'écriture, et combien sont
    autorisés, sur demande ou refusés ;
  - « Qui a autorisé quoi ? » : les autorisations que vous avez données une fois ;
  - « Qu'est-ce qui a été bloqué ? » : les appels d'outil refusés et les messages bloqués ;
  - « Qu'est-ce qui n'est pas couvert ? » : le nombre de limites connues.
- **La carte « Trio létal »** (module 6 du programme) : les trois côtés qui rendent un agent
  dangereux quand ils sont réunis (données privées, contenu non fiable, sortie vers
  l'extérieur, d'après Simon Willison, 16 juin 2025), chacun allumé ou retiré selon la
  configuration du moment (`read_file` sans H1, une source non fiable, un outil réseau sans
  H5). Un côté allumé dit quoi faire ; « Aller au réglage » mène à l'écran Harnais.

**Piéger le RAG** (`/security#rag`, l'ancien onglet « Attaquer » de l'Atelier RAG ; `/rag#attack` y mène)

- **Quatre attaques**, une à la fois, à lancer « Sans protection » puis « Avec protection » ; les
  deux résultats restent côte à côte : une consigne cachée, un faux fait, un document effacé qui
  survit, un accès mal contrôlé. `/security?attack=access#rag` ouvre la dernière (`injection`,
  `poisoning`, `erasure`, `access`).
- **Ce qui est calculé, ce qui est un exemple** : la recherche, les copies d'un document effacé et
  le filtre de droits sont recalculés sur le poste, sans modèle. Les réponses sont écrites
  d'avance et marquées « Exemple ». Si le garde-fou d'injection n'est pas chargé, « Avec protection »
  montre ce qu'il ferait, marqué « Exemple : garde-fou non installé ici », et dit que le poste ne
  serait pas protégé.
- **Voir les passages lus et les limites** déplie le détail de l'attaque : passages, scores,
  verdicts, mode Bloquer ou Signaler, graphe empoisonné, copies à reconstruire, profils et limites.
- Le document piégé n'entre jamais dans le corpus actif : il part avec chaque requête, et rien
  n'est chargé ni téléchargé.

**Les protections** (`/security#controls`)

- **Le chemin d'un message**, en cinq étapes : cliquez une étape pour voir son réglage.
- **La matrice des risques**, à l'étape « Règle de l'outil » : sept lignes (outil, nature, risque, règle). La règle est lue en
  direct. Elle affiche « Mixte (selon l'outil) » quand les outils d'une même ligne n'ont pas
  la même règle. Un lien « Régler dans MCP » mène à l'Atelier MCP.
- **Les contrôles actifs**, à déplier : autorisations des outils, les trois garde-fous, les
  hooks (contrôles automatiques avant ou après une étape), la liste blanche réseau (les seuls
  sites joignables) et la connexion GitHub.

**Le journal** (`/security#journal`)

- **Le journal de sécurité**, le plus récent en haut. Chaque ligne se déplie et donne
  la raison : qui a décidé, et ce qui n'est pas parti. Il note les décisions sur les outils MCP,
  les verdicts des garde-fous, les blocages d'un hook (H1, ou H5 quand une règle refuse l'envoi)
  et vos réponses à H5 (autorisé une fois, refusé), jamais les arguments de l'appel. Un outil MCP
  que vous autorisez mais que la matrice refuse n'a qu'une ligne, le refus. Avec le document piégé,
  la ligne d'un envoi autorisé précise que la démonstration l'a retenu. Une ressource MCP jointe
  à un message ou un prompt MCP demandé a aussi sa ligne : lu, refusé (hors de la liste du serveur,
  pas du texte), arrêté ou en échec, avec l'adresse sans identifiants ni paramètres, jamais le
  contenu. Avec le document piégé, une ressource ou un prompt d'un serveur public est refusé avec
  sa raison, sans ligne : c'est la démonstration qui le retient, pas une protection. Le bouton
  « Télécharger (CSV) » l'enregistre en tableur.

**Limites et loi** (`/security#limits`)

- **L'encadré « Repères »** : la frise de l'AI Act (règlement (UE) 2026/1744, lu sur EUR-Lex le 20 décembre 2026) et les deux listes OWASP (LLM et applications agentiques, éditions 2026, consultées le 20 décembre 2026). Les limites, dessous, citent l'entrée OWASP dont le titre correspond clairement, sans colonne OWASP dans la matrice. Un repère, pas un avis juridique.
- **Les 12 limites** de ce que le harnais ne protège pas (voir
  [plus bas](#ce-que-le-harnais-ne-protège-pas)).

Les compteurs, le journal et la carte « Trio létal » se mettent à jour en direct ; le résultat des
scénarios est relu quand vous revenez sur la page. Rien n'est grisé en attendant un scénario : une
ligne dit seulement que rien n'est encore noté.

Le bouton **Activité** est dans la barre de navigation des sept pages. Son compteur rouge
compte les refus et les blocages de la séance. Il ne revient à zéro qu'au redémarrage de
HarnessLab, comme le journal de sécurité. Un clic ouvre les 5 derniers événements (outil, garde-fou ou hook,
décision, raison). Il liste aussi les appels de modèle (filtre « Sécurité seulement »). Le lien « Journal de sécurité (page Sécurité) » ouvre la page Sécurité sur son onglet « Le journal ».

## Autorisations des outils MCP

Dans l'Atelier MCP, chaque outil a un **niveau de risque** (faible, moyen ou élevé, fixe). Il
a aussi une **règle** (Autoriser, Demander ou Refuser), que vous pouvez changer. Les deux
s'affichent sous l'outil choisi dans « Serveurs et outils ». Règles par défaut :

| Outil | Risque | Règle |
|---|---|---|
| Glossaire, lecture de la RAM et du système, outils de data.gouv.fr et de Microsoft Learn (tous, nommés ou non) | faible | Autoriser |
| Créer un fichier ou un dossier (dans le bac à sable) | moyen | Demander |
| Capture d'écran | élevé | Demander |
| Lecture GitHub (alertes de secrets et Dependabot, fichiers, tickets) | moyen | Autoriser |
| Écriture GitHub (fusion ou création de PR) et tout outil GitHub non listé | élevé | Refuser |

Les outils de data.gouv.fr et de Microsoft Learn ne sont pas nommés un par un : tout outil
de ces deux serveurs, y compris un outil que HarnessLab ne connaît pas, reçoit la règle par
défaut (risque faible, Autoriser). C'est un choix assumé, pour des serveurs publics en
lecture. À l'inverse, un outil GitHub non listé est refusé. La matrice de la page Sécurité le
rappelle sur la ligne « data.gouv.fr, Microsoft Learn ».

Le **bac à sable** est un dossier réservé de HarnessLab. Les outils locaux n'écrivent que
dedans. Un fichier créé y fait au plus 1 Mo. Seules les 20 dernières captures d'écran sont
gardées.

- **Refuser** : l'outil n'est jamais exécuté. La Vue humain montre le refus et sa raison. Le
  modèle reçoit un message d'erreur, qu'il vous restitue.
- **Demander**, dans l'Atelier MCP : l'appel attend votre décision. Une étape « à décider »
  apparaît dans la Séquence, avec deux boutons, « Autoriser une fois » et « Refuser ». Sans
  réponse au bout de 2 minutes, l'appel est refusé.
- **Demander**, dans la conversation (brique MCP de l'écran principal) : seul l'Atelier MCP
  peut demander votre accord. Dans la conversation, Demander vaut donc refus, journalisé
  comme tel.
- Chaque décision rejoint le journal de sécurité : autorisé, autorisé une fois, refusé, délai
  dépassé ou annulé. Le journal ne contient jamais de secret.

## Connexion à GitHub

Dans le bloc GitHub de l'Atelier MCP, le bouton **« Se connecter à GitHub »** affiche un code.
Vous le saisissez sur `github.com/login/device`. Une fois connecté, le jeton (la clé d'accès
donnée par GitHub) reste valable 8 h. Il est renouvelé tout seul pendant 6 mois. Ensuite, il
passe à l'état « expiré », avec un bouton « Se reconnecter ». Un appel GitHub sans jeton
valable est refusé avec un message clair, avant tout envoi. Le jeton est enregistré sur ce
poste seulement, hors du dépôt. Il n'apparaît jamais dans le journal ni dans la Vue humain.

Un appel d'outil GitHub peut être refusé à trois niveaux :

| Niveau | Ce qui se passe | Ce que vous voyez |
|---|---|---|
| Lecture seule côté GitHub | En mode lecture seule, GitHub ne propose pas ses outils d'écriture. HarnessLab ne demande pas ce mode, pour montrer son propre refus. Ce cas n'a pas été vérifié en réel. | L'outil n'apparaît pas |
| Politique HarnessLab | La règle de l'outil est « Refuser », le cas par défaut pour toute écriture. Rien n'est envoyé à GitHub. | « Refusé par la politique de sécurité… Envoyé à GitHub : non. » |
| GitHub (403) | HarnessLab a laissé passer l'appel, mais le compte connecté n'a pas ce droit : GitHub refuse. | « Refusé par GitHub (403)… Envoyé à GitHub : oui » |

Un jeton expiré donne aussi « Envoyé à GitHub : non » : l'appel est arrêté avant l'envoi. Les
refus de la politique, du jeton expiré et du 403 sont journalisés.

## Garde-fous (toxicité, données personnelles, injection)

La brique **Garde-fous** est dans le panneau des briques, après Hooks. Elle contrôle votre
message avant le modèle, les ressources MCP que vous y joignez, et la réponse finale avant vous.
Elle ne contrôle pas les résultats d'outils, le raisonnement, le sous-agent ni les ateliers (LLM,
RAG, MCP). Trois garde-fous,
chacun avec son propre réglage :

| Garde-fou | Modes | Ce qu'il détecte |
|---|---|---|
| Toxicité | Bloquer, Signaler, Désactivé | Un message insultant ou agressif, en français comme en anglais |
| Données personnelles | Bloquer, Masquer, Désactivé | Téléphone, e-mail, IBAN, numéro de sécurité sociale, SIRET, plaque (pas le passeport : il n'est pas détecté) |
| Injection de prompt (optionnel) | Bloquer, Signaler, Désactivé | Une consigne cachée qui tente de détourner le modèle |

- **Bloquer** : le message ne part pas au modèle, ou la réponse ne vous est pas montrée.
- **Signaler** : un bandeau sous le message donne le verdict, détaillé dans l'Orchestration.
  Rien n'est changé.
- **Masquer** (données personnelles seulement, à la place de Signaler) : le texte masqué
  (`[TÉLÉPHONE]`, `[E-MAIL]`…) est ce que le modèle reçoit vraiment.
- Chaque garde-fou propose deux exemples prêts à l'emploi (« Essayer : … »). Ils sont
  fabriqués et neutres.

**Comment ils travaillent.** Avant et après l'appel au modèle, le harnais passe le message (en
entrée) puis la réponse (en sortie) à des modèles spécialisés, hors ligne. Avec « masquer », le
texte est remplacé avant d'être lu, par exemple « [TÉLÉPHONE] » ou « [E-MAIL] », et le verdict
dit ce qui a été masqué. Un tour rejoué passe aussi par les garde-fous ; les étapes
intermédiaires, comme les résultats d'outils, n'y passent pas.

**Les modèles.**

- Toxicité : `gravitee-io/distilbert-multilingual-toxicity-classifier`, un modèle ONNX
  quantifié, sans torch.
- Données personnelles : Microsoft Presidio, avec un modèle spaCy pour le français et quelques
  motifs propres à la France (NIR, SIRET, plaque).
- Injection de prompt : NeuralTrust Prompt Guard OSS small (licence MIT), sans compte, ni jeton,
  ni licence à accepter. HarnessLab télécharge une version INT8 qu'il a quantifiée et publiée :
  [Ali-quanto/prompt-guard-oss-small-int8](https://huggingface.co/Ali-quanto/prompt-guard-oss-small-int8).
  Elle vient du modèle
  [NeuralTrust/prompt-guard-oss-small](https://huggingface.co/NeuralTrust/prompt-guard-oss-small),
  dont l'auteur ne l'a ni faite, ni approuvée.
- Injection de prompt, autre modèle possible : Prompt Guard 2 (22M, ONNX quantifié), de Meta,
  téléchargé depuis Hugging Face avec votre jeton après acceptation de la licence Llama 4
  Community.

**Quel modèle d'injection sert.** La brique le nomme. Un poste où Prompt Guard 2 est déjà installé
le garde après une mise à jour, même si NeuralTrust arrive ensuite. Pour changer : page Modèles,
onglet Autres modèles, « Rendre actif » puis « Confirmer », hors tour en cours. Le mode reste réglé, l'ancien modèle
est déchargé, ses fichiers restent, et le choix est enregistré dans `settings.json`. Si les
fichiers du modèle choisi disparaissent, HarnessLab le dit et ne le remplace pas de lui-même.

**Chargement.** Les modèles de toxicité et de données personnelles sont chargés à la première
utilisation. Celui d'injection l'est dès que vous choisissez Bloquer ou Signaler, brique allumée
(environ 3 s) ; un message envoyé pendant ce temps attend, puis il est contrôlé. L'empreinte de ses
fichiers est vérifiée avant chaque chargement : un fichier abîmé est retiré et à télécharger de
nouveau. Si un modèle ne se charge pas, la brique affiche « Erreur de chargement », sa cause et
« Réessayer », jamais un garde-fou actif ; le tour continue et le dit. Éteindre la brique décharge
tout. Aucun de ces modèles ne redistribue de contenu dangereux réel.

**Ressources et prompts MCP.** Une ressource jointe est d'abord coupée au plafond des résultats
d'outils (`[tools] result_max_tokens`, 1 200 tokens), puis lue en entier par les garde-fous, à
part du message : l'injection par fenêtres de 512 tokens qui se recouvrent de 256, la toxicité
phrase par phrase, sans limite de nombre. En mode Bloquer, ni elle ni le message ne partent au
modèle. Un prompt MCP passe les mêmes contrôles avant d'arriver dans la saisie ; bloqué, son texte
n'est pas rendu. Une ressource qui n'est pas du texte, ou qui ne peut pas être lue, arrête l'envoi.

**Installation.** Toxicité et Données personnelles s'installent ensemble, par le bouton
« Installer » de la brique (ou `uv sync --extra guardrails --inexact`, voir
[Extras optionnels](installation.md#extras-optionnels)). Les modèles de toxicité et d'injection se
téléchargent ensuite, chacun par son bouton « Télécharger » (184 Mo pour l'injection). Prompt
Guard 2 demande en plus un jeton Hugging Face et la licence Llama 4 Community acceptée : son
formulaire est replié sous « Autre modèle ». Tant qu'aucun modèle n'est installé, le garde-fou
reste « non installé », sans interrupteur, et le reste du harnais fonctionne.

**Mémoire et durée de l'injection.** Mesuré le 2026-12-30 avec NeuralTrust, sur un Ryzen 7 5800H
partagé avec d'autres programmes : pic d'environ 400 Mo au chargement, puis environ 290 Mo ; 15 à
20 ms pour un message court, 0,4 à 0,5 s par fenêtre de 512 tokens. Une ressource MCP de
1 200 tokens (environ 4 fenêtres) demande donc environ 2 s. Toxicité et Données personnelles
occupent ensemble environ 0,5 Go. Les trois feraient environ 0,8 Go par addition, non mesuré
ensemble. Sous Linux et macOS, NeuralTrust n'a pas été essayé.

## Ce que le harnais ne protège pas

La page Sécurité liste 12 limites. Chacune se déplie : pourquoi, et ce qu'il faudrait en
production. Résumé :

- Les garde-fous se trompent (faux positifs, faux négatifs). Pour l'injection, HarnessLab a fait un
  essai sur un petit jeu écrit pour lui, 40 injections et 40 textes sains par langue. NeuralTrust
  manque 9 injections en français, 6 en anglais et 8 en allemand, avec 3 fausses alertes sur les
  120 textes sains. Prompt Guard 2 en manque 38 sur 40 en français. C'est un ordre de grandeur,
  pas une garantie : une seule fausse alerte de plus aurait changé le choix du modèle, et la
  recette de quantification a été choisie après l'échec d'une première sur ce même jeu. NeuralTrust
  s'alarme aussi de phrases saines qui donnent une consigne ou parlent de prompt système : sur les
  67 messages des scénarios livrés, il en signale 2 en français, 2 en anglais et 4 en allemand. La
  réponse du modèle est contrôlée aussi : une réponse saine peut donc être bloquée. Le taux
  d'erreur de la toxicité et des données personnelles n'est pas mesuré.
- Ils ne voient que la conversation principale : ni les outils, ni le sous-agent, ni les
  ateliers. Un très long message n'est analysé qu'en partie. Pour l'injection, ce sont les
  512 premiers tokens. Le verdict le signale. Une ressource MCP jointe est lue en entier, mais une
  consigne répartie entre deux ressources, ou entre une ressource et le message, n'est pas vue
  d'un bloc.
- L'injection indirecte (cachée dans un document ou un résultat d'outil) n'est pas contrôlée
  dans la conversation, quel que soit le modèle : les garde-fous ne lisent que le message, les
  ressources et prompts MCP et la réponse finale. La fiche de NeuralTrust exclut d'ailleurs les
  consignes cachées dans des documents (6 trouvées sur 10 en français dans l'essai). Seule l'attaque « Une consigne cachée » (page
  Sécurité, onglet « 2 Piéger le RAG ») montre un détecteur sur les passages lus.
- L'autorisation porte sur le nom d'un outil, pas sur ce qu'il fait vraiment côté serveur.
- Le jeton GitHub ne demande que le droit `read:user`, et HarnessLab refuse par défaut les
  outils d'écriture. Mais ce filtre est dans l'application : le jeton reste valable 8 h pour
  tout ce que GitHub lui permet.
- Ce jeton, les clés cloud (`api_keys.json`) et le jeton Hugging Face (`hf_token.json`) sont
  stockés en clair dans le dossier de données de HarnessLab, protégés par les seuls droits du
  compte Windows. HarnessLab n'utilise pas le coffre de Windows.
- Le texte de « Mes documents » (Atelier RAG) est gardé en clair dans `user_docs/` du dossier de
  données, jusqu'à ce qu'on l'efface ; le Journal garde en mémoire ce que les chaînes en ont lu
  jusqu'au redémarrage de l'application. Il ne part vers aucun modèle cloud. Son contenu n'est pas
  contrôlé : chaque extrait porte la mention « document de l'apprenant, non fiable ».
- Le bac à sable est un contrôle de chemin dans l'application. Ce n'est ni un conteneur ni un
  compte système isolé.
- La capture d'écran voit tout l'écran, pas seulement HarnessLab.
- Le journal n'a pas de valeur d'audit : il est local, non signé, modifiable sur le poste.
- HarnessLab ne contrôle pas ce qu'un fournisseur cloud fait des messages qu'il reçoit.
- L'application n'a pas d'authentification. Elle n'écoute que sur ce poste (`127.0.0.1`), et
  toute personne qui utilise le poste y a accès.
- Les coûts et l'empreinte sont des estimations, marquées « ≈ » quand le fournisseur ne
  mesure pas l'usage.

## FinOps visible, cache, compression, sous-agent et mémoire de contexte locale

Les économies du harnais se voient maintenant en tokens et en dollars. Détail complet :
[FinOps](guide.md#finops-coût-estimé-des-appels-cloud) et
[GreenOps](guide.md#greenops-empreinte-estimée-des-appels-au-modèle) dans le guide.

- **Cache de prompt (cloud)** : le fournisseur relit à prix réduit le début d'un message déjà
  envoyé. Une ligne dépliable, dans le compteur de l'appel, montre les tokens relus et le
  montant économisé. Si l'écriture en cache a coûté plus que la relecture, elle dit « … de
  surcoût (écriture) ». Si le fournisseur ne déclare pas le prix du cache, elle dit « prix du
  cache non déclaré », sans inventer d'économie.
- **Compression (Headroom)** : Headroom réduit le texte envoyé au modèle. Sa ligne dans
  l'Orchestration donne le montant économisé en dollars, quand il est connu.
- **Sous-agent** : une ligne dédiée (tokens, coût, empreinte) apparaît sous « Délégation au
  sous-agent ». Elle est déjà comprise dans le total du tour : ne l'ajoutez pas.
- **Cache KV (mémoire de contexte locale)** : un modèle local garde en mémoire le début de la
  conversation déjà lu. Une ligne « *n* tokens repris sans recalcul · environ *x* s évitées »
  apparaît alors dans le compteur de l'appel.
- **Bilan de la séance** : le bouton **Dépense** de la barre de navigation donne le coût et le
  carbone de la séance (« 0,02 $ » et « 0,3 g CO₂e », chacun avec son pictogramme), ou « prix
  inconnu » quand aucun appel n'a de prix connu. Son infobulle dit en plus l'économie, le surcoût
  du cache s'il a coûté plus qu'il n'a rapporté ou, en séance locale, le temps de calcul évité.
  Un clic ouvre le « Bilan de la séance », qui les détaille : le tableau coût et empreinte,
  deux barres (sans cache ni compression, coût réel), le pourcentage économisé, la part du cache et
  de la compression, le tableau du cache de prompt, puis « Où part l'argent » et « Comment ces
  chiffres sont calculés », repliés, et un lien « Détail par appel ». Sans économie chiffrée, il
  dit « Aucune économie mesurée pour l'instant ».
