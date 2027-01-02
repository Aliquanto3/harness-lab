---
title: 'Q3 : autoriser l''envoi de « Mes documents » et de la copie de travail à un fournisseur cloud'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

Spec seule, à relire avant le code. Fiche : Q3 de `_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/stories.yaml` (`realignment` l'emporte). Base lue : ad2e9a3a. « Texte de l'apprenant » : « Mes documents » (Q1, Q2) ou la copie de travail modifiée d'Exemplia, titres compris. Tant que les questions A1 à A3 (§ 8) n'ont pas de réponse, leur recommandation est supposée.

## 1. Inventaire des envois
Avant : ce que fait le code. Après : avec l'accord pour **ce** fournisseur et **ce** texte ; sans lui, rien ne change.

| # | Étape, fonction | Ce qui partirait | Garde actuelle | Avant | Après accord |
|---|---|---|---|---|---|
| 1 | Génération, modèle actif (`_generation_run` → `_rag_lab_ask`) | extraits et titres, ou documents entiers (`full_corpus`), et question | `_rag_lab_ask` | sautée | part |
| 2 | Génération, `model:<id>` (même chemin, autre fournisseur que le modèle actif) | idem | idem, `ask.model` | sautée | part, selon le fournisseur **de l'étape** |
| 3 | Seconde génération de Self-RAG (`_regenerate_run`) | idem | idem | sautée | part |
| 4 | Contexte lu par le modèle : boucle d'agent, arbre de sections, graphe, wiki (`LabRun._ask`) | noms et textes lus, résumés, entités, pages | idem | sauté | part |
| 5 | Juge en cascade du routeur, du filtre, de l'ancrage (`_judge`) | passage, ou contexte et affirmation (routeur : question) | idem | pas d'avis du juge | part |
| 6 | Décisions cloud, filtre et ancrage (`_passage_filter`, `_grounding` → `DecisionApi`, toujours OpenRouter) | un appel par passage ou par phrase | `LabRun._decision` | sautées | partent, si l'accord vise OpenRouter |
| 7 | Décision cloud du routeur (`_router`, `_router_gate`) | la question seule | idem (plus strict que nécessaire) | sautée | part, même accord |
| 8 | Compression « résumé » (`_rag_lab_compressor`, `uses_engine`) | chaque extrait | au prêt du compresseur, une fois par étape | non prêté | part ; garde relue à chaque extrait |
| 9 | Juge cloud d'« Évaluer » (`judge_rag_lab_run` → `_CloudJudge`) | passages et réponse, renvoyés par la page | `_rag_copy_runs`, `_rag_user_runs` | 409 | copie : part si l'accord couvre ce que **l'exécution** a lu. « Mes documents » : toujours 409 (Q2, pas de question préparée) |
| 10 | Reconstructions : contextes, PageIndex, graphe, RAPTOR, wiki (`rebuild_rag_lab_contexts`, `RebuildRun`) | tout le corpus | `_rag_lab_rebuild_blocked`, puis `_rag_lab_ask` | 409 | copie : part, résultat soumis à `set_aside.py`. « Mes documents » : 409 jusqu'à Q9 |
| 11 | Mise à jour d'une structure (`UpdateRun._model_writes`) | le texte qu'on vient de saisir | `corpus_stays_here`, puis `_rag_lab_ask` | la règle, sans modèle | inchangé : ce texte n'a pas encore été montré dans l'encadré |
| 12 | **Export OTLP de l'atelier, copie de travail** (`export_rag_lab_otel`) | question, prompts avec passages, réponses, libellé d'une mise à jour | **aucune** | **part** si `[otel] endpoint` et `capture_content` sont réglés, au clic | sans les textes, accord ou non (A3) |
| 13 | Export OTLP, « Mes documents » | structure et mesures, sans texte | `private` | sans texte | inchangé : un collecteur n'est pas un fournisseur autorisé |
| 14 | Question : réécriture, décomposition, suivi, HyDE, repli (`_query`, `_retry`, `question_only`) | la question et les trois précédentes ; jamais un extrait | exemptée à dessein | part | inchangé, l'encadré le dit |
| 15 | Embedding et reranking de l'atelier (`_rag_lab_embedder`, `_rag_lab_reranker`) | (Q8 : tout le corpus, puis les candidats) | options cloud grisées (J9) ; `outbound.may_leave` refuse `learner` | rien | rien jusqu'à Q8 |
| 16 | Index de la brique RAG (`build_rag_index`, J9, J10) | corpus livré, audience `all` | `_rag_sent_chunks` lit `RagContent` seul | jamais ce texte | inchangé |
| 17 | Serveur MCP de l'atelier (`rag_mcp_start`, `_rag_mcp_run`, `exposed.search`) | passages, à un client peut-être cloud | refusé au démarrage ; `work_copy=None` à chaque recherche ; découpage `paragraphs` seul (pas de contextes reconstruits) | jamais ce texte | inchangé, l'accord n'y change rien |
| 18 | Conversation principale, historique, sous-agent cloud (L3), outils (`read_file`, `search_documents`) | message de l'utilisateur, `content/` | séparation : aucun ne lit `user_docs/` ni la copie | jamais ce texte | inchangé ; Q4 et Q15 devront appeler la garde, avec l'hôte du modèle qui lit |
| 19 | Cas d'évaluation d'agent, Découvrir, pièges du RAG, diagnostic | contenus livrés | séparation | jamais ce texte | inchangé |
| 20 | Modèle local ou servi (CAG, génération, juge) | prompt sur la boucle locale | modèles « cloud » d'Ollama écartés (`_ollama_cloud`) | reste sur le poste | inchangé, aucun accord demandé |
| 21 | Nouvel essai automatique, redirection | | aucun nouvel essai cloud ; `follow_redirects=False` | rien | « Arrêter » et « Retirer » coupent l'attente d'espacement |
| 22 | Journal (mémoire), épinglage, journaux de la console | Journal : extraits et prompts ; console : message d'erreur d'une copie illisible (`workcopy.load`) ou d'un arbre illisible (`_rag_lab_steps`), qui peut citer du texte | rien ne part du poste | local | Q3 n'y ajoute aucun texte ; ces deux avertissements n'écrivent plus que le type d'erreur |

**Sans garde aujourd'hui : la ligne 12 seulement.** Il faut deux réglages et un clic, et l'écran dit que « les textes partent aussi », mais il parle du « corpus », pas du texte saisi par l'apprenant.

## 2. Portée
| Sujet | Règle |
|---|---|
| Défaut | refus. Texte d'origine inconnue, accord illisible, hôte différent : refus |
| Un seul calcul | `_docs_cloud_refusal(target, read)` → `None` ou la raison. `target` : hôte et nom du fournisseur. `read` : `None` (corpus livré) ou `LearnerText(source, prints)`, pris **une fois** dans ce que l'exécution lit vraiment. Lu par les lignes 1 à 11, les notes d'options et les cartes ; `corpus_stays_here` et `_rag_copy_runs` deviennent des lectures de ce calcul |
| Fournisseur | par fournisseur (décision 4 de la SPEC), reconnu à son **hôte** : deux entrées de même nom et d'adresses différentes sont deux fournisseurs ; les modèles OpenRouter et les décisions cloud en sont un seul. OpenRouter relaie à d'autres hébergeurs : ses lignes de politique le disent |
| Séance | en mémoire seule, jusqu'au redémarrage (décision 4) ; ni `settings.json`, ni navigateur, ni scénario |
| « Mes documents », copie de travail | deux accords séparés (A2) |
| Document ajouté ou modifié | l'accord garde l'empreinte (titre et texte) de chaque document montré ; l'exécution est couverte si tout ce qu'elle lit l'est. Ajout ou modification : redemandé (A1). Retrait d'un document : rien à redemander. Import **pendant** une exécution : elle ne lit pas le nouveau document, elle continue |
| Copie de travail | empreinte des documents ajoutés ou modifiés ; une copie non vide exige un accord, même si elle ne fait que supprimer (comme aujourd'hui) |
| Autre modèle, même fournisseur | rien à redemander (décision 4) ; un prix changé non plus, la portée n'est pas un montant |
| « Retirer l'autorisation » | possible à tout moment. Sous le même verrou : accord effacé, puis annulation de l'appel en cours vers cet hôte s'il porte ce texte. Les appels suivants sont refusés ; une exécution qui n'envoie rien à cet hôte continue |
| Envoi déjà commencé | ce qui est parti l'est, l'écran le dit. Contrôle et inscription de l'appel sous le même verrou : aucun appel ne commence après un retrait |
| « Effacer mes documents » | accords de « Mes documents » effacés d'abord, puis arrêt de l'exécution et effacement (Q2). « Revenir à l'état livré » : de même pour la copie |
| « Réinitialiser », « Annuler » | ni effacé ni créé, comme J10 (T4) |
| Deux onglets | état du serveur, diffusé par l'événement. Un encadré périmé est refusé (409) et relu ; deux clics font un accord et un événement |
| Plafond, clé, « Arrêter », repli | inchangés, contrôlés à chaque appel ; un accord n'est pas une dépense autorisée. Une étape refusée est sautée avec sa raison, jamais confiée à un modèle local sans le dire (esprit du point 1 du 2027-01-02) |

## 3. Articulation avec J10, Q8, Q9, Q11
- **J10.** Registres séparés : `_rag_consents` couvre le corpus livré envoyé par la brique, celui-ci le texte de l'apprenant dans l'atelier ; l'un ne vaut jamais pour l'autre. Même esprit : « Si le contenu change » (2027-01-02) est écrit pour J10 et proposé ici (A1).
- **Embedding cloud.** Il ne reçoit que le corpus livré jusqu'à Q8 : `may_leave(origin="learner")` reste `False`, avec un test. Q8 y lira `_docs_cloud_refusal`, en gardant l'audience `all` (point 2 du 2027-01-02) pour les documents d'Exemplia modifiés.
- **Q9** : même garde à la reconstruction ; son estimation s'ajoute à l'accord, elle ne le remplace pas. Il lèvera le 409 de « Mes documents » (ligne 10) et rangera les structures dans `user_docs_dir(owner)/structures`, effacées avec les documents. **Q11** compare sur le poste, rien ne part.
- **Q4** : des extraits entrés dans la conversation repartent à chaque tour ; un retrait devra aussi les en écarter.

## 4. Contrat
- **État** (module `session/docs_consent.py`, sur le modèle de `CloudRag`) : `_docs_cloud_allowed: dict[(hôte, source), Accord{provider, prints, documents, chars}]`, sous `self._lock` ; `source` vaut `user` ou `copy`. `_docs_cloud_call` : hôte, source et `CancelToken` de l'appel en cours. Par exécution, `run_id` → `LearnerText` remplace `_rag_copy_runs`.
- **Lecture** : `GET /api/rag_lab` gagne `cloud_consent: [{provider_id, provider, host, source, state, documents, chars}]`, `state` valant `allowed` ou `changed` (accord donné, contenu changé depuis). `GET /api/rag_lab/cloud_consent?provider=&source=` rend l'encadré : rangées, `consent_id`.
- **Intentions** : `allow_docs_cloud{provider, source, consent_id}`, en `idle` seulement ; `revoke_docs_cloud{provider, source}`, dans tout état, sans effet si rien n'est accordé. `consent_id` couvre hôte, source, empreintes et chiffres montrés. Refus : 409 `{detail, reason}`, `reason` ∈ `busy`, `changed`, `no_key`, `empty` ; 404 pour un fournisseur inconnu.
- **Événement** `user_docs_cloud_allowed{provider, scope: "session", source, allowed, cause, documents, chars}`, contexte `docs`, `cause` ∈ `learner`, `erased`, `copy_reset`. Ni titre, ni texte, ni empreinte, ni `consent_id` ; rien dans les journaux de la console.
- **Refus** : clé unique `rag.user_docs.cloud_consent` (`user`, `copy`, `changed_user`, `changed_copy`), dans `content/messages.yaml`, `{fournisseur}` rempli. Elle remplace `rag_lab.generation.{work_copy,user_docs}`, `rag_lab.decision.{work_copy,user_docs}`, `session.rag_lab.{rebuild_work_copy,judge_work_copy,work_copy_note,compress_work_copy,compress_user_docs}`. `rag_lab_stage_ended` et les 409 gagnent `consent: {provider_id, source}` ou `null` : la page place le bouton sans lire la phrase. **Décisions cloud** : la garde est aussi relue par `CappedApi` avant **chaque** appel, pour qu'un retrait vaille entre deux passages.

## 5. Écran
- **Refus** : la raison à sa place actuelle (carte et focus de l'étape, avancement, cartes de reconstruction, juge), suivie du bouton « Autoriser… ». Deux fournisseurs refusés : deux boutons, deux encadrés successifs, jamais un accord groupé.
- **Encadré** (`rag-consent.js`) : dans la page, sous la ligne de « Lancer » (ou sous le panel, dans « Évaluer »), un seul ouvert, `role="region"` nommé par son titre. Il chiffre : documents, extraits à la taille de la chaîne, Mo, coût si tout le texte part une fois ; puis les lignes de politique (`policy_rows` : entraînement, conservation…).
- **État autorisé** : une ligne par accord au même endroit, visible dès qu'il existe, quel que soit le corpus choisi, avec « Retirer l'autorisation » (sans confirmation : c'est le sens prudent). Rien n'est relancé d'office : une exécution coûte.
- **Clavier** : à l'ouverture, focus sur le titre (`tabindex="-1"`), puis « Ne pas autoriser », puis « Autoriser… » : Entrée répétée n'autorise rien. Échap ferme ; le focus revient au bouton d'ouverture, ou à « Lancer » s'il a disparu. Après l'accord, focus sur « Lancer ». Anneau `:focus-visible` en clair et en sombre.
- **Lecteurs d'écran** : accord, retrait et changement annoncés une fois (`role="status"`) ; rangées en tableau à en-têtes de ligne ; bouton grisé (exécution en cours) avec sa raison par `reasons.js`. **390 px** : rangées empilées, boutons pleine largeur, aucun défilement horizontal. Vérifier aussi 768 px, projection, allemand et nom de fournisseur long.

## 6. Textes, dans l'ordre où l'apprenant les voit (`en` et `de` dans la même story)
1. « Mes documents », remplace `cloud_text` : « Aucun texte de vos documents ne part vers un modèle cloud sans votre accord. Sans lui, les étapes qui l'enverraient sont sautées. Votre question, elle, peut partir. »
2. Note d'option, copie modifiée : « Copie de travail modifiée : avec un modèle cloud, cette étape sera sautée tant que vous n'avez pas autorisé son fournisseur. »
3. Refus, documents : « Vos documents ne partent pas chez {fournisseur} tant que vous ne l'avez pas autorisé. » Copie : « Votre copie de travail ne part pas chez {fournisseur} tant que vous ne l'avez pas autorisé. »
4. Refus après un changement : « Vos documents ont changé depuis votre accord : ils ne partent pas chez {fournisseur} tant que vous ne l'avez pas autorisé de nouveau. » Copie : « Votre copie de travail a changé depuis votre accord : elle ne part pas chez {fournisseur} tant que vous ne l'avez pas autorisé de nouveau. »
5. Bouton, sous le refus et dans l'encadré : « Autoriser {fournisseur} pour cette séance » Titre de l'encadré : « Envoyer vos documents à {fournisseur} ? » ou « Envoyer votre copie de travail à {fournisseur} ? »
6. « Ce qui peut partir : le texte de vos documents et leurs titres, en extraits ou en entier selon la chaîne, puis ce que les modèles en ont tiré (résumés, réponses). » Copie : « Ce qui peut partir : le corpus Exemplia avec vos modifications, en extraits ou en entier selon la chaîne, puis ce que les modèles en ont tiré (résumés, réponses). »
7. Rangées. « Texte » : « {documents} documents, {extraits} extraits, {mo} Mo » (et le singulier). « Vers » : « {fournisseur} ({hebergement}) ». « Coût si tout part une fois » : « ≈ {euros}, soit {dollars}, sans compter les réponses (estimation : prix relevé le {prix_le} ; {taux} pour 1 $, taux relevé le {taux_le}) », ou « non chiffré : prix non déclaré pour ce modèle ». « Pour quelles étapes » : « toutes celles qui utilisent un modèle de {fournisseur} dans l'Atelier RAG ». « Jusqu'à quand » : « jusqu'au redémarrage de HarnessLab, ou jusqu'à ce que vous retiriez l'autorisation ou changiez ces textes ». Puis les lignes de politique du fournisseur, déjà écrites.
8. « HarnessLab ne retire pas les données personnelles : relisez vos textes avant d'autoriser. » Puis : « Votre question part déjà, avec ou sans cette autorisation. Le plafond de dépense reste contrôlé à chaque appel. »
9. Boutons : « Ne pas autoriser », puis « Autoriser {fournisseur} pour cette séance ».
10. Bouton grisé : « Une exécution est en cours : attendez sa fin ou arrêtez-la. » Encadré périmé : « Vos textes ou les chiffres affichés ont changé : rien n'est autorisé. Relisez, puis confirmez. » Annonce après l'accord : « {fournisseur} est autorisé pour cette séance. Relancez la chaîne. »
11. Ligne d'état : « Autorisé pour cette séance : « Mes documents » vers {fournisseur}. » ou « Autorisé pour cette séance : la copie de travail vers {fournisseur}. » Bouton : « Retirer l'autorisation » (nom accessible : « Retirer l'autorisation donnée à {fournisseur} »).
12. Après un retrait : « Autorisation retirée : plus aucun de ces textes ne part chez {fournisseur}. Votre question, elle, peut partir. Ce qui est déjà parti ne peut pas être repris. »
13. Reconstruction : raison 3 ou 4, précédée de « Reconstruction indisponible. » Juge : de même, « Juge cloud indisponible. » Juge, copie effacée depuis : « Juge cloud indisponible : cette exécution a lu une copie de travail que vous n'avez plus. Choisissez un juge local, ou relancez la chaîne. » Compression : « La carte Compression réécrit les extraits avec {fournisseur}. » puis la raison 3 ou 4.
14. Export OTLP, copie (A3) : « Cette exécution a lu votre copie de travail : l'export part sans les textes, ni question, ni passage, ni réponse. »

À réaligner aussi : trois `avoid_text` de `content/rag_lab.yaml` (« seul le corpus fictif Exemplia part au cloud »), `docs/guide.md` (Mes documents ; copie de travail), `docs/securite.md`, `tools/e2e/README.md`, `s_rag_lab_user_docs`.

## 7. Plan de tests
- **Balayage** `test_rag_lab_cloud_copy.py` : reste vert à la clé près (cas « sans autorisation »). Chaque ligne 1 à 11, et chaque option de chaque étape (`every_stage`), sur `user` et `copy`, passe en trois états : refusée (aucun corps ne contient la phrase témoin ni le titre) ; autorisée (elle part, vers le **bon** hôte seulement) ; autorisée pour un **autre** fournisseur (rien ne part). Faux transport par hôte. Exceptions écrites en dur : lignes 9 et 10 sur « Mes documents » (409 même autorisé), ligne 11 (jamais). Une option nouvelle entre d'elle-même dans le balayage. Mêmes trois états pour les lignes 12 à 19 : jamais le texte, même autorisé. Embedding cloud actif sur la brique compris.
- **Nouveau** `tests/test_user_docs_cloud.py` : nouvelle séance, refus ; fichiers du dossier de données identiques avant et après l'accord ; document ajouté, modifié, retiré, réimporté à l'identique, renommé ; import pendant une exécution ; autre modèle du même fournisseur ; même nom, autre hôte ; trois fournisseurs dans une chaîne, un seul autorisé ; une source sans l'autre ; effacement, retour à l'état livré, « Réinitialiser » puis « Annuler » ; `consent_id` périmé ; double clic ; plafond atteint malgré l'accord.
- **Retrait pendant** : un flux de génération, l'attente d'espacement, deux passages du filtre, deux extraits compressés, une reconstruction (l'état d'avant reste). Compter les requêtes après le retrait : zéro. **Fuites** : phrase témoin, titre et empreinte absents de l'événement, des 409, de `caplog` ; structure reconstruite après accord supprimée avec la copie.
- **E2E** `s_rag_lab_user_docs`, étendu, par l'écran : faux fournisseur, refus, encadré au clavier, Échap, accord, sortie au Journal vers l'hôte, document ajouté, retrait, second onglet, 390 px, contraste clair et sombre. Un scénario pour la copie (génération, reconstruction).

## 8. Questions
**Déjà tranché** : accord par fournisseur et pour la séance (décision 4 de la SPEC) ; pas d'anonymisation automatique (SPEC, « Non-goals ») ; texte gardé jusqu'à « Effacer », « Réinitialiser » n'y touche pas (2027-01-02, point 5) ; Q8 après la recette de J9 et J10 (point 4).
**Techniques (orchestrateur)**
- T1. `_docs_cloud_allowed` passe de `set[str]` à un dictionnaire par hôte et source, l'événement gagne cinq champs, `revoke_docs_cloud` est un nom nouveau : trois écarts aux « Contrats partagés ». Recommandé : oui.
- T2. Mise à jour de la copie (ligne 11) : garder la règle, même autorisé. La fiche la cite parmi les étapes à autoriser. Recommandé : oui ; si Anaël choisit B en A1, elle pourra partir.
- T3. Routeur cloud (ligne 7) : il n'envoie que la question mais est refusé aujourd'hui. Recommandé : laisser refusé sans accord, une seule règle pour les décisions cloud.
- T4. « Réinitialiser » laisse l'accord, comme J10. Recommandé : oui, la ligne d'état reste visible.
- T5. Un retrait arrête l'appel en cours vers ce fournisseur, donc l'exécution. Recommandé : oui.
**Produit et confidentialité (Anaël)**
- A1. Vous autorisez Groq, puis vous importez un nouveau document. Faut-il redemander ? **A** : oui, dès qu'un texte est ajouté ou modifié ; un clic de plus à chaque changement, mais rien ne part sans avoir été compté dans l'encadré. **B** : non, l'accord vaut pour tout ce qui sera ajouté dans la séance ; plus fluide, mais un document sensible importé plus tard part sans prévenir. Recommandation : A, comme votre choix pour J10.
- A2. Un accord pour « Mes documents » vaut-il aussi pour la copie de travail d'Exemplia ? **A** : non, deux accords ; autoriser une phrase d'essai n'ouvre pas vos propres fichiers. **B** : un seul pour les deux ; un clic de moins, mais le premier accord couvre plus que ce qu'on regardait. Recommandation : A.
- A3. L'export OTLP envoie les mesures d'une exécution à un outil de suivi, sur clic. Si l'option « avec les textes » est réglée, il envoie aussi le texte de votre copie de travail ; pour « Mes documents », jamais. **A** : même règle pour la copie, jamais les textes ; l'option ne sert plus que sur Exemplia livré. **B** : laisser partir, en le disant à l'écran. Recommandation : A.
- A4. Les textes du § 6 vous conviennent-ils mot pour mot ?

## 9. Écarts entre la fiche et le code
- La fiche ne cite pas l'export OTLP (ligne 12), et Q2 l'a laissé en report ; Q3 le ferme si A3 = A. Le compresseur, vérifié une fois par étape, doit l'être à chaque extrait.
- « Encadré commun avec J10 » : `cloud.figure_rows` n'accepte qu'un `CloudEmbedding` (prix d'entrée, libellé « À l'indexation »), et `cloudWarningTable` vit dans `app.js`, que la page RAG ne charge pas. Repris : la forme des rangées et `policy_rows` ; à extraire : le formatage et le tableau.
- « N extraits, coût estimé » : le nombre d'extraits envoyés dépend de chaque question ; l'encadré donne la borne « si tout part une fois ». « Toute étape » de la fiche : pour « Mes documents », le juge, la reconstruction et la mise à jour restent refusés (Q2, Q9) même avec l'accord.
- Trois clés propres à « Mes documents » (`generation.user_docs`, `decision.user_docs`, `compress_user_docs`), créées par Q2, manquent à la liste des textes à remplacer. La phrase imposée (« Vos documents… ») serait fausse pour la copie : une variante sous la même clé.
