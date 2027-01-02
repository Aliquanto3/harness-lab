# Consolidation des audits externes de HarnessLab, 2026-12-19

## 1. En-tête

- **Version auditée** : `main` à `7d9ed253` (2.3.1), la même pour les quatre rapports.
- **Rapports consolidés** (dossier `docs/audit-externe/rapports/`, liste relevée à 12 h 49) :

  | Rapport | Agent et modèle | Famille | Mode d'exploration | Constats | Idées |
  |---|---|---|---|---|---|
  | `antigravity-gemini-helium-xhigh-2026-12-19.md` | Antigravity, Gemini Helium | Google (G) | Application en direct, faux modèle | 56 | 21 |
  | `codex-gpt-6-2026-12-19.md` | Codex, GPT-6 | OpenAI (O) | Code et captures (le navigateur n'a pas joint l'application) | 8 | 4 |
  | `mistral-vibe-mistral-large-4-0-2026-12-19.md` | Mistral Vibe, Mistral Large 4.0 | Mistral (M) | Application pilotée par son API, sans vision | 47 | 22 |
  | `claude-code-fable-5-2-2026-12-19.md` | Claude Code, Claude Fable 5.2 | Anthropic | Application en direct, faux modèle | 85 | 23 |

- **Décompte des familles** : trois familles externes (G, O, M). Le rapport Claude vient de la même famille que le concepteur : il est noté « + int. » (contrôle interne) et n'entre pas dans le chiffre.
- Les quatre rapports sont complets (chacun se termine par sa section 7). Le dernier a été écrit à 12 h 46. Un rapport arrivé plus tard n'est pas pris en compte ici.
- **Comment j'ai vérifié** :
  - dans le code et les contenus, par recherche ciblée et lecture des lignes citées ;
  - dans l'application lancée avec le faux modèle (`tools/e2e/stack.py`, « Faux fournisseur (e2e) »), à 1280 × 720, 1366 × 768 et 1440 × 900, en thème sombre et en français : pages Modèles, Harnais (scénario « LLM nu » joué, « Évaluer l'agent », Journal, Glossaire), Sécurité, RAG (Construire et Évaluer) ;
  - pour les contrastes, par calcul sur les couleurs de `tokens.css`.

  Je n'ai jugé aucun constat sur une capture seule : les captures de `tools/e2e/screenshots/` sont presque toutes anciennes.
- **Décisions déjà prises, consultées** : PRD (`_bmad-output/planning-artifacts/prds/…/prd.md`), UX (`…/ux-designs/…/EXPERIENCE.md`, `DESIGN.md`), propositions de changement (`sprint-change-proposal-*.md`), `deferred-work.md`, `docs/`, commentaires de décision dans le code.

### Légende des tableaux

- **Familles** : nombre de familles externes qui relèvent le point, avec leurs lettres. « + int. » : le rapport Claude le relève aussi.
- **État** :
  - **vérifié** : je l'ai constaté moi-même ;
  - **en partie** : une partie seulement est confirmée ;
  - **infirmé** : je n'ai pas pu le reproduire, ou c'est faux ;
  - **non vérifiable** : je n'avais pas le moyen de le contrôler (vrai modèle, lecteur d'écran, source externe non lue).
- **Gravité** : celle que je retiens après vérification. Elle peut différer de celle des rapports.
- **ID d'origine** : les identifiants des rapports, tels quels (`antigravity-NN`, `codex-NN`, `MV-NN` ou `MN-NN`, `claude-code-NN`).

---

## 2. Synthèse

Les quatre rapports disent la même chose sur l'essentiel : **HarnessLab explique bien ce qu'il montre, mais il ne dit pas à l'apprenant quoi faire**. Le parcours repose sur le formateur.

Les points relevés par les trois familles externes :

- la consigne du scénario, cachée derrière le petit « i » (H-01) ;
- les cinq sous-onglets RAG au même niveau, sans chemin conseillé (R-01) ;
- l'atelier MCP, figé sur l'ancienne poignée de main sans dater la version (P-01) ;
- l'AI Act et l'OWASP absents de la page Sécurité (S-08) ;
- A2A, la coordination entre agents, absent (E-01) ;
- la documentation périmée (D-01) ;
- les captures de référence périmées (K-15).

Viennent ensuite, à deux familles :

- les notes internes de développement visibles par l'apprenant (K-01) ;
- les garde-fous qu'aucun scénario ne montre (H-08) ;
- les raisons des boutons grisés, lisibles au survol seulement (K-02) ;
- le mode projection absent de quatre pages (K-03) ;
- la couleur or qui veut dire à la fois « OK » et « avertissement » (K-05) ;
- le glossaire peu relié aux scénarios (K-12) ;
- l'accueil absent de la page Modèles (Mo-01).

Sur 74 constats retenus, 73 se vérifient en tout ou en partie ; un seul n'a pas pu être revu (R-07). Deux affirmations des rapports sont infirmées (§ 4) : le débordement d'« Évaluer l'agent » à 1440 px, et celle de Mistral selon laquelle aucun contraste n'est sous 4,5:1.

**Ce que les quatre rapports demandent de garder** :

- le cycle d'un outil dans Orchestration ;
- l'expérience « éteindre la brique, rejouer, comparer » ;
- la frontière du poste toujours visible ;
- l'honnêteté sur les limites (12 limites, « Démonstration, pas un banc ») ;
- l'atelier LLM et l'analogie du restaurant pour MCP ;
- la discipline des couleurs par jetons ;
- les messages d'erreur du fournisseur (ce qui se passe, que faire).

La première décision à prendre conditionne une bonne part du reste : **le public visé** (décision 1).

**Décisions prises le 2026-12-19** (§ 8) : Anaël retient toutes les recommandations, sauf la 9. Le serveur partagé est prévu, mais reporté après les lots A à H et sorti du correct-course immédiat.

---

## 3. Constats retenus

### 3.1 Commun à toutes les pages

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| K-01 | Des notes internes de développement s'affichent à l'apprenant, en français, en anglais et en allemand : « story 10/12/19b », « AD-4/8/9/13/14 », « CAP-6 », « NFR-1 », « voir la story suivante », « /agent-cost-kit:mesurer-couts », « tools/eval/measure_cases.py », « à enregistrer avec Granite 4.0 Micro et Mistral Small ». | pédagogie · majeur | antigravity-01, MV-04 (partie), MV-21, claude-code-07 (partie), claude-code-71 | 2 (G, M) + int. | **vérifié** : environ 25 lignes visibles en français (`messages.yaml:193, 459, 536, 800, 1739, 1743, 1758` ; `rag_attack.yaml:62, 145` ; `rag_erasure.yaml:199, 215, 216` ; `rag_sheets.yaml:16-17` ; `scenarios.yaml:371, 432, 528, 583` ; `bricks/guardrails.yaml:18`), les mêmes en EN et DE ; « à enregistrer avec Granite… » vu en direct sur RAG/Évaluer. | B |
| K-02 | La raison d'une option grisée n'est donnée qu'en infobulle, sur un bouton désactivé : hors d'atteinte au clavier, au tactile et au lecteur d'écran (Langue, Rejouer, Compacter, Vider le cache, Comparer, Scénario, Changer de modèle, Lancer dans RAG…). L'atelier MCP a déjà la bonne solution : bouton grisé mais atteignable, raison écrite à côté. | clarté · majeur | antigravity-23, MV-15, MV-29, MV-30, MV-44, claude-code-18 | 2 (G, M) + int. | **vérifié** : `site-nav.js:79-84` (langue : désactivée, raison dans `title`) ; `app.js:1440`. La correction applique une règle UX déjà posée : « information au seul survol bannie » (`_bmad-output/specs/spec-harness-lab-v1-1-vague-2/ux/.memlog.md:8`). | D |
| K-03 | Le mode projection (textes agrandis pour la salle) n'existe que sur Harnais et MCP. LLM, RAG, Sécurité et Modèles ne le proposent pas. | esthétique · majeur | antigravity-22, MV-11, claude-code-25 | 2 (G, M) + int. | **vérifié** : bouton présent dans `index.html` et `mcp.html` seulement ; `initProjection` appelé dans `app.js:7331` et `mcp.js:2601`. Le test `tests/test_web_app.py:120` fige ce périmètre (lot 4 du 2026-10-04) : un choix de livraison, pas une exclusion décidée. | C |
| K-04 | Contraste : le texte secondaire est juste sous le seuil de lisibilité en thème clair. Les bordures de volets et de cartes sont très pâles. En sombre, un volet se distingue à peine du fond. | esthétique · mineur | antigravity-46, MV-37, claude-code-62 | 2 (G, M) + int. | **vérifié** par calcul : texte secondaire `#6E7886` sur `#F6F8FB` = 4,21:1 (minimum 4,5) ; bordure `#CED5DF` sur blanc = 1,48:1 (3 recommandé) ; sombre, volet sur fond = 1,08:1. | C |
| K-05 | Une même teinte or signifie « OK / réussi / risque faible / Autoriser » et ressemble presque à l'orange pâle de l'avertissement. Un contrôle en avertissement passe pour réussi. | esthétique · majeur | antigravity-07, MV-14, claude-code-28 | 2 (G, M) + int. | **vérifié** : fonds « ok » et « avertissement » à 1,03:1 en clair, 1,11:1 en sombre (`diagnostic.html:37-38`). Vient de `DESIGN.md:815` (`ok-background: accent-soft`) et de la charte générique v2.1 : voir décision 3. | C |
| K-06 | Les pictogrammes mélangent les émojis du système, qui changent selon l'ordinateur, des symboles Unicode et des icônes au trait. Les lecteurs d'écran lisent les émojis à voix haute (« 🛠️ Modèles »). | esthétique · mineur | antigravity-40, antigravity-41, MV-38, claude-code-64 | 2 (G, M) + int. | **vérifié** : « 🛠️ Modèles » dans la barre commune, vu en direct. Va dans le sens de la règle UX « pas d'emoji » (même memlog). | C |
| K-07 | Les boutons désactivés sont à 40 % d'opacité : projetés, ils disparaissent. | esthétique · mineur | antigravity-56 (partie), claude-code-63 | 1 (G) + int. | **vérifié** : `app.css:2268, 2445, 2651, 4586`. | C |
| K-08 | Les panneaux flottants se superposent : ouvrir le Glossaire laisse le Journal ouvert par-dessus son en-tête, ce qui masque la recherche et le bouton « Fermer ». | clarté · majeur | antigravity-06, claude-code-83 (partie) | 1 (G) + int. | **vérifié** en direct à 1440 × 900. | D |
| K-09 | Aucune page n'a de lien d'évitement « Aller au contenu » : au clavier, il faut traverser toute la barre commune à chaque page. | clarté · mineur | antigravity-21, claude-code-103 (idée) | 1 (G) + int. | **vérifié** : aucune des six pages. | D |
| K-10 | Le mot « Journal » désigne trois contenus. Le lien « Tout le journal » mène à la page Sécurité, qui promet « Tous les événements de la séance » mais ne garde que les décisions sur les outils et les verdicts des garde-fous. Juste après un blocage par le hook H1, elle affiche « bloqué : 0 ». | clarté · majeur | MV-16, claude-code-22 | 1 (M) + int. | **vérifié** : `ui.yaml:160` et `:2195` ; `mcp/security_log.py:1-4` n'enregistre que l'autorisation des outils MCP et les garde-fous, pas les hooks. | D |
| K-11 | Un même objet porte plusieurs noms : « Atelier RAG » et « Atelier recherche documentaire » ; « Harnais » et « page d'accueil » ; « Comparer » pour trois actions différentes ; « plafond » pour les appels et pour la dépense. | clarté · mineur | MV-27, claude-code-50 | 1 (M) + int. | **vérifié** : titre de `/rag` et lien « RAG » ; `ui.yaml:2163` (« page d'accueil ») ; trois boutons « Comparer ». | B |
| K-12 | Le glossaire est peu relié : aucun lien vers lui dans les modules 1 à 8 ni sur les cartes de briques. Il manque des termes (LLM nu, brique, MRR, rappel@k, top-k, BM25, JSON-RPC, OAuth). Les définitions sont denses, sans analogie. | pédagogie · majeur | antigravity-18, MV-05, claude-code-45 | 2 (G, M) + int. | **vérifié** : les 17 liens de `scenarios.yaml` commencent à la ligne 545 (module 9) ; aucun dans `content/bricks/` ; 62 termes, aucun pour ceux cités. | E |
| K-13 | Les composants varient d'une page à l'autre : deux gabarits de boutons, deux styles d'onglets (RAG, MCP), quatre largeurs de page, pas de survol sur les boutons secondaires, styles écrits dans les pages Sécurité et Modèles, 14 tailles de police fixées en dur dans l'atelier LLM. | esthétique · mineur | MV-12, MV-31 à MV-36, MV-39, antigravity-56 (partie), claude-code-83 | 2 (G, M) + int. | **en partie** : styles en ligne confirmés (78 lignes dans `security.html`, 95 dans `diagnostic.html`), 14 tailles en dur dans `llm.css` ; le reste, relevé par Mistral seul, non recompté. | C |
| K-14 | La page Sécurité fait défiler en douceur sans tenir compte du réglage « réduire les animations » du poste. | clarté · mineur | antigravity-47 | 1 (G) | **en partie** : `security.js:60`. Le reste du constat est **infirmé** : le fil réseau du schéma s'arrête bien quand on réduit les animations (`pages.css:1656`). | D |
| K-15 | Les captures de référence (`tools/e2e/screenshots/`) sont presque toutes anciennes (marque WaveStack, palette violette). Un audit fondé sur elles juge une interface périmée. | outillage · mineur | MV-47, claude-code-61 ; limite signalée aussi par codex et antigravity | 3 (G, O, M) + int. | **vérifié** par les quatre rapports (antigravity : 15 captures du jour sur 155). | B |
| K-16 | Petites finitions : le lien « Modèles » est le seul de la barre sans infobulle ; aucune page n'a de description ; changer de langue depuis RAG renvoie à des boutons d'une autre page. | clarté · cosmétique | MV-28, MV-46, claude-code-56 | 1 (M) + int. | **vérifié** pour l'infobulle et la description (aucune) ; le renvoi de langue non revu. | B |

