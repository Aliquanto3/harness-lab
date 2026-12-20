---
title: 'Recherche technique : déploiement cloud multi-utilisateurs de HarnessLab (lot I)'
type: 'technical'
shape: 'select (hébergeur) + explore (accès, plafonds, BYOK, navigateur)'
topic: 'Déploiement cloud multi-utilisateurs de HarnessLab (lot I)'
decision: "Choisir l'hébergeur, le mode d'accès, les plafonds de dépense, la politique BYOK et la part de calcul déportée dans le navigateur du mode serveur"
source: 'Recherche web native (6 chercheurs, 1 tour) + relecture directe des pages de prix clés par le lead'
status: complete
preset: 'standard (6 chercheurs, 1 tour, relances ciblées par le lead)'
validation: 'normal'
created: '2026-12-20'
updated: '2026-12-20'
claims_verified: 4
claims_unverified: 7
---

# Recherche technique : déploiement cloud multi-utilisateurs de HarnessLab (lot I)

**Décision servie :** choisir l'hébergeur, le mode d'accès, les plafonds de dépense, la politique « clé apportée par l'utilisateur » (BYOK) et la part de calcul déportée dans le navigateur, pour un mode serveur qui partage le code de la version locale.

**Comment lire ce rapport.** Chaque affirmation porte un renvoi `[n]` vers l'annexe des sources. Les prix marqués « lu directement » ont été relus par le lead sur la page officielle le 2026-12-20. Les autres viennent des digests des chercheurs (`digests/`), dont certaines pages n'ont été lues qu'en résumé : leur confiance est donnée. Le contexte du dépôt (`code-inventaire.md`) oriente les questions, il ne sert pas de preuve.

## Synthèse pour décider

1. **L'application tient aujourd'hui dans un seul processus, avec une seule séance et des compteurs globaux.** Le premier mode serveur le plus sûr garde **un seul processus, une seule instance**, et y range **une séance par apprenant**. Il ne cherche pas à répartir la charge sur plusieurs répliques. L'affinité de session (« sticky sessions »), fragile partout où elle existe [16][21], devient alors inutile. Il ne reste qu'à choisir où faire tourner **un conteneur** de 2 à 4 vCPU et 4 à 8 Go, avec un Postgres et un stockage S3.
2. **Hébergeur recommandé : Scaleway, en conteneur serverless** : société française, région Paris, prix relus à la source [1][3]. Une requête peut y durer jusqu'à 60 min, avec mise à zéro après 15 min d'inactivité [2]. Un fournisseur OpenTofu existe [26]. Coût estimé **≈ 13 à 15 € par mois** pour 10 comme pour 100 utilisateurs, dont l'essentiel est la base. Il faut compter **≈ 100 €** pour 1 000 utilisateurs en accès public. **Réserve à lever par un essai** : la plateforme vise 80 requêtes simultanées par instance [2], et chaque apprenant garde un flux SSE ouvert. Il faut vérifier qu'une instance unique tient 100 flux. Le repli est prêt chez le même hébergeur : une **machine virtuelle** à ~15 € par mois [4], avec la même image et la même base.
3. **Pour les déploiements internes chez un client Microsoft**, Azure Container Apps est la cible de réplication naturelle. On y trouve l'authentification Entra ID intégrée [17], la frontière de données de l'UE [18] et un coût équivalent. Il coupe toutefois les requêtes à 240 s [15]. HarnessLab supporte déjà cette coupure, car son flux reprend depuis `Last-Event-ID`.
4. **Les plafonds des fournisseurs ne remplacent pas un compteur par apprenant.** Seul OpenRouter crée par API des clés plafonnées en dollars, avec une remise à zéro quotidienne [39]. Mistral plafonne par clé en console [42]. Anthropic plafonne par espace de travail [44], OpenAI par projet [46], Groq par organisation [49]. Google n'offre que les plafonds de son palier [48]. L'application doit tenir **son propre registre de dépense par apprenant, persistant**, car un conteneur serverless redémarre souvent. Les plafonds des fournisseurs servent de filet.
5. **BYOK : jamais de clé brute dans le navigateur** (XSS [56]), ni d'appel direct du navigateur vers le fournisseur. OpenAI demande de passer par son propre serveur [51], et ce chemin court-circuiterait le harnais, que la formation montre justement. La voie propre en mode public est le **flux OAuth PKCE d'OpenRouter** [54]. L'apprenant y autorise HarnessLab et la clé obtenue est plafonnée, expirable et révocable. En mode interne, la clé de l'opérateur suffit.
6. **Le navigateur ne soulage presque pas le serveur en mode « cloud seulement »**. Le processus y attend surtout les API. Les gains réels sont pédagogiques ou de sécurité : lire les documents de l'apprenant chez lui [67][68], ou montrer « ce qui tourne dans votre navigateur ». Rien n'est indispensable au premier déploiement.

**Plus grosse réserve :** la tenue en charge, avec 100 flux SSE ouverts et autant de séances en mémoire dans un seul processus Python, n'a été mesurée nulle part. C'est la première story d'essai à faire.

## 1. Hébergeurs (forme « choisir entre candidats »)

### Cadre d'exigences (tiré du dépôt et de la demande, pas de la recherche)

- **Portes dures** : exécution d'un conteneur OCI ; région UE ; flux longs (SSE de plusieurs minutes) ; sortie HTTPS vers les API de LLM ; exploitable par une seule personne.
- **Préférences pondérées** :

| Critère | Poids |
|---|---|
| Coût aux trois paliers | 3 |
| Souveraineté UE | 3 |
| Simplicité | 3 |
| Mise à zéro | 2 |
| Portabilité (OpenTofu, Postgres, S3) | 2 |
| Authentification d'entreprise intégrée | 1 |

- **Paliers chiffrés** :
  - 10 utilisateurs à usage léger ;
  - 100 utilisateurs, soit 4 journées de 7 h par mois avec 50 à 100 connectés simultanés ;
  - 1 000 utilisateurs en accès public, avec un trafic diffus et une instance allumée en permanence.
- Le coût des LLM est hors de ce calcul.

### Candidats et faits établis

