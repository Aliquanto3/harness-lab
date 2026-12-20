---
id: SPEC-harness-lab-deploiement-cloud
companions:
  - ../../planning-artifacts/architecture/architecture-agentic-harness-training-demo-2026-09-23/ARCHITECTURE-SPINE.md
  - ../../planning-artifacts/research/deploiement-cloud-2026-12/decisions-a-trancher.md
  - ../../planning-artifacts/research/deploiement-cloud-2026-12/research.md
  - ../../planning-artifacts/research/deploiement-cloud-2026-12/code-inventaire.md
sources:
  - ../../planning-artifacts/prds/prd-agentic-harness-training-demo-2026-09-22/prd.md
  - ../../../docs/audit-externe/consolidation-2026-12-19.md
---

> **Contrat canonique.** Ce SPEC, `stories.yaml` et les fichiers listés dans `companions:` disent quoi construire, tester et valider pour le lot I. Ces fichiers associés sont :
> - la spine d'architecture : AD-29 à AD-39, fusionnés le 2026-12-20 (l'amendement d'origine reste en trace) ;
> - les décisions d'Anaël : réponses 1 à 12 ;
> - la recherche : prix et sources ;
> - l'inventaire du code.
>
> **Quand ce lot s'applique.** Il démarre après les lots A à H et les quatre specs du 2026-12-20. Les points de départ `fichier:ligne` ont été relevés sur `main` (f9398d3c), puis revérifiés sur `main` (6b9aa9b8) le 2026-12-20 : ils restent **à revérifier** au moment de chaque story, puisque les lots encore en cours modifient le code.

# Lot I : HarnessLab sur un serveur, pour plusieurs apprenants

## Why

Il s'agit d'une **opportunité** et d'une **vision**. Aujourd'hui, HarnessLab s'installe sur chaque poste, sans droits administrateur, et sert une seule personne. Anaël veut le montrer par une simple URL : formations internes de 50 à 100 personnes, démonstrations chez des clients, peut-être une version publique. En partage d'écran, il utilise déjà surtout des modèles cloud (décision du 2026-12-20).

Les quatre audits du 2026-12-19 posent deux préalables : l'authentification et les séances séparées (décision 9 b). Il faut aussi tenir la dépense des modèles sous plafond et garder la promesse « rien ne sort sans le dire ». Le serveur doit rester souverain, peu coûteux à l'arrêt et déplaçable chez un client.

## Capabilities

- **CAP-1**
  - **intent :** un apprenant ouvre HarnessLab par une URL, sans rien installer, et fait un tour avec un modèle cloud.
  - **success :** depuis un poste sans HarnessLab, avec un jeton valide, le premier tour cloud aboutit **en moins d'une minute** après l'ouverture de l'URL, instance éteinte au départ.
- **CAP-2**
  - **intent :** l'accès se fait sans mot de passe ni donnée nominative. En mode public, par des jetons créés par l'opérateur ; en interne, par la connexion d'entreprise (OIDC : Entra ID, Google Workspace).
  - **success :** la base ne contient ni e-mail, ni nom, ni mot de passe. Un jeton révoqué ou expiré reçoit 401 à la requête suivante. Une connexion OIDC d'un locataire non admis est refusée.
- **CAP-3**
  - **intent :** chaque apprenant a sa propre conversation, ses briques, sa mémoire, son journal, ses documents, sa dépense et sa langue.
  - **success :** dans un test de bout en bout à deux navigateurs et deux jetons, aucun événement, aucune donnée et aucune dépense de A n'apparaît chez B, ni dans le flux, ni dans l'API, ni en base.
- **CAP-4**
  - **intent :** la dépense en modèles est plafonnée par apprenant (jour, séance) et pour l'application (jour, mois). Les plafonds survivent aux redémarrages.
  - **success :** au plafond, l'appel n'est pas envoyé. La raison nomme le plafond et propose un modèle moins cher s'il en existe un. Après un redémarrage, la dépense du jour est intacte.
- **CAP-5**
  - **intent :** en mode serveur, les capacités risquées sont fermées et grisées avec leur raison. Les actions sont réservées à un rôle (apprenant, formateur, opérateur).
  - **success :** en mode serveur, aucune intention ne lance de processus fils, n'écrit hors des ports de stockage ou ne lit `api_keys.json`. Une action au-dessus du rôle reçoit 403 avec sa raison.
- **CAP-6**
  - **intent :** HarnessLab ne garde que le minimum, pour une durée définie, et l'apprenant peut tout effacer.
  - **success :**
    - « Effacer mes données » rend un rapport, puis plus rien de l'apprenant ne reste en base.
    - Un apprenant sans visite depuis 30 jours est purgé.
    - Les journaux d'exploitation ne contiennent ni prompt ni clé.
    - Une fiche de registre et une mention d'information existent en français, en anglais et en allemand.
- **CAP-7**
  - **intent :** l'opérateur déploie HarnessLab sur Scaleway, puis le réplique chez un client sur Azure, par des modules OpenTofu et un runbook.
  - **success :** une personne qui suit le runbook seul déploie une instance Azure fonctionnelle **en moins d'une heure**, chronométrée.
