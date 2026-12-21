# Digest H1 hébergeurs UE (Scaleway, Clever Cloud, OVHcloud) — tour 1

Limites de ce tour : les pages officielles de Scaleway (prix, limites, FAQ, blog) ont répondu 403 à la lecture directe ; la page de prix OVHcloud est tronquée ; la page de prix Clever Cloud n'affiche pas de chiffres. La plupart des chiffres ci-dessous viennent donc de résumés de recherche (qui citent les pages officielles) ou de sites tiers : confiance abaissée, à relire sur la page officielle avant décision. Consulté le 2026-12-20 pour tout le digest.

## Affirmations
| # | Affirmation | Source (titre, URL) | Éditeur | Date | Consulté | Confiance | Classe |
|---|---|---|---|---|---|---|---|
| 1 | Scaleway Serverless Containers : 0,00001 €/vCPU-s au-delà de 200 000 vCPU-s gratuits par compte et par mois ; 0,000002 €/GB-s au-delà de 400 000 GB-s gratuits ; stockage éphémère et trafic entrant/sortant gratuits. | Pricing serverless + FAQ Serverless Containers, https://www.scaleway.com/en/pricing/serverless/ et https://scaleway.com/en/docs/serverless-containers/faq (lus via résumé de recherche, 403 en lecture directe) | Scaleway | non datée | 2026-12-20 | moyenne | prix |
| 2 | Le tarif mémoire des Serverless Containers a doublé (0,000001 → 0,000002 €/GB-s) lors d'une hausse de prix attribuée à la hausse du coût de la RAM ; un forum tiers date cette hausse du 1er juin 2026 (non confirmé par Scaleway). | « A transparent update on Scaleway pricing », https://www.scaleway.com/en/blog/a-transparent-update-on-scaleway-pricing/ | Scaleway | 2026 (date exacte non vérifiée) | 2026-12-20 | moyenne | prix |
| 3 | Scaleway annonce une nouvelle mise à jour ciblée de prix sur certaines lignes du catalogue au 1er janvier 2027 (RAM DDR5 d'entreprise +140 % à +390 %) ; les lignes touchées ne sont pas vérifiées : relire le tableau avant décision. | « Navigating the hardware supercycle… », https://www.scaleway.com/en/blog/navigating-the-hardware-supercycle-and-impact-on-scaleway-pricing/ | Scaleway | 2026 | 2026-12-20 | moyenne | prix |
| 4 | Scaleway Serverless Containers : durée de requête HTTP configurable de 10 s à 60 min (une ancienne page de concepts disait 900 s, probablement périmée) ; scale-to-zero après 15 min d'inactivité ; image conseillée < 1 Go ; échelle minimale possible pour éviter le démarrage à froid. | Containers limitations, https://www.scaleway.com/en/docs/serverless-containers/reference-content/containers-limitations/ (via résumé) | Scaleway | non datée | 2026-12-20 | moyenne | fonction/perf |
| 5 | Affinité de session / SSE sur Serverless Containers : non trouvée. (Le Load Balancer Scaleway propose la stickiness par cookie et un délai serveur par défaut de 300 000 ms, mais c'est un autre produit.) | Configuring load balancer, https://www.scaleway.com/en/docs/network/load-balancer/reference-content/configuring-load-balancer | Scaleway | non datée | 2026-12-20 | basse (pour Serverless Containers) | fonction |
| 6 | Scaleway Managed PostgreSQL DB-DEV-S (2 vCPU, 2 Go) : 0,0156 €/h le nœud principal, soit ≈ 11,4 €/mois (calcul à 730 h, mon estimation) ; HT ; sauvegardes 0,03 €/Go/mois. | Managed databases pricing, https://www.scaleway.com/en/pricing/managed-databases-pricing/ (via résumé) | Scaleway | non datée | 2026-12-20 | moyenne | prix |
| 7 | Scaleway Object Storage : ≈ 0,0146 €/Go/mois (Multi-AZ Standard), ≈ 0,012 €/Go/mois (One Zone-IA) ; 75 Go de sortie gratuits par mois puis 0,01 €/Go (une page italienne donne ≈ 0,016 € : écart non résolu). | Storage pricing, https://scaleway.com/en/pricing/storage (via résumé) | Scaleway | non datée | 2026-12-20 | moyenne | prix |
| 8 | Scaleway : certifié HDS et ISO 27001 ; qualification SecNumCloud non obtenue, offre IaaS/PaaS « en cours de qualification » chez l'ANSSI. | Scaleway SecNumCloud, https://www.scaleway.com/en/security-and-compliance/secnumcloud/ ; ANSSI, https://cyber.gouv.fr/secnumcloud | Scaleway ; ANSSI | non datée | 2026-12-20 | moyenne | juridique |
| 9 | OVHcloud annonce (communiqué du 1er sept. 2026) que SNC Cloud Platform a obtenu la qualification SecNumCloud ; une autre page OVHcloud la dit encore en cours : écart non résolu, à vérifier dans le catalogue ANSSI. Dépend du périmètre : ce n'est pas forcément le Public Cloud standard. | https://corporate.ovhcloud.com/en/newsroom/news/ovhcloud-obtains-secnumcloud-qualification-snc-cloud-platform/ ; https://www.ovhcloud.com/fr/secnumcloud/ | OVHcloud | 2026-09-01 | 2026-12-20 | moyenne | juridique |
| 10 | Clever Cloud : pas de qualification SecNumCloud (d'après un comparatif Qovery, source tierce) ; les charges SecNumCloud passent par une infrastructure partenaire. | https://www.qovery.com/blog/numspot-ovhcloud-scaleway-secnumcloud-sovereign-cloud-comparison | Qovery | non datée | 2026-12-20 | basse | juridique |
| 11 | Clever Cloud Cellar (S3) : tarif unique de 10 € HT par To, stockage et trafic sortant, depuis le 1er décembre 2026 (≈ 0,01 €/Go). | « What's new on Clever Cloud in 2026 », https://www.clever.cloud/blog/company/2026/12/04/whats-new-on-clever-cloud-2026/ | Clever Cloud | 2026-12-04 | 2026-12-20 | haute | prix |
| 12 | Clever Cloud : fournisseur Terraform 3.1 (changelog du 2026-11-10), compatible OpenTofu, publié au registre sous CleverCloud/clevercloud, licence MIT ; commande expérimentale `clever terraform generate` (2026-11-03). | Même blog ; https://www.clever.cloud/product/terraform/ | Clever Cloud | 2026-12-04 | 2026-12-20 | haute | version |
| 13 | Clever Cloud : cinq zones de disponibilité à Paris (ETIX, Telehouse TH3…), HTTP/2 du répartiteur Sōzu pour domaines personnalisés (2026-11-18). Facturation à la seconde, plafond de dépense réglable, crédits d'essai sans carte. | Même blog ; https://clever.cloud/pricing/ | Clever Cloud | 2026-12-04 | 2026-12-20 | haute | fonction |
| 14 | Clever Cloud calcul : 0,00825 €/h par vCPU et 0,0219 €/h par Go de RAM (page de comparaison marketing, notes de bas de page non lues). Soit environ 0,0219×2 + 0,00825×1 ≈ 0,052 €/h pour 1 vCPU + 2 Go ≈ 38 €/mois en continu (mon calcul, non vérifié). | https://www.clever.cloud/clever-cloud-vs-gcp/ (via résumé) | Clever Cloud | non datée | 2026-12-20 | basse | prix |
| 15 | Clever Cloud, tarifs mensuels tiers : flavor XS ≈ 16 €/30 j (1 vCPU), S ≈ 32 €/30 j (2 vCPU), M ≈ 76 €/30 j (4 vCPU) ; PostgreSQL payant le plus petit ≈ 15 €/mois (512 Mio–1 Go de RAM) ; offre DEV gratuite partagée, 256 Mo, sans sauvegarde. | Clever Cloud Review 2026, https://c9group.dev/en/articles/clever-cloud-european-cloud-review | c9group (tiers) | 2026 | 2026-12-20 | basse | prix |
| 16 | Clever Cloud : l'autoscaling des applications est décrit (adaptation continue dans des limites fixées) ; aucune documentation trouvée sur délai maximal de requête, SSE ou affinité de session. | https://clever.cloud/pricing/ | Clever Cloud | non datée | 2026-12-20 | moyenne (autoscaling) / non vérifié (SSE, affinité) | fonction |
| 17 | OVHcloud : fournisseur Terraform/OpenTofu officiel, maintenu par OVHcloud (dépôt github.com/ovh/terraform-provider-ovh). | https://www.ovhcloud.com/en/public-cloud/terraform/ | OVHcloud | non datée | 2026-12-20 | haute | version |
| 18 | OVHcloud Managed PostgreSQL : le blog OVHcloud donne 0,0746 €/h pour DB1-4 après changement de prix (≈ 54 €/mois à 730 h, mon calcul) ; un catalogue tiers donne 54,458 ; offre Essential B3-8 à 143,15 €/mois selon un comparatif tiers. Plan le plus petit et prix actuel non confirmés. | https://blog.ovhcloud.com/en/posts/pricing-evolution-of-public-cloud-bare-metal-and-vps-at-ovhcloud/ ; https://pricelist.ovh/ ; https://dev.to/moveinfra-eu/same-setup-seven-clouds-server-and-database-prices-compared-lep | OVHcloud ; tiers | 2026 | 2026-12-20 | basse | prix |
| 19 | OVHcloud Object Storage : sortie réputée gratuite (une revue tierce) ; prix au Go ≈ 0,012 $ (page officielle tronquée, chiffre exact non vérifié). AI Deploy ≈ 0,04 $/h selon un agrégateur (non vérifié). | https://www.ovhcloud.com/en-ie/public-cloud/prices/ ; https://c9group.dev/en/articles/ovhcloud-european-cloud-review | OVHcloud ; tiers | 2026 | 2026-12-20 | basse | prix |
| 20 | OVHcloud Managed Kubernetes : doc officielle sur l'affinité de session avec Nginx Ingress ; Load Balancer OVHcloud avec stickiness. Aucun délai SSE vérifié. | https://docs.ovhcloud.com/fr/guides/public-cloud/containers-orchestration/managed-kubernetes/sticky-session-nginx-ingress | OVHcloud | non datée | 2026-12-20 | moyenne | fonction |
| 21 | Scaleway : fournisseur Terraform, présenté par HashiCorp comme partenaire ; statut « officiel » et espace de noms non confirmés ici. | https://www.hashicorp.com/partners/tech/scaleway | HashiCorp | non datée | 2026-12-20 | basse | version |

## Estimations de coût mensuel (hors LLM) — hypothèses et calcul
Hypothèses communes : 1 vCPU + 2 Go par instance ; 100 utilisateurs = 4 journées de 7 h = 28 h/mois = 100 800 s ; sauvegardes et stockage objet négligeables (< 5 Go) ; HT ; chiffres des lignes 1, 6, 14, 15, 18 (confiance moyenne à basse).

**Scaleway (Serverless Containers + DB-DEV-S ≈ 11,4 €)**
- 10 utilisateurs, échelle à zéro : usage ≪ paliers gratuits → conteneur ≈ 0 € ; total ≈ 12–15 € (la base domine). Avec une instance toujours allumée (échelle minimale 1, 2,63 M s) : vCPU (2,63 M − 0,2 M) × 1e-5 ≈ 24 € ; mémoire 2×2,63 M = 5,26 M GB-s, moins 0,4 M, × 2e-6 ≈ 10 € ; total ≈ 46 €.
- 100 utilisateurs : 3 instances pendant 28 h = 302 400 vCPU-s → (302 400 − 200 000) × 1e-5 ≈ 1 € ; mémoire 604 800 GB-s → (604 800 − 400 000) × 2e-6 ≈ 0,4 € ; total ≈ 13–15 € (base incluse). Hypothèse « 3 instances suffisent à 100 flux simultanés » non vérifiée, et l'affinité de session sur plusieurs instances n'est pas établie (ligne 5).
- 1 000 utilisateurs (public, diffus) : 2 instances toujours allumées ≈ 2×34 ≈ 70 € + base ≈ 12–25 € → ≈ 85–100 € (ordre de grandeur, dépend du trafic).

**Clever Cloud (flavor S ≈ 32 €/mois + PostgreSQL payant ≈ 15 €)**
- 10 : une instance XS ou S allumée en continu ≈ 16–32 € + base 15 € (ou DEV gratuite) ≈ 31–47 €.
- 100 : facturation à la seconde avec autoscaling : base S ≈ 32 € + 2 instances supplémentaires 28 h × 0,052 €/h ≈ 3 € + base 15 € ≈ 50 €.
- 1 000 : 2–3 instances S/M continues ≈ 64–150 € + base ≈ 15–40 € ≈ 80–190 €.
- Cellar : 10 €/To, soit ≈ 0,05 € pour 5 Go.

**OVHcloud** : trop peu de prix fiables pour chiffrer ; ordre de grandeur indicatif seulement : base gérée DB1-4 ≈ 54 €/mois (ligne 18, basse confiance) + instance ou Kubernetes (prix non lus) → probablement ≥ 70–100 € par palier à une instance continue. Non vérifié.

## Pistes à creuser
- Lire à la main (navigateur) les pages de prix et de limites Scaleway (blocage 403 aux outils) : prix du tableau 2027, limite de requête, affinité et SSE sur Serverless Containers (sinon Kapsule ou instance + Load Balancer avec cookie).
- Clever Cloud : documentation Sōzu/répartiteur (délai d'inactivité, SSE, cookie d'affinité) et calculateur de prix en ligne pour les flavors réels.
- OVHcloud : page de prix complète, Managed Databases le plus petit plan, AI Deploy (conteneur HTTP, délais), périmètre exact de SNC Cloud Platform (ANSSI).
- Statut Terraform Scaleway (registre : scaleway/scaleway, supposé officiel, non vérifié).
- CLOUD Act : déclarations propres de chaque hébergeur (aucune lue directement ce tour).
- Retours d'expérience ≤ 12 mois et pannes : status pages, forums.

## Cherché sans trouver
- Pages officielles Scaleway lisibles directement (403) ; démarrage à froid chiffré en secondes ; affinité de session sur Serverless Containers ; plafond d'inactivité SSE.
- Délai maximal de requête et SSE chez Clever Cloud ; affinité de session chez Clever Cloud.
- Prix actuels et fiables OVHcloud (instances, Postgres le plus petit, Object Storage au Go, AI Deploy).
- Tarifs Secret Manager et Cockpit/journaux (prix, rétention) pour les trois hébergeurs.
- Retours d'expérience récents sur simplicité ou pannes.
- Déclarations des hébergeurs sur le CLOUD Act (Scaleway, OVHcloud, Clever Cloud) lues à la source.