**Scaleway, conteneurs serverless (Paris).**
- Calcul (lu directement) [1] : 0,00001 € par vCPU-s et 0,000002 € par Go-s, avec 200 000 vCPU-s et 400 000 Go-s gratuits par compte et par mois.
- Limites (lues directement) [2] : requête de 10 s à 60 min, mise à zéro après 15 min, retour à une seule instance après 30 s, au plus 6 vCPU et 12 Go par conteneur. La concurrence de 80 est une **cible d'autoscaling, pas un plafond strict**. Aucune affinité de session n'est documentée.
- Postgres géré DB-DEV-S (2 vCPU, 2 Go) : 0,0156 € par heure, soit ≈ 11,4 € par mois (lu directement) [3].
- Stockage objet ≈ 0,0146 € par Go et par mois, avec 75 Go de sortie gratuits (confiance moyenne) [H1-7, non relu].
- Hausse de prix : la mémoire a doublé en 2026 et une nouvelle hausse ciblée est annoncée au 1er janvier 2027 [5]. Le prix est donc **à relire avant de s'engager**.
- Pas qualifié SecNumCloud, qualification en cours [6].
- Machine virtuelle de repli : DEV1-M (3 vCPU, 4 Go) ≈ 14,74 € par mois, DEV1-L (4 vCPU, 8 Go) ≈ 31,27 € (lu directement) [4]. L'adresse IPv4 et le disque sont en plus.

**Clever Cloud (Paris, plateforme gérée).** Grille publique de l'API de prix, lue directement le 2026-12-20 [7] :
- application XS (1 vCPU, 1,1 Go) : 0,0222 € par heure, soit ≈ 16 € par mois ;
- application S (2 vCPU, 2 Go) : 0,0444 € par heure, soit ≈ 32 € par mois ;
- application M (4 vCPU, 4 Go) : 0,1056 € par heure, soit ≈ 77 € par mois ;
- PostgreSQL à partir de ≈ 5 € par mois (xxs) ou ≈ 10 € par mois (s) ;
- stockage S3 Cellar à 10 € par To, stockage et sortie compris, depuis le 1er décembre 2026 [8].

Facturation à la seconde. Fournisseur Terraform 3.1 compatible OpenTofu, sous licence MIT [9]. Ni le délai maximal d'une requête, ni le comportement des flux SSE, ni la mise à zéro n'ont été trouvés : **non vérifiés**.

**OVHcloud.** Fournisseur Terraform officiel [10]. Qualification SecNumCloud annoncée en septembre 2026 pour l'offre « SNC », mais contredite par une autre page [12]. Le plus petit Postgres géré coûterait ≈ 54 € par mois [11] (confiance basse). Les prix n'ont pas été lus de façon fiable : **non chiffré**. La compatibilité S3 est documentée avec ses manques : pas de politique de bucket, pas de SSE-KMS [27].

**Azure Container Apps (France Central).**
- Prix lus par l'API publique d'Azure [13] : vCPU actif à 0,000024 $ par seconde, mémoire à 0,000003 $ par Gio-s.
- Gratuit chaque mois : 180 000 vCPU-s et 360 000 Gio-s ; rien n'est facturé à zéro réplique [14].
- Requêtes coupées à **240 s** [15]. Affinité par cookie en révision unique, « best effort » [16].
- « Easy Auth » prend en charge Entra ID, Google et tout fournisseur OIDC. Par défaut, tout le locataire Entra peut se connecter, il faut donc restreindre [17].
- Frontière de données de l'UE pour les services régionaux, avec des transferts résiduels [18].
- Postgres B1ms ≈ 14 $ par mois [13].

**Google Cloud Run (Paris).**
- Facturation par instance : 0,000018 $ par vCPU-s, avec 240 000 vCPU-s gratuits [19].
- Délai de requête de 300 s par défaut, 3 600 s au plus [20]. Affinité « best effort » [21].
- Authentification par Identity Platform ou par IAP « pour utilisateurs internes ». Rien n'est dit d'Entra ID [H2-12].
- Prix de Cloud SQL en Europe : non lus.

**Fly.io.** Machine de 1 Go : 6,70 $ par mois [22]. Postgres géré à partir de 4 $ (256 Mo) ou 38 $ (1 Go) [23]. Délais SSE non vérifiés.

**Render (Francfort).** Service de 1 CPU et 2 Go : 25 $ par mois. Postgres à partir de 6 $ [24]. Délais HTTP non vérifiés.

### Coût mensuel estimé (hébergement seul, hors LLM, HT)

| Palier | Scaleway conteneurs | Scaleway VM | Clever Cloud | Azure ACA | Cloud Run | Fly.io | Render |
|---|---|---|---|---|---|---|---|
| 10 util. | ≈ 12–14 € | ≈ 17–20 € | ≈ 21 € (XS + PG xxs) | ≈ 14 $ | ≈ 8–10 $ (PG US) | ≈ 5 $ | ≈ 13–31 $ |
| 100 util. | ≈ 13–15 € | ≈ 17–20 € | ≈ 38 € (S + PG xxs) | ≈ 15 $ | ≈ 8–10 $ | ≈ 40 $ | ≈ 31 $ |
| 1 000 util. | ≈ 100 € | ≈ 35–50 € | ≈ 87 € (M + PG s) | ≈ 165–205 $ | ≈ 110–150 $ | ≈ 65–70 $ | ≥ 80–100 $ |

**Hypothèses de calcul.**
- **Palier 100 sur Scaleway** : conteneur de 2 vCPU et 4 Go, actif 4 × 7 h = 100 800 s. Cela fait 201 600 vCPU-s et 403 200 Go-s, presque entièrement dans le gratuit [1]. Il reste la base, à 11,4 € [3].
- **Palier 1 000 sur Scaleway** : instance allumée en permanence. Le calcul vaut (5 256 000 − 200 000) × 0,00001 ≈ 50,6 €, et la mémoire (10 512 000 − 400 000) × 0,000002 ≈ 20,2 €. S'y ajoute un DB-DEV-M à ≈ 27,9 € [3].
- **Machine virtuelle** : DEV1-M, puis DEV1-XL au palier 1 000 [4], avec SQLite ou Postgres sur la même machine ; IPv4 et disque estimés.
- **Clever Cloud** : instance allumée en permanence [7]. La mise à zéro n'est pas vérifiée.
- **Colonnes Azure, Cloud Run, Fly.io et Render** : calculs du digest H2, en dollars ; le prix de Cloud SQL est celui des États-Unis.

