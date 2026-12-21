# Lot I — décisions à trancher avant l'architecture et les stories

Date : 2026-12-20. Sources : `research.md` (même dossier, renvois `[n]`) et `code-inventaire.md` (état du code). Réponse attendue sous la forme « 1 A ; 2 ok ; 5 B… ». Les options marquées **(reco)** sont la recommandation.

## 1. Hébergeur principal

**Contexte.** Il faut faire tourner un conteneur (2 à 4 vCPU, 4 à 8 Go), une base Postgres et un stockage de fichiers, dans l'UE, exploités par une seule personne. Les prix de Scaleway et de Clever Cloud ont été relus à la source le 2026-12-20.

**Options.**
- **A. Scaleway, conteneurs serverless (Paris) (reco).**
  - S'éteint seul après 15 min sans visite et accepte des requêtes de 60 min [2].
  - ≈ 13 à 15 €/mois pour 10 ou 100 utilisateurs, ≈ 100 € pour 1 000 [1][3].
  - Inconnue : tenue de 100 flux ouverts sur une seule instance (essai I0). En cas d'échec : VM Scaleway, même image.
- **B. Clever Cloud.**
  - Le plus simple (déploiement par `git push`), français, facturé à la seconde.
  - ≈ 21 à 38 €/mois [7].
  - Inconnues : délai maximal des requêtes et extinction automatique.
- **C. VM Scaleway avec Docker.**
  - ≈ 15 à 20 €/mois fixes [4], sans aucune limite de plateforme.
  - En contrepartie : mises à jour du système, HTTPS et sauvegardes à votre charge.