- **CAP-8**
  - **intent :** un seul code sert les deux modes. Le mode local reste celui d'aujourd'hui.
  - **success :** la suite de tests du mode local passe sans modification de ses attentes, et l'installation locale est inchangée.
- **CAP-9** (décision 13, retenue le 2026-12-20)
  - **intent :** les modèles souverains de Scaleway (API serverless hébergée à Paris) sont proposés au catalogue cloud, en local comme sur le serveur.
  - **success :** un tour du Harnais sur `mistral-small-3.2-24b-instruct-2506` via `api.scaleway.ai` aboutit. Son coût est compté au registre, et la fiche du modèle dit où il est hébergé.
- **CAP-10** (seconde vague)
  - **intent :** en mode public, l'apprenant peut utiliser son propre compte OpenRouter, sans copier de clé.
  - **success :** après le flux OAuth PKCE, les tours de l'apprenant partent avec sa clé, plafonnée et expirable. La clé n'apparaît ni en base, ni dans un journal, ni dans le navigateur.
- **CAP-11**
  - **intent :** un formateur voit, pour les apprenants de sa salle, la progression et la dépense, jamais les conversations.
  - **success :** la vue de la salle liste chaque jeton de la salle avec son étape de parcours et sa dépense du jour. Aucune route ne rend à un formateur le texte d'une conversation.

## Constraints

- **Décisions d'Anaël du 2026-12-20, à respecter telles quelles** (`decisions-a-trancher.md`) :
  - Scaleway en conteneurs serverless, avec une base PostgreSQL serverless ;
  - une seule instance ;
  - cloud seulement ;
  - jetons d'abord, OIDC ensuite ;
  - trois rôles ;
  - plafonds de 1 €/jour par apprenant, 30 €/jour et 150 €/mois pour l'application ;
  - fournisseurs selon l'audience ;
  - pas de BYOK au premier déploiement ;
  - rien d'obligatoire dans le navigateur ;
  - données minimales.
- **Règles d'architecture.** AD-29 à AD-39 de la spine s'appliquent. Les ADs 1 à 28 restent en vigueur avec les amendements listés (AD-3, AD-8, AD-15, AD-18, AD-20).
- **Mode local intact.** Le mode local garde son comportement, ses tests et son installation. Toute différence passe par `ServerPolicy` (AD-29).
- **Aucun mot de passe** n'est géré par HarnessLab, ni aucune donnée nominative stockée (AD-30).
- **Un seul chemin pour les appels cloud.** Tout appel de modèle cloud passe par `run_call` et le `SpendLedger`, contrôlés avant l'envoi. Il n'y a jamais de bascule de modèle silencieuse (AD-32).
- **Rien de sensible dans le navigateur.** Aucune clé, aucun jeton d'accès lisible ni aucune requête de modèle n'est construit par le navigateur (AD-37).
- **Raisons écrites par le serveur.** Toute fonction fermée ou grisée en mode serveur porte sa raison, calculée par le serveur (D1).
- **Configuration du serveur.** Elle passe par les variables d'environnement seulement. Elle ne dépend d'aucun service propriétaire sans équivalent : PostgreSQL standard, image OCI, OpenTofu (AD-39).
- **Langues.** Les textes d'interface sont écrits en français, avec leurs surcouches anglaise et allemande (`content/i18n/{en,de}/`).
- **Données et journaux.** Journaux d'exploitation : 6 mois. Purge des apprenants inactifs : 30 jours. Conversation : éphémère, et l'interface le dit.

## Non-goals

- Plusieurs instances ou une répartition de charge ; l'état reste en mémoire d'un processus.
- Des modèles locaux sur le serveur, ou un modèle partagé avec file d'attente.
- SAML, l'inscription libre, ou des comptes à mot de passe.
- Le calcul dans le navigateur (tokenizer, BM25, embeddings, lecture de documents, petit LLM) : ce sont des essais ultérieurs (décision 11).
- La conservation des conversations au-delà de la séance.
- La facturation des apprenants ; la vente.
- Rouvrir sur le serveur l'atelier MCP en stdio, GitHub ou le bac à sable.

## Success signal

- Une formation de 50 apprenants se tient sur l'instance Scaleway, avec ces résultats :
  - chaque apprenant ne voit que sa séance ;
  - aucune dépense ne dépasse les plafonds ;
  - le coût d'hébergement du mois reste sous 20 € (hors modèles) ;
  - le serveur coûte moins d'un euro par mois quand personne ne s'en sert.
- Une instance de démonstration est répliquée chez un client sur Azure en moins d'une heure.

## Assumptions

- Les lots A à H et le lot Q (contrat `owner`, `user_docs_dir`) seront fusionnés avant le lot I. Les points de départ seront revérifiés story par story.
- La base Serverless SQL Database de Scaleway accepte le pilote PostgreSQL retenu : c'est vérifié par l'essai I0.
- Une instance de 2 à 4 vCPU tient au moins 100 séances. Sinon, `max_sessions` est réduit, et les instances multiples sortent du hors-périmètre par une nouvelle décision.

## Open Questions

- Quelle durée de conservation des journaux offre Scaleway Cockpit ? À lire dans la story I9.