### Coût à l'arrêt et pour une courte démo (ajout du 2026-12-20)

- **Base serverless.** Scaleway propose aussi une base PostgreSQL serverless (« Serverless SQL Database »), lue directement [75]. Elle est facturée 0,13752 € par vCPU et par heure (4 Go de RAM par vCPU), avec une fenêtre minimale de 5 min quand elle est active. Le stockage coûte 0,000272 € par Go et par heure, soit ≈ 0,20 € par Go et par mois. Les sauvegardes quotidiennes, gardées 7 jours, sont gratuites.
- **Réveil.** Une base au repos se réveille en « quelques secondes de délai » sur les requêtes, et un minimum d'1 vCPU évite ce démarrage à froid [76].
- **Ce que cela change.** Avec cette base à la place du DB-DEV-S, le coût fixe tombe de ≈ 11,4 € à **quelques dizaines de centimes par mois**.
- **Limites à vérifier.** La compatibilité avec les extensions PostgreSQL et le temps de réveil réel ne sont **pas vérifiés** : c'est à mettre dans l'essai I0.
- **Calcul d'une démo.** Une démo de 30 min tient les 30 min elle-même, plus 15 min avant la mise à zéro [2]. Pour 2 vCPU et 4 Go, cela fait 5 400 vCPU-s et 10 800 Go-s, très loin des gratuits mensuels [1]. Ces gratuits couvrent ≈ 27 h par mois d'une telle instance, et l'heure suivante coûte ≈ 0,10 €.

### Matrice pondérée (notes de 1 à 5, à repondérer à volonté)

| Critère (poids) | Scaleway conteneurs | Scaleway VM | Clever Cloud | Azure ACA | Cloud Run | Fly.io |
|---|---|---|---|---|---|---|
| Coût (3) | 5 | 4 | 3 | 4 | 4 | 4 |
| Souveraineté UE (3) | 5 | 5 | 5 | 2 | 2 | 1 |
| Simplicité pour une personne (3) | 4 | 3 | 5 | 3 | 4 | 4 |
| Mise à zéro (2) | 5 | 1 | 2 (non vérifié) | 5 | 5 | 4 |
| Portabilité (2) | 4 | 5 | 4 | 4 | 4 | 3 |
| Auth d'entreprise intégrée (1) | 1 | 1 | 1 | 5 | 3 | 1 |
| **Total (max 70)** | **63** | **53** | **54** | **51** | **52** | **44** |

**Choix** : Scaleway en conteneurs serverless. **Second** : Clever Cloud. Il passe devant si l'on veut un simple `git push` sans registre d'images, ou si l'essai de 100 flux SSE échoue chez Scaleway et que Clever Cloud le réussit. **Meilleur argument contre le choix** : on ignore comment se comporte une instance unique au-delà de la cible de 80 requêtes simultanées [2]. Si la plateforme ouvre une seconde instance, les séances en mémoire se séparent. **Couverture la moins chère** : la même image sur une VM Scaleway [4], derrière Caddy pour le HTTPS. La sortie coûte une heure et aucun changement de code. Les notes de souveraineté reposent sur le siège social. Aucune déclaration sur le CLOUD Act n'a été lue (§ Questions ouvertes).

## 2. Portabilité

- **Ce qui rend HarnessLab portable** :
  - une image OCI unique (`linux/amd64`, exigée par Scaleway [2]) ;
  - une configuration entièrement par variables d'environnement (principe 12-factor [29]) ;
  - Postgres standard et un stockage objet S3 limité aux opérations communes : `PutObject`, `GetObject`, `ListObjects`, URL présignées. Ce qui manque chez OVHcloud (politiques de bucket, SSE-KMS [27]) ou n'est pas documenté chez Scaleway et Cellar [28] ne doit pas servir ;
  - l'infrastructure décrite en OpenTofu, stable en v1.13.12 au 17 décembre 2026 [25], avec des fournisseurs Scaleway [26], Clever Cloud [9] et OVHcloud [10] ;
  - une authentification OIDC générique dans l'application, pas celle de la plateforme.
- **Ce qui verrouillerait** :
  - « Easy Auth » d'Azure [17] ou IAP de Google comme seule authentification ;
  - les files, bases NoSQL et fonctions propriétaires ;
  - les secrets lus par SDK propriétaire plutôt que par variables d'environnement ;
  - les journaux lus seulement dans la console de l'hébergeur.
- **Procédure « chez un client en moins d'une heure »** : un module OpenTofu par cible (Scaleway, Azure), une image publiée et un fichier d'environnement modèle. Le client fournit son locataire OIDC et une clé de fournisseur LLM. Il faut aussi un script de compatibilité S3 et une vérification de santé. La tenue de cette heure n'est **pas vérifiée**, c'est l'objet d'une story d'essai.

## 3. Accès et données personnelles

- **Mode web public : jetons pré-générés.** OWASP recommande [37][38] :
  - la clé dans un en-tête, jamais dans l'URL ;
  - des réponses 401, 403 et 429 distinctes ;
  - une génération par CSPRNG, une durée de vie explicite, une révocation immédiate et journalisée ;
  - aucun secret dans les journaux.

  Les sources lues ne disent rien du stockage haché ni des préfixes. Nous recommandons néanmoins de stocker l'empreinte SHA-256 du jeton, avec un préfixe lisible (`hl_…`) pour le reconnaître. *Recommandation, non sourcée.*