- **D. Azure Container Apps.**
  - Connexion Entra ID intégrée, coût voisin [13][14].
  - Société américaine (le CLOUD Act s'applique), requêtes coupées à 240 s [15].
  - À garder comme **deuxième cible** pour les clients Microsoft (décision 2).

## 2. Déploiement chez un client

**Question.** Livrer dès le lot I une deuxième cible de déploiement, en plus de la principale ?

**Options.**
- **A. Oui, Azure Container Apps (reco).**
  - Un deuxième module OpenTofu et une procédure chronométrée « moins d'une heure ».
  - Coût : environ 2 stories.
- **B. Non.** La cible unique et la procédure écrite suffisent ; Azure viendra quand un client le demandera.

## 3. Une instance ou plusieurs

**Contexte.** Aujourd'hui, tout l'état (conversation, journal, compteur de dépense) vit en mémoire dans un seul processus.

**Options.**
- **A. Une seule instance, une séance par apprenant en mémoire (reco).** C'est le moins de code. Plafond pratique : ce que tient une machine, à mesurer par I0.
- **B. Plusieurs instances, état sorti dans Postgres ou Redis.** C'est une refonte d'`AppSession` et du journal. Elle n'est utile qu'au-delà de quelques centaines d'utilisateurs simultanés.

## 4. Mode d'accès au premier déploiement

**Contexte.** Deux modes sont prévus : (a) des **jetons** pré-générés par vous, sans nom ni e-mail ; (b) la **connexion d'entreprise** (OIDC : Entra ID, Google Workspace). Aucun mot de passe n'est géré dans les deux cas.

**Options.**
- **A. Jetons d'abord, OIDC ensuite dans le même lot (reco).**
  - Les jetons servent tout de suite aux formations internes, aux démos et au web.
  - OIDC demande un locataire de test chez un client (ou un locataire Entra gratuit) : il passe en seconde vague.
- **B. Les deux ensemble.** Plus long avant le premier déploiement.
- **C. Jetons seulement.** OIDC reporté hors du lot.

## 5. Rôles

**Contexte.** K13 (« Enregistrer comme exemple ») écrit pour tout le monde. Certaines actions (gérer les modèles, les clés, le diagnostic) ne doivent pas être accessibles à un apprenant.

**Options.**
- **A. Trois rôles (reco).** `apprenant`, `formateur` (K13, mode formateur, voir la salle) et `opérateur` (vous : jetons, plafonds, clés, diagnostic). Le rôle est porté par le jeton, ou par un groupe OIDC.
- **B. Deux rôles.** Apprenant et opérateur ; le formateur est un opérateur.

## 6. Modèles locaux sur le serveur

**Options.**
- **A. Aucun : cloud seulement en mode serveur (reco).** Les fonctions locales sont grisées, avec leur raison (règle D1). C'est cohérent avec votre décision du 2026-12-20.
- **B. Un modèle partagé servi (llama-server ou Ollama) avec une file d'attente.** Il faut une machine plus grosse (≈ +30 à 50 €/mois) et la voie chat N1 à N4.
- **C. Plus tard, dans le navigateur de l'apprenant (WebLLM).** C'est l'essai de la décision 10.

## 7. Outils risqués en mode serveur

**Contexte.** Plusieurs éléments sont aujourd'hui partagés par tout le processus :
- un serveur MCP local lancé comme processus ;
- un jeton GitHub unique ;
- un dossier « bac à sable » MCP commun ;
- les téléchargements de modèles ;
- la saisie de clés.

**Options.**
- **A. Fermés par défaut, grisés avec leur raison (reco).** Restent ouverts : les outils réseau sous liste d'hôtes, et les serveurs MCP publics en lecture seule. Le serveur MCP du glossaire rouvre plus tard, un processus par apprenant, après essai.
- **B. Tout ouvrir avec un bac à sable par apprenant.** Plus de code et plus de risque dès le premier déploiement.

## 8. Plafonds de dépense (montants par défaut, modifiables par l'opérateur)

**Contexte.** Le compteur actuel est unique pour le processus et revient à zéro au redémarrage. Il sera remplacé par un registre par apprenant, gardé en base.

**Options.**
- **A. Montants recommandés (reco).**
  - Par apprenant : 1 €/jour, une séance comptant pour une journée.
  - Pour l'application : 30 €/jour et 150 €/mois.
  - Au plafond : refus expliqué, avec la proposition d'un modèle moins cher. Jamais de bascule silencieuse (« rien sans le dire »).
  - Les jetons (tokens) sont affichés, mais le plafond se compte en euros.
- **B. Autres montants** : à donner.
- **C. Bascule automatique** vers un modèle moins cher, annoncée dans la barre.

## 9. Fournisseurs de modèles autorisés sur le serveur

**Contexte.** Seul OpenRouter permet une clé plafonnée par apprenant chez le fournisseur [39]. Mistral, Anthropic et OpenAI plafonnent par espace de travail ou par projet. Google ne permet pas de fixer son propre plafond [48].

**Options.**
- **A. Selon le mode (reco).**
  - Public : OpenRouter (une clé par apprenant, plafonnée chez OpenRouter) et Mistral.
  - Interne : tout fournisseur dont l'opérateur a la clé, avec son plafond réglé chez le fournisseur.
  - Gemini seulement en interne.
- **B. Tous partout**, avec le seul plafond de HarnessLab.

## 10. Clés apportées par l'apprenant (BYOK)

**Options.**
- **A. Aucune au premier déploiement ; en public ensuite, connexion OpenRouter (OAuth PKCE) (reco).**
  - L'apprenant autorise HarnessLab sans copier de clé.
  - La clé obtenue est plafonnée, expire et peut être révoquée [54].
  - Elle reste en mémoire du serveur le temps de la séance, jamais dans le navigateur ni en base.
- **B. Saisie d'une clé brute** (tout fournisseur), gardée en mémoire du serveur pour la séance. Plus de risque de fuite et de responsabilité [51][52].
- **C. Jamais.**

## 11. Calcul dans le navigateur

**Contexte.** En cloud seulement, le serveur attend surtout le réseau : déporter du calcul fait peu baisser la facture. Le gain est pédagogique, ou de sécurité (ne pas analyser sur le serveur les fichiers des apprenants).

**Options.**
- **A. Rien d'obligatoire au premier déploiement (reco).** Le schéma d'architecture montre déjà « ce qui tourne où ». Deux essais plus tard :
  - lecture des documents dans le navigateur (docling.rs ou LiteParse) ;
  - embeddings e5-small (118 Mo) [63][67][68].
- **B. Dès le lot I** : comptage de jetons et BM25 dans le navigateur, à titre démonstratif.
- **C. Dès le lot I** : lecture des documents dans le navigateur.

## 12. Données gardées et durée

**Options.**
- **A. Minimum (reco).**
  - La conversation reste éphémère : perdue au redémarrage, avec un avertissement.
  - Sont gardés : l'identifiant haché, l'empreinte du jeton, le registre de dépense, la mémoire et les documents de l'apprenant.
  - Effacement après 30 jours sans connexion, et effacement immédiat à la demande.
  - Journaux sans contenu de prompt ni clé, gardés 6 mois [33].
  - Fiche de registre et mention d'information livrées avec le lot.
- **B. Conversations aussi gardées, 30 jours.** Plus utile au formateur, mais donne plus de données personnelles à protéger.

## Réponses d'Anaël (2026-12-20)

« 1 A avec base Postgres serverless ; le reste ok. »

| # | Retenu |
|---|---|
| 1 | **A** : Scaleway, conteneurs serverless (Paris), **base PostgreSQL serverless** (Serverless SQL Database) au lieu du DB-DEV-S ; repli VM Scaleway |
| 2 | A : Azure Container Apps en deuxième cible (module OpenTofu + procédure « moins d'une heure ») |
| 3 | A : une instance, une séance par apprenant |
| 4 | A : jetons d'abord, OIDC (Entra ID, Google) en seconde vague du lot |
| 5 | A : rôles apprenant, formateur, opérateur |
| 6 | A : aucun modèle local en mode serveur |
| 7 | A : outils risqués fermés par défaut, grisés avec raison |
| 8 | A : 1 €/jour par apprenant ; 30 €/jour et 150 €/mois pour l'application ; refus expliqué + proposition d'un modèle moins cher |
| 9 | A : public = OpenRouter + Mistral ; interne = tout fournisseur à clé opérateur ; Gemini en interne seulement |
| 10 | A : pas de BYOK au premier déploiement ; OAuth PKCE d'OpenRouter ensuite, en public |
| 11 | A : rien d'obligatoire dans le navigateur ; essais plus tard |
| 12 | A : données minimales, conversation éphémère, purge à 30 jours, journaux 6 mois, registre et mention |

| 13 | **Oui** : Scaleway Generative APIs (serverless, Paris) au catalogue cloud, en local et sur le serveur, et parmi les fournisseurs du mode public (story I15) |