### 3.2 Harnais

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| H-01 | La consigne du scénario, qui est la leçon, est cachée derrière un petit « i » à côté de « Vue humain ». Au changement de scénario, seuls les prompts suggérés apparaissent : l'apprenant seul ne sait pas qu'il doit éteindre une brique, rejouer ou ouvrir « Comparer ». | pédagogie · majeur (bloquant pour antigravity et claude-code) | antigravity-02, codex-01, MV-02, claude-code-01 | **3 (G, O, M)** + int. | **vérifié** en direct (« LLM nu », 1440 × 900) et dans `app.js:3225-3300`. Va contre une décision UX : `EXPERIENCE.md:169` a choisi cette bulle « pour ne prendre aucune place à la conversation », à la place du bloc replié de la story 22. Voir décision 2. | A |
| H-02 | Aucun point d'entrée : l'état vide dit « Envoyez un message », le sélecteur de scénario démarre vide, en bas, parmi les réglages. Environ 65 commandes visibles à la fois. | pédagogie · majeur | MV-01, MV-03, claude-code-02 | 1 (M) + int. | **vérifié** en direct. Une carte d'accueil devra rester intégrée à la page, sans fenêtre par-dessus : la règle UX dit « aucune modale sur la zone de démo » (même memlog). | A |
| H-03 | Le texte vide de la Vue humain est celui de Contexte LLM : « le contexte envoyé au modèle apparaîtra ici ». | clarté · mineur | antigravity-38, MV-01 (preuve), claude-code-55 | 2 (G, M) + int. | **vérifié** : `ui.yaml:321`, utilisé par `app.js:1169` ; vu en direct. | A |
| H-04 | L'en-tête de la Vue humain empile cinq boutons, coupés à 1280 et à 1440 px. À 1280 × 720, la conversation tombe à une centaine de pixels : on voit le prompt, pas la réponse. | esthétique · majeur (bloquant pour claude-code) | codex-02, antigravity-09, claude-code-03 | 2 (G, O) + int. | **vérifié** en direct en français à 1280 × 720 et 1440 × 900 ; allemand non revu. | C |
| H-05 | La barre du bas se tronque : le scénario devient « Choisir », le modèle « harnes… », « Changer de modèle… » devient « Changer de » ou « Change », « Évaluer l'agent » se réduit à « ✓ ». | esthétique · majeur | antigravity-08, claude-code-23 | 1 (G) + int. | **vérifié** en direct à 1280 × 720 et 1440 × 900. À rapprocher du suivi ouvert `deferred-work.md:970` : aucune mesure sous 1280 px. | C |
| H-06 | En projection, la bande du schéma garde une hauteur fixe (320 px), quelle que soit la hauteur de l'écran ; sur un vidéoprojecteur 1280 × 720, les quatre volets deviennent illisibles. | esthétique · majeur | MV-10, claude-code-04 | 1 (M) + int. | **en partie** : code vérifié (`tokens.css:135`, `pages.css:2195`, aucune règle selon la hauteur) ; rendu projeté non revu en direct. | C |
| H-07 | Le début du module 1 accroche : « Raisonnement », en 2e position, est souvent indisponible puis éteint ensuite ; « Mémoire globale » fait appeler un outil avant le module Outils ; « agent » et « harnais » ne sont définis qu'au module 9. | pédagogie · majeur | antigravity-16, claude-code-09, claude-code-11 ; Mistral juge ce pli « assumé » (§ 5.2) ; codex juge l'ordre bon | 2 (G, M) + int. | **vérifié** : ordre de `scenarios.yaml` (l. 70 à 140) ; consigne l. 127-129 ; carte Raisonnement « Indisponible » en direct (faux fournisseur). Ne contredit pas `docs/guide.md:94-100`, qui éteint volontairement le raisonnement après le module 1. | E |
| H-08 | Aucun scénario n'allume la brique Garde-fous, ne montre une injection par un document lu, ni la confirmation humaine avant un outil (H5). La sécurité n'est vécue que par le hook H1 et le scénario SOC. | pédagogie · majeur | antigravity-16, MV-06, claude-code-10 | 2 (G, M) + int. | **vérifié** : ni la brique `guardrails` ni H5 dans `scenarios.yaml` ; la carte de validation existe pourtant (`app.js:5046-5054`). | E |
| H-09 | Aucun pont entre le programme et les ateliers LLM, RAG, MCP et la page Sécurité. « LLM nu » ne renvoie pas à l'atelier LLM. | pédagogie · majeur | MV-07, claude-code-05, claude-code-06, antigravity § 5 | 2 (G, M) + int. | **vérifié** : aucune mention d'un atelier ni d'un onglet dans `scenarios.yaml`. | A |
| H-10 | Les consignes font 100 à 250 mots. Elles mêlent la voix de l'apprenant, celle du formateur (« Prévenez l'auditoire… ») et des termes de concepteur (« exception AD-9 », « octet pour octet »). | pédagogie · majeur | MV-04, claude-code-07, antigravity-56 (partie), antigravity-idea-08 | 2 (G, M) + int. | **vérifié** : `scenarios.yaml:226, 371, 528, 583, 596-644`. | E |
| H-11 | Le public « enfant de 12 ans accompagné » n'a aucun contenu à lui : les exemples sont adultes (RH, SOC, IAM). Le skill « Explication pour un enfant de 10 ans » existe mais aucun scénario ne l'utilise. | pédagogie · majeur | MV-08, antigravity-48, claude-code-93 (idée) | 2 (G, M) + int. | **vérifié** : `content/skills/explain_like_ten/` existe, aucune occurrence dans `scenarios.yaml`. Dépend de la décision 1. | E |
| H-12 | Le scénario « Lire un bilan d'agent-cost-kit » (outil de développeur de l'auteur) est au même niveau que le tronc commun ; le module Cache a cinq scénarios. | pédagogie · mineur | claude-code-43, antigravity § 5, MV-04 (partie) | 2 (G, M) + int. | **vérifié** : `scenarios.yaml:514-536`. | E |
| H-13 | « Réinitialiser » (collé à « Changer de modèle »), « Vider la conversation » et « Rétablir le prompt par défaut » effacent d'un clic, sans confirmation ni annulation. | clarté · majeur | antigravity-25, claude-code-20 | 1 (G) + int. | **vérifié** : `app.js:7365`, `:7377`, le clic lance l'action directement. Une fenêtre par-dessus irait contre « aucune modale sur la zone de démo » : préférer une confirmation dans la page ou un bandeau « Annuler » de 10 secondes. | D |
| H-14 | Dans la carte de validation humaine, « Autoriser » est le bouton mis en avant, et « Autoriser et ne plus demander » est juste à côté : le choix qui laisse partir des données est le plus facile. | clarté · majeur | claude-code-21 | 0 + int. | **vérifié** : `app.js:5048-5050`. | D |
| H-15 | Des consignes et messages envoient au mauvais endroit : « Évaluer l'agent (barre du haut) », « le sélecteur de modèle de la barre haute ». Ces commandes sont en bas. Même erreur en EN et DE. La barre du bas est d'ailleurs balisée comme un en-tête de page. | clarté · majeur | antigravity-26, MV-19, claude-code-19 | 2 (G, M) + int. | **vérifié** : `scenarios.yaml:598` ; `messages.yaml:208, 219, 2012` ; `index.html:279`. Nuance : `scenarios.yaml:520`, cité par claude-code, parle de « Dépense », qui est bien en haut. | B |
| H-16 | Les tiroirs « Modifier le prompt » et « Mémoire » se disent modaux, mais seul le panneau des briques est neutralisé : la touche Tab sort du tiroir. Les boutons « Mode focus » portent tous le même nom pour un lecteur d'écran. | clarté · mineur | antigravity-24, antigravity-27, claude-code-58 (même défaut sur LLM) | 1 (G) + int. | **vérifié** : `index.html:118, 134` ; `app.js:1824` ; `index.html:110, 192`. | D |
| H-17 | Dès le premier tour, Contexte LLM montre du texte technique brut : « Gabarit de conversation · hors brique », un corps JSON, « Appel t1.main.c1 ». « Hors brique » n'est expliqué nulle part. | pédagogie · majeur | claude-code-08, claude-code-82 | 0 + int. | **vérifié** en direct avec le faux fournisseur cloud ; avec un modèle local, le gabarit est du texte, non revu. | E |
| H-18 | Le panneau des briques a une barre de défilement horizontale inutile et coupe ses textes. Les numéros de volets passent de 1 à 4 quand « Évaluer l'agent » est ouvert. | esthétique · mineur | claude-code-66, claude-code-29 | 0 + int. | **vérifié** en direct. | C |