- **Mode interne : OIDC.**
  - **Entra ID.** `sub` est propre à chaque application, immuable et jamais réutilisé. `oid` est commun à toutes les applications mais demande la portée `profile` [30]. Microsoft recommande `sub` ou `oid` comme clé, et déconseille `email` et `preferred_username`, qui changent [30]. En multi-locataire, il faut valider `iss` et `tid` [30]. `openid` seul suffit pour obtenir `sub` (confiance moyenne).
  - **Google.** `sub` est stable, unique et jamais réutilisé. `hd` n'existe que pour Workspace et se vérifie côté serveur [31].
  - **Bibliothèque.** Authlib est active, en v1.9.12 au 16 décembre 2026 [32]. Son intégration Starlette n'est pas reconfirmée dans ce tour.
- **RGPD (CNIL).**
  - Journaux conservés **6 mois à 1 an** en glissant, plus longtemps seulement si c'est justifié [33][34].
  - Les utilisateurs doivent être informés de la journalisation [33].
  - Une donnée pseudonymisée reste personnelle [35] : le `sub` haché est donc une donnée personnelle, mais minimale.
  - Le registre des traitements vaut pour tout organisme [36].

## 4. Plafonds de consommation

### Côté fournisseurs (filet de sécurité)

| Fournisseur | Plafond dur | Par clé | Clés créées par API | Code au plafond |
|---|---|---|---|---|
| OpenRouter | oui, par clé ; solde prépayé | **oui** (`limit` en $, remise jour/semaine/mois) [39] | **oui** (`POST /keys`) [39] | 402 [40] |
| Mistral | oui, de l'organisation à la clé, 24 h à 1 an [42] | oui, en console [42] | oui, sans champ de plafond vu [43] | 402 [42] |
| Anthropic | oui, plafond du palier + plafond par espace de travail [44] | non [45] | non, console seulement [45] | 429 ou 400 [44] |
| OpenAI | oui, par organisation ou par projet [46] | `spend_limit` sur clé de projet [47] | non documenté [47] | 429 [46] |
| Google Gemini | plafond du palier seulement (T1 250 $) [48] | non [48] | non trouvé | 429 [48] |
| Groq | oui, organisation seulement, suivi en retard de 10 à 15 min [49] | non [49] | non trouvé | 400 [49] |

OpenRouter renvoie le coût réel de chaque requête (`usage.cost`), même en flux [41]. **Conséquence** : seul OpenRouter permet de déléguer au fournisseur un plafond dur **par apprenant**. Ailleurs, le plafond par apprenant ne peut venir que de HarnessLab. Les codes d'erreur diffèrent : HarnessLab doit traduire chacun et ne pas réessayer au plafond.

### Côté application

- La limitation de débit dispose de bibliothèques maintenues : `limits` 5.8.0 et slowapi 0.1.10, avec stockage en mémoire, Redis ou autre [50]. Le stockage en mémoire suffit pour un seul processus.
- Le plafond en euros par apprenant, par jour et par séance, et le plafond global de l'application par jour et par mois sont à tenir **dans Postgres**. Le compteur actuel est une variable du processus (`code-inventaire.md` § 3), remise à zéro à chaque redémarrage, qui est fréquent en serverless [2].

## 5. Clés apportées par l'utilisateur (BYOK)

- **Côté navigateur.** Tous les fournisseurs testés acceptent techniquement un appel CORS depuis le navigateur, d'après un test de préflight du 2026-12-20 [B-1 à 3, digest]. Anthropic exige l'en-tête `anthropic-dangerous-direct-browser-access` [53]. Ce n'est garanti par aucune documentation. Une clé en `localStorage` ou `sessionStorage` est lisible par une faille XSS [56].
- **Règles des fournisseurs.** OpenAI déconseille le partage de clé et demande de passer par son propre serveur [51]. Anthropic tient le titulaire du compte responsable de toute activité faite avec sa clé [52].
- **Chiffrement côté serveur.** C'est la pratique de LibreChat (AES avec `CREDS_KEY`) [58]. Elle a ses incidents : en 2026, deux CVE ont exposé des secrets ou contourné des restrictions de clés dans LibreChat et Open WebUI [59][60]. Aucune fuite de clé BYOK d'utilisateur final n'a été trouvée.
- **OAuth PKCE d'OpenRouter** [54]. L'utilisateur autorise HarnessLab et l'application reçoit une vraie clé, plafonnable (`limit`), expirable (de 1 h à jamais) et révocable, facturée sur ses crédits. OpenRouter recommande de la garder chiffrée côté serveur, jamais dans le stockage du navigateur. À ne pas confondre avec le « BYOK » d'OpenRouter, où l'utilisateur dépose ses propres clés de fournisseur, avec 5 % de frais [55].
- **Journaux.** OWASP demande d'exclure jetons et secrets des journaux [57]. HarnessLab masque déjà les clés dans les traces sortantes (`net/factory.py`, voir l'inventaire).

## 6. Calcul dans le navigateur

