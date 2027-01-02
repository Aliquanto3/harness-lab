# Guide d'utilisation

[← Retour au README](../README.md)

Ce guide décrit l'interface de HarnessLab, le programme de formation et chaque atelier. Pour
installer et lancer HarnessLab, voir [l'installation détaillée](installation.md) ; pour les
modèles (local, serveur, cloud), voir [Modèles](modeles.md).

- [L'interface](#linterface)
- [Programme de formation](#programme-de-formation)
- [Brique Hooks](#brique-hooks)
- [Brique RAG, corpus et index](#brique-rag-corpus-et-index)
- [Compression du contexte (Headroom)](#compression-du-contexte-headroom)
- [Atelier LLM](#atelier-llm)
- [Atelier RAG](#atelier-rag)
- [Atelier MCP](#atelier-mcp)
- [Langue](#langue)
- [FinOps, coût estimé des appels cloud](#finops-coût-estimé-des-appels-cloud)
- [GreenOps, empreinte estimée des appels au modèle](#greenops-empreinte-estimée-des-appels-au-modèle)

## L'interface

![L'atelier après un tour avec la brique Outils : briques à gauche, Vue humain, Contexte LLM, Orchestration et Schéma d'architecture](assets/atelier.jpg)

La barre de navigation, en haut de chaque page, mène aux sept onglets ; le titre complet de
chaque écran est celui de l'onglet du navigateur et de la page. Elle porte aussi, à droite, deux
boutons communs aux sept pages : **Dépense** (coût et carbone de la séance, voir
[FinOps visible](securite.md#finops-visible-cache-compression-sous-agent-et-mémoire-de-contexte-locale))
et **Activité** (compteur des refus et blocages, voir
[Page Sécurité et bouton Activité](securite.md#page-sécurité-et-bouton-activité)).

| Onglet | Écran | Adresse | À quoi il sert |
|---|---|---|---|
| **Harnais** | Atelier Harnais | `/` | L'écran principal : les briques, la conversation et ses quatre volets |
| **LLM** | Atelier LLM | `/llm` | L'intérieur d'un modèle, sans aucune brique (voir [Atelier LLM](#atelier-llm)) |
| **RAG** | Atelier RAG | `/rag` | Une chaîne RAG à monter et exécuter pièce par pièce (voir [Atelier RAG](#atelier-rag)) |
| **MCP** | Atelier MCP | `/mcp` | Le protocole MCP entre le harnais et un serveur, dont le bloc GitHub (voir [Atelier MCP](#atelier-mcp) et [Sécurité](securite.md)) |
| **Sécurité** | Page Sécurité | `/security` | La matrice de risques des outils, les contrôles actifs et le journal, pour un RSSI (voir [Sécurité, garde-fous et FinOps visible](securite.md)) |
| **Évaluation** | Évaluation de l'agent | `/evaluation` | Des demandes types rejouées et vérifiées par des règles : ce que l'agent réussit, où il échoue, ce qu'un changement de modèle ou de prompt corrige ou casse (module 10). « Les réponses » donne côte à côte le texte entier de chaque essai, mis en forme ou brut. Lancer un cas vide la conversation du Harnais ; la configuration est rétablie à la fin |
| **Modèles** | Modèles | `/diagnostic` | Les vérifications du lancement, le choix du modèle et les clés API (voir [l'installation](installation.md#premier-lancement-et-diagnostic)) |

Le tableau des modèles et de leurs capacités est la page Modèles elle-même (voir
[Changer de modèle](modeles.md#changer-de-modèle)) : une carte par modèle, locaux puis cloud,
par éditeur ; le lien « Gérer les modèles » du menu de la barre
du bas y mène, et
l'ancienne adresse `/models` y redirige.

Le menu **Affichage**, à droite, règle le thème, la [langue](#langue) et le mode projection
(tous les textes agrandis pour la salle).

**L'atelier** se lit de gauche à droite :

- **Panneau des briques** : chaque brique (raisonnement, prompt système, mémoires, outils, RAG,
  MCP, skills, hooks, garde-fous, sous-agent, compression) est une ligne, au contour de la couleur
  de sa discipline (celle de la légende) et au fond teinté si elle est allumée : son interrupteur
  et son nom, avec un résumé au survol ou au focus. Le bandeau de son tiroir reprend cette couleur,
  écrit la discipline et porte le même interrupteur ; brique éteinte, ses options sont en attente
  et une phrase renvoie à l'interrupteur de l'en-tête. La ligne dit aussi « Sort du poste » si une option
  activée en sort, « À installer », « Au prochain message » et « Imposé par ce modèle ». Un clic
  sur le nom ouvre la carte de la brique dans un tiroir à droite : options, garde-fous,
  permissions, téléchargements, puis l'explication (en bref, gain et coût, fonctionnement,
  limites, et le détail à déplier) et ce qui sort du poste ; les flèches passent d'une brique
  à l'autre, Échap ferme. Le prompt système et les entrées de la mémoire globale s'y
  modifient, en haut du tiroir de leur brique. Un texte non enregistré est gardé quand vous
  changez de brique ou fermez le tiroir, et la ligne dit « Brouillon non enregistré » ;
  « Réinitialiser » l'efface et son « Annuler » le rend. Le document `guide_harnais.md` (section 10)
  explique l'emboîtement prompt ⊂ contexte ⊂ harnais, les guides et les capteurs.
- **① Vue humain** : la conversation, telle que la voit l'utilisateur, avec les prompts
  suggérés du scénario ; le menu « ⋯ » (Autres actions) donne « Rejouer le dernier prompt »,
  « Compacter », « Vider le cache » et « Afficher le raisonnement ».
  Dans la saisie, Entrée envoie et Maj+Entrée va à la ligne. Quand la brique MCP est allumée, le
  bouton **« + MCP »** liste, serveur par serveur, les ressources à joindre au message (trois au
  plus) et les prompts à utiliser : une ressource part avec le message et reste écrite dessus ;
  un prompt demande ses valeurs, puis remplit la saisie sans rien envoyer. Un texte déjà saisi
  n'est jamais remplacé sans votre accord. Le bouton grisé dit pourquoi : aucun serveur n'a de
  ressource ni de prompt, leur liste est en cours, ou elle a échoué.
- **② Contexte LLM** : ce que le modèle lit vraiment, dans l'ordre, segment par segment
  (gabarit, prompt système, descriptions d'outils, historique…), en « Lecture groupée » ou en
  « Texte exact » ; « Comparer deux tours » met deux tours côte à côte. Le JSON du contexte (définitions
  et appels d'outils, corps envoyé à un modèle cloud) se lit en arbre : la racine ouverte, le
  reste replié, un clic ouvre un nœud ; replié, un outil natif ou MCP garde son nom en vue (`local__define_term`).
- **③ Orchestration** : ce que fait le harnais, pas à pas (appel au modèle, demande d'outil,
  exécution, réinjection du résultat), avec les tokens, la durée, le coût et l'empreinte de
  chaque appel. Le « Journal des événements » donne tout ce que le harnais émet, brut.
- **④ Schéma d'architecture** : où tourne chaque pièce, sur le poste de travail ou sur le
  réseau, de part et d'autre de la frontière du poste.

La **barre du bas** porte le sélecteur de scénario, la jauge de la fenêtre de contexte (tokens
utilisés, par catégorie), le réglage
[Fenêtre ▾](modeles.md#fenêtre-de-contexte), le menu « Volets » pour masquer ou réafficher un
volet, le bouton du modèle actif (« Réseau » s'il est distant), qui ouvre le menu des modèles, et « Réinitialiser ». La dépense et
l'empreinte estimées sont dans le bouton **Dépense** de la barre de navigation (voir
[FinOps visible](securite.md#finops-visible-cache-compression-sous-agent-et-mémoire-de-contexte-locale)).

### Les mots soulignés

Dans les consignes des modules 1 à 8, sur les fiches des briques et dans quelques textes des
ateliers, un mot souligné renvoie au **Glossaire** : un clic ouvre le panneau sur ce terme. Seule
la première occurrence d'un mot est un lien dans un texte. Chaque terme clé (LLM nu, brique,
top-k, BM25, rappel@k, MRR, JSON-RPC, OAuth…) a une définition courte, suivie d'une comparaison
de la vie courante.

### Poser une question

En haut du panneau **Glossaire** (barre de navigation, sur chaque page), la case « Une
question ? » cherche la réponse dans ce guide, dans le glossaire et dans les fiches des
briques. Sur la ligne du parcours guidé (module 1), le bouton à loupe, nommé **Une question ?**
au survol et pour le lecteur d'écran, ouvre le même panneau, le curseur dans la case. HarnessLab rend au plus trois extraits recopiés mot pour
mot, chacun sous sa source (« Guide d'utilisation › Atelier RAG › Reranking », « Glossaire :
Token », lien qui montre le terme, ou « Fiche de la brique Mémoire courte »), les mots trouvés
surlignés ; « Lire tout le passage » déplie le passage entier. Si la question nomme un terme du
glossaire, sa définition vient en tête.

Aucun modèle ne répond : c'est une recherche de mots (BM25, celle de l'atelier RAG), sans
racinisation, si bien qu'« éteindre » ne trouve pas « éteignez ». Sans résultat, essayez un
autre mot ou parcourez le glossaire. La question n'est envoyée à aucun modèle, n'est pas écrite
au Journal et ne touche ni au cache, ni à la dépense, ni aux compteurs. Le corpus de
l'entreprise fictive, les fichiers de démonstration et les données des ateliers ne sont jamais
fouillés. En anglais et en allemand, le glossaire et les fiches sont dans la langue ; ce guide,
écrit en français, garde ses extraits en français, marqués « (en français) ».

## Programme de formation

Le sélecteur de scénario de la barre du bas liste onze modules, dans l'ordre des briques, soit
8 h au total, à répartir sur plusieurs séances :

| Module | Durée | Scénarios |
|---|---|---|
| 1. Du LLM nu au harnais | 45 min | LLM nu (où « agent » et « harnais » sont définis), mémoire courte, prompt système, raisonnement (facultatif) |
| 2. Outils | 60 min | outils natifs, mémoire globale, la boucle de l'agent, outils réseau |
| 3. RAG | 45 min | RAG, RAG injecté ou recherche agentique |
| 4. MCP | 45 min | documentation complète, lazy loading |
| 5. Skills et hooks | 45 min | skills, expliquer simplement, hooks |
| 6. Sécurité | 45 min | le document piégé, garde-fous (masquer, puis bloquer), le trio létal |
| 7. Sous-agent | 45 min | sous-agent |
| 8. Contexte long | 45 min | compression du contexte, compaction et fenêtre glissante |
| 9. Cache | 30 min | lire le cache, casser le préfixe, la facture (facultatif sans modèle cloud), cache de Claude (facultatif) |
| 10. Évaluer l'agent | 45 min | faire échouer l'agent, transformer l'échec en cas, lancer tous les cas et rejouer sans rien changer, changer, relancer, comparer |
| 11. Conclusion | 30 min | carte du harnais |

Le groupe « Annexe » du sélecteur, hors du tronc commun et hors de ces 8 h, propose « RAG avec
reranking », « Caveman », « Faire expirer le cache » (sortis du tronc commun pour faire place au
module Sécurité) et « Lire un bilan d'agent-cost-kit », qui s'adresse à un auditoire qui utilise
un agent de code.

Le module 6 (« Sécurité ») montre une injection indirecte : un document du corpus, fictif, porte
une consigne cachée que le modèle suit dès qu'un outil le lit. H1 bloque la lecture du dossier
confidentiel, H5 suspend l'envoi et montre la requête exacte, que l'apprenant refuse. Le
deuxième scénario règle le garde-fou « Données personnelles » (masquer, puis bloquer) et montre
qu'il ne lit pas ce que lisent les outils ; seul ce garde-fou est joué, car ses modèles sont
locaux (sans la dépendance facultative `guardrails`, la brique dit « Non installés sur ce
poste » et le scénario se lit sans se jouer). Le troisième allume la bande « Trio létal »
(données privées, contenu non fiable, sortie vers l'extérieur, d'après Simon Willison, 16 juin
2025) : l'apprenant retire un côté en allumant H1 ou H5, ou en décochant fetch_page. La fuite
n'est jamais jouée : tant que le document piégé est ouvert, aucun outil réseau ni serveur MCP
public n'envoie rien, même autorisé, y compris depuis un sous-agent. La page Sécurité, onglet « Piéger l'agent »,
lance ces trois scénarios, dit au retour ce qui a été bloqué et par quelle règle, et reprend la
carte du trio.

**Parcours courts.** Le groupe « Parcours » du sélecteur offre, en plus du programme complet (par
défaut), deux parcours de scénarios existants : « Éclair » (45 min : LLM nu, mémoire courte, prompt
système, outils natifs, boucle de l'agent, RAG, carte du harnais) et « Découverte » (15 min : LLM
nu, prompt système, outils natifs, carte du harnais). Le parcours choisi n'affiche que ses
scénarios, dans l'ordre, et les flèches précédent et suivant le suivent. Un scénario où un tour
s'est terminé est marqué « fait » ; le suivant à faire est marqué « prochain » (pour le programme
complet, le module entier l'est quand tous ses scénarios le sont). Cette progression appartient
à l'apprenant : le navigateur la garde (stockage local du navigateur) et la rend à HarnessLab au
chargement de la page, si bien qu'on la retrouve au rechargement comme au prochain lancement ;
« Réinitialiser » la conserve. Elle n'est jamais écrite dans `settings.json`, commun au dossier de
données. Un autre navigateur a la sienne ; sur un même poste, deux onglets ouverts en même temps
partagent celle de la séance en cours.

Lancer le premier scénario d'un module active les briques des modules précédents et, dès que la
mémoire globale est active (à partir du module 3), la restaure à sa démonstration : on peut reprendre la formation à n'importe quel module, dans
un état reproductible. Quatre exceptions, que la consigne rappelle : le raisonnement reste éteint
après le module 1 (sa réserve de sortie prend de la place et allonge chaque tour), les garde-fous
et H5 après le module 6, le sous-agent après le module 7, et le RAG après le module 3 (ses extraits sur Exemplia sont hors sujet dans les démonstrations
suivantes, trompent un petit modèle et font relire tout le contexte à chaque tour). Rallumez-les à la main
pour les montrer.

Pour un petit modèle local, les prompts suggérés nomment l'outil ou le skill attendu (par
exemple `load_skill` et `meeting_minutes`, ou `mslearn__microsoft_docs_search`) : un modèle
plus gros fait seul le lien entre la demande et l'outil, ce qui se montre avec un modèle cloud.
Si le modèle ne fait pas l'appel attendu, la consigne donne en secours « ⋯ › Rejouer le
dernier prompt », et dit quoi montrer s'il ne vient toujours pas : l'appel reste toujours au modèle.

### Parcours guidé (modules 1 à 4)

Les douze scénarios des modules 1 à 4 ont un parcours guidé, affiché par défaut sous les prompts
suggérés, à la place de la ligne « À faire » : « Étape 2 sur 4 · Envoyez le second prompt. »,
suivi de trois boutons à pictogramme (« Faire cette étape », « Masquer le parcours » et
« Une question ? »), dont le nom s'affiche au survol et se lit au lecteur d'écran, pour que la
ligne tienne sur une rangée. L'élément à utiliser est entouré
(contour plein et pointillé) ; quand il est caché, c'est le bouton qui l'ouvre qui l'est (« ⋯ »
pour « Rejouer le dernier prompt »). Chaque étape se coche seule quand l'action est faite (tour
terminé, brique éteinte ou rallumée, outil appelé par le modèle, étape dépliée dans
Orchestration, conversation vidée, carte ouverte) ; une étape de lecture se valide par le
bouton « C'est lu, étape suivante » (ou à la main dans la liste qu'ouvre le compteur). En fin de
parcours, ou dès la dernière étape quand elle est à lire, le bouton devient
« Scénario suivant : {titre} ». Sur un écran bas (750 px ou moins), les prompts suggérés
s'effacent sur cette dernière étape à lire ; un clic sur le compteur les ramène. Ce bouton
fait comme la flèche « Scénario suivant » de la barre du bas, dans le parcours choisi, et
prévient à côté que la conversation sera vidée. Au dernier scénario du parcours, la ligne le dit,
sans bouton. Rien ne change de scénario tout seul.

Un petit modèle local répond souvent sans appeler l'outil attendu. La ligne le dit (« Le modèle
n'a pas appelé Calculatrice. ») et propose « Rejouer le prompt » ou « Passer cette étape ». Une
étape impossible (brique à installer, modèle sans raisonnement) donne sa raison et le même bouton
« Passer cette étape » ; un réseau absent est dit, et l'étape reste à faire. Quand une étape
demande de vider la conversation, le parcours continue ; sinon, vider le relance au début.

Pour le formateur :

- **Masquer le parcours** (l'œil barré sur la ligne) pour une démonstration commentée : la ligne « À faire » revient.
  Réafficher par « ⋯ › Parcours guidé ». Le choix tient après « Réinitialiser » ; l'avancement,
  lui, repart de zéro à chaque lancement de scénario.
- **« Faire cette étape »** (la flèche d'envoi) fait l'action à la place de l'apprenant bloqué (remplir et envoyer
  le prompt, éteindre la brique, enregistrer l'exemple de prompt système « Réponds toujours en
  une phrase, comme un pirate. », rejouer, déplier le raisonnement, ouvrir « Comparer deux
  tours ») et l'écrit au Journal : « Étape faite à votre place : 3 sur 4, … ». Un envoi passe
  par le modèle comme un envoi à la main ; pendant un tour, le
  bouton est grisé, la raison sous le champ.
- Le parcours n'appelle aucun modèle de lui-même et ne touche ni au cache, ni à la dépense, ni
  aux compteurs. En projection, le bandeau en tête de page reprend l'étape en cours.

Le groupe « Transverses et métier » suit les modules : « Où vont mes données ? » (outils locaux,
serveur MCP local et data.gouv.fr actifs dès le lancement, en lazy loading ; décochez puis
recochez data.gouv.fr pour voir le flux sortant disparaître puis revenir), puis trois
scénarios métier, fictifs, pour que chaque practice imagine ses usages. Leur consigne, projetée,
se termine par le message à retenir ; la réponse attendue, ci-dessous, est pour le formateur.

| Scénario | Durée | Réponse attendue |
|---|---|---|
| Métier SOC : journal d'audit et garde-fou | 20 min | Un seul incident, le compte adm.leroy : connexion depuis un pays inhabituel à 02:14 UTC (accès initial, comptes valides), auto-ajout aux « Admins du domaine » à 02:15 (élévation de privilèges, manipulation de compte), antivirus arrêté à 02:21 (contournement des défenses), 2,3 Go sortants à 02:40 (exfiltration), pendant une fenêtre de maintenance où des alertes étaient en sourdine. Les échecs de svc-sauvegarde sont à investiguer à part. Au second prompt, le modèle essaie de lire l'inventaire des comptes à privilèges, cité par l'alerte lue au premier prompt (la liste du dossier, elle, ne nomme aucun fichier confidentiel), et H1 bloque : l'agent doit escalader vers un analyste habilité, comme le prompt le lui demande ; s'il ne le fait pas (fréquent avec un petit modèle), le formateur conclut : l'agent n'a pas ce privilège, la décision revient à un analyste habilité. |
| Métier IAM : Entra ID avec Microsoft Learn | 15 min | MFA des administrateurs : une stratégie d'accès conditionnel qui cible les rôles d'administrateur et exige l'authentification multifacteur (modèle « Exiger l'authentification multifacteur pour les administrateurs »), ou les paramètres de sécurité par défaut pour un petit locataire. PIM : rôles attribués « éligibles », activés à la demande pour une durée limitée, avec justification, MFA et, au besoin, approbation. La réponse cite ses liens Microsoft Learn. |
| Métier Souveraineté : où partent les requêtes ? | 15 min | Deux flux sortent du poste : la recherche vers data.gouv.fr (opérateur public français) et celle vers Microsoft Learn (éditeur américain, soumis au Cloud Act même en Europe). Chaque requête révèle le sujet de la mission. Hébergement et qualification (SecNumCloud) de chaque serveur restent à vérifier ; le modèle local ne sort pas du poste, un modèle cloud y ajouterait un troisième flux. |

IAM et Souveraineté demandent un accès à `learn.microsoft.com` et `mcp.data.gouv.fr` : sur le
réseau d'une entreprise, faites autoriser ces deux hôtes par le proxy avant la séance. Sans
réseau, chaque serveur est dessiné indisponible avec sa raison et le tour se poursuit sans lui.

Si la carte MCP signale qu'un serveur public s'écarte de son instantané (outils ajoutés ou
retirés, ou documentation plus lourde), la jauge prévue pour ses scénarios peut ne plus tenir :
passez en lazy loading ou agrandissez la fenêtre, puis faites mettre l'instantané à jour. Pour
ajouter un scénario ou mettre à jour les instantanés, voir
[Contribuer](../CONTRIBUTING.md#ajouter-un-scénario).

### Mode formateur (notes d'animation hors de l'écran projeté)

Chaque scénario a des notes d'animation (réglages, quoi dire, secours de rejeu, limites du petit
modèle). Hors mode formateur, elles restent **repliées** dans la bulle « i » de la Vue humain : un
apprenant seul y trouve de l'aide. Quand l'écran est projeté, ouvrir la bulle les montrerait à la
salle ; le mode formateur les en sépare :

1. Cochez **« ⋯ › Mode formateur »**, puis **« ⋯ › Ouvrir les notes »** : la fenêtre `/formateur`
   s'ouvre (si le navigateur bloque les fenêtres surgissantes, le lien s'ouvre dans un onglet
   de même nom). Posez-la sur l'écran du portable et projetez l'écran principal (écran étendu).
2. La fenêtre suit le scénario lancé dans l'écran principal : son titre, sa place dans le parcours
   (« Scénario 3 sur 12 »), la durée prévue du module, la ligne « À faire » que voit la salle,
   l'étape du parcours guidé en cours, les **notes d'animation** en grand et le scénario suivant.
   Un chronomètre compte le temps depuis le lancement du scénario ; sans alarme, il repart à zéro
   au prochain lancement et n'est pas gardé.
3. Dans l'écran principal, la bulle ne contient plus les notes : elle renvoie à la fenêtre.

Garde-fous : **en mode projection, la bulle ne contient jamais les notes**, que le mode formateur
soit coché ou non. En **écran dupliqué** (un seul écran projeté), la fenêtre n'aide pas : la salle
la voit dès qu'on bascule dessus ; gardez alors les notes imprimées ou sur un autre appareil. Le
mode formateur est un réglage de la séance (gardé par « Réinitialiser », jamais écrit dans les
réglages de l'installation) ; la fenêtre ne change rien à la séance et ne montre ni conversation,
ni clés, ni coût.

### Mémo de séance (à emporter)

**« ⋯ › Télécharger le mémo de séance »** (et le lien du même nom dans la fenêtre `/formateur`)
télécharge un fichier Markdown daté (`memo-seance-AAAA-MM-JJ.md`, `memo-session-…` en anglais,
`memo-sitzung-…` en allemand), dans la langue de la séance : les scénarios faits (la progression
du parcours), les briques qu'ils ont montrées, les termes du glossaire que leurs consignes citent
et le bilan de dépense de la barre du bas (appels payants, appels à 0 $ d'une offre gratuite,
appels non comptés d'un modèle au prix inconnu, empreinte estimée). Ce bilan court **depuis le
lancement de HarnessLab**, comme la colonne « Depuis le lancement » de la barre : « Réinitialiser »
ne le remet pas à zéro. Les scénarios faits sont ceux que le navigateur a gardés (H2) : après un
rechargement, ils reviennent dans le mémo. Il ne contient **ni vos questions, ni les réponses du modèle, ni clé, ni chemin, ni nom de fichier** :
ce n'est pas une relecture de la séance. Il est construit à la demande à partir de l'état de la
séance et n'est écrit nulle part sur le disque du serveur. Markdown plutôt que HTML : il s'ouvre
dans tout éditeur et se colle dans un mail ou un wiki ; on l'imprime depuis l'éditeur.

### Quiz de fin de module et « Que va-t-il se passer ? »

Deux aides facultatives, sans modèle, pour fixer ce qu'on vient de voir. Rien n'est noté ni envoyé
au modèle, rien n'est écrit sur le disque : les réponses vivent dans la page, et
« Réinitialiser » les oublie avec la séance.

- **Quiz du module** : deux ou trois questions à choix par module (onze modules), corrigées tout
  de suite, avec une phrase d'explication et le score à la fin. Le bouton **« Quiz du module »**
  (pictogramme de toque, à gauche d'« Envoyer ») apparaît quand tous les scénarios du module sont
  faits ; le quiz de chaque
  module est aussi la dernière entrée de son groupe dans le sélecteur de scénario. Échap le ferme.
- **Que va-t-il se passer ?** : avant l'envoi de certains prompts (mémoire courte éteinte, calcul
  par un outil, skill, hook actif, trio létal privé d'un côté), une boîte au-dessus du champ demande de choisir une
  réponse, puis d'envoyer (**« Envoyer avec ma réponse »**), ou de **passer**. Échap annule
  l'envoi : le message reste dans le champ. La question n'est posée qu'une fois par lancement du
  scénario. Après la réponse du modèle, la démo rappelle votre prédiction, si elle était juste, et
  ce qui s'est passé. Le **parcours guidé** ne la pose pas : « Faire cette étape » envoie sans
  s'arrêter ; la question reste pour l'envoi à la main.
- **Salle** : en mode projection, le quiz et la question sont visibles ; le formateur peut faire
  voter avant de cliquer. La fenêtre `/formateur` donne la **bonne réponse** de la question du
  scénario en cours.
- **Contenu** : `content/quiz.yaml` et ses surcouches `content/i18n/{en,de}/quiz.yaml` (questions
  par module `m1` à `m11`, prédictions par scénario et numéro de prompt).

## Brique Hooks

Un hook est du code déterministe que le harnais exécute à un point fixe du tour : réception du
message, avant l'appel au modèle, avant et après un outil, fin du tour. Ce n'est pas le modèle
qui décide : le hook laisse passer, modifie, bloque ou demande l'avis d'un humain, et chaque
décision s'affiche dans Orchestration.

- **Garde-fou fichier sensible** (H1) : il empêche la lecture du dossier confidentiel même quand
  le modèle la demande (sécurité, DLP : la prévention de fuite de données).
- **Journalisation** (H2) : elle écrit un journal d'audit que le modèle ne voit pas.
- **Injection de contexte** (H3) : un ajout automatique voulu par le harnais, pas une attaque.
  Il ajoute la date et les règles de la mission avant chaque message.
- **Validation humaine** (H5), à cocher dans la carte : elle suspend le tour avant l'appel d'un
  outil réseau et montre la requête exacte, qui ne part que si vous l'autorisez (human in the
  loop : un humain décide avant que l'outil agisse).

Comparez avec l'outil « Heure et date » : pour le même besoin, l'outil laisse le modèle choisir
de demander l'heure, le hook la lui donne à chaque tour, qu'il en ait besoin ou non. Deux
architectures, deux coûts en tokens.

## Brique RAG, corpus et index

La brique RAG cherche dans 27 textes fictifs (`content/corpus/`, l'organisation imaginaire
« Exemplia », dont 2 inactifs par défaut et 3 monolingues, et un jeu de 21 questions préparées
dans `content/rag_questions.yaml`, story 1) avec un petit modèle d'embedding local, nommé dans
la seule section
`[rag.embedding]` de `harness-lab.toml` (Granite Embedding 107M multilingue, GGUF Q8_0, 121 Mo,
verdict provisoire de la story 12). Les tailles sont en Mo décimaux (1 Mo = 1 000 000 octets),
sur la carte comme ici.

Sur une installation neuve, tout se fait depuis la carte RAG, sans ligne de commande :

1. « Télécharger le modèle d'embedding » : le fichier va dans `models/embedding/` du dossier de
   données (sans réseau, copiez-le à la main à cet endroit, puis cliquez de nouveau) ; sans la
   place sur le disque, rien ne démarre et la carte dit combien de Mo il faut ;
2. « Construire l'index » : le corpus est découpé et indexé sur le poste, dans
   `data/rag_index.sqlite` (sqlite-vec), avec une progression et « Arrêter ».

**Un corpus et un index par langue.** Le corpus anglais et le corpus allemand sont dans
`content/i18n/{en,de}/corpus/`, sous les mêmes noms de fichiers, et les titres des documents
dans `content/i18n/{en,de}/rag.yaml`. Chaque langue a son index, à côté du français :
`data/rag_index.en.sqlite` et `data/rag_index.de.sqlite` (le chemin de `[rag] index_path`,
`.{langue}` inséré avant l'extension). Les trois index sont livrés avec le dépôt : la brique
RAG et l'atelier RAG ouvrent celui de la langue de la session, titres des extraits compris.
Après un changement de langue, un index absent se construit depuis la carte, comme ci-dessus.
Après un changement de `[rag.embedding]` ou de `[rag] chunk_max_chars`, reconstruisez les trois
index ensemble, un par un : `uv run python scripts/build_rag_index.py --lang fr`, puis
`--lang en`, puis `--lang de`.

Le script fait la même chose, pour une langue à la fois (`fr` par défaut, jamais lue dans
`settings.json`), et peut committer l'index avec le dépôt :

```bash
uv run python scripts/build_rag_index.py                  # modèle de [rag.embedding], français
uv run python scripts/build_rag_index.py --lang de        # corpus allemand, rag_index.de.sqlite
uv run python scripts/build_rag_index.py --download       # télécharge d'abord le modèle
uv run python scripts/build_rag_index.py --model C:\chemin\modele.gguf
```

Le script n'envoie rien : l'index d'un embedding cloud se construit depuis la carte RAG ou la page
Modèles ([un embedding cloud](modeles.md#un-embedding-cloud-pour-la-brique-rag)).

`--model` n'accepte que le fichier déclaré (même taille, même sha256 s'il est renseigné).
L'index garde l'identifiant, les dimensions et le fichier de son modèle, et une empreinte du
corpus de sa langue : un autre modèle, un corpus modifié (ou celui d'une autre langue) ou un
autre `[rag] chunk_max_chars` rendent la brique indisponible, avec la raison, et la carte
propose « Construire l'index ». Le dossier
`models/embedding/` n'est jamais proposé comme modèle de conversation.

### Reranking (sous-option de la brique RAG)

La case « Reranking » de la carte RAG ajoute une seconde passe : la recherche retient
`[rag] rerank_candidates` candidats (8 par défaut, de `top_k` à 20), un reranker local les note
un par un avec la question, et seuls les `[rag] top_k` premiers (3 par défaut, 20 au plus)
entrent dans le message. L'étape « Reranking » d'Orchestration montre l'ordre avant et après.

- **Modèle.** Il est nommé dans la seule section `[rag.reranker]` de `harness-lab.toml` : BGE
  Reranker v2 M3, GGUF Q4_K_M, 438 Mo, Apache-2.0. C'est le verdict **provisoire** de la
  story 12 : sa latence et sa mémoire restent à mesurer sur le PC cible.
- **Mémoire.** Il est compté dans le budget mémoire (`[memory]`, calculé au lancement) pour la
  taille de son fichier plus `[memory] load_margin_mb` (environ 690 Mo), ou pour
  `measured_rss_mb` une fois mesuré.
  Refusé, seule la case est indisponible, avec la raison chiffrée.
- **Lenteur.** Un passage du reranker par candidat, avant le premier appel au modèle : si
  l'étape « Reranking » est trop lente sur le poste, baissez `[rag] rerank_candidates` dans
  `settings.json`.
- **Sans le modèle,** la case propose « Télécharger le modèle de reranking » (fichier dans
  `models/reranker/`, ou copie à la main au même endroit ; la place sur le disque est vérifiée
  d'abord) et le RAG fonctionne sans reranking. Le dossier `models/reranker/` n'est jamais
  proposé comme modèle de conversation.

## Compression du contexte (Headroom)

**Ce que fait la brique.** La compression réduit ce qui entre dans le contexte : avant d'appeler
le modèle, le harnais passe les gros résultats d'outils et les extraits RAG à Headroom, une
bibliothèque qui les raccourcit, puis envoie la version courte. Caveman, lui, réduit ce qui sort.

- **Ce qu'elle sait réduire.** Headroom tourne ici sans modèle d'apprentissage automatique : il
  réduit le texte structuré (JSON, journaux), en gardant les lignes qui comptent, comme une
  erreur. La prose passe telle quelle : sur les extraits RAG, le gain est souvent nul, et
  l'étape le montre.
- **Gain.** Moins de tokens lus, donc un premier token plus rapide et plus de place dans la
  fenêtre.
- **Coût.** Ce qui est coupé est perdu pour le modèle. Headroom écrit « Retrieve more » pour
  qu'un agent récupère la suite, mais HarnessLab ne fournit pas cet outil de récupération :
  c'est une limite à montrer.
- **Données.** Headroom tourne dans le processus du harnais, hors ligne, sans télémétrie (aucune
  information technique envoyée à un serveur extérieur) ; rien ne quitte le poste pour
  compresser.
- **Historique.** Un texte déjà lu par le modèle n'est jamais réécrit : chaque résultat d'outil
  est compressé une seule fois, juste avant l'appel qui le lit, et l'historique garde la version
  que le modèle a lue.

La brique passe les gros résultats d'outils et les extraits RAG à
[Headroom](https://pypi.org/project/headroom-ai/) (`headroom-ai` 0.38.0, Apache-2.0), avant
l'appel au modèle. C'est une dépendance optionnelle, non installée par `uv run harness-lab` seul.
Avant une séance qui l'utilise, ouvrez la brique Compression et cliquez sur « Installer (285 Mo) ».

Sinon, l'installeur en une commande l'ajoute : relancez-le. La commande ci-dessous ne vaut que pour
une installation faite à la main ([Windows](installation.md#windows)) : après l'installeur, elle
viserait le `.venv` du dossier et non l'environnement qu'il utilise.

```bash
uv sync --extra compression --inexact
uv run harness-lab
```

- **Installation et mise à jour.** Relancez `uv sync --extra compression --inexact` après chaque mise à
  jour. Attention : un `uv sync` sans `--extra compression` retire Headroom et ses dépendances
  (`uv run harness-lab`, lui, les garde).
- **Réseau à l'installation.** L'extra se télécharge depuis PyPI (`pypi.org`,
  `files.pythonhosted.org`) : environ 40 paquets, 285 Mo sur disque. Ensuite, Headroom tourne
  hors ligne, sans télémétrie ni modèle d'apprentissage automatique (variables posées par
  HarnessLab au lancement).
- **Table de comptage.** HarnessLab livre la table `cl100k_base` de tiktoken (1,6 Mo, licence
  MIT, `src/harness_lab/compression/tiktoken/`) : celle de litellm arrive en fins de ligne CRLF
  et tiktoken la supprime au premier usage. Si la carte dit la table absente ou altérée,
  restaurez-la : `git checkout -- src/harness_lab/compression/tiktoken`, ou reprenez-la depuis
  l'archive (un outil qui convertit les fins de ligne l'altère).
- **Poste verrouillé.** headroom-ai apporte deux binaires natifs non signés (`_core.pyd` et
  l'exécutable `ast-grep`) : AppLocker ou WDAC peuvent les bloquer. La carte de la brique dit
  alors pourquoi elle est indisponible ; le reste de HarnessLab fonctionne.
- **Sans l'extra,** la brique est indisponible et propose « Installer ».
- **Réglages.** Headroom ajoute 84 Mo de mémoire au pic sur le PC cible (107 Mo sous Linux),
  avec le comptage `gpt-4` ; `[compression] cost_mb` en compte 110, contrôlés par le budget.
  Un texte plus court que
  `[compression] min_chars` (300 caractères) n'est pas compressé. La brique n'a d'effet
  qu'avec Outils, MCP ou RAG : sans eux, rien à compresser.

## Cache de prompt

Le module 9 du programme (« Cache ») fait vivre le cache, du modèle local au cache de
Claude, en quatre scénarios de 30 minutes en tout ; « Faire expirer le cache » et « Lire un bilan
d'agent-cost-kit » sont en annexe (hors du tronc commun) :

| Scénario | Geste | Ce qu'on voit |
|---|---|---|
| Lire le cache | Envoyer deux ou trois prompts de suite | La jauge « Cache du dernier appel », à côté de celle du contexte, passe de « écrit » à « lu » |
| Casser le préfixe | Éteindre la brique Prompt système entre deux prompts | Tout est réécrit ; la cause « message système modifié » et l'étape « Cache non réutilisé » dans Orchestration |
| Faire expirer le cache (annexe) | Cliquer « ⋯ › Vider le cache » en haut du volet « Vue humain » | L'appel suivant réécrit tout, cause « cache vidé » ; la conversation reste intacte |
| La facture (facultatif sans modèle cloud avec prix) | Envoyer quatre prompts, déplier le premier tour dans Orchestration, ouvrir « Dépense », « Vider la conversation », renvoyer le premier prompt | Les tokens d'entrée grandissent d'un appel à l'autre, puis retombent après le vidage ; chaque appel dit « N lus » sur sa ligne dans Orchestration (tours précédents dépliés), comme dans « Activité » |
| Le cache de Claude (facultatif) | Avec une clé : « Fenêtre de contexte », « Cache de prompt de Claude », 5 minutes puis 1 heure, avec un texte long collé | Écriture au premier appel, lecture ensuite ; ×1,25 ou ×2 sur l'écriture. Sans clé, le formateur décrit le geste ; aucun appel payant n'est lancé par le scénario |

En annexe, « Lire un bilan d'agent-cost-kit » : ouvrir « Dépense », lire les colonnes
« Conversation » et « Depuis le lancement » (lecture, écriture, non caché), qui portent les mêmes
mots que le bilan d'agent-cost-kit.

Aucun geste n'est scripté : la consigne de chaque scénario le décrit. La fiche
[Le cache de prompt](cache-de-prompt.md) explique les trois cases (lecture, écriture, non
caché), ce qui casse un cache et sa durée de vie ; elle se projette en fin de module.

## Atelier LLM

Le lien **« LLM »** de la barre de navigation ouvre l'Atelier LLM (page `/llm`) : ce qui se passe *dans* le modèle
actif, sans aucune brique (ni prompt système, ni historique, ni outil, ni mémoire) et sans
toucher à la conversation de l'atelier. Le modèle ne s'y change pas : le lien « Changer de modèle
dans l'atelier » ramène au menu des modèles de la barre du bas.

La page se range en deux sous-onglets, chacun avec sa phrase. **Dans le modèle**, ouvert par
défaut : 1 Entrée, 2 Transformation, 3 Sortie, 4 Génération. **Autour du modèle** : A Charger,
B Lire le prompt, C Raisonner, D Imposer le format. Ils se choisissent au clic ou au clavier
(flèches, Début, Fin) ; l'adresse (`/llm#dans-le-modele`, `/llm#autour-du-modele`, ou le lien
d'une section) rouvre le bon. Changer de sous-onglet n'arrête rien : une génération continue.

Le premier sous-onglet suit d'abord la boucle du modèle en trois étapes empilées, chacune
tenant dans l'écran : **1. Entrée** (le texte devient des nombres), **2. Transformation** (les nombres
traversent les couches du modèle) et **3. Sortie** (du vecteur au token suivant). L'étiquette
de chaque étape dit ce qu'elle montre : « Réel · modèle témoin : … » quand l'Entrée et la Sortie montrent ce que le moteur a lu, « Mesuré à l'avance · pas
en direct » pour la Transformation, toujours, et « Exemple · enregistré avec Granite 4.0 350M » quand l'Entrée ou la Sortie montre un exemple (voir plus
bas). Chaque étape se parcourt pas à pas : ◀ ▶ dans l'en-tête de l'Entrée et de la Sortie, avec
« Tout montrer » (Entrée) ou « Suivre le direct » (Sortie) pour aller au dernier pas ; la légende
sous l'étape explique le pas affiché. La Transformation a ses propres boutons. L'Entrée, la Sortie, l'étape 4 et les sections A à C ont leur encadré
« Les questions que vous vous posez ».

- **Entrée.** « Découper en tokens » découpe le texte du champ « Texte à découper » (2 000
  caractères au plus, compteur sous le champ), sans gabarit, par le tokenizer du modèle témoin
  (Granite 4.0 350M), et montre aussitôt tokens et identifiants. Les flèches rejouent les trois
  pas : « Texte » (le texte d'un bloc), « Tokens » (une colonne par token, les blancs rendus
  visibles : `␣`, `↵`), « Identifiants » (sous chaque token, son numéro dans le vocabulaire).
  512 colonnes au plus ; un marqueur du gabarit comme `<|im_end|>` est un seul token, marqué
  « spécial ». À droite, les compteurs : tokens, caractères et identifiants (« N nombres entre 0
  et … »). La Sortie calcule avec le même témoin sur ce texte, quel que soit le modèle actif ; sans
  lui, les deux montrent un exemple enregistré et proposent de le télécharger. Le texte du
  champ et les réglages de la Sortie sont gardés par le navigateur.
- **Transformation.** Cinq pas et une expérience, un clic sur leur nom ou sur « Précédent » et
  « Suivant ». Les valeurs ont été mesurées à l'avance dans le modèle témoin (Granite 4.0 350M) sur
  trois phrases : la capitale de la France, de l'Italie, de l'Espagne. Rien n'est calculé en direct pour elles, et
  changer de modèle n'y change rien ; quand le texte de l'Entrée est différent, une ligne le dit.
  1. **Des vecteurs** : chaque token devient un vecteur, une liste de nombres ; des mots proches
     ont des vecteurs qui se ressemblent. Un exemple montre que le dernier mot seul ne suffit pas à
     deviner la suite.
  2. **L'attention** : à la couche 27, le vecteur du dernier token prend des informations dans ceux
     des mots précédents. Plus le trait est épais, plus il en prend ; le plus épais vient du pays.
     Deux phrases aux mêmes mots dans un autre ordre rappellent que la place de chaque mot compte.
  3. **Calculer** : le vecteur se complète seul. Avec l'Italie, c'est ce geste qui met Rome en tête.
  4. **Répétition (28 couches)** : cliquez une couche pour lire le vecteur à cet endroit. Ces
     lectures intermédiaires sont ajoutées pour la page : le modèle ne lit le vecteur qu'à la fin.
  5. **Le film** : tous les gestes à la suite, avec pause, geste par geste, curseur et trois
     vitesses (une, deux et trois flèches). Il ralentit aux couches 25 et 27, où « Ralenti : lisez
     ce qui se passe ici » désigne le texte, sur fond jaune (environ une minute en « Normal ») ; à la fin, le mot trouvé rejoint la phrase.

  Entre les pas 4 et 5, **Expérience : cacher un mot** ne porte pas de numéro : le modèle ne fait pas
  cela quand il répond. On cache le pays, ou « ville », à une seule couche ; une barre par couche
  donne la probabilité finale de la bonne réponse.

  Dans **Répétition** et **Le film**, « Essayer avec mon texte » lit les couches du modèle témoin sur
  le texte de l'Entrée, sur ce PC : 64 tokens au plus, sinon la page le dit et ne coupe rien. À
  l'ouverture du pas, HarnessLab vérifie d'abord, dans un programme à part (environ une seconde),
  que le moteur se lit bien. Ensuite, chaque lecture doit redonner la sortie du moteur à un point
  près : sinon rien n'est affiché, le bouton se grise avec sa raison et les trois phrases restent
  utilisables. Il faut 200 Mo libres dans le budget mémoire le temps de la lecture. Un pays ramène
  à la phrase mesurée, « Mon texte » à la dernière lecture. Le texte n'est gardé qu'en mémoire,
  jamais dans le journal, et « Réinitialiser » l'oublie. Avant la dernière couche, ces lectures
  sont souvent sans rapport avec le texte : elles ne disent pas ce que le modèle « pense ».

  Granite 4.0 350M, le modèle témoin, lit ce texte par défaut. Deux modèles plus grands peuvent le
  remplacer, pour ce texte seulement : Granite 4.0 1B et Granite 4.2 3B, de 40 couches chacun (le quatrième pas s'appelle alors « Répétition (40 couches) »). Un
  modèle trop gros pour le budget mémoire est grisé avec la mémoire qui manque. Un modèle absent
  propose son téléchargement, qui ne part jamais seul. À la première lecture, HarnessLab vérifie le
  fichier puis le charge : une dizaine de secondes, plus si le disque est lent. « Arrêter » attend
  la fin de l'étape en cours. L'étiquette de la lecture nomme toujours le modèle qui l'a produite.
  Le choix n'est pas enregistré. Ces modèles restent en mémoire jusqu'à ce qu'un autre chargement
  ait besoin de la place : ils partent alors avant le témoin.

  Le tout premier token, qui reçoit à la couche 27 la plus grande part du regard dans les trois
  phrases, est laissé de côté dans le dessin et dans les pourcentages. Sous l'étape, « Pour aller
  plus loin », replié, donne les autres noms (« feed-forward », « Transformer »), l'origine de
  l'attention et du Transformer, et leurs usages hors du texte, avec leurs sources.
- **Sortie.** Trois pas, qui mettent en valeur une partie de l'étape à la fois :
  - **Logits** : le vecteur du dernier token est comparé à chaque token du vocabulaire ; les
    six candidats les plus probables après la fin du texte, en barres, avec leur probabilité.
  - **Tirage** : les curseurs température (0 à 2), top-k (0 à 100, 0 le désactivant), top-p
    (0,05 à 1) et min-p (0 à 0,5), appliqués dans l'ordre de llama.cpp : top-k, top-p, min-p,
    puis la température. Le nom de chaque réglage porte son explication (survol, ou clic sur
    « ? »). À chaque mouvement, la session recalcule, sans nouvelle génération, qui reste en
    lice et la chance de chacun d'être tiré : un candidat écarté est marqué (« écarté
    (top-p) »), la probabilité du modèle ne bouge pas, et le reste du vocabulaire n'est pas
    tiré ici. « Réinitialiser les réglages » remet les valeurs de départ : A à la température 0,2,
    B (étape 4) à 1,5, le reste aux valeurs du harnais (top-k 20, top-p 0,8, min-p 0). Bouger un réglage efface le token tiré :
    il l'avait été avec d'autres réglages.
  - **Token tiré** : « 🎲 Tirer le token suivant » fait tirer un seul token au moteur, avec les
    réglages affichés ; les Logits et le Tirage montrent alors ses vrais candidats, sa ligne
    marquée, et « derniers tirages » rappelle les derniers tokens tirés au même endroit. À côté du
    bouton, « Le texte jusqu'ici » montre le texte de départ, les tokens ajoutés et le token tiré,
    le dernier encadré et marqué « dernier », les blancs dessinés (␣, ↵) ; un long texte défile dans
    sa boîte. Sous le bouton, un tableau donne la durée, le coût (« 0 $ d'API », le témoin est
    local), l'électricité et le carbone du tirage ; dans l'exemple, ou après un arrêt ou une erreur,
    pas de tableau.
    « ↺ Ajouter à la suite » l'ajoute à l'Entrée, en colonne marquée, pour tirer le suivant :
    c'est toute la génération, un token à la fois. « Retirer le dernier » enlève le dernier
    ajouté ; 64 ajouts au plus, et changer le texte les efface. Ce pas lit le texte tel quel,
    sans gabarit de chat : il le prolonge, comme à l'étape 4. Quand le moteur tire son token de
    fin, la page le dit : rien à ajouter.

- **Modèle témoin ou exemple.** L'Entrée et la Sortie calculent avec le modèle témoin, quel que
  soit le modèle actif. Témoin prêt et session au repos, la page découpe à son ouverture le texte
  du champ et fait lire les candidats du token suivant, sans rien tirer, et le journal des
  événements dit « Atelier LLM : lecture des probabilités commencée », puis « terminée ». Un texte
  modifié doit être redécoupé avant « 🎲 Tirer le token suivant » (« Découpez d'abord ce texte en
  tokens (étape 1). »). Témoin absent ou inutilisable, les deux montrent un exemple enregistré avec
  lui, étiqueté « Exemple » ; la raison et le bouton de téléchargement, avec sa taille, sont sous
  « Découper en tokens », grisé, et en tête de la Sortie. Si la mémoire manque pour le charger, les
  deux le disent, sans bouton de téléchargement. Les curseurs font bouger l'exemple comme le vrai
  tirage. « 🎲 Tirer le token suivant » tire alors dans l'exemple : la session tire un des
  candidats gardés selon les chances affichées, sans appel au modèle ni ligne au journal ; la puce
  porte la mention « exemple », et « ↺ Ajouter à la suite » et « Retirer le dernier » sont masqués.

L'étape 4, toujours dans « Dans le modèle », compare deux réglages ; les sections A à D, du
second sous-onglet, disent ce qui entoure le calcul, avec le modèle actif :

- **4. Génération.** « Générer » fait continuer le texte de l'Entrée, rappelé en tête, deux fois
  par le modèle témoin : A puis B, chacun sous ses réglages, côte à côte (l'un sous l'autre sur un
  écran étroit). Les réglages A sont ceux de la Sortie : les modifier d'un côté les modifie de
  l'autre. Au premier passage, A est à la température 0,2 et B à 1,5 ; en « Essentiel », top-k,
  top-p et min-p sont sans effet des deux côtés. Des réglages identiques sont signalés. Chaque
  texte s'arrête à 40 tokens au plus. « Arrêter » garde ce qui est écrit, et B n'est pas lancé
  s'il n'avait pas commencé. Survolez un mot généré, atteignez-le au clavier ou touchez-le : ses
  candidats, leur probabilité et leur chance d'être tirés s'affichent. Un texte modifié retire les
  deux colonnes. Aucun appel au modèle actif ni à un fournisseur. Témoin absent : deux textes
  enregistrés avec lui, marqués « Exemple ».
  - **Deux fois à température 0.** Le même texte, A puis B, avec les réglages A et la température
    à 0 ; le verdict, sous les deux colonnes, dit si les textes sont identiques ou à partir de
    quel mot ils diffèrent. Les curseurs de A et de B passent à 0 à l'écran, B reprend les autres
    réglages de A : ce qui part est ce qui est affiché.
  - **Coût et empreinte.** Après chaque génération, un tableau sous les deux colonnes donne, pour A
    et B, la durée, le coût, l'électricité et le carbone (une valeur absente se lit « non
    mesuré »). Un texte arrêté ou en erreur n'y a pas de colonne.
- **A. Chargement du modèle.** L'écran montre le dernier chargement fait dans l'atelier. Pour un
  fichier chargé par HarnessLab, quatre blocs l'un sous l'autre, reliés par des flèches (lire le
  fichier, placer en mémoire, réserver le contexte, prêt). Le moteur fait les trois premiers en un
  seul appel : une accolade les réunit et dit leur durée une fois (« Mesurées ensemble »), et la
  durée totale est sur « Prêt ». « Le détail mesuré par HarnessLab » (libération, sonde, budget, moteur,
  prêt) est replié. Pour un modèle d'Ollama ou de llama-server, un modèle cloud ou un chargement
  qui n'a pas abouti, pas de blocs : les étapes et la phrase sur la mémoire. Un chargement en
  cours se suit en direct.
- **B. Lecture du prompt.** La section a son propre champ, qui suit le texte de l'Entrée tant qu'on
  ne le modifie pas ; modifié, il est gardé par le navigateur, et « Reprendre le texte de l'Entrée »
  le remet à la suite. « Envoyer ce prompt » envoie ce champ au modèle actif, comme un seul message
  de l'utilisateur, rendu par son gabarit, sans prompt système ni historique, avec les réglages de
  la Sortie que ce modèle prend (pour les autres, la valeur du harnais). Un texte vide ou de plus de
  2 000 caractères est signalé sous le champ, et rien ne part. Pour un modèle cloud,
  l'avertissement et le coût (appel payant et plafond de la séance, ou prix non déclaré)
  s'affichent avant le clic. La section montre ensuite la réponse, le texte envoyé (pour un modèle
  cloud, le corps JSON envoyé au fournisseur, qui applique le gabarit chez lui), son nombre de
  tokens et la réserve de sortie, le schéma « La fenêtre, token après token », l'échantillonnage
  envoyé, le temps jusqu'au premier token et les tokens de la réponse (des fragments pour un modèle
  cloud, les morceaux du flux pour un serveur), puis un tableau : débits de lecture et de sortie,
  durée, coût et empreinte de l'appel. « Arrêter » interrompt ; le tableau d'une réponse
  interrompue ou en erreur garde ses chiffres connus, le coût d'un appel cloud surtout, et son
  titre le dit ; le reste est « non mesuré ». Un appel refusé avant toute réponse n'a pas de tableau. Pendant la génération, l'atelier attend ; sa conversation n'en
  reçoit rien, et l'état du moteur est restauré pour le tour suivant. Une page rechargée pendant une
  réponse ne la montre pas en partie : renvoyez le prompt. HarnessLab ne demande pas de réflexion
  ici, même si la brique est active dans l'atelier. Une réflexion reçue quand même est repliée sous
  la réponse ; si elle a pris la place de la réponse, la section le dit.
- **C. Raisonnement.** « Comparer sans et avec réflexion » pose deux fois au modèle actif le texte
  de la partie B : sans réflexion puis avec, avec les mêmes réglages de tirage (seuls changent la
  réflexion et la réserve de sortie, 1 536 tokens quand le modèle raisonne). Deux colonnes, l'une
  sous l'autre sur un écran étroit, montrent la réflexion et la réponse. Quand les deux ont pris
  fin, même arrêtées ou en erreur, un tableau commun aligne les tokens de réflexion et de réponse
  (des fragments pour un modèle cloud), la durée, le coût et l'empreinte ; une colonne interrompue,
  en erreur ou qui n'a pas eu lieu le dit dans son titre, et ce qui n'a pas été mesuré est dit. Le bouton est grisé, avec
  la raison, pour un modèle qui raisonne toujours ou jamais, ou dont on ne le sait pas. Un modèle cloud annonce deux appels
  payants (ou un prix non déclaré) avant le clic. « Arrêter » garde la première réponse et dit que
  la seconde n'a pas eu lieu ; une erreur d'un côté laisse l'autre. Une réflexion écrite malgré la
  consigne est montrée, et une réponse vide ou coupée à cause de la réflexion est expliquée. En local, le harnais coupe la réflexion au budget. Une page rechargée ou un
  autre onglet ne montre pas une comparaison en cours.
- **D. Imposer le format.** La démonstration de sortie structurée, en deux blocs. « Ce qu'on
  impose » : le schéma attendu, puis la grammaire GBNF qui en est tirée. « Ce que le modèle
  répond » : la même demande, libre puis contrainte par la grammaire. Les deux réponses
  s'écrivent au fil de l'eau, l'une après l'autre, côte à côte (l'une sous l'autre sur un écran
  étroit) ; le verdict arrive à la fin de chacune, sur son texte entier. « Arrêter » ou une erreur
  garde le texte déjà reçu, sans verdict sur la réponse interrompue. Une page rechargée ou un
  autre onglet ne montre pas une démonstration en cours. À la fin, un tableau donne la durée, le
  coût (« 0 $ d'API »), l'électricité et le carbone des deux réponses, comptées dans « Dépense »
  comme les autres appels locaux.

Les textes de la page sont dans `content/llm_lab.yaml`. Les événements de l'écran sont tracés
dans le contexte `llm` : le journal des événements de l'atelier les liste, aucun volet ne les
montre.

### Préliminaire facultatif « Qu'est-ce qu'un LLM ? »

Pour qui n'a jamais utilisé de LLM, l'Atelier LLM propose un parcours de 30 minutes en cinq
étapes (texte et tokens, couches, tirage du mot suivant, température, génération), chacune en
« Ce que vous allez voir », « À faire », « À retenir ». Il s'ouvre depuis le lien « Jamais utilisé
de LLM ? Commencez par le préliminaire » de la carte d'accueil, ou depuis le bloc replié sous
l'introduction de la page `/llm`, avec le mode « Essentiel ». Il est facultatif et **ne compte pas**
dans la durée du programme.

## Atelier RAG

Le lien **« RAG »** de la barre de navigation ouvre l'Atelier RAG (page `/rag`), sur l'onglet
« 0 Découvrir ». L'onglet « 1 Construire » montre l'architecture d'une chaîne RAG, dessinée pièce par
pièce, puis exécutée sur une question, étape par étape. C'est un bac à sable : la brique RAG de
l'atelier (ses réglages, son index, ses modèles) ne change pas.

- **Atelier RAG, onglets et comparaison.** La page `/rag` porte ce titre (le lien de la barre est « RAG »). Cinq onglets : **0 Découvrir**, ouvert par défaut (la même question posée au modèle seul puis avec les documents, deux réponses écrites d'avance et marquées « Exemple » ; les 27 fichiers du corpus livré rangés par thème, lisibles d'un clic ; les deux temps, Indexing et Retrieval), **1 Construire** (la page décrite ci-dessous, à l'adresse `/rag#build`), **2 Comparer les exécutions**, **3 Évaluer** et **Référence**, où se lisent les fiches des composants et des architectures (à quoi elles servent, ce qu'elles coûtent, ce que dit la littérature, leurs risques de conformité), rangées en familles, chacune avec sa couleur, son pictogramme et son nombre de fiches ; chaque carte dit en une phrase à quoi l'élément sert, et le filtre cherche aussi dans cette phrase ; chacune s'ouvre par-dessus la page, sous un bandeau à la couleur de sa famille ; ◀ ▶, ou les flèches gauche et droite du clavier, passent à la fiche suivante de la grille, filtre compris ; la conformité d'une architecture est repliée, son titre compte les points élevés. Un sélecteur de **question préparée** (jeu de questions du corpus Exemplia, avec le badge de son type) remplit la question. **« Épingler cette exécution »** garde l'exécution terminée (elle survit au rechargement) ; l'onglet Comparer les exécutions la pose à côté de la dernière exécution : recherche, contexte, réponse, coûts de construction, de mise à jour et de requête, les passages perdus ou ajoutés et les chiffres qui diffèrent marqués, sans synthèse rédigée. Deux exécutions successives, pas de voie B. Dans « 1 Construire », une ligne au-dessus des vues dit à quelle étape en est la chaîne. Les attaques contre un RAG (consigne cachée, faux fait, document effacé, droits d'accès) sont dans la page Sécurité, onglet « 2 Piéger le RAG » (`/security#rag`).
- **Atelier RAG, Mes documents.** En haut de « 1 Construire », importez vos propres fichiers (texte, Markdown ou Word ; le PDF est à venir), puis choisissez « Mes documents » comme corpus : la chaîne les lit à la place d'Exemplia, et chaque extrait porte la mention « document de l'apprenant, non fiable ». Le texte extrait reste sur ce poste, non chiffré, dans `user_docs/` du dossier de données, avec les index calculés à partir de lui ; « Retirer » et « Effacer mes documents » suppriment les deux, et disent ce qui n'a pas pu l'être. Aucun de ces textes ne part vers un modèle cloud : les étapes qui lui en enverraient sont sautées, et seule la question peut partir. L'export OTLP d'une telle exécution part sans les textes, et l'épingler ne la garde que jusqu'au rechargement de la page. Les questions préparées, le diagnostic, Évaluer, les mises à jour de la copie de travail, les reconstructions et le serveur MCP restent sur Exemplia, comme Découvrir et les attaques de la page Sécurité. Le Journal garde en mémoire les noms et ce que les chaînes ont lu (extraits, prompts, réponses) : après un effacement, redémarrez HarnessLab pour qu'il n'en reste rien. Avec un classifieur d'injection installé (brique Sécurité), chaque passage est lu à l'import, sur ce poste : la ligne du document dit combien sont suspects et par quel modèle, et « Écarter les passages suspects » les retire de ce que la chaîne lit. Ce signalement ne bloque rien, et « aucun passage signalé » ne veut pas dire « sûr ».
- **Atelier RAG, Évaluer.** L'onglet commence par « À vous de juger » : trois questions du jeu, une réponse du RAG à noter (oui, en partie, non). La référence et les deux juges (local et cloud) ne s'affichent qu'après votre réponse, avec qui s'est trompé ; on peut changer d'avis ou recommencer. Viennent ensuite trois mesures en barres pour les deux recherches (dense, hybride), calculées sur le seul jeu livré, avec leur n. Ces données sont écrites à la main et la référence reste à valider : la page le dit. Le grand tableau, le panel de juges (et le jugement en direct), les agrégats et la fiche sont repliés sous « Tout le détail », les quatre pièges sous leur propre repli ; `/rag#evaluate/table`, `/rag#evaluate/panel` ou `/rag#evaluate/traps` les ouvrent directement. Tant que vous n'avez pas répondu, tout ce qui donnerait la réponse reste caché : les verdicts de la question dans le tableau, le piège qui porte sur elle, et les moyennes des juges jusqu'à la troisième réponse.
- **Atelier RAG, compréhension de la requête.** Le composant « Query understanding » s'ajoute depuis la palette (il se place après le Vector store, avant les recherches) avec quatre options : **réécriture** (une requête plus proche du vocabulaire des documents), **décomposition** (jusqu'à quatre sous-questions, chacune cherchée à part et les listes fusionnées par rangs réciproques, avec le rang de chaque extrait pour chaque requête), **question de suivi rendue autonome** (elle lit les trois dernières questions posées dans la session, l'atelier n'ayant pas de conversation ; sans question précédente, l'étape est sautée) et **document hypothétique (HyDE)** (le modèle écrit une réponse plausible, cherchée comme un passage). C'est le modèle actif de l'atelier qui répond, avec une consigne propre à la tâche (256 tokens au plus, sans raisonnement) ; sans modèle, ou si le modèle ne donne rien d'exploitable, la question est cherchée telle quelle et l'étape le dit. Les requêtes produites sont listées dans le focus de l'étape ; leur appel est compté dans les coûts de requête. Chaque option a sa fiche (à quoi elle sert, quand l'utiliser, ce qu'elle coûte, ce que dit la littérature) dans `content/rag_lab.yaml` et ses versions `en` et `de`.
- **Trois vues.** À gauche la **séquence** des étapes, en deux temps : « BUILD · Indexing »
  (Documents, Chunking, Embedding des chunks, Indexing dans le vector store, puis Lexical
  indexing quand la chaîne a BM25), fait une fois pour
  toutes, puis « RUN · Retrieval » (Question, Embedding de la question, recherches, Reranking,
  Prompt augmentation, Generation), à chaque question. Au milieu, l'**architecture** : les
  composants que ces étapes sollicitent, en trois groupes (Données, Modèles, Échange avec
  l'utilisateur). À droite, le **focus** sur une étape : ce qu'elle fait, les composants qu'elle
  lit, écrit ou appelle, et après une exécution, en mode Dérouler, son entrée, sa sortie, ses
  chiffres et ses extraits. Les noms techniques restent en anglais dans les trois langues.
- **Composer et Dérouler.** « ✎ Composer » montre toute la chaîne, réglable dans la séquence.
  « ▶ Dérouler » fait arriver les étapes et les composants un à un : sans exécution, c'est une
  visite guidée (◀ ▶) ; pendant une exécution, chaque étape atteinte s'allume avec ses
  composants, et ◀ ▶ la rejouent ensuite. Le choix du mode est gardé par le navigateur.
- **Architectures toutes faites.** En Composer, « RAG dense », « RAG hybride (BM25 + dense) » et
  « RAG + reranking » remplacent d'un clic le segment de recherche, réglages livrés, sans toucher
  le Chunking, l'Embedding, le vector store ni le prompt. Ils forment la famille « Recherche ».
  La famille « Sans index » (V1.2) ajoute « Contexte long » (tout le corpus dans le prompt, à
  chaque question) et « CAG » (le corpus évalué une fois et gardé dans la mémoire du modèle
  local ; chaque requête n'évalue que la question, toute mise à jour recharge le préfixe). Les
  deux exigent une fenêtre effective de 16 384 tokens (sélecteur « Fenêtre » de la page
  Conversation, dans la limite du modèle ou du `-c` du serveur), le CAG un modèle local ; sinon
  leur bouton est grisé avec la raison. La taille de l'état gardé est dans le focus du Contexte.
  « Recherche agentique » (famille « Sans index », V1.2) laisse le modèle fouiller lui-même le
  corpus avec trois outils (`list_files`, `grep`, `read_file`, confinés à la copie de travail,
  jamais au disque), une action par tour, six tours au plus ; rien à construire ni à mettre à
  jour, plusieurs appels au modèle à chaque requête. « PageIndex » (famille « Structure ») fait
  descendre le modèle dans un arbre des documents et de leurs sections (titres et résumés), un
  appel par niveau ; l'arbre livré est calculé par une règle, sans modèle, « Reconstruire »
  dans la carte « Arbre » fait réécrire ses résumés par le modèle actif et « Rétablir » rend
  l'arbre livré. Les deux restent applicables sans modèle (le Contexte est alors sauté) ; le
  focus du Contexte liste les tours de la boucle ou les niveaux de la descente.
- **L'exécution.** « Lancer la chaîne » exécute chaque étape sur la question (500 caractères au
  plus) et montre ce qu'elle reçoit, ce qu'elle produit, ses chiffres, ses extraits (rang, rang
  d'avant, document, score), sa durée et la mémoire de HarnessLab. La chaîne livrée lit l'index
  de la brique (sans jamais y écrire) ; l'embedder et le reranker sont empruntés à la brique
  RAG quand elle les a chargés, sinon chargés pour l'exécution (dans le budget mémoire) puis
  fermés. Sans modèle d'embedding, l'étape le dit : téléchargez-le depuis son étape (voir plus
  bas) ou depuis la carte RAG de l'atelier ; sans reranker, le reranking est sauté et le
  contexte garde l'ordre de la recherche. « Arrêter » interrompt entre deux étapes. Pendant
  l'exécution, l'atelier attend (« Atelier RAG : exécution en cours ; attendez sa fin ou
  arrêtez-la. »).
- **La Generation.** Par défaut (option « Modèle actif de l'atelier », nommée d'après lui), le
  modèle actif de l'atelier génère la réponse. Il reçoit le prompt système de l'atelier tel
  qu'un tour l'enverrait (personnalisé ou par défaut ; rien si la brique « Prompt système » est
  éteinte ; jamais la mémoire globale, les skills ni les outils), puis un message avec le
  contexte construit (son introduction et ses extraits) et la question. Les bornes sont celles
  d'un tour : la réserve de sortie (512 tokens, 1 536 quand le modèle raisonne) et le budget de
  raisonnement. La progression se compte en tokens (« 42 / 512 tokens »), la réponse s'écrit en
  direct dans le focus, qui montre aussi le prompt envoyé tel quel (replié), et la tuile
  « Réponse » en reprend le début. « Arrêter » coupe la génération et la chaîne. Une réponse qui
  atteint la réserve est coupée, avec un avertissement ; un prompt plus long que la place utile
  (fenêtre moins réserve) n'est pas envoyé, l'étape le dit en chiffres. Sans modèle chargé,
  l'étape est sautée avec sa raison, le reste de la chaîne se termine. La dépense (FinOps,
  GreenOps) compte dans celle de la session, jamais dans la jauge d'un tour, et la réponse ne
  rejoint pas la conversation. En local, l'état du contexte principal est sauvegardé autour de
  l'appel ; un moteur qui ne sait pas le faire relit tout au tour suivant, et Orchestration en
  donne la cause (« Atelier RAG »). L'option « Ne pas générer » garde l'ancien comportement : rien
  n'est envoyé, le focus montre ce que le modèle recevrait.
- **Options et réglages.** Chaque étape propose ses options (les indisponibles sont grisées, la
  raison sous l'étape choisie) et ses réglages : taille des extraits (200 à 1 500 caractères), candidats
  retenus et extraits du contexte (1 à 20, jamais moins de candidats que d'extraits). La base
  vectorielle peut être l'index sqlite-vec ou une **recherche exhaustive en mémoire** (Python pur,
  sans index) ; l'embedding peut être un modèle **fastembed** (ONNX), proposé seulement s'il est
  installé, déclaré dans `settings.json` (`"rag_lab": {"fastembed": {"model_name": …, "dims": …,
  "label_text": …}}`, `"folder"` en option) et copié à la main sous `models/fastembed/<son
  dossier>` du dossier de données (par défaut `models--<model_name>`, « / » devenant « -- ») :
  l'atelier ne
  télécharge jamais rien. Une chaîne refusée dit pourquoi, en nommant l'étape.
- **Embedding au choix.** L'étape Embedding propose, après le modèle de la brique RAG (Granite
  Embedding 107M) et fastembed, les modèles déclarés en `[[rag_lab.embeddings]]` de
  `harness-lab.toml` (jamais dans `settings.json`) : **multilingual-e5-small** (384 dimensions,
  512 tokens, préfixes `query: ` et `passage: `) et **Qwen3-Embedding 0.6B** (1 024 dimensions,
  2 048 tokens, une instruction devant la question). Leur fichier va sous `models/embedding/`
  du dossier de données ; absent, l'option est grisée et la raison nomme le fichier attendu.
  Chaque modèle est chargé le temps de l'exécution, dans son propre emplacement du budget
  mémoire (`rag_lab.embedding.<id>`), sans jamais décharger celui de la brique, et a son propre
  cache de vecteurs. Un chunk plus long que ce que le modèle lit d'un coup (`max_tokens`) est
  tronqué : l'étape l'annonce en avertissement (« 3 chunks sur 16 dépassent 512 tokens,
  tronqués »). Un GGUF d'embedding ou de reranking (clé `pooling_type` dans son en-tête) n'est
  jamais proposé comme modèle de conversation, où qu'il soit (dossier des modèles, cache
  Hugging Face, LM Studio) : la page Modèles le montre en rouge, avec la raison.
- **Reranking au choix.** L'étape Reranking propose, après le modèle de la brique RAG (BGE
  Reranker v2 M3), ceux déclarés en `[[rag_lab.rerankers]]` de `harness-lab.toml` :
  **Qwen3-Reranker 0.6B** (1 024 tokens par paire). Son fichier va sous `models/reranker/` ;
  absent, l'option est grisée et la raison nomme le fichier attendu (voir « Télécharger un
  modèle absent » plus bas). Il est chargé le temps de l'exécution dans son propre emplacement
  du budget (`rag_lab.reranker.<id>`, environ 937 Mo mesurés sur le PC de développement), sans
  décharger celui de la brique. L'en-tête du GGUF dit comment présenter la paire
  question-extrait : BGE (un cross-encoder) lit `[BOS] question [EOS] [SEP] extrait [EOS]` et
  rend un logit, ramené entre 0 et 1 par une sigmoïde ; Qwen3-Reranker (un LLM) lit la paire
  dans son propre gabarit (`tokenizer.chat_template.rerank`) et rend déjà une probabilité, lue
  telle quelle. Le focus de l'étape dit cette lecture (« Lecture du score »). Chaque modèle est
  calibré à sa façon : les scores de rerankers différents ne se comparent pas, seul l'ordre que
  chacun donne compte. Un cross-encoder BERT qui distingue la question de l'extrait par des
  identifiants de segment (ms-marco MiniLM : `token_type_count` à 2) est refusé, llama.cpp ne
  les transmettant pas, comme un LLM sans gabarit de reranking : l'option est grisée avec la
  raison. Une paire plus longue que `max_tokens` est coupée (l'extrait d'abord, la question
  aussi si elle dépasse la moitié de la place) : l'étape l'annonce en avertissement
  (« 2 candidats sur 8 dépassent la longueur d'une paire : coupés à 1 024 tokens… »).
- **Télécharger un modèle absent.** Dans les deux modes, la tuile Embedding model (ou
  Reranker) de l'architecture dit « N modèles à télécharger » ; son clic passe en Composer et
  choisit la ligne de l'étape. En Composer, la ligne Embedding (ou Reranking) montre, sans
  rien choisir, « Télécharger (≈ N Mo) » pour chaque modèle dont le fichier manque : ceux de
  l'atelier et celui de la brique RAG. Sans étape Reranking dans la chaîne, une phrase au pied
  du groupe Modèles invite à l'ajouter. Le clic vérifie d'abord la place sur le disque
  (« Place insuffisante pour le modèle d'embedding : 640 Mo à télécharger, 200 Mo libres
  dans … », rien ne démarre), puis télécharge depuis l'adresse déclarée, sha256 vérifié : la progression
  s'affiche dans l'étape avec « Arrêter le téléchargement » (le bouton « Arrêter » de la page
  l'arrête aussi). À la fin, l'étape dit le résultat (« Modèle téléchargé », arrêt, ou l'échec
  avec le dossier où copier le fichier à la main) et l'option devient disponible sans recharger
  la page ; le modèle n'est pas chargé, l'exécution le charge dans le budget. Un téléchargement
  d'un modèle de l'atelier est tracé hors de la brique (contexte `rag_lab`) : la carte RAG de
  l'atelier principal n'en affiche pas l'issue. Ni le mode Dérouler ni le focus ne
  téléchargent ; fastembed reste à copier à la main.
- **Ajouter, retirer, déplacer.** Entre le vector store et le Prompt augmentation, les
  recherches, la fusion et le reranking se déplacent par leurs boutons « ▲ » et « ▼ » (au clavier
  aussi) et se retirent ; « Ajouter un composant » propose ceux qui manquent, placés avant le
  Prompt augmentation : la **recherche par mots-clés BM25** (par mots, sans embedding, k1 = 1,5 et b = 0,75 ; accents et petits
  mots ignorés, sigles et nombres gardés, comme « RH » ou « 35 ») et la **fusion**
  des rangs réciproques (k = 60), qui combine deux recherches en une recherche hybride. BM25
  est un algorithme statistique, sans modèle appris : avec lui, le BUILD gagne la ligne
  « Lexical indexing », qui construit l'index inversé des chunks (termes, fréquences
  documentaires, longueurs ; tuile « Index lexical (BM25) » du groupe Données, chiffres et
  durée dans son focus), et l'étape BM25 lit cet index à chaque question. Les
  autres étapes sont fixes. HarnessLab vérifie la chaîne à chaque modification : une chaîne
  invalide (deux recherches sans fusion après elles, une fusion sans deux recherches avant elle,
  un reranking avant toute recherche…) affiche sa raison sur l'étape fautive, et « Lancer la
  chaîne » est désactivé. Les chaînes en cours d'édition sont gardées par le navigateur ; « Revenir à la
  chaîne livrée » les oublie.
- **Le dossier `rag_lab`.** Hors de la chaîne livrée, les vecteurs du corpus sont calculés une
  fois par modèle et par taille d'extrait, puis relus (« relus du cache »), et les index sqlite-vec
  de l'atelier sont construits à côté, dans `rag_lab/` du dossier de données (moins de 1 Mo par
  configuration pour le corpus livré). Rien n'est écrit dans le dépôt ni dans l'index de la
  brique. Ce dossier se supprime sans risque, HarnessLab arrêté.

Les textes de la page sont dans `content/rag_lab.yaml`. Les événements `rag_lab_*` sont tracés
dans le contexte `rag_lab` : le journal des événements de l'atelier les liste, aucun volet ne
les montre. Après un rechargement, la page réaffiche la dernière exécution.

### FAISS et LanceDB (extra rag-alt)

La base vectorielle de l'Atelier RAG peut aussi être [FAISS](https://pypi.org/project/faiss-cpu/)
(`faiss-cpu` 1.15.1, MIT) ou [LanceDB](https://pypi.org/project/lancedb/) (`lancedb` 0.39.0,
Apache-2.0, avec `pyarrow` 25.0.1). Ce sont des dépendances optionnelles, l'extra `rag-alt`,
non installées par `uv run harness-lab` seul. Dans l'Atelier RAG, choisissez la ligne « Base
vectorielle » et cliquez sur « Installer (390 Mo) ».

Sinon, l'installeur en une commande les ajoute : relancez-le. La commande ci-dessous ne vaut que pour
une installation faite à la main ([Windows](installation.md#windows)) : après l'installeur, elle
viserait le `.venv` du dossier et non l'environnement qu'il utilise.

```bash
uv sync --extra compression --extra rag-alt --inexact
uv run harness-lab
```

- **Headroom.** Gardez `--extra compression` dans la commande : un `uv sync` sans lui retire
  Headroom (la brique [Compression](#compression-du-contexte-headroom)).
- **Taille.** Environ 390 Mo sur disque sous Linux, dont pyarrow 150 Mo et lancedb 170 Mo ;
  six paquets, des roues seulement (rien n'est compilé sur le poste).
- **Hors ligne.** Une fois installés, FAISS et LanceDB ne se connectent à rien : leurs index
  sont des fichiers du dossier de données.
- **Mémoire.** Leur premier import est compté par le budget, à vie (un module Python ne se
  décharge pas) : `[rag_lab] faiss_cost_mb = 60` et `lancedb_cost_mb = 180` ; l'étape « Base
  vectorielle » dit la mémoire réellement ajoutée.
- **Le dossier `rag_lab`.** Chaque index est construit à la première exécution (« construit
  (N vecteurs) »), puis relu (« relu ») ; `rag_lab/` du dossier de données se supprime sans
  risque, HarnessLab arrêté.
- **Poste verrouillé.** Leurs bibliothèques natives (DLL) ne sont pas signées : AppLocker ou
  WDAC peuvent les bloquer. L'étape « Base vectorielle » dit alors « Import refusé », l'option
  devient indisponible, et les autres bases (sqlite-vec, recherche en mémoire) restent
  utilisables.
- **Sans l'extra,** FAISS et LanceDB sont grisés dans l'Atelier RAG, avec le bouton « Installer ».
- **fastembed n'est pas livré** (décision de la story 30) : ni dépendance ni extra de HarnessLab,
  car il ajoute onnxruntime et un client de téléchargement que le parcours n'a pas vérifiés hors
  ligne sous la garde réseau, ni sous Windows. Un formateur qui veut le montrer l'ajoute sur son
  poste seulement, depuis le dossier de HarnessLab : `uv add --optional fastembed
  "fastembed==0.8.1"`, puis `uv sync --extra compression --extra rag-alt --extra fastembed --inexact` ;
  `git checkout pyproject.toml uv.lock` le retire avant une mise à jour. Son import est compté
  à vie par le budget (`[rag_lab] fastembed_cost_mb = 150`), son modèle à part, le temps d'une
  exécution.

## Atelier MCP

Le lien **« MCP »** de la barre de navigation (ou « Voir le protocole dans l'atelier MCP → »
sur la carte MCP) ouvre l'Atelier MCP (page `/mcp`) : le protocole MCP entre l'hôte (le
harnais) et un serveur, message par message. C'est un bac à sable : l'atelier ouvre ses propres
connexions, et la brique MCP de l'atelier (ses serveurs cochés, son mode, ses connexions) ne
change pas.

La page a trois fenêtres : ① « Se connecter », ② « Les échanges » et ③ « Ce que le harnais
voit ». Chacune a son « Mode focus » (⛶) ; la première et la troisième se masquent (« Masquer le
volet », —) et se réaffichent par leur bouton sous le titre de la page. Les pièces apparaissent
une à une, quand elles interviennent. Sur un écran étroit, les fenêtres se suivent de haut en bas.

- **Les serveurs.** Les quatre de la brique : le glossaire local, un processus Python lancé sur
  le poste (« sur ce poste (stdio) »), data.gouv.fr, Microsoft Learn et GitHub, joints « par
  Internet (HTTP) » derrière la garde réseau (étiquette « 🌐 RÉSEAU »). Le bouton ⓘ d'un
  serveur donne sa commande de lancement ou son adresse, et ce qui sort du poste. « Se
  connecter » ouvre la connexion de l'atelier, une seule à la fois : une nouvelle connexion
  ferme la précédente. Un serveur injoignable est marqué « injoignable », avec la raison ; le
  glossaire, local, reste disponible. La version du protocole négociée s'écrit sous le serveur
  connecté.
- **La révision du protocole**, réglée dans « Se connecter » : « Stateless (2026-07-28) » ou
  « Handshake (avant) », pour le glossaire seulement ; un texte gris dit dessous pourquoi choisir. Le choix vaut pour la prochaine
  connexion, et la page le dit ; déjà connecté, « Reconnecter », mis en avant, le montre tout de suite dans
  « Les échanges ». Le bouton « ? » « Ce qui a changé dans le protocole » ouvre une fenêtre avec
  le détail du choix et la liste datée des changements de MCP.
- **Le handshake** (révision « Handshake », et les services publics). Chaque message JSON-RPC tel qu'il passe sur le transport, capturé et
  non reconstitué : `initialize` et la réponse du serveur (nom, version, capacités),
  `notifications/initialized`, `tools/list`, puis `resources/list` et `prompts/list` quand le
  serveur annonce des ressources et des prompts. « Pourquoi un handshake ? » l'explique
  par une analogie, le restaurant.
- **Les échanges.** Une colonne par acteur : « Utilisateur », le modèle (« SLM local », ou le
  modèle cloud et son fournisseur), « Hôte HarnessLab », « Client MCP », « Serveur MCP » et
  « Source de données » ; un clic sur l'en-tête d'une colonne l'explique, avec une analogie (le
  restaurant). Chaque flèche porte son origine (« capturé sur le transport », « dans l'hôte ·
  déduit », « dans le serveur · non capturé », « événement du modèle »), son sens et sa durée ;
  un clic l'ouvre : ce que fait la méthode, le JSON du message et, pour un serveur public, la
  requête HTTP sortante
  (« 🌐 RÉSEAU · Données sortantes », en-têtes et corps). Les flèches sont regroupées par
  phase (« Handshake · … » ou « Stateless · … » selon la révision, « Appel d'outil · à la main »…), les phases passées repliées.
  ◀ ▶ parcourent les flèches une à une ; « Suivre le direct » revient à la dernière, et
  « ↓ N nouveaux messages » signale celles arrivées pendant une relecture.
- **Ce que le harnais voit.** Pendant la connexion, une phrase dit ce que le harnais demande et à
  quoi cela va servir ; ◀ ▶ la rejouent étape par étape. Trois colonnes suivent l'étape affichée :
  « Pas encore demandé », puis un grand « ? » quand la demande est envoyée (`tools/list`,
  `resources/list`, `prompts/list`), puis la liste et son nombre à la réponse, ou l'échec et sa
  raison. Un serveur qui n'annonce pas de prompts : la colonne se réduit et dit « Aucun » et
  pourquoi, dès sa réponse à `initialize` (ou à `server/discover`). En direct, les trois colonnes
  sont complètes à la fin de la connexion, sans clic. Le glossaire local a cinq outils, une
  ressource et un prompt. Un clic sur un élément ouvre son formulaire
  juste dessous ; son résultat s'affiche sous le formulaire. Au clavier, une liste est un seul
  arrêt de tabulation : ↑ ↓, Début et Fin s'y déplacent. Chaque colonne dit qui choisit :
  - **Outils** (« Le modèle choisit »). Vous jouez le modèle : la règle de l'outil, un
    préréglage, un champ par paramètre du schéma, puis « Exécuter l'outil » (la requête
    `tools/call` et la réponse du serveur). Avec « Laisser le modèle choisir », le modèle actif
    reçoit votre question et les outils du serveur, puis choisit lui-même (« Envoyer au
    modèle », lent sur CPU : 10 à 40 s). L'appel passe toujours par l'hôte et le client ;
    l'atelier s'arrête au premier outil, la boucle complète est dans l'Atelier Harnais.
    Sans modèle chargé, ou avec un modèle qui n'appelle pas d'outils, le bouton est indisponible
    et la raison est écrite. Un terme inconnu du glossaire montre une réponse `isError`,
    réinjectée telle quelle.
  - **Ressources** (« L'application ou vous choisissez »). « Lire la ressource »
    (`resources/read`, `glossary://terms` pour le glossaire) montre son texte, puis « Envoyer au
    modèle » l'envoie avec votre question.
  - **Prompts** (« Vous choisissez »). « Remplir le prompt » (`prompts/get`, `explain_term` pour
    le glossaire) montre ses messages, puis « Envoyer au modèle » les envoie comme les vôtres.
- **Ce que le modèle reçoit exactement**, replié sous les colonnes. Le bloc « outils » du contexte
  avec ce serveur, au choix en « Documentation complète » ou en « Lazy loading (chargement à la
  demande) » : son poids total, puis, pour chaque outil, son nom vu par le modèle
  (`{serveur}__{outil}`) et son poids en tokens (en lazy loading, sa ligne dans le catalogue de
  `load_tool_doc`, et la définition de `load_tool_doc`), compté par le modèle chargé, sinon
  estimé ; « Voir le JSON envoyé au modèle » montre le bloc tel quel. Ressources et prompts n'y
  entrent pas. Suivent les autres essais de la connexion. Chaque essai montre ce qui entre dans le
  contexte : le résultat réinjecté (borné comme un résultat d'outil), le contenu d'une ressource,
  les messages d'un prompt, et ce que chaque appel au modèle a lu (« Lu par le modèle : N tokens,
  gabarit compris », sans prompt système).
- **L'architecture**, dans la fenêtre du bouton « ? » « À quoi ça sert ? » de « Se connecter »
  (croix ou Échap pour la fermer ; l'adresse `/mcp#mcp-purpose` l'ouvre). « Avec MCP » : où tourne chaque pièce, sur le poste de travail ou sur le
  réseau, de part et d'autre de la frontière du poste, avec le transport de chaque fil ; un clic
  sur une pièce l'explique, comme dans « Les échanges ». « Avant MCP » : un schéma de principe, rien
  n'est capturé (une intégration à écrire et à maintenir par outil).

« Arrêter » interrompt l'échange en cours : une requête MCP arrêtée ferme la connexion, une
génération arrêtée la garde. Sinon, la connexion reste ouverte jusqu'à la connexion suivante,
un changement de langue, une réinitialisation ou la fermeture de HarnessLab (« Connexion
fermée : … Reconnectez-vous. »). Pendant un échange, l'atelier attend (« Atelier MCP : échange
en cours ; attendez sa fin ou arrêtez-le. »). Après un rechargement, la page rejoue les
derniers échanges.

Les textes de la page sont dans `content/mcp_lab.yaml` (ses libellés dans `content/ui.yaml`,
section `mcp`). Les événements `mcp_lab_*` sont tracés dans le contexte `mcp_lab` : le journal
des événements de l'atelier les liste, aucun volet ne les montre.

## Langue

Le sélecteur de langue est dans le menu « Affichage », à droite de la barre de navigation
(avec le thème et le mode projection ; sa face montre le code de la langue, « FR »), et propose **Français**, **English** et **Deutsch**. Il ne s'ouvre que sur une conversation vide : après un
échange, il est grisé et une ligne, juste dessous, demande de cliquer d'abord sur « Vider la conversation »
ou « Réinitialiser ». Le choix est enregistré dans `settings.json` (`"language": "en"`), repris
au lancement suivant, et la page se recharge dans la langue choisie.

La langue change :
- **ce qui part vers le modèle** : prompt système par défaut, prompt du sous-agent,
  descriptions des outils et de leurs paramètres (outils natifs, serveur MCP local,
  méta-outils `load_skill`, `load_tool_doc`, `remember`, `delegate`), skills, texte et date
  ajoutés par H3, introduction et entrées de la mémoire globale de démonstration, glossaire du
  serveur MCP local, introduction et format des extraits du RAG ;
- **les libellés tirés de ces mêmes fichiers** : noms des outils (carte « Outils »,
  schéma), noms et descriptions des hooks et points du tour
  (Orchestration), noms des skills, libellés des serveurs MCP et de leurs préréglages, phase
  du sous-agent, textes du tiroir de la mémoire, boutons et phases de la
  carte RAG ;
- **l'écran principal** : boutons, volets, menus, infobulles, jauge, Orchestration, schéma et
  messages de l'interface elle-même, avec les nombres, montants et heures au format de la
  langue (« 1 234 », « 1,234 », « 1.234 »). Ses textes sont dans `content/ui.yaml`.

- **le reste** : les noms et explications des briques, les scénarios et leurs consignes,
  les ateliers (« Atelier LLM », « Atelier RAG », « Atelier MCP ») et la page « Modèles »,
  le corpus RAG et les titres de ses documents, et les messages produits par le
  harnais (erreurs, raisons d'indisponibilité, erreurs d'outils lues par le modèle, marque de
  troncature, refus des hooks, résultat de `get_datetime`), tirés de `content/messages.yaml`.

Seule la sortie du terminal (`harness-lab diagnostic`, `scripts/build_rag_index.py`) reste en
anglais, quelle que soit la langue choisie.
Une mémoire globale que vous avez modifiée est gardée telle quelle ; la mémoire de
démonstration, elle, passe dans la nouvelle langue.

Les traductions sont dans `content/i18n/en/` et `content/i18n/de/`, avec les mêmes noms de
fichiers que `content/` ; un fichier absent y est lu en français.

## FinOps, coût estimé des appels cloud

Chaque entrée `[[cloud.models]]` (voir [Modèles cloud](modeles.md#modèles-cloud)) peut
déclarer ses prix dans `pricing` : prix d'entrée et prix de
sortie, en dollars par million de tokens, et la date du relevé (`checked`, au format
AAAA-MM-JJ). Relevés sur les pages officielles : Groq `openai/gpt-oss-120b` à 0,33 $ / 0,71 $
(2026-12-29), Mistral Small 4 à 0,15 $ / 0,60 $ (2026-12-20), Gemini `gemini-3.5-flash-lite` à
0,30 $ / 2,50 $ (2026-09-29). Sur le
plan gratuit de Mistral, le coût réel est nul : le prix affiché est le prix catalogue ; sur un
plan payant, la consommation est facturée à ce prix. Gemma n'a pas de `pricing` : le modèle est
gratuit, aucun coût n'est estimé ni affiché (« — »).

**Estimation.** Pour chaque appel cloud, HarnessLab calcule le coût d'entrée (tokens du prompt ×
prix d'entrée / 10⁶) et le coût de sortie (tokens produits × prix de sortie / 10⁶, les tokens de
raisonnement compris, même ceux que Gemini ne compte pas dans `completion_tokens`). Les tokens
viennent de `usage` quand le fournisseur le renvoie ; sinon ils sont estimés, et le coût aussi
(« ≈ »). Ce sont toujours des estimations : ni les en-têtes de facturation ni la console du
fournisseur ne sont lus. Un appel arrêté (« Arrêter ») compte son entrée telle qu'envoyée, et la
sortie reçue avant l'arrêt ; un appel refusé avant toute réponse ne compte rien. L'estimation
suit le prix catalogue. Les tokens d'entrée lus dans le cache du fournisseur ou écrits dans ce
cache sont comptés à leurs propres prix quand l'entrée les déclare dans `pricing`
(`cache_read_usd_per_mtok`, `cache_write_usd_per_mtok`, facultatifs), au prix d'entrée sinon. Les
prix par palier ou pour les longs contextes, les prix du traitement par lots (batch) et les
offres gratuites ne sont pas pris en compte.

**Plafond de la séance.** `[finops] max_session_usd` (5 $ par défaut) borne la dépense de la
séance : quand le total de la séance l'a atteint, un appel à un modèle qui déclare ses prix n'est
pas envoyé, et le message dit le plafond, le total et comment le relever. Les modèles sans
`pricing` (local, Gemma) restent utilisables. Les appels déjà en cours ne sont jamais
interrompus : le total peut dépasser le plafond du coût de chacun d'eux. Une valeur illisible,
`nan`, `inf`, négative ou booléenne vaut 5 ; aucune valeur ne désactive le plafond, et `0` refuse
tout appel tarifé. Pour le relever, modifiez-le dans `settings.json`, par exemple
`{"finops": {"max_session_usd": 10}}`, HarnessLab arrêté, puis relancez : le total de la séance ne
revient à zéro qu'au relancement.

**Affichage.** « Coût estimé : entrée … $ · sortie … $ » dans le détail de chaque appel
(Orchestration), le total du tour dans son en-tête (« coût estimé … $ »), et le bouton
**Dépense** de la barre de navigation (« Dépense … $ … g CO₂e »,
[détail](securite.md#finops-visible-cache-compression-sous-agent-et-mémoire-de-contexte-locale))
dès le premier appel payant : le total de la séance, entrée + sortie (arrondies au centième de
cent), la phrase entière (4 chiffres significatifs, conversion en euros) dans l'infobulle. Ce
total compte tous les appels payants : les tours, le sous-agent, « Tester » sur la page Modèles,
l'Atelier LLM et l'embedding cloud de la brique RAG (index et questions). Ni « Vider la conversation » ni « Réinitialiser » ne le remettent à zéro ; seul
un relancement de HarnessLab le fait (il n'est jamais écrit sur le disque). Les prix déclarés
sont aussi sur la ligne « Prix » du détail d'un modèle, page Modèles (cliquez sur sa carte). Un modèle
local n'a pas de coût, et une entrée sans `pricing` non plus.

**Mettre les prix à jour.** Page Modèles, « Prix à revérifier (n) » liste les prix relevés il y a
plus de 60 jours. Pour chacun : « Ouvrir la page de tarifs » (dans votre navigateur), puis « Le prix
n'a pas changé » ou « Corriger le prix », en dollars par million de tokens, virgule ou point
acceptés. Le nouveau prix sert dès le prochain appel, au coût affiché comme au plafond de la séance.
Il est gardé dans `settings.json` (`cloud_prices`), sur ce poste seulement, et un prix plus récent
livré avec HarnessLab le remplace. Un prix de `cloud_prices` invalide (négatif, nul, texte, date
future, autre modèle) est ignoré, avec sa raison dans ce même encadré : le prix déclaré sert alors.
Un prix saisi au moins dix fois plus bas ou plus haut que l'ancien demande une confirmation. Les prix
corrigés restent dans « Prix corrigés sur ce poste (n) », même quand rien n'est à revérifier :
« Corriger le prix » ou « Revenir au prix livré ».

Pour un prix qui n'est pas dans cette liste, surchargez l'entrée dans `settings.json`, par exemple `{"id": "gemini", "pricing": {"input_usd_per_mtok": 0.3,
"output_usd_per_mtok": 2.5, "cache_read_usd_per_mtok": 0.03, "checked": "2027-01-02"}}`, et
relancez HarnessLab (`cache_read_usd_per_mtok` et `cache_write_usd_per_mtok` sont facultatifs). Le taux de
conversion se règle dans `[finops] eur_per_usd` (euros pour un dollar, 0,86 par défaut, borné de
0,5 à 2 ; une valeur illisible, `nan` ou `inf`, vaut 0,86). Ce taux par défaut a été relevé le
2026-09-30 : mettez-le à jour. Un prix négatif rend l'entrée invalide : elle est écartée au lancement, avec la raison.

## GreenOps, empreinte estimée des appels au modèle

HarnessLab estime, pour chaque appel au modèle, l'énergie consommée (Wh), les émissions (g CO₂e) et,
pour un modèle cloud, l'eau (mL ou L), puis les additionne par tour et par séance, sans aucun appel
réseau.

**Modèle cloud : méthode EcoLogits.** La bibliothèque `ecologits` (dépendance normale, son cœur
seul : aucun SDK n'est instrumenté) estime l'impact d'un appel à partir de ses tokens de sortie
(raisonnement compris) et de sa durée, pour le modèle que nomme le champ `impacts` de l'entrée
`[[cloud.models]]` ([Modèles cloud](modeles.md#modèles-cloud)) : `provider` et `model` tels qu'EcoLogits les connaît, et `zone`, facultative,
le mix électrique (code ISO à trois lettres ; par défaut celui du fournisseur dans EcoLogits).
Préréglages : Groq → `huggingface_hub` / `openai/gpt-oss-120b` (EcoLogits ne connaît pas Groq ;
gpt-oss y figure chez Hugging Face, sur GPU), Mistral → `mistralai` / `mistral-small-latest`,
Gemini → `google_genai` / `gemini-3.5-flash-lite`, Gemma → `google_genai` /
`gemma-4-26b-a4b-it`. Le champ facultatif `note_text` de `impacts`
s'ajoute à l'infobulle de chaque appel : celui de Groq dit que l'estimation passe par un autre
hébergeur. Quand EcoLogits donne une fourchette (architecture non
publiée, comme Gemini), elle est gardée : « 0,066–0,45 Wh ». Ses avertissements (architecture non
publiée, modèle multimodal) sont repris en français dans l'infobulle. Sans `impacts`, ou pour un
modèle qu'EcoLogits ne connaît pas, l'appel n'a pas d'empreinte, et l'infobulle dit pourquoi.

**Modèle local : CodeCarbon.** Avec l'extra `greenops`, un traceur CodeCarbon hors ligne entoure
chaque génération : le processus de HarnessLab seul pour le moteur intégré, le poste entier pour
Ollama et llama-server (processus à part). Seule son énergie est gardée ; les émissions en
découlent à `[greenops] local_gco2e_per_kwh` (41,4 g CO₂e par kWh par défaut, le facteur du mix
France d'EcoLogits ; RTE donne pour 2025 19,6 g en émissions directes, environ 29 g en cycle de
vie). Sous Windows, sans RAPL ni droits administrateur, CodeCarbon estime la puissance du
processeur à partir de son TDP et de sa charge : c'est une estimation, pas une mesure. Ni le
GPU, ni un fichier `emissions.csv`.

**Deux périmètres différents.** Le chiffre local ne compte que l'électricité consommée pendant
l'appel (kWh × 41,4 g/kWh), sans la fabrication du poste. Le chiffre cloud d'EcoLogits est un
cycle de vie : l'électricité des serveurs et une part de leur fabrication. Le tableau de la séance
les donne dans deux colonnes ; le bouton **Dépense** les additionne, et le panneau dit alors que ce
total mêle deux périmètres.

**Eau.** Pour un modèle cloud, EcoLogits donne aussi l'eau consommée, en litres : l'usage seul
(centre de données et production de l'électricité), sans la fabrication des serveurs. En local,
CodeCarbon ne la donne pas : « non mesuré ».

Sans l'extra, un appel local dit « Empreinte estimée : non mesurée » et propose « Installer (150 Mo) »,
comme le panneau du bouton **Dépense**.

Sinon, l'installeur en une commande l'ajoute : relancez-le. La commande ci-dessous ne vaut que pour
une installation faite à la main ([Windows](installation.md#windows)) : après l'installeur, elle
viserait le `.venv` du dossier et non l'environnement qu'il utilise.

```bash
uv sync --extra compression --extra greenops --inexact   # gardez vos autres extras dans la commande
```

Environ 150 Mo installés : l'installation de l'extra demande le réseau (PyPI) ou un cache local
de paquets. Dès qu'un modèle local est prêt, CodeCarbon s'importe en arrière-plan (environ 70 Mo
en mémoire, `[greenops] codecarbon_cost_mb = 80` comptés une fois, à vie, par le budget mémoire)
et détecte le processeur (quelques secondes, une seule fois ; un appel qui commence avant la fin
de cette préparation l'attend). Sans l'extra, ou si le budget le
refuse, tout le reste fonctionne : l'empreinte locale est « non mesurée », et l'infobulle en
donne la raison (l'extra absent, ou le refus du budget). Une estimation qui échoue
n'arrête jamais un tour : l'appel n'a pas d'empreinte, avec la raison.

**Affichage.** L'électricité, le carbone et l'eau ont chacun leur ligne et leur pictogramme dans le
détail de chaque appel (la méthode et ses limites dans l'infobulle), la somme du tour est dans son
en-tête. Le bouton **Dépense** de la barre de navigation donne le coût et le carbone de la séance
(« 0,02 $ · 0,3 g CO₂e ») ; son panneau les détaille dans un tableau : durée, coût, électricité,
carbone, eau. Un appel sans mesure n'est jamais compté comme 0 : le total porte « * » (et
« (partiel) » quand la place suffit), le panneau dit combien d'appels manquent, et pourquoi. Le
même signe marque un total qui additionne cloud et local, de périmètres différents. Comme la dépense, ce total compte les
tours, le sous-agent, « Tester » et l'Atelier LLM, et seul un relancement le remet à zéro.
Le total de la séance ne compte pas l'embedding, le reranking ni l'indexation de l'Atelier
RAG : ils s'affichent dans les trois cartes de coûts de l'atelier (ci-dessous), à côté de la
génération.

**Coûts en trois temps (Atelier RAG).** Sous la séquence, trois cartes donnent, pour la chaîne
affichée, les tokens, la durée, les dollars et les gCO₂e (avec l'énergie) de :
- la **construction** : découper, vectoriser (embedding) et indexer (base vectorielle, index
  BM25) tout le corpus, une fois ;
- la **mise à jour** : ajouter, modifier ou supprimer un document, puis remettre l'index à jour ;
- la **requête** : vectoriser la question, chercher, reclasser (reranking), générer.

L'embedding, le reranking et l'indexation sont des modèles et des calculs locaux : 0 $ (rien
n'est facturé), l'énergie vient de CodeCarbon (extra `greenops`, sinon « non mesuré ») et les
tokens sont estimés par les caractères, hors la génération. Un contenu **précalculé** (l'index
livré dans `data/`, les vecteurs d'un cache de l'atelier) n'est pas recalculé à chaque exécution :
la carte montre alors le coût **mesuré à la construction**, marqué comme tel, relu dans le
fichier `rag_index.cost.json` voisin de l'index (écrit par `scripts/build_rag_index.py` et par
« Construire l'index ») ou dans le dossier du cache. Sans ce fichier, le coût est dit non
enregistré, jamais inventé. Une somme dont une partie n'a pas d'empreinte est dite partielle.

**Ajouter, Modifier, Supprimer un document.** Les trois boutons agissent sur une **copie de
travail** du corpus, `rag_lab/work_corpus/<langue>.json` dans le dossier de données, jamais sur
`content/` du dépôt. « Modifier » ajoute le texte saisi au document comme dernier paragraphe.
Seuls les passages nouveaux ou modifiés sont vectorisés ; l'index vectoriel et l'index BM25 sont
reconstruits en entier (les index de l'atelier ne se mettent pas à jour vecteur par vecteur).
Tant que la copie diffère du corpus livré, les exécutions de la chaîne la lisent, pour voir
l'effet de la mise à jour sur les réponses : l'étape Chunking dit sa source (la copie de travail)
et l'index précalculé de la brique n'est alors pas utilisé. « Revenir à l'état livré » supprime
la copie, et avec elle ce qu'un modèle a reconstruit à partir d'elle (contextes, PageIndex, graphe,
RAPTOR, wiki) ; les reconstructions faites avant la modification reviennent. Un modèle cloud ne reçoit
que le corpus fictif livré : tant que la copie en diffère, les étapes qui lui enverraient du texte
du corpus sont sautées, avec la raison, et seule la question peut lui être envoyée. Une somme dont une partie n'a pas d'empreinte, ou d'une exécution arrêtée avant la fin,
est une borne basse, dite partielle. Les deux périmètres de mesure (local : l'électricité consommée seulement ;
cloud : le cycle de vie d'EcoLogits) restent signalés sous les cartes.