### 3.3 LLM

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| L-01 | Les encadrés « Les questions que vous vous posez » sont de simples puces, sans réponse attachée. Claude cite au contraire ces encadrés comme un point fort. | pédagogie · mineur | antigravity-20 | 1 (G) | **en partie** : `llm.js:233-236` rend des puces sans réponse ; je n'ai pas vérifié si la section y répond plus bas. | F |
| L-02 | Titres en anglais et en majuscules (INPUT, TRANSFORMATION, OUTPUT), quatre réglages de tirage d'emblée alors que la température suffit pour débuter, faute d'accord « 1 autres candidats ». | pédagogie · mineur | claude-code-47, antigravity-43 | 1 (G) + int. | **en partie** : accord vérifié (`llm_lab.yaml:514`) ; titres non revus en direct. | F |
| L-03 | « À 0, le modèle prend toujours le token le plus probable (réponse identique à chaque fois) » : vrai en local, pas garanti chez un fournisseur cloud. | état de l'art · mineur | claude-code-73 | 0 + int. | **vérifié** : `llm_lab.yaml:389-392`. | B |

### 3.4 RAG

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| R-01 | Les cinq sous-onglets (Construire, Comparer, Évaluer, Attaquer, Fiches) sont au même niveau, sans ordre conseillé ni infobulle. « Comparer » reste vide sans raccourci vers « Construire ». « Fiches » est une référence, pas une étape. | pédagogie · majeur | codex-03, antigravity-03, MV-09, claude-code-13 | **3 (G, O, M)** + int. | **vérifié** en direct (1366 × 768). | A |
| R-02 | L'introduction est un bloc dense en anglais technique (build, run, chunks, vector store, Dense retrieval, Reranking, Generation, « BUILD · INDEXING ») ; le titre de la page est une longue phrase. | pédagogie · majeur | antigravity-03, MV-22, MV-24, claude-code-12 | 2 (G, M) + int. | **vérifié** en direct. | F |
| R-03 | « Évaluer » s'ouvre sur une liste brute de juges écartés (« écarté : famille inconnue, écarté par prudence ») et des tableaux longs ; « rappel@3 », « MRR », « grammaire GBNF » ne sont pas expliqués. | pédagogie · majeur | antigravity-13, MV-23, claude-code-14 | 2 (G, M) + int. | **vérifié** en direct. | F |
| R-04 | « Attaquer » empile trois démonstrations lourdes (document piégé, effacement, droits d'accès) où se mêlent calculs réels et exemples simulés ; des contrôles bruts du navigateur côtoient les composants de l'application. | pédagogie · majeur | antigravity-14, claude-code-30 | 1 (G) + int. | **en partie** : structure vérifiée (`rag.html:328-425`) ; non revu en direct. | F |
| R-05 | « Fiches » affiche des codes internes d'hypothèses (« H1 (…) : partiellement soutenue », « H12 ») et 38 fiches à plat, sans « par où commencer ». | pédagogie · majeur | antigravity-15, MV-21 | 2 (G, M) | **vérifié** : `rag_sheets.yaml:71-76, 123-128` (34 codes H), `rag_lab.yaml` (27). | F |
| R-06 | Approximations techniques : « Aucun vecteur » pour RAPTOR et GraphRAG sans préciser « dans la version simplifiée de l'atelier » ; similarité « de 0 à 1 » (elle va de −1 à 1) ; Corrective RAG sans la recherche web du papier d'origine ; Cursor rangé parmi les outils qui cherchent par grep plutôt que par embeddings. | état de l'art · mineur | antigravity-29, antigravity-54 (Cursor), antigravity-56 (cosinus), claude-code-75 | 1 (G) + int. | **vérifié** pour les textes : `rag_lab.yaml:573, 586` ; `bricks/rag.yaml:16-18, 57-60` ; `rag_sheets.yaml:600-607` non relu. Faits externes (papiers RAPTOR et GraphRAG, indexation de Cursor) : liens de redirection d'antigravity, **à vérifier**. | B |
| R-07 | Chemins de dossiers temporaires Windows affichés en clair ; GraphRAG en longs tableaux sans schéma ; cadres vides pendant 3 à 4 secondes sans « Chargement… ». | esthétique · mineur | antigravity-37, antigravity-44, claude-code-60 | 1 (G) + int. | **non vérifiable** ici : non revu en direct (index RAG non construit), captures anciennes. | F |

### 3.5 MCP

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| P-01 | L'atelier enseigne la poignée de main (`initialize` puis `initialized`) comme le passage obligé, sans dater la version. La révision du protocole du 2026-07-28 la supprime (chaque requête porte sa version, méthode `server/discover`) et ajoute des nouveautés absentes de l'atelier : tâches longues, demande d'information à l'utilisateur en cours d'appel, schéma de sortie des outils. | état de l'art · majeur | codex-05, antigravity-30, MV-43, claude-code-31, claude-code-42 | **3 (G, O, M)** + int. | **vérifié** côté application : `mcp/connection.py:119` et `mcp/lab.py:671` (`mode="legacy"`), `mcp_lab.yaml:20-25`. Sources datées : spécification MCP 2026-07-28 (codex, consultée le 2026-12-19) ; changelog de la révision (claude-code [S1], relu) ; révision 2025-06-18 pour le schéma de sortie (Mistral, consultée le 2026-12-19). | G |
| P-02 | L'aide dit « Les trois serveurs de la brique MCP… les deux autres sont des services publics » : il y en a quatre, et GitHub n'est pas un service public. Même erreur en EN et DE. | clarté · majeur | MV-18 | 1 (M) | **vérifié** : `mcp_lab.yaml:14-18` ; `mcp/servers.py:23` (quatre serveurs). | B |
| P-03 | Mots coupés en plein milieu et chevauchements dans le schéma et le tableau (« toke/ns », « HarnessLa/b »), surtout en projection ; « Lazy loading » non traduit ; modes de transport (« stdio », « Streamable HTTP ») au premier plan. | esthétique · mineur | antigravity-12, claude-code-26, claude-code-48 | 1 (G) + int. | **en partie** : « Lazy loading » vérifié (`ui.yaml:1766`) ; chevauchements non revus en direct. | F |

### 3.6 Sécurité

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| S-01 | La page parle au consultant : « 12 limites connues, à dire au client ». Le salarié en formation n'a pas de client. | pédagogie · mineur | antigravity-48, MV-25, claude-code-49 | 2 (G, M) + int. | **vérifié** : `ui.yaml:2206`, vu en direct. Le PRD vise bien des consultants (§ 2.1) : dépend de la décision 1. | B |
| S-02 | La limite « L'injection indirecte passe si le détecteur est absent » laisse croire qu'avec Prompt Guard les documents et résultats d'outils sont contrôlés. Or la limite voisine dit que les garde-fous ne lisent que la conversation principale. | état de l'art · majeur | antigravity-32, claude-code-32 ; idée MN-21 | 1 (G) + int. | **vérifié** : `messages.yaml:2332-2339`. | B |
| S-03 | L'atelier RAG annonce « Prompt Guard 2 (86M) », alors que HarnessLab charge la version 22M, choisie pour tenir en mémoire, et plus faible hors de l'anglais. | état de l'art · majeur | antigravity-28, claude-code-32 | 1 (G) + int. | **vérifié** : `rag_attack.yaml:28` contre `guardrails/injection.py:2-8` (décision écrite « 22M, not 86M »). | B |
| S-04 | Les clés d'API cloud (`api_keys.json`) et le jeton Hugging Face (`hf_token.json`) sont aussi stockés en clair, mais la limite n°6 ne cite que le jeton GitHub. | état de l'art · majeur | antigravity-33 | 1 (G) | **vérifié** : `config.py:2056, 2274` ; `messages.yaml:2349-2350` ; `docs/securite.md:153`. Protection par le coffre de Windows sans droits d'administrateur : **à vérifier**. | B |
| S-05 | Textes contradictoires ou faux. Le jeton GitHub est dit « à droits limités » dans la synthèse et « larges » dans les limites. `docs/securite.md` dit que le garde-fou détecte le passeport : il ne le détecte pas. Les chiffres « Llama Guard : 38 % contre 75 % » sont introuvables tels quels. `docs/securite.md` se dit « encore un brouillon ». | état de l'art · mineur | MV-26, MV-41, MV-42, antigravity-54 (Llama Guard), claude-code-74 (brouillon) | 2 (G, M) + int. | **vérifié** : `ui.yaml:2146` contre `messages.yaml:2345-2346` ; `securite.md:116` contre `guardrails/pii.py` (aucune entité passeport) ; `messages.yaml:2330` ; `securite.md:142`. Chiffres Llama Guard : **à vérifier**, deux familles ne les retrouvent pas dans la source de Meta. | B |
| S-06 | La page est un tableau de bord où tout vaut 0 à l'arrivée, et son mode d'emploi est en dernière ligne. Quand un composant manque, la seule issue proposée est une commande de terminal (`uv sync --extra …`), avec des noms de bibliothèques, et un renvoi à une « page d'accueil » qui n'existe pas. | pédagogie · majeur | claude-code-15, claude-code-24, antigravity-39 et antigravity-48 (bibliothèques exposées) | 1 (G) + int. | **vérifié** : compteurs à 0 en direct ; trois commandes `uv sync` dans les textes français ; `ui.yaml:2163`. | E (page), B (messages) |
| S-07 | « Régler dans MCP » et « Télécharger (CSV) » : texte collé en haut du bouton, souligné, bouton hors des cartes ; les cinq cartes d'étapes n'ont pas la même hauteur. | esthétique · mineur | antigravity-04, claude-code-70 | 1 (G) + int. | **vérifié** en direct : le lien est en bloc de 34 px de haut, son texte de 17 px en occupe le haut (`pages.css:649-658`). | C |
| S-08 | La page ne donne ni le calendrier de l'AI Act (Omnibus de juillet 2026, article 4 sur la maîtrise de l'IA par les salariés, article 50 sur la transparence), ni de lien vers l'OWASP (Top 10 LLM, Top 10 des applications agentiques). Les fiches RGPD et AI Act ne renvoient pas aux textes. | état de l'art · majeur | codex-08, antigravity-34, MN-13, MN-14, claude-code-37, claude-code-38 | **3 (G, O, M)** + int. | **vérifié** : aucune occurrence d'« OWASP » dans `content/`, `docs/`, `src/` ; `rag_sheets.yaml:120`. Sources datées : EUR-Lex, version consolidée au 2026-07-27 du règlement 2024/1689 (codex, consultée le 2026-12-19) ; Lewis Silkin, 2026-07-27 (claude-code [S2], source secondaire) ; OWASP Top 10 agentique (claude-code [S3], vu en recherche) ; calendrier de la Commission pour l'article 4 (Mistral, consulté le 2026-12-19). Dates exactes à recouper avec le Journal officiel. **Vérifié en ligne le 2026-12-19** : règlement (UE) 2026/1744 du 8 juillet 2026, publié au JO le 24 juillet, en vigueur le 27 juillet 2026 ; article 4 réécrit (fournisseurs et déployeurs « prennent des mesures » pour la maîtrise de l'IA de leur personnel, sans niveau garanti ; la Commission et les États membres les soutiennent) ; article 50 applicable depuis le 2 août 2026, délai au 2 décembre 2026 pour le marquage (50(2)) des systèmes mis sur le marché avant cette date ; haut risque reporté au 2 décembre 2027 (annexe III) et au 2 août 2028 (annexe I). Sources lues : texte publié sur artificialintelligenceact.eu, regulation-ai.eu (page du 2026-12-07) ; EUR-Lex n'a pas répondu ; version consolidée du règlement 2024/1689 non trouvée. | G |
| S-09 | Il manque la défense par conception, idée clé de 2025-2026 : un agent qui lit du contenu non fiable, accède à des données privées et peut écrire vers l'extérieur est vulnérable (la « trifecta létale ») ; il faut retirer l'un des trois. | état de l'art · majeur | claude-code-36, antigravity-idea-03 et § 5 | 1 (G) + int. | **vérifié** : absent de `content/`, `docs/`, `src/`. Sources : Willison, 2025-06-16 ; Beurer-Kellner et al., 2025-06-10 (claude-code [S11], [S12], vues en recherche : **à vérifier**). | G et E |

### 3.7 Modèles

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| Mo-01 | La page d'arrivée d'un nouveau poste n'a ni phrase d'accueil ni premier geste ; aucun modèle n'est marqué « pour débuter » ; après l'activation, aucun lien vers le Harnais. | pédagogie · majeur | antigravity-19, MV-13, claude-code-17 | 2 (G, M) + int. | **vérifié** en direct : le titre « Modèles » est suivi des « Contrôles » et des filtres. | A |
| Mo-02 | Le plafond de dépense est expliqué par son réglage (« [finops] max_session_usd dans settings.json, HarnessLab arrêté, puis relancé ») plutôt que par son sens. Les prix sont en dollars par million de tokens, sans équivalent concret. Le bilan Dépense emploie « Hors anneau », « Sans optimisation » sans les expliquer, et ne dit pas ce que l'estimation ne compte pas. | pédagogie · majeur | antigravity-19, claude-code-16, claude-code-46, claude-code-81 | 1 (G) + int. | **vérifié** : `ui.yaml:1833` (vu en direct), `:123`, `:155`. | B |
| Mo-03 | Cartes compactes : noms tronqués (« faux-llama-s… ») ; ouvrir une carte réorganise toute la grille. | esthétique · mineur | antigravity-10, claude-code-68 | 1 (G) + int. | **vérifié** en direct à 1280 × 720. | C |
| Mo-04 | Dans l'avertissement « Ce modèle tourne hors de votre poste », le curseur est d'emblée sur « Utiliser ce modèle » : une touche Entrée réflexe envoie hors du poste. La fenêtre est chargée, le fond peu assombri. | clarté · mineur | claude-code-51, claude-code-69, antigravity-42 | 1 (G) + int. | **vérifié** en direct : le focus est sur `cloud-warning-confirm`. | D |
| Mo-05 | Préréglages et prix à mettre à jour : Groq `gpt-oss-120b` à 0,15 et 0,60 $ par million de tokens, relevés le 2026-09-29 ; préréglage Claude sur Haiku 4.5 alors que Haiku 5.5 coûte dix fois moins ; Mistral présenté avec un « hébergement dans l'UE plausible » sur son point d'accès mondial ; EcoLogits 0.11.2. | état de l'art · majeur | claude-code-34, claude-code-35, claude-code-72, claude-code-85 | 0 + int. | **vérifié** côté configuration : `harness-lab.toml:556-562, 455-463, 727-740`. Prix de Haiku 5.5 (0,10 et 0,50 $) confirmé par la grille de prix interne d'Anaël (octobre 2026). Le reste vient des sources de claude-code consultées le 2026-12-19 (GroqCloud [S8], Mistral [S9], PyPI [S18]) : **à vérifier** avant de changer les chiffres. | G |
| Mo-06 | La dépense n'est pas rapportée à une tâche réussie, alors que le FinOps de l'IA recommande le coût par résultat utile. | état de l'art · mineur | codex-07 | 1 (O) | **vérifié** : rien de tel dans le bilan ni dans `docs/guide.md`. Source : FinOps Foundation, AI FinOps Overview (codex, consultée le 2026-12-19). | G |

### 3.8 Documentation et textes de référence

| N° | Constat consolidé | Axe · gravité | ID d'origine | Familles | Vérification | Lot |
|---|---|---|---|---|---|---|
| D-01 | Documentation périmée : `docs/guide.md` annonce l'onglet Fiches « à venir » ; `docs/modeles.md` dit que le cache d'Anthropic « n'est jamais activé », alors qu'il se règle (désactivé, 5 minutes, 1 heure) ; `docs/guide-testeur.md` parle encore de « Diagnostic ». | documentation · mineur (majeur pour le cache) | codex-04, antigravity-52, MV-17 | **3 (G, O, M)** | **vérifié** : `guide.md:383` ; `modeles.md:468-469` contre `harness-lab.toml:400-403` ; `guide-testeur.md:19`. | B |
| D-02 | Glossaire : « Juge LLM… HarnessLab s'en passe », alors que RAG/Évaluer en montre un panel ; « Échantillonnage » oublie min-p. | état de l'art · mineur | claude-code-74 | 0 + int. | **vérifié** : `glossary.yaml:184-186`, `:46-48`. | B |
| D-03 | En allemand, « Garde-fous » reste en français. | clarté · mineur | antigravity-39 | 1 (G) | **vérifié** : `i18n/de/ui.yaml:330, 2111` ; `i18n/de/messages.yaml:298, 309`. | B |
| D-04 | Le chargement à la demande d'un skill est décrit comme le seul fonctionnement possible : placé dans le message système, il casse le cache. Le texte ne dit pas que d'autres harnais le laissent dans l'historique et gardent le cache. | état de l'art · mineur | claude-code-33 | 0 + int. | **en partie** : `bricks/skills.yaml:15-21` et `docs/cache-de-prompt.md:31-34` décrivent le choix de HarnessLab sans le présenter comme un choix ; la brique MCP dit déjà qu'en local la documentation reste dans l'historique. Source : Anthropic, « Tool use with prompt caching » (claude-code [S7]). | G |

### 3.9 Manques par rapport à l'état de l'art (contenus à ajouter)

| N° | Manque | ID d'origine | Familles | Vérification et sources | Lot |
|---|---|---|---|---|---|
| E-01 | **A2A**, la coordination entre agents indépendants, et sa différence avec MCP (agent vers outil). | codex-06, antigravity-35, MN-16, claude-code-76 | **3 (G, O, M)** + int. | **vérifié** absent. Sources : annonce A2A 1.0 (codex, a2a-protocol.org, consultée le 2026-12-19) ; Linux Foundation, 2026-04-09 (claude-code [S4], vue en recherche). Mistral cite encore la v0.3 de juillet 2025 : retenir la 1.0, à confirmer. Le PRD met le « multi-agent collaboratif » en V2 (§ 7.2) : une explication maintenant, une démonstration en V2 (décision 11). | G |
| E-02 | **Sorties structurées** : forcer un format par schéma ou grammaire. La mécanique existe, mais seulement pour le juge RAG. | antigravity-55, MN-15, claude-code-41 | 2 (G, M) + int. | **vérifié** : `models/engine.py:534` ; seule mention pour l'apprenant dans `rag_evaluation.yaml`. Sources de Mistral (OpenAI 08/2024, Anthropic 11/2025, MCP 2025-06-18, consultées le 2026-12-19). | G |
| E-03 | **Traces OpenTelemetry** limitées à l'atelier RAG : la boucle principale de l'agent n'en émet pas. | antigravity-53, claude-code-39 | 1 (G) + int. | **vérifié** : `trace/otel.py:1-14`. Noms exacts des étapes : **à vérifier** (claude-code [S5], vue en recherche). | G |
| E-04 | **Planification** : un agent qui tient une liste de tâches et la coche. | MN-18, claude-code-40 | 1 (M) + int. | **vérifié** absent. Aucune source lue : **à vérifier**. | G |
| E-05 | **Pilotage d'un ordinateur ou d'un navigateur** par l'agent, et son coût en tokens. | antigravity-54, MN-19, claude-code-78 | 2 (G, M) + int. | **vérifié** absent de `content/`. Sources : claude-code [S6], [S17] ; les autres : **à vérifier**. | G |
| E-06 | **Mémoire durable** : contradictions, oubli, mémoire empoisonnée par une injection. La mémoire actuelle est une liste plate (20 entrées de 300 caractères). | antigravity-36, MN-20, claude-code-80 | 2 (G, M) + int. | **vérifié** : `memory.py:27-28`. Réécrire la mémoire globale est un non-objectif du lot du 2026-10-24 (`sprint-change-proposal-2026-10-24-etat-de-l-art-harnais.md:126`). Je retiens donc une fiche et un scénario « mémoire empoisonnée », pas une nouvelle mémoire (voir § 4). | G et E |
| E-07 | **Identité de l'agent** (au nom de qui il agit, avec quels droits, combien de temps) et confiance dans un serveur MCP tiers (registre, version figée). | claude-code-77, antigravity-31 (partie) | 1 (G) + int. | **vérifié** absent. Source : OWASP agentique (claude-code [S3]). | G |
| E-08 | **Choix du modèle selon la tâche et réglage d'effort**, premiers leviers de coût ; comparaison local et cloud. | claude-code-79, MN-17, antigravity-idea-12 | 2 (G, M) + int. | **vérifié** : seulement dans l'atelier RAG et en commentaire de configuration. Le PRD met le routage en V2 (§ 7.2) : une comparaison guidée maintenant, pas de routeur. | G |

---

## 4. Constats écartés, infirmés ou reclassés

| ID d'origine | Constat | Décision | Raison |
|---|---|---|---|
| antigravity-05 | « Évaluer l'agent » fait déborder la page à 1440 × 900. | **infirmé** | Mesuré en direct : largeur de page = largeur de fenêtre (1440 px), le volet tient. |
| MV, points forts | « 215 paires couleur/fond, aucune sous 4,5:1 ». | **infirmé** | Texte secondaire à 4,21:1 en thème clair (K-04). |
| MV, points forts ; antigravity-47 (partie) | « Toutes les animations respectent le mouvement réduit » (Mistral) ; « le fil réseau tourne sans arrêt » (antigravity). | **infirmés tous deux en partie** | Le fil réseau s'arrête en mouvement réduit (`pages.css:1656`) ; le défilement de la page Sécurité, lui, ne teste pas ce réglage (K-14). |
| antigravity-17 | Les prompts suggérés dictent le nom technique des outils, ce qui nuit au naturel. | **écarté en partie** | Décision du 2026-10-24 (`sprint-change-proposal-2026-10-24-etat-de-l-art-harnais.md:61`) : nommer l'outil est voulu, cela illustre l'« échafaudage » qu'un petit modèle demande. L'idée d'un exemple enregistré en secours reste (I-19). |
| claude-code-27 | Les pointillés sont partout et diluent le signal « ça sort du poste ». | **écarté** | Décision de design : `DESIGN.md:629` (`network-border-style: dashed`) met en pointillé tout ce qui passe par le réseau, cartes cloud comprises. À rouvrir seulement avec la décision 3, sur les couleurs. |
| antigravity-54 (partie) | Distinguer conteneur, gVisor et microVM pour l'isolation des outils. | **écarté** | Non-objectif du lot du 2026-10-24 (`…:126` : bacs à sable du système et modes de permission, « un simple rappel suffit ») ; la limite « bac à sable sans isolation » est déjà affichée. |
| antigravity-36, MN-20 | Refaire la mémoire globale (types de mémoire, extraction automatique, expiration). | **écarté pour ce cycle** | Non-objectif du même lot (« La réécriture de la mémoire globale »). Retenu sous forme de fiche et de scénario (E-06). |
| MN-16, codex-06 (démo) ; MN-17 | Démonstration A2A avec deux agents ; routeur de modèles. | **reportés en V2** | PRD § 7.2 : « Multi-agent collaboratif : V2 », « Routage vers des modèles spécialisés : V2 ». L'explication reste retenue (E-01, E-08) ; voir décision 11. |
| antigravity-31 | La politique d'autorisation MCP laisse passer par défaut les outils non nommés des serveurs autres que GitHub. | **reclassé en décision** (décision 10) | Choix écrit dans le code (`mcp/policy.py:78-84` : outils non nommés de data.gouv.fr et Microsoft Learn) ; les quatre serveurs sont fixes et ces deux-là sont en lecture seule. |
| antigravity-51 (partie) | Sur LLM, « Changer de modèle dans l'atelier » pointe vers `/` au lieu de `/diagnostic`. | **écarté** | Le lien mène voulu au sélecteur de modèle de l'Atelier Harnais (barre du bas), comme son texte l'annonce. |
| antigravity-16 (partie) | `scenarios.yaml` affirme à tort que H3 a été montré au module 5. | **reclassé** (commentaire de code) | C'est un commentaire du fichier (`scenarios.yaml:15`), invisible pour l'apprenant. À corriger au passage, sans constat apprenant. |
| MV-40 | L'export OpenTelemetry écrit la clé `content` au lieu de `text`. | **non retenu, à vérifier** | Aucune source relue aujourd'hui ; les exemples des conventions GenAI que je connais utilisent `content` pour une partie texte. Mistral marque lui-même le nom `invoke_workflow` « à vérifier ». |
| antigravity-54 (partie) | Appel à `/api/alpha/decisions` et à `pplx-decider-flash-v1.2`, alors qu'une v1.3 existerait. | **non vérifiable** | Source donnée par un lien de redirection, non lue. |
| claude-code-65 | Le logo ressemble à un bouton de menu. | **non retenu** | Avis de goût, une seule source (interne). Gardé en idée. |
| antigravity-09 (allemand), antigravity-11, antigravity-45, antigravity-49, antigravity-50 ; claude-code-52, -53, -57, -59, -67, -84 ; MV-45 | Troncatures en allemand, menu de modèle coupé, largeur de 511 px, détails d'accessibilité fins (retour du focus, `scope="col"`, annonces, tailles de cibles, légende dans le menu, survol à 40 %, « Inconnue lignes »). | **non vérifiés** | Non rejoués ici. Plausibles et peu coûteux : à reprendre dans la story D3, avec un contrôle au clavier et au lecteur d'écran. |

---

## 5. Idées nouvelles consolidées

| N° | Idée | ID d'origine | Familles | Effort | Lot |
|---|---|---|---|---|---|
| I-01 | **Parcours guidé scripté**, sans modèle, désactivable : il désigne l'élément suivant et avance quand l'état change. C'est la base du « tuteur ». | codex-I1, antigravity § 5 et idea-20, MV § 5.3, claude-code-86 | **3** + int. | M | H |
| I-02 | Parcours courts dans le sélecteur (éclair 45 min, découverte 15 min). | antigravity-idea-01, MV-20, MN-06 | 2 | S à M | H |
| I-03 | Progression sauvegardée : modules faits, prochain module. | MN-01, claude-code-95 | 1 + int. | S | H |
| I-04 | Quiz de fin de module, sans IA. | codex-I4, antigravity-idea-09, MN-03, claude-code-88 | **3** + int. | S à M | H |
| I-05 | « Prédire avant de voir » : une question avant d'envoyer le prompt. | antigravity-idea-09, claude-code-87 | 1 + int. | S | H |
| I-06 | Mode formateur : notes d'animation séparées de la consigne projetée. | codex-I3, antigravity-idea-08, MN-04, claude-code-89 | **3** + int. | M | H |
| I-07 | Export de séance : un mémo sans secret ni conversation complète par défaut. | codex-I3, antigravity-idea-10, MN-05, claude-code-94 | **3** + int. | S à M | H (décision 8) |
| I-08 | Dictée vocale entièrement locale. | codex-I2, antigravity-idea-21, MV § 5.4, claude-code § 5 | **3** + int. | M à L | H (décision 5) |
| I-09 | Exemples familiers (recettes, club, bibliothèque), scénario « Expliquer simplement », voire un palier « Français simple ». | antigravity-idea-02, MN-02, claude-code-93 | 2 + int. | S (scénario) à L (palier) | E (décision 1) |
| I-10 | Mode découverte : les volets s'ouvrent au rythme du parcours. | MN-10, antigravity-idea-20 | 2 | M | C |
| I-11 | Scénario « Trio létal » : données privées, document piégé, sortie bloquée. | antigravity-idea-03, claude-code-36 | 1 + int. | S | E |
| I-12 | Comparateur MCP 2025 et 2026-07-28 ; simulation d'une description d'outil modifiée en silence. | antigravity-idea-14, claude-code-105 | 1 + int. | M | G |
| I-13 | Démonstration des sorties structurées. | antigravity-idea-15, MN-15, claude-code-41 | 2 + int. | M | G |
| I-14 | Carte OWASP, frise de l'AI Act, fiche « article 4 ». | antigravity-idea-17, MN-13, MN-14, codex-08 | **3** | S | G |
| I-15 | Défis « Trouve la faille » et « Brique mystère ». | antigravity-idea-11, claude-code-90 | 1 + int. | S à M | E |
| I-16 | Aide-mémoire des raccourcis clavier. | antigravity-idea-18, MN-08, claude-code-103 | 2 + int. | S | D |
| I-17 | Un jeu de 12 pictogrammes au trait, un par brique. | MN-12, antigravity-41, claude-code-98 | 2 + int. | M | C |
| I-18 | Mode « scène » en projection (un volet géant et une mini-carte), thème « salle » à fort contraste. | claude-code-97, claude-code-101, MN-11 | 1 + int. | M | C |
| I-19 | Secours « Voir un exemple enregistré », clairement marqué, quand le petit modèle échoue. | antigravity-idea-06 | 1 | M | E |
| I-20 | Flèches « scénario précédent / suivant ». | antigravity-idea-07 | 1 | S | A |
| I-21 | Carte du harnais vide au départ, qui se remplit brique après brique. | claude-code-92 | int. | M | E |
| I-22 | Repère « léger / moyen / lourd » selon la mémoire libre du poste. | antigravity-idea-13 | 1 | S | C |
| I-23 | « Qu'est-ce que c'est ? » sur tout libellé technique, relié au glossaire. | MN-07 | 1 | M | E |
| I-24 | Sous-navigation par ancres dans Construire et Attaquer. | antigravity-idea-19 | 1 | S | F |
| I-25 | Rejouer pas à pas deux exécutions côte à côte dans Comparer. | MN-22 | 1 | M | F |
| I-26 | Scénario « La facture » avec le modèle tarifé factice. | claude-code-91 | int. | S | E |
| I-27 | Bascule « où placer un outil ou un skill chargé » avec la jauge du cache. | claude-code-106 | int. | M | G |
| I-28 | « Deux fois à température 0 » sur un modèle cloud. | claude-code-107 | int. | S | G |
| I-29 | Fin de tour annoncée au lecteur d'écran ; légende « Ce qui se clique sur cette page » partout ; message du Journal vide plus parlant. | claude-code-104, claude-code-102, MN-09 | 1 + int. | S | D |
| I-30 | Animation du trajet d'un message ; matrice des risques en carte de chaleur. | claude-code-99, claude-code-100 | int. | S à M | C |
| I-31 | Sous-agent sur un modèle différent (petit local pour lire, cloud pour conclure). | claude-code-108 | int. | M | V2 (routage, PRD § 7.2) |
| I-32 | Salle partagée sur un serveur. | claude-code-96 ; les quatre rapports signalent l'absence d'authentification | **3** + int. | L | décision 9 : lot I, reporté |

---

## 6. Réponses consolidées aux questions de l'équipe

### 6.1 Les sous-onglets RAG

**Les quatre rapports sont d'accord** : il faut un chemin conseillé, « Construire » d'abord (c'est déjà l'onglet ouvert par défaut), et « Fiches » à part, comme une référence.

Ils divergent sur la troisième étape :

- « Évaluer » pour codex et Mistral (comprendre, mesurer, juger, casser) ;
- « Attaquer » pour antigravity et Claude : c'est le plus concret, et il donne envie de mesurer.

**Proposition** :

- onglets numérotés 1 Construire, 2 Comparer, 3 Attaquer, 4 Évaluer ;
- « Fiches » à droite, sous le nom « Référence » ;
- une ligne « À faire ici » en tête de chaque onglet ;
- un bouton « Aller à Construire » quand Comparer est vide ;
- rien de verrouillé, pour que le formateur puisse sauter (story A5).

### 6.2 Les scénarios du Harnais

**Ordre** : la progression d'ensemble est bonne pour les quatre rapports. Deux familles (G, M) et le contrôle interne relèvent les mêmes accrocs au module 1 (H-07) ; codex juge l'ordre bon. Claude ajoute la Carte du harnais, qui arrive avant la fin, et « Où vont mes données ? », qui arrive trop tard.

**Pertinence** : tous pertinents, sauf « Lire un bilan d'agent-cost-kit », à passer en annexe (H-12).

**Manques, par nombre de familles** :

- Garde-fous : 2 (G, M) + int. ;
- coordination entre agents (A2A) : 3, à traiter par une explication (E-01) ;
- version enfant ou novice : 2 + int. ;
- ponts vers les ateliers : 2 + int. ;
- confirmation humaine (H5) et injection par un document lu : 1 (G) + int. ;
- hallucination : 1 + int. ;
- même tâche en local et en cloud : 1 + int. ;
- la boucle de l'agent et sa limite : int. ;
- la facture : int.

### 6.3 Tuteur IA

**Unanimité des quatre rapports** : pas de tuteur IA par défaut, et aucun tuteur qui clique à la place de l'apprenant. On commence par un **parcours guidé scripté**, sans modèle, désactivable (I-01) : il lève les deux blocages constatés (par où commencer, quoi faire après le prompt) sans coût de mémoire ni risque d'erreur.

S'il faut ensuite un modèle, les rapports s'accordent sur des conditions :

- réutiliser le modèle de la séance, jamais un second modèle ;
- ancrer chaque réponse dans les contenus du dépôt, avec des citations ;
- un canal séparé, qui ne touche ni le cache, ni le journal, ni les compteurs ;
- des réponses courtes (150 à 200 tokens, 15 à 40 secondes sur CPU d'après antigravity et Mistral).

Risques cités : un tuteur qui se trompe détruit la leçon (« un petit modèle hallucine ») ; il rend l'apprenant passif ; il ralentit le poste ; il devient une cible d'injection s'il lit les documents piégés.

Claude propose de montrer ce tuteur, en fin de programme, comme un harnais à étudier.

### 6.4 Dictée vocale

**Utile** surtout pour l'accessibilité, l'enfant et la démonstration projetée ; peu utile au salarié qui tape vite.

**Pas avec la dictée du navigateur** : l'audio peut partir vers un service en ligne. Sources : MDN, citée par codex et Claude ; en local, Edge n'existe qu'en préversion et sans le français (Microsoft Learn, mise à jour du 2026-11-23, claude-code [S14]).

**Faisable par un moteur local côté Python**, en extra optionnel :

- Whisper ou faster-whisper, tailles tiny à small : 0,2 à 1,5 Go de mémoire, à mesurer sur le poste cible ;
- Parakeet v3 : 25 langues ; licence **à vérifier** (Claude, antigravity).

Conditions communes : appuyer pour parler, « J'écoute… » visible, le texte arrive dans le champ et l'apprenant envoie lui-même, aucun audio écrit sur le disque. Claude conseille d'attendre que les raisons des boutons grisés soient visibles (K-02).

### 6.5 Autres idées

Convergence à trois familles :

- mode formateur (I-06) ;
- quiz sans IA (I-04) ;
- export de séance (I-07).

Les quatre rapports avertissent : un serveur partagé suppose d'abord une authentification et des séances séparées. La page Sécurité le dit déjà : l'application n'a pas d'authentification.

---

## 7. Découpage en lots et en stories

Les lots sont rangés par valeur pour l'apprenant. B est fait de corrections de textes rapides et peu risquées : il peut tourner en même temps que A, à condition de partager les fichiers par vague. A et B touchent tous deux `content/*.yaml` et `app.js` : deux stories du même fichier ne vont pas dans la même vague.

### Lot A : savoir quoi faire (premier pas et parcours visible)

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| A1 | Consigne visible au changement de scénario, selon la décision 2. | H-01 | S (option b) ou M (option c) |
| A2 | Accueil du Harnais intégré à la page, sans fenêtre par-dessus : « Commencez ici · Module 1 · LLM nu », un bouton qui lance le scénario, « Explorer librement » ; texte vide de la Vue humain corrigé ; flèches « scénario précédent / suivant ». | H-02, H-03, I-20 | S |
| A3 | Accueil de la page Modèles : deux phrases, un modèle marqué « pour débuter », lien « Aller au Harnais » après l'activation. | Mo-01 | S |
| A4 | Ponts entre le programme et les ateliers : « Pour aller plus loin » en fin de consigne, lien de la carte RAG vers l'atelier RAG, lien retour depuis chaque atelier. | H-09 | S |
| A5 | Chemin conseillé dans l'atelier RAG (§ 6.1). | R-01 | S |

### Lot B : des textes justes, sans jargon interne (FR, EN, DE)

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| B1 | Retirer les notes internes des textes visibles, et ajouter un test qui refuse « story », « AD-n », « CAP-n », « NFR-n » et les chemins d'outils internes dans les textes de `content/`. | K-01 | M |
| B2 | Emplacements faux (« barre du haut »), un seul nom par objet, plus de « page d'accueil », lien « Modèles » avec infobulle. | H-15, K-11, K-16 | S |
| B3 | Limites de sécurité justes : injection indirecte, Prompt Guard 22M, clés et jeton Hugging Face en clair, droits du jeton GitHub, passeport, chiffres de Llama Guard, mention « brouillon », « à dire au client » (selon la décision 1). | S-01 à S-05 | S |
| B4 | Justesse technique : « quatre serveurs » MCP ; « Aucun vecteur dans la version de l'atelier » ; similarité ; Corrective RAG ; Cursor ; température 0 ; glossaire (juge LLM, min-p) ; « Garde-fous » en allemand. | P-02, R-06, L-03, D-02, D-03 | S |
| B5 | Dépense et installation en mots simples : le plafond expliqué par son sens, le réglage dans un détail replié ; un bilan Dépense lisible, avec « ce que l'estimation ne compte pas » ; « Non installé sur ce poste : demandez à votre formateur », la commande dans un détail « Pour l'installateur ». | Mo-02, S-06 (messages) | S |
| B6 | Documentation à jour (`guide.md`, `modeles.md`, `guide-testeur.md`) et captures de référence régénérées avant tout nouvel audit. | D-01, K-15 | S |

### Lot C : lisible à l'écran et en salle

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| C1 | En-tête de la Vue humain compact : actions secondaires dans un menu « ⋯ », même hauteur que les autres volets. | H-04 | M |
| C2 | Barre du bas sans troncature : scénario et modèle toujours lisibles, passage sur deux lignes sous une certaine largeur. | H-05 | M |
| C3 | Mode projection sur les six pages, et hauteur de la bande du schéma adaptée à la hauteur de l'écran. | K-03, H-06 | M |
| C4 | Couleurs d'état (selon la décision 3) ; contraste du texte secondaire et des bordures ; boutons désactivés lisibles sans transparence forte. | K-04, K-05, K-07 | S |
| C5 | Finitions : boutons de la page Sécurité, cartes de Modèles, panneau des briques, numéros de volets, composants communs (boutons, onglets, styles sortis des pages, tailles de police de l'atelier LLM). | S-07, Mo-03, H-18, K-13 | M |
| C6 | Pictogrammes uniformes au trait, à la place des émojis porteurs de sens. | K-06, I-17 | M |

### Lot D : des gestes sûrs et des raisons visibles

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| D1 | Raison des options grisées écrite en clair, bouton atteignable au clavier, sur le modèle de l'atelier MCP. | K-02 | M |
| D2 | Confirmation dans la page, ou « Annuler » pendant 10 secondes, pour Réinitialiser, Vider et Rétablir ; « Refuser » mis en avant dans la carte de validation, « Autoriser et ne plus demander » éloigné ; focus sur « Annuler » dans l'avertissement cloud. | H-13, H-14, Mo-04 | S |
| D3 | Accessibilité : un seul panneau flottant ouvert à la fois, focus gardé dans les tiroirs, lien « Aller au contenu », boutons « Mode focus » nommés d'après leur volet, défilement qui respecte « réduire les animations », aide-mémoire des raccourcis, puis reprise des points non vérifiés du § 4 au clavier et au lecteur d'écran. | K-08, K-09, H-16, K-14, I-16 | M |
| D4 | Journal : un nom par contenu, et un compteur qui compte aussi les blocages des hooks, ou qui l'écrit. | K-10 | S |

### Lot E : un programme complet

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| E1 | **Module Sécurité** : garde-fous (signaler puis bloquer), injection par un document lu, confirmation humaine (H5), trio létal, puis la page Sécurité « à remplir » (« lancez tel scénario, puis revenez »). | H-08, S-06, S-09, I-11 | L |
| E2 | Retouches de l'ordre (selon la décision 6) : mémoire globale après les outils natifs, raisonnement facultatif en fin de module 1, « agent » et « harnais » définis dès le premier scénario, scénario « La boucle de l'agent », Carte du harnais en conclusion, agent-cost-kit en annexe. | H-07, H-12 | M |
| E3 | Consignes en trois blocs (« Ce que vous allez voir », « À faire », « À retenir »), réglages et notes d'animation dans un détail replié. | H-10 | M |
| E4 | Glossaire : liens dans les modules 1 à 8 et les briques, termes manquants, une phrase simple et une analogie par terme clé. | K-12 | M |
| E5 | Scénario « Expliquer simplement » (skill déjà présent) et exemples familiers (selon la décision 1). | H-11, I-09 | S |
| E6 | Premier tour lisible : une vue simple du contexte au module 1 (consigne, vos messages, réponse), le texte exact à un clic ; « Hors brique » expliqué. | H-17 | M |

### Lot F : des ateliers plus digestes

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| F1 | RAG : introduction courte en français, terme anglais entre parenthèses, titre court. | R-02 | S |
| F2 | RAG/Évaluer : ouvrir sur la question et une synthèse en barres, juges écartés repliés, rappel@k et MRR expliqués. | R-03 | M |
| F3 | RAG/Attaquer en trois cartes-questions, avec un badge « calculé ici » ou « exemple simulé » ; Fiches sans codes H, avec trois fiches « à lire en premier ». | R-04, R-05 | M |
| F4 | LLM : réponses aux « questions que vous vous posez », titres en français, mode « essentiel » (température seule), accord corrigé. | L-01, L-02 | S à M |
| F5 | MCP : plus de mots coupés, « chargement à la demande », transports en mots simples (« sur ce poste », « par Internet »). | P-03 | S |
| F6 | RAG : chemins locaux masqués, « Chargement… » annoncé, à revérifier d'abord en direct. | R-07 | S |

### Lot G : à jour fin 2026 (contenus d'état de l'art)

| Story | Contenu | Constats | Effort |
|---|---|---|---|
| G1 | MCP : nommer la version montrée (lue dans la connexion), encadré qui sépare « nouveau en juillet 2026 » (sans état, `server/discover`, version dans chaque requête) de « existait déjà, absent de l'atelier » (demande à l'utilisateur et schéma de sortie, 2025-06-18 ; tâches longues, 2025-11-25), répartition à vérifier sur les journaux officiels ; selon la décision 7. | P-01, I-12 | M |
| G2 | Sécurité : frise datée de l'AI Act (article 4, article 50, Omnibus), colonne OWASP dans la matrice et les 12 limites, carte « trio létal » calculée d'après les briques actives. | S-08, S-09, I-14 | M |
| G3 | Préréglages et prix : Groq, préréglage Claude (décision 12), Mistral en Europe, EcoLogits, et une alerte quand un prix a été relevé il y a plus de 60 jours (le champ `checked` existe). Chaque prix revérifié à sa source avant d'être changé. | Mo-05 | S à M |
| G4 | Fiches courtes : A2A et MCP, planification, pilotage d'un ordinateur, identité de l'agent, mémoire durable, choix du modèle et effort, coût par tâche réussie. | E-01, E-04 à E-08, Mo-06 | M |
| G5 | Démonstration des sorties structurées, dans LLM ou dans la brique Outils. | E-02, I-13 | M |
| G6 | Traces OpenTelemetry d'un tour de la conversation principale, toujours sur demande et sans contenu par défaut. | E-03 | M |
| G7 | Cache : présenter le placement d'un skill chargé comme un choix, et montrer l'autre en option. | D-04, I-27 | S à M |

### Lot H : guide et outils du formateur (idées)

| Story | Contenu | Idées | Effort |
|---|---|---|---|
| H1 | Parcours guidé scripté, désactivable : la base du « tuteur » (décision 4). | I-01 | M |
| H2 | Parcours éclair de 45 minutes dans le sélecteur, progression sauvegardée. | I-02, I-03 | S à M |
| H3 | Quiz de fin de module et « Prédire avant de voir ». | I-04, I-05 | S à M |
| H4 | Mode formateur. | I-06 | M |
| H5 | Export de séance en mémo (décision 8). | I-07 | S à M |
| H6 | Dictée vocale locale, en extra optionnel (décision 5). | I-08 | M à L |

**Ordre conseillé** : vague 1, A et B ; vague 2, D et C (C1 et C2 avant toute consigne plus visible) ; puis E, F, G ; H en dernier, sauf H1, qui peut suivre E3 si la décision 4 le retient.

Volume indicatif :

- A : 5 stories S (A1 en M selon la décision 2) ;
- B : 5 S et 1 M ;
- C : 1 S et 5 M ;
- D : 2 S et 2 M ;
- E : 1 S, 4 M et 1 L ;
- F : 3 S et 3 M ;
- G : 2 S et 5 M ;
- H : 6 stories, de S à L.

### Lot I : serveur partagé et travail en groupe (reporté, décision 9)

Hors du correct-course immédiat, à faire après les lots A à H. Contenu attendu : authentification, séances séparées par apprenant, budget cloud global (I-32). Les quatre rapports posent l'authentification et les séances séparées comme préalables. À inscrire au moins dans `deferred-work.md` et dans le PRD, comme version ultérieure.

Les variantes des options (2026-12-19) sont comparées dans `docs/audit-externe/maquettes/variantes/comparaison-variantes-2026-12-19.html` ; leurs suites sont reportées au § 8, sous chaque décision.

### Ajustements après les maquettes du 2026-12-19

Les quatre agents ont dessiné le parcours corrigé, écran par écran ; comparaison dans `docs/audit-externe/maquettes/comparaison-2026-12-19.html`. Les familles comptent comme au § 3 (Claude Code en contrôle interne, « + int. »).

| Story | Ajustement | Appui |
|---|---|---|
| A1 | La ligne « À faire » se place au-dessus des prompts suggérés, dans la Vue humain ; en projection, elle devient un bandeau en tête. | G, M + int. ; O, int. pour la projection |
| A3 | Filtres et contrôles du poste repliés au premier lancement ; bouton vers le Harnais grisé avec sa raison, puis actif. | 3 (G, O, M) + int. |
| C2 | À 1280 px, la barre du bas tient sur une ligne : le passage sur deux lignes ne sert qu'en dessous. | G, M + int. |
| C3 | Selon la décision 13 (deux volets en scène) : effort M à L. | G, O + int. |
| E1 | Déroulé commun : document piégé lu par un outil, blocage du fichier confidentiel par H1, demande d'envoi suspendue par H5, refus de l'apprenant ; l'écran dit que les garde-fous ne lisent pas le document (S-02) ; bouton direct depuis la page Sécurité. | 3 (G, O, M) + int. |
| E3 | La consigne de « LLM nu » (`scenarios.yaml:76`, « il l'invente ») prévoit les deux cas : le modèle invente l'heure, ou avoue ne pas la savoir. Les trois familles externes dessinent le second. | G, O, M |
| E5 | Le skill chargé se voit dans Contexte LLM et dans la jauge. | G, M + int. |
| G2 | OWASP dans un encadré « Repères » et dans chaque limite, plutôt qu'en colonne de la matrice ; dates de l'AI Act vérifiées le 2026-12-19 (S-08) ; la maquette Mistral, qui dit l'Omnibus « en discussion », se trompe. | O, M + int. (G pour la colonne) |

À ne pas reprendre : la structure à trois volets de la maquette Codex, sans Orchestration ni schéma (contraire à `EXPERIENCE.md:41-67`), et des garde-fous qui bloqueraient la consigne cachée d'un document (contraire au code, S-02).

---

## 8. Décisions d'Anaël

### Réponses du 2026-12-19

Anaël retient toutes les recommandations ci-dessous, y compris les précisions « Après les maquettes » et « Après les variantes », sauf la 9.

| Décision | Retenu | Précisions |
|---|---|---|
| 1. Public visé | **B** | Français par défaut écrit plus simplement (E3, E4), sans palier à part. PRD § 2 à mettre à jour. |
| 2. Consigne | **b**, puis **c** | Ligne « À faire » fixe au-dessus des prompts suggérés, bandeau en tête en projection (A1). Les étapes qui avancent (« 1 sur 3 ») viennent avec c, après C1 et avec H1. |
| 3. Couleur « OK » | **a** | Vert doux propre à HarnessLab, pictogrammes ✓ ⚠ ✕, orange pour « à confirmer », pictogramme propre à « Demander » (C6). Écart signalé à la charte générique pour sa prochaine version. |
| 4. Tuteur IA | **a**, puis **b** | Parcours guidé scripté (H1), puis réponses tirées des contenus du dépôt. |
| 5. Dictée vocale | **a** | b seulement si un besoin d'accessibilité réel se présente. |
| 6. Ordre du programme | **c** | La recommandation était « a, ou c si la décision 1 retient B » : la 1 retient B. |
| 7. MCP | **a**, puis **b** | Encadré qui sépare « nouveau en juillet 2026 » et « existait déjà » ; faits **à vérifier** sur les pages officielles avant d'écrire. b sur le serveur local du glossaire, après un essai d'une heure. |
| 8. Mode formateur et export | **b** | PRD § 7.2 à préciser : le mémo n'est pas une relecture de séance. |
| 9. Serveur partagé | **b, reporté** | Voir la réponse sous la décision 9 et le lot I (§ 7). |
| 10. Outils MCP non nommés | **a** | Réglage écrit dans `docs/securite.md` et la matrice. |
| 11. A2A, routage | **a** | Fiches maintenant (G4), démonstrations en V2. |
| 12. Préréglage Claude | **a** | Haiku 5.5, après lecture de la page de prix d'Anthropic au moment de G3. |
| 13. Mode projection | **b** | Deux volets en scène, bouton « 4 volets » dans le bandeau de projection ; C3 en L. |

Le détail de chaque décision suit, tel qu'il a été présenté.

**1. Le public visé.**

*Contexte.* Le PRD vise des consultants en formation, « le formateur est seul aux commandes, HarnessLab est projeté » (PRD § 2.3) ; « les clients en autonomie » sont une cible V2 (§ 2.2). Le prompt d'audit vise un salarié non spécialiste, et si possible un enfant de 12 ans accompagné. Une bonne part des constats (H-01, H-02, H-10, H-11, S-01, le tuteur) vient de cet écart.

*Question.* HarnessLab doit-il aussi servir à un apprenant seul, et à un enfant ?

*Options.*
- A. Rester centré sur le formateur. On ne fait que ce qui sert aussi la salle : B, C, D, une partie de E.
- B. Ajouter l'apprenant autonome, sans palier enfant complet : un scénario « Expliquer simplement » et des exemples familiers. Il faut alors mettre à jour le PRD (§ 2), et les lots A, E3 et H1 prennent tout leur sens.
- C. B, plus un palier « Français simple » complet, en surcouche comme l'anglais et l'allemand (lot L, et chaque texte à maintenir dans une langue de plus).

*Recommandation.* **B** : c'est ce que demandent les audits, sans doubler la maintenance des textes.

*Après les maquettes (2026-12-19).* Inchangée. Les maquettes ne départagent pas A, B et C (B était imposé par leur prompt), mais montrent le coût de B : un scénario « Expliquer simplement », dessiné par les quatre, et une porte « avec un enfant » sur l'accueil du Harnais (G, int.).

*Après les variantes (2026-12-19).* B pour les quatre agents. Idée commune à G et int. : écrire le français par défaut plus simplement (lots E3 et E4), en reprenant quelques formulations de C, sans palier à part. M garde C pour le jour où une demande réelle apparaît.

**2. La consigne du scénario.**

*Contexte.* La bulle derrière le « i » est une décision UX (`EXPERIENCE.md:169`) : ne prendre aucune place à la conversation. Les trois familles externes la jugent trop cachée. À 1280 × 720, la conversation n'a déjà qu'une centaine de pixels (H-04).

*Question.* Comment rendre la consigne visible ?

*Options.*
- a. Ouvrir la bulle une fois, automatiquement, à chaque nouveau scénario (S). Garde la décision, mais couvre la conversation jusqu'au premier clic.
- b. Une ligne « À faire : … » toujours visible au-dessus des prompts suggérés ; le « i » pour le détail (S à M, une ligne de hauteur).
- c. Un bandeau repliable, en étapes à cocher (M). Il demande d'avoir d'abord libéré de la place (C1).

*Recommandation.* **b** maintenant, puis **c** avec le parcours guidé (H1).

*Après les maquettes (2026-12-19).* Inchangée, précisée. Les quatre maquettes dessinent b et montrent qu'elle tient en 1280 × 720. La ligne se place au-dessus des prompts suggérés (G, M + int. ; Codex la met en tête de page) ; en projection, elle devient un bandeau en tête (O + int.). Les étapes qui avancent (« 2 sur 3 », Claude) annoncent c. Limite : le prompt citait cette recommandation et personne n'a dessiné a ou c.

*Après les variantes (2026-12-19).* b maintenant pour les quatre ; c plus tard, avec C1 et le parcours guidé H1 (G, M, int.). Personne ne retient a. Reste à choisir entre une ligne fixe (b) et une ligne qui n'affiche que l'étape en cours, « 1 sur 3 », et avance à l'envoi (option de Claude Code, contrôle interne : A1 passe en M, avec une partie de E3).

**3. La couleur « OK ».**

*Contexte.* L'or pour « OK » vient de la charte générique v2.1 (`DESIGN.md:815`), partagée avec d'autres projets. Trois familles constatent la confusion avec l'avertissement (contraste entre les deux fonds : 1,03).

*Options.*
- a. Un jeton vert doux propre à HarnessLab pour « OK / réussi / faible », plus des pictogrammes ✓ ⚠ ✕.
- b. Changer la charte générique : tous les projets qui l'utilisent changent aussi.
- c. Garder l'or et n'ajouter que les pictogrammes.

*Recommandation.* **a**, en signalant l'écart à la charte générique pour une prochaine version.

*Après les maquettes (2026-12-19).* Inchangée, précisée. Les quatre maquettes dessinent a. Pour « à confirmer » ou « sur demande », les trois familles externes prennent l'orange ; Claude ajoute un bleu « vous décidez ». Je recommande l'orange, avec son pictogramme : trois couleurs d'état, pas quatre.

*Après les variantes (2026-12-19).* a pour les quatre. Ajout pour C6 : avec a, « Moyen » et « Demander » portent le même triangle orange ; donner à « Demander » un pictogramme propre, celui d'une personne, dans le même orange (int.).

**4. Le tuteur IA.**

*Options.*
- a. Parcours guidé scripté, sans modèle (I-01).
- b. a, plus des réponses tirées des contenus du dépôt, par recherche, sans texte inventé.
- c. Un tuteur fondé sur un modèle.

*Conséquences.* c coûte du temps de calcul sur CPU, risque des erreurs d'explication et brouille « ce que le modèle lit ». Les quatre rapports le déconseillent par défaut.

*Recommandation.* **a**, puis **b**. Le tuteur qui clique, seulement en « Faire cette étape » explicite, écrit au Journal.

*Après les variantes (2026-12-19).* Dessinée par G seul : a, puis b, confirmée. Le guide et ses extraits cités répondent sans attente ni texte inventé ; c (15 à 40 s par réponse sur CPU, estimation) reste une étude de cas avancée.

**5. La dictée vocale.**

*Options.*
- a. Pas maintenant.
- b. Un extra optionnel 100 % local, après D1 : modèle à télécharger, mémoire à mesurer, micro parfois bloqué en entreprise.
- c. La dictée du navigateur, à écarter : l'audio peut sortir du poste, et elle contredirait la leçon « rien ne sort du poste ».

*Recommandation.* **a**, puis **b** si un besoin d'accessibilité réel se présente.

**6. L'ordre du programme.**

*Contexte.* Un changement d'ordre touche `docs/guide.md` (durées, 7 h 45), la reprise par module (`guide.md:94`), les tests de bout en bout des scénarios et les trois langues.

*Options.*
- a. Retouches : mémoire globale après les outils natifs, raisonnement facultatif, Carte du harnais en conclusion, agent-cost-kit en annexe, plus un module Sécurité (E1).
- b. La refonte proposée par Claude : un module 0 « Qu'est-ce qu'un LLM ? », 11 modules.

*Recommandation.* **a** : la progression d'ensemble est jugée bonne par les quatre rapports.

*Après les variantes (2026-12-19).* Dessinée par M seul. Il retient a, plus une option de son cru, notée ici **c** : les retouches de a, et un préliminaire facultatif « Qu'est-ce qu'un LLM ? » de 30 min dans l'atelier LLM, hors décompte (S à M, avec F4). C'est le seul apport net de b, sans refondre le programme. Durées dessinées : a 8 h 30, b 9 h 05 (indicatives). Recommandation : **a**, ou **c** si la décision 1 retient B.

**7. MCP.**

*Options.*
- a. Nommer la version montrée et ajouter un encadré sur la révision du 2026-07-28 : un contenu seulement (M).
- b. Faire aussi parler à l'atelier le protocole sans état (L). Cela dépend de la bibliothèque `mcp` et des serveurs publics, qui ne le parlent peut-être pas encore.

*Recommandation.* **a** maintenant ; **b** quand data.gouv.fr ou Microsoft Learn parleront la nouvelle révision.

*Après les variantes (2026-12-19).* Dessinée par int. seul (contrôle interne), avec deux constats vérifiés le 2026-12-19. (1) La bibliothèque `mcp` 2.2.0 du dépôt annonce la révision 2026-07-28 comme la plus récente, mais HarnessLab se connecte en mode « legacy » (`src/harness_lab/mcp/connection.py:119`, `src/harness_lab/mcp/lab.py:671`) : le serveur du glossaire, lancé par HarnessLab, peut montrer les deux échanges sans attendre les serveurs publics. (2) L'encadré du lot G1 mélangeait les révisions : d'après les journaux des modifications officiels (résultats de recherche, pages non relues en entier, **à vérifier** avant d'écrire), 2026-07-28 apporte le mode sans état (plus de poignée de main ni de session), `server/discover`, la version et les capacités dans chaque requête, et annonce l'abandon de Roots, Sampling et Logging ; la demande à l'utilisateur et le schéma de sortie datent de 2025-06-18, les tâches longues de 2025-11-25 (expérimental). Recommandation précisée : **a** maintenant, avec un encadré qui sépare « nouveau en juillet 2026 » de « existait déjà, absent de l'atelier » ; **b** sur le serveur local du glossaire après un essai d'une heure (M ou L), sans attendre les serveurs publics.

**8. Mode formateur et export de séance.**

*Contexte.* Le PRD écarte « l'enregistrement et la relecture de sessions » (§ 7.2) ; le repli prévu est une vidéo. Trois familles proposent un mode formateur et un export.

*Options.*
- a. Mode formateur seulement.
- b. a, plus un mémo exporté (scénarios faits, briques, termes, coût), qui n'est pas une relecture : à préciser dans le PRD.
- c. Rien.

*Recommandation.* **b**.

*Après les variantes (2026-12-19).* Dessinée par O seul : b, confirmée. Le mémo reprend les scénarios faits, les briques, les termes et le coût, sans conversation ni relecture.

**9. Serveur partagé et travail en groupe.**

*Contexte.* Pas d'authentification, une seule séance en mémoire (`docs/securite.md`).

*Options.*
- a. Confirmer que c'est hors périmètre.
- b. Un lot dédié : connexion, séances séparées, budget cloud global.

*Recommandation.* **a**.

*Réponse d'Anaël (2026-12-19).* **b, reporté**, et non a. Le déploiement sur un serveur partagé est prévu, mais seulement une fois toutes les autres modifications faites. Il sort donc du correct-course immédiat et devient le lot I (§ 7). Il doit rester prévu au moins dans `deferred-work.md` et, si possible, dans le PRD comme version ultérieure. Le PRD écrit aujourd'hui : « pas de mode serveur partagé : une instance par poste » (`prd.md:524`). Le correct-course doit le reformuler en « pas dans cette version, prévu ensuite » et l'ajouter à § 7.2. Suggestion pour les lots A à H : ranger les nouveaux états (progression de H2, mémo de H5) dans la séance, pas dans l'application entière, pour ne pas compliquer le lot I.

**10. L'autorisation par défaut des outils MCP non nommés.**

*Contexte.* Les outils de data.gouv.fr et de Microsoft Learn que la table ne nomme pas sont autorisés par défaut, à risque faible (`mcp/policy.py:78-84`) ; GitHub est refusé par défaut.

*Options.*
- a. Garder ce réglage et l'écrire dans `docs/securite.md` et la matrice.
- b. Passer à « demander » : plus sûr, mais plus de clics pendant les démos.

*Recommandation.* **a** : les quatre serveurs sont fixes, et ces deux-là sont en lecture seule.

**11. A2A, routage et planification.**

*Contexte.* Le PRD met le multi-agent et le routage en V2 (§ 7.2).

*Options.*
- a. Des fiches explicatives maintenant (G4), les démonstrations en V2.
- b. Des démonstrations maintenant, ce qui élargit le périmètre de la V1.

*Recommandation.* **a**.

**12. Le préréglage Claude.**

*Contexte.* Le modèle recommandé est Haiku 4.5 (1 $ et 5 $ par million de tokens) ; Haiku 5.5 coûte 0,10 $ et 0,50 $. Claude signale un palier de prix au-delà de 100 000 tokens, à vérifier.

*Options.*
- a. Passer à Haiku 5.5 et gérer son palier.
- b. Garder Haiku 4.5 et mettre ses prix à jour.

*Recommandation.* **a**, après une lecture de la page de prix d'Anthropic au moment de la story G3.

**13. Le mode projection (ajoutée après les maquettes du 2026-12-19).**

*Contexte.* La story C3 prévoit d'agrandir les textes et d'adapter la hauteur du schéma à l'écran. Trois maquettes sur quatre vont plus loin : en projection, deux grands volets « en scène » (Vue humain et Contexte LLM), les autres réduits à un bandeau que le formateur ouvre d'un clic (G, O + int. ; idée I-18). Mistral garde les quatre volets agrandis, et c'est dans sa maquette qu'apparaît la seule étiquette coupée des quatre (« Prompt systè… »).

*Question.* En projection sur un écran de 1280 × 720, montre-t-on les quatre volets ou deux ?

*Options.*
- a. Quatre volets agrandis, bande du schéma adaptée (C3 tel quel, M). La salle voit tout, en plus petit ; le formateur n'a rien à manipuler.
- b. Deux volets en scène, les autres en bandeau, choisis par le formateur ; Vue humain et Contexte LLM par défaut (L). Lisible au fond de la salle ; le formateur doit penser à mettre Orchestration ou le schéma en scène quand il en parle.

*Recommandation.* **b**, avec un choix par défaut selon le module (par exemple Orchestration en scène pour les hooks). C3 passe de M à L.

*Après les variantes (2026-12-19).* b pour G, M et int. ; a pour O, qui préfère montrer le cycle complet. M a changé d'avis (il dessinait a) : la largeur manque aux quatre volets même une fois l'étiquette corrigée. G et M proposent de garder la vue à quatre volets en second mode, d'un bouton dans le bandeau de projection, ce qui répond à la raison de O. Recommandation : **b**, avec ce bouton ; C3 reste en L.

---

## 9. Ce que cette consolidation n'a pas vérifié

- **Aucun vrai modèle** : seul le faux fournisseur cloud a tourné. Le gabarit local, les durées sur CPU et le comportement des scénarios quand le petit modèle n'appelle pas l'outil ne sont pas revus.
- **Pas de lecteur d'écran, pas de parcours clavier complet** : les constats d'accessibilité viennent du code et de quelques gestes. Les points listés « non vérifiés » au § 4 sont à reprendre dans D3.
- **Allemand, anglais, thème clair et projection** : peu ou pas revus en direct ; les constats correspondants reposent sur le code et sur les rapports.
- **Pages et onglets non ouverts en direct** : LLM, MCP, RAG/Attaquer et Fiches, et « Évaluer l'agent » au-delà de son ouverture.
- **Sources externes** : je n'ai relu aucune page web, sauf pour l'Omnibus de l'AI Act (S-08, vérifié le 2026-12-19) ; pour les révisions de MCP (décision 7, lot G1), seulement des résultats de recherche sur les journaux officiels, à vérifier. Les sources citées sont celles des rapports, avec leur date de consultation ; celles d'antigravity passent par des liens de redirection d'un outil de recherche. Tout ce qui n'a pas de source lue est marqué « à vérifier ».
- **Rapport tardif** : un rapport arrivé après 12 h 49 n'est pas inclus.