| Élément | Gain serveur | Poids | Compatibilité | Verdict proposé |
|---|---|---|---|---|
| Comptage de jetons (`@huggingface/tokenizers`, gpt-tokenizer) | faible | ~9 ko + vocabulaire [61][74] | partout | plus tard, pour la pédagogie seulement |
| BM25 (MiniSearch, Orama) | faible : le RAG tourne dans le tour, côté serveur | quelques ko [73] | partout | plus tard |
| Embeddings multilingual-e5-small int8 | moyen (documents de l'apprenant) | **118 Mo** [63] | WASM partout ; WebGPU sur Chrome, Edge, Firefox Windows et Safari 26 [71] | plus tard, après essai de latence sur CPU |
| bge-m3, rerankers lourds | — | 568 à 700 Mo [64] | — | **jamais** |
| Classifieur de garde-fou (Prompt Guard 2 22M) | faible | licence Llama, export communautaire [66] | WASM | plus tard, en démonstration seulement : un garde-fou côté client se contourne |
| Lecture de documents (docling.rs wasm, LiteParse wasm) | moyen, et **sécurité** : on ne parse pas de fichiers non fiables sur le serveur | ≈ 3,4 Mo pour docling.rs (sans OCR) ; OCR de LiteParse 7 à 27 Mo [67][68] | WASM | plus tard, après essai de qualité et de licence |
| Petit LLM (WebLLM, Transformers.js WebGPU) | élevé si l'on remplace les modèles locaux du serveur | 0,5 à plusieurs Go [70] | WebGPU ; iGPU non mesuré | plus tard, optionnel : « le modèle local, c'est votre navigateur » |
| API Prompt intégrée (Gemini Nano, Phi-4-mini) | — | 22 Go de disque libre requis ; bloquable par stratégie [69] | Chrome 148 ; Edge en préversion | **jamais** comme dépendance |

**Exigences transverses.**
- Les threads WASM demandent l'isolation cross-origin (COOP et COEP), sinon ONNX Runtime retombe en mode mono-thread [65].
- Les modèles doivent être servis depuis l'origine de HarnessLab et épinglés par empreinte. Transformers.js ne vérifie pas l'intégrité des modèles [62].
- Quotas de stockage [72] : jusqu'à 60 % du disque sur Chromium, plafond de 10 Gio sur Firefox. Safari efface les données après 7 jours sans visite.
- **Aucune clé ni aucun secret dans le navigateur.**

## 7. Modèles souverains chez Scaleway (ajout du 2026-12-20)

### Deux offres

**API serverless, facturée au token [77].** Prix au million de tokens, en entrée puis en sortie, lus directement :

| Modèle | Entrée | Sortie | Remarque |
|---|---|---|---|
| mistral-small-3.2-24b | 0,15 € | 0,35 € | |
| gpt-oss-120b | 0,15 € | 0,60 € | |
| gemma-4-26b-a4b | 0,25 € | 0,50 € | |
| qwen3.6-35b-a3b | 0,25 € | 1,50 € | |
| deepseek-v4-flash | 0,40 € | 0,80 € | entrée lue dans le cache : 0,08 € |
| qwen3.8-27b | 0,60 € | 3,30 € | |
| deepseek-v4.1-flash | 0,60 € | 1,80 € | entrée lue dans le cache : 0,12 € |
| qwen3.5-397b-a17b | 0,60 € | 3,60 € | |
| llama-3.3-70b | 0,90 € | 0,90 € | |
| mistral-medium-3.5-128b | 1,50 € | 7,50 € | |
| glm-5.3 | 1,80 € | 5,50 € | |

Autres modèles de la même offre :
- embeddings `bge-multilingual-gemma2` et `qwen3-embedding-8b` : 0,10 € ;
- OCR `lightonocr-3-0.8b` : 2,20 € en entrée ;
- transcription `whisper-large-v3` : 0,003 € par minute.

Aucun modèle de reranking n'est listé. Un palier gratuit couvre 1 M de tokens et 60 min de transcription [77][78].

**Déploiement dédié, facturé à l'heure de GPU [77].** Il n'est facturé qu'une fois le modèle déployé.

| GPU | Prix horaire | Prix mensuel |
|---|---|---|
| L4 24 Go | 0,93 € | ≈ 679 € |
| L40S 48 Go | 1,72 € | ≈ 1 255 € |
| H100 80 Go | 3,40 € | ≈ 2 482 € |

### Conditions d'usage

- **API.** Elle est compatible OpenAI [78]. HarnessLab la parle déjà (`api = openai_chat`).
- **Hébergement.** Tous les modèles serverless tournent aujourd'hui dans un centre de données de Paris exploité par OPCORE. Scaleway pourra ouvrir d'autres régions européennes, en prévenant ses clients [78].
- **Confidentialité.** Scaleway applique par défaut une « Zero Data Retention Policy » : le contenu des prompts n'est ni lu, ni réutilisé, ni analysé [79]. Une exception existe en serverless : sur une erreur ou un abus, la requête entière peut être gardée **jusqu'à deux semaines**. Elle ne s'applique pas au déploiement dédié [79].
- **Pas de plafond dur.** Le seul garde-fou est une alerte de facturation [78]. Le registre de dépense de HarnessLab (R4) est donc indispensable avec ce fournisseur.
- **Non vérifié.** Appel d'outils, raisonnement et `usage` en flux, modèle par modèle : à mettre dans une story d'essai.

## Constats croisés

- **Une instance, des séances.** L'architecture actuelle et les contraintes des plateformes mènent à la même conclusion. Chez tous les candidats, l'affinité de session est « best effort » [16][21]. Côté application, l'état vit en mémoire : une séance (`AppSession`), un journal global, des compteurs de module. La voie la moins risquée garde un processus unique avec un registre de séances, et non plusieurs répliques. Le serverless sert alors seulement à **éteindre** l'instance hors des formations, pas à **la multiplier**.
- **Ce qui doit survivre à un redémarrage va dans Postgres.** La mise à zéro après 15 min [2] efface les séances en mémoire. Les conversations peuvent rester éphémères, comme aujourd'hui où elles ne survivent pas au relancement. Mais le registre de dépense, les jetons d'accès, la mémoire de l'apprenant et ses documents (contrat `owner` du lot Q) doivent persister.
- **Les coupures d'ingress sont déjà absorbées.** Le flux SSE reprend depuis `Last-Event-ID` (`code-inventaire.md` § 1). La coupure de 240 s d'Azure [15] ou de 300 s de Cloud Run [20] ne disqualifie donc personne, à condition que le journal soit **par apprenant**.
- **OpenRouter sert deux fois.** Ses clés plafonnées créées par API [39] donnent un plafond dur par apprenant, et son OAuth PKCE [54] donne un BYOK propre. Le mode public peut donc s'appuyer sur OpenRouter seul, ce qui simplifie les plafonds et la responsabilité.
- **Le navigateur est d'abord une leçon.** En mode cloud seulement, le serveur attend surtout le réseau. Déporter du calcul ne réduit guère la facture, mais rend visible « ce qui tourne où », que demande le schéma d'architecture.

## Recommandations (à trancher par Anaël)

| # | Recommandation | Confiance | Alimente |
|---|---|---|---|
| R1 | Scaleway conteneurs serverless (Paris), instance unique (`max_scale = 1`), Postgres DB-DEV-S, stockage objet ; repli : VM Scaleway, même image | moyenne : les prix sont lus à la source, mais la tenue de 100 flux n'est pas mesurée | spine (mode serveur), story d'essai |
| R2 | Azure Container Apps comme deuxième cible OpenTofu, pour les clients Microsoft | moyenne | stories de réplication |
| R3 | Authentification dans l'application (OIDC générique par Authlib ; jetons opaques hachés pour le mode public), jamais de mot de passe | haute [30][31][37] | contrat d'identité |
| R4 | Registre de dépense par apprenant dans Postgres ; plafonds par jour et par séance (apprenant), par jour et par mois (application) ; plafonds des fournisseurs réglés en plus | haute pour le principe, moyenne pour les fournisseurs | contrat de dépense |
| R5 | BYOK : pas au premier déploiement interne ; en public, OAuth PKCE d'OpenRouter, clé gardée en mémoire du serveur le temps de la séance | moyenne [54][56] | contrat des clés |
| R6 | Navigateur : rien d'obligatoire au premier déploiement ; essais plus tard (lecture des documents, embeddings, petit LLM) | moyenne | partage navigateur/serveur |
| R7 | Journaux sans contenu de prompt ni clé, 6 mois glissants ; identifiant haché ; mention d'information et fiche de registre | haute [33][36][57] | stories RGPD |

## Questions ouvertes

1. **Charge** : une instance de 2 à 4 vCPU tient-elle 100 séances et 100 flux SSE ? Comment Scaleway se comporte-t-il au-delà de la cible de 80 requêtes avec `max_scale = 1` ? → story d'essai (I0).
2. **Clever Cloud** : délai maximal d'une requête, flux SSE, mise à zéro. → lire la doc ou ouvrir un ticket, si Clever Cloud devient le choix.
3. **CLOUD Act et transferts** : aucune déclaration lue pour Scaleway, Clever Cloud, Google, Fly.io ni Render. → lire les DPA avant une version publique.
4. **Prix Scaleway au 1er janvier 2027** [5]. → relire les grilles le jour du déploiement.
5. **OVHcloud** : prix non lus. → ne compte qu'en option souveraine SecNumCloud.
6. **Champ de coût par réponse** chez Anthropic, OpenAI, Mistral, Google et Groq : non lu. → le prix du catalogue de HarnessLab reste la base de l'estimation.
7. **Latence réelle** d'e5-small et de docling.rs en WASM sur un poste d'entreprise. → essai, si R6 est retenue.

## Annexe des sources

| # | Affirmation soutenue | Éditeur (lien) | Date de publication | Consulté | Confiance |
|---|---|---|---|---|---|
| [1] | Prix des conteneurs serverless (Paris) | [Scaleway](https://www.scaleway.com/en/pricing/serverless/) | non datée | 2026-12-20 (lu directement) | haute |
| [2] | Limites des conteneurs serverless (60 min, 15 min, concurrence 80) | [Scaleway Docs](https://www.scaleway.com/en/docs/serverless-containers/concepts/containers-limitations/) | revue 2025-09-17 | 2026-12-20 (lu directement) | haute |
| [3] | Postgres géré DB-DEV-S et DB-DEV-M | [Scaleway](https://www.scaleway.com/en/pricing/managed-databases/) | non datée | 2026-12-20 (lu directement) | haute |
| [4] | Machines virtuelles DEV1 et PLAY2 | [Scaleway](https://www.scaleway.com/en/pricing/virtual-instances/) | non datée | 2026-12-20 (lu directement) | haute |
| [5] | Hausse de prix 2026, mise à jour au 2027-01-01 | [Scaleway blog](https://www.scaleway.com/en/blog/navigating-the-hardware-supercycle-and-impact-on-scaleway-pricing/) | 2026 | 2026-12-20 | moyenne |
| [6] | SecNumCloud en cours | [Scaleway](https://www.scaleway.com/en/security-and-compliance/secnumcloud/) | non datée | 2026-12-20 | moyenne |
| [7] | Grille de prix des applications et de PostgreSQL | [Clever Cloud API](https://api.clever-cloud.com/v4/billing/price-system?zone_id=par&currency=EUR) | en direct | 2026-12-20 (lu directement) | haute |
| [8] | Cellar à 10 € par To | [Clever Cloud blog](https://www.clever.cloud/blog/company/2026/12/04/whats-new-on-clever-cloud-2026/) | 2026-12-04 | 2026-12-20 | haute |
| [9] | Fournisseur Terraform 3.1, MIT | [Clever Cloud](https://www.clever.cloud/product/terraform/) | 2026-11-10 | 2026-12-20 | haute |
| [10] | Fournisseur Terraform officiel | [OVHcloud](https://www.ovhcloud.com/en/public-cloud/terraform/) | non datée | 2026-12-20 | haute |
| [11] | Postgres DB1-4 ≈ 54 € par mois | [OVHcloud blog](https://blog.ovhcloud.com/en/posts/pricing-evolution-of-public-cloud-bare-metal-and-vps-at-ovhcloud/) | 2026 | 2026-12-20 | basse |
| [12] | SecNumCloud de SNC Cloud Platform | [OVHcloud](https://corporate.ovhcloud.com/en/newsroom/news/ovhcloud-obtains-secnumcloud-qualification-snc-cloud-platform/) | 2026-09-01 | 2026-12-20 | moyenne |
| [13] | Prix ACA et Postgres (France Central) | [Microsoft, API des prix](https://prices.azure.com/api/retail/prices) | en direct | 2026-12-20 | haute |
| [14] | Gratuits mensuels d'ACA, zéro réplique | [Microsoft Learn](https://learn.microsoft.com/en-us/azure/container-apps/billing) | 2026-03-25 | 2026-12-20 | haute |
| [15] | Délai de requête de 240 s | [Microsoft Learn](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview) | 2026-12-01 | 2026-12-20 | haute |
| [16] | Affinité de session ACA | [Microsoft Learn](https://learn.microsoft.com/en-us/azure/container-apps/sticky-sessions) | 2025-06-30 | 2026-12-20 | haute |
| [17] | Easy Auth, fournisseurs, restriction du locataire | [Microsoft Learn](https://learn.microsoft.com/en-us/azure/container-apps/authentication) | 2026-12-01 | 2026-12-20 | haute |
| [18] | Frontière de données de l'UE | [Microsoft Learn](https://learn.microsoft.com/en-us/privacy/eudb/eu-data-boundary-learn) | 2026-07-22 | 2026-12-20 | haute |
| [19] | Prix de Cloud Run (Paris, Tier 1) | [Google Cloud](https://cloud.google.com/run/pricing) | non datée | 2026-12-20 | moyenne |
| [20] | Délai de requête de Cloud Run | [Google Cloud](https://docs.cloud.google.com/run/docs/configuring/request-timeout) | non datée | 2026-12-20 | haute |
| [21] | Affinité « best effort » de Cloud Run | [Google Cloud](https://docs.cloud.google.com/run/docs/configuring/session-affinity) | non datée | 2026-12-20 | haute |
| [22] | Prix des machines Fly.io | [Fly.io](https://docs.fly.io/about/pricing) | non datée | 2026-12-20 | moyenne |
| [23] | Postgres géré de Fly.io | [Fly.io](https://docs.fly.io/mpg/) | non datée | 2026-12-20 | moyenne |
| [24] | Prix de Render | [Render](https://render.com/pricing) | non datée | 2026-12-20 | moyenne |
| [25] | OpenTofu v1.13.12 | [OpenTofu (GitHub)](https://github.com/opentofu/opentofu/releases) | 2026-12-17 | 2026-12-20 | haute |
| [26] | Fournisseur Scaleway au registre OpenTofu (2.95.0) | [OpenTofu](https://opentofu.org/docs/language/providers/) | 2026-12-15 | 2026-12-20 | moyenne |
| [27] | Compatibilité S3 d'OVHcloud | [OVHcloud Docs](https://docs.ovhcloud.com/en/guides/storage-and-backup/object-storage/s3-s3-compliancy.md) | 2026-12-01 | 2026-12-20 | haute |
| [28] | Cellar compatible S3 | [Clever Cloud Docs](https://developers.clever-cloud.com/doc/addons/cellar) | non datée | 2026-12-20 | moyenne |
| [29] | Configuration par l'environnement | [12factor.net](https://12factor.net/config) | non datée | 2026-12-20 | haute |
| [30] | Revendications `sub`, `oid`, `tid` et `iss` d'Entra ID | [Microsoft Learn](https://learn.microsoft.com/en-us/entra/identity-platform/id-token-claims-reference) | 2026-12-05 | 2026-12-20 | haute |
| [31] | `sub` et `hd` de Google | [Google](https://developers.google.com/identity/openid-connect/openid-connect) | non datée | 2026-12-20 | haute |
| [32] | Authlib v1.9.12 | [Authlib (GitHub)](https://github.com/authlib/authlib/releases) | 2026-12-16 | 2026-12-20 | moyenne |
| [33] | Conservation des traces et information | [CNIL](https://www.cnil.fr/fr/securite-tracer-les-operations) | 2024-03-14 | 2026-12-20 | haute |
| [34] | Recommandation sur la journalisation | [CNIL](https://www.cnil.fr/fr/la-cnil-publie-une-recommandation-relative-aux-mesures-de-journalisation) | 2021 | 2026-12-20 | moyenne |
| [35] | Le pseudonymisé reste personnel | [CNIL](https://cnil.fr/fr/recherche-scientifique-hors-sante/enjeux-avantages-anonymisation-pseudonymisation) | non datée | 2026-12-20 | moyenne |
| [36] | Registre des traitements | [CNIL](https://www.cnil.fr/fr/RGPD-le-registre-des-activites-de-traitement) | 2018-04-13 | 2026-12-20 | haute |
| [37] | Clé en en-tête, codes 401, 403 et 429 | [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) | non datée | 2026-12-20 | haute |
| [38] | Génération, expiration, révocation | [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) | non datée | 2026-12-20 | haute |
| [39] | Clés OpenRouter par API, `limit` et `limit_reset` | [OpenRouter](https://openrouter.ai/docs/api-reference/api-keys/create-api-key) | non datée | 2026-12-20 | haute |
| [40] | Code 402 au plafond d'OpenRouter | [OpenRouter](https://openrouter.ai/docs/api-reference/limits) | non datée | 2026-12-20 | haute |
| [41] | `usage.cost` d'OpenRouter | [OpenRouter](https://openrouter.ai/docs/use-cases/usage-accounting) | non datée | 2026-12-20 | haute |
| [42] | Plafonds de Mistral, jusqu'à la clé | [Mistral AI](https://docs.mistral.ai/admin/billing-usage/limits) | non datée | 2026-12-20 | moyenne |
| [43] | API d'administration des clés de Mistral | [Mistral AI](https://docs.mistral.ai/api/endpoint/beta/admin/api-keys) | non datée | 2026-12-20 | basse |
| [44] | Plafonds d'Anthropic par palier et par espace de travail | [Anthropic](https://platform.claude.com/docs/en/manage-claude/workspaces) | non datée | 2026-12-20 | haute |
| [45] | Clés d'Anthropic créées en console seulement | [Anthropic](https://platform.claude.com/docs/en/manage-claude/api-keys) | non datée | 2026-12-20 | haute |
| [46] | Plafonds durs d'OpenAI par projet | [OpenAI](https://developers.openai.com/api/docs/guides/rate-limits) | non datée | 2026-12-20 | moyenne |
| [47] | `spend_limit` des clés de projet OpenAI | [OpenAI](https://developers.openai.com/api/reference/resources/organization/subresources/projects/subresources/api_keys) | non datée | 2026-12-20 | moyenne |
| [48] | Plafonds de palier de Gemini | [Google AI Studio](https://aistudio.google.com/docs/rate-limits) | non datée | 2026-12-20 | moyenne |
| [49] | Plafond de Groq par organisation | [Groq](https://console.groq.com/docs/spend-limits) | non datée | 2026-12-20 | moyenne |
| [50] | Bibliothèques `limits` et slowapi | [PyPI](https://pypi.org/pypi/limits/json) | 2026 | 2026-12-20 | haute |
| [51] | Clé non partagée, passer par son serveur | [OpenAI Help](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety) | 2026-12 | 2026-12-20 | haute |
| [52] | Responsabilité du titulaire | [Anthropic](https://www.anthropic.com/legal/commercial-terms) | 2025-06-17 | 2026-12-20 | moyenne |
| [53] | En-tête CORS d'Anthropic | [Simon Willison](https://simonwillison.net/2024/Aug/23/anthropic-dangerous-direct-browser-access) | 2024-08-23 | 2026-12-20 | moyenne |
| [54] | OAuth PKCE d'OpenRouter, `limit` et `expiration` | [OpenRouter](https://openrouter.ai/docs/use-cases/oauth-pkce) | non datée | 2026-12-20 | haute |
| [55] | « BYOK » d'OpenRouter, 5 % de frais | [OpenRouter](https://openrouter.ai/docs/use-cases/byok) | non datée | 2026-12-20 | haute |
| [56] | Stockage du navigateur exposé par XSS | [OWASP WSTG](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/12-Testing_Browser_Storage) | non datée | 2026-12-20 | moyenne |
| [57] | Données à exclure des journaux | [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | non datée | 2026-12-20 | haute |
| [58] | Clés chiffrées de LibreChat | [LibreChat](https://librechat.ai/docs/configuration/dotenv) | non datée | 2026-12-20 | moyenne |
| [59] | CVE-2026-44653 | [Rapid7](https://www.rapid7.com/db/vulnerabilities/cve-2026-44653/) | 2026-06-02 | 2026-12-20 | moyenne |
| [60] | CVE-2026-45339 | [GitLab Advisories](https://advisories.gitlab.com/pypi/open-webui/CVE-2026-45339/) | 2026 | 2026-12-20 | moyenne |
| [61] | Transformers.js v4, tokenizers à ~9 ko | [Hugging Face](https://huggingface.co/blog/transformersjs-v4) | 2026-02-09 | 2026-12-20 | moyenne |
| [62] | Cache, origine des modèles, pas de contrôle d'intégrité | [Hugging Face Docs](https://huggingface.co/docs/transformers.js/api/env) | 2026 | 2026-12-20 | moyenne |
| [63] | e5-small int8 = 118 Mo | [Hugging Face](https://huggingface.co/Xenova/multilingual-e5-small/tree/main/onnx) | — | 2026-12-20 | haute |
| [64] | bge-m3 = 568 à 700 Mo | [Hugging Face](https://huggingface.co/onnx-community/bge-m3-ONNX/tree/main/onnx) | — | 2026-12-20 | haute |
| [65] | COOP et COEP pour les threads WASM | [web.dev](https://web.dev/articles/coop-coep) | variée | 2026-12-20 | moyenne |
| [66] | Prompt Guard 2 22M | [Hugging Face](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M) | non datée | 2026-12-20 | moyenne |
| [67] | docling.rs wasm | [docling.rs](https://docling-project.github.io/docling.rs/) | non datée | 2026-12-20 | moyenne |
| [68] | LiteParse wasm | [LlamaIndex](https://developers.llamaindex.ai/liteparse/guides/browser-usage/) | 2026 | 2026-12-20 | moyenne |
| [69] | API Prompt de Chrome | [Chrome for Developers](https://developer.chrome.com/docs/ai/prompt-api) | 2026 | 2026-12-20 | haute |
| [70] | WebLLM | [arXiv](https://arxiv.org/abs/2412.15803) | 2024 | 2026-12-20 | moyenne |
| [71] | Prise en charge de WebGPU | [web.dev](https://web.dev/blog/webgpu-supported-major-browsers) | 2025-11-25 | 2026-12-20 | haute |
| [72] | Quotas de stockage | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria) | 2026 | 2026-12-20 | haute |
| [73] | MiniSearch BM25 | [npm](https://npmjs.com/package/minisearch) | non datée | 2026-12-20 | moyenne |
| [74] | gpt-tokenizer | [GitHub](https://raw.githubusercontent.com/niieani/gpt-tokenizer/main/README.md) | 2026 | 2026-12-20 | moyenne |
| [75] | Prix de Serverless SQL Database | [Scaleway](https://www.scaleway.com/en/pricing/managed-databases/#serverless-sql-database) | non datée | 2026-12-20 (lu directement) | haute |
| [76] | Réveil d'une base au repos, minimum d'1 vCPU | [Scaleway Docs](https://www.scaleway.com/en/docs/serverless-sql-databases/faq/) | non datée | 2026-12-20 (lu directement) | haute |
| [77] | Prix des API serverless et du déploiement dédié | [Scaleway](https://www.scaleway.com/en/pricing/model-as-a-service/) | non datée | 2026-12-20 (lu directement) | haute |
| [78] | Palier gratuit, hébergement à Paris, compatibilité OpenAI, pas de plafond dur | [Scaleway Docs](https://www.scaleway.com/en/docs/generative-apis/faq/) | non datée | 2026-12-20 (lu directement) | haute |
| [79] | Zero Data Retention, exception de deux semaines | [Scaleway Docs](https://www.scaleway.com/en/docs/generative-apis/security/data-privacy/) | revue 2025-10-03 | 2026-12-20 (lu directement) | haute |

## Carte de péremption

Les affirmations qui vieillissent le plus vite, avec leur date de relecture :

| Classe | Fenêtre | Affirmations | À relire avant le |
|---|---|---|---|
| Prix | 3 mois | [1] [3] [4] [7] [13] [19] [22] [24] | **2027-01-01** pour Scaleway (hausse annoncée [5]), 2027-03-20 pour les autres |
| Versions | 1 mois | [25] [32] [50] [61] | 2027-01-20 |
| Offres et plafonds des fournisseurs | 3 mois | [39] à [49] | 2027-03-20 |
| Navigateurs | 6 mois | [69] [71] | 2027-06-20 |
| Juridique (CNIL, OWASP) | 2 ans | [33] à [38] | 2028-12 |

Relecture la plus proche : **le 1er janvier 2027, prix de Scaleway**. Ce rapport de choix est à rafraîchir s'il a plus de deux trimestres quand on s'en sert.
