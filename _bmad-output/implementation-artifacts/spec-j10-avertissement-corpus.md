---
title: 'J10 : avertissement « Le corpus part hors du poste », chiffré'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

La fenêtre d'avertissement d'un embedding cloud (J9) chiffre ce qui part, et une indexation plus
chère que le reste du plafond de la séance est refusée avant tout envoi.

## Comportement

| Cas | Résultat |
|---|---|
| « Rendre actif », « Reconstruire l'index », « Construire l'index » | rangées `figure_rows` : extraits et Mo de texte réellement envoyés (audience `all`, préfixe et coupe compris), destinataire et hébergement, coût estimé en euros et en dollars (date du prix et du taux), « à chaque tour, la question » |
| Estimation | tokens = longueur / `chars_per_token` par extrait ; prix `pricing` de l'entrée ; taux `[finops] eur_per_usd`, daté par `eur_per_usd_checked` |
| `consent_id` | couvre aussi les chiffres (extraits, octets, coût, taux, dates) |
| Construction, coût estimé > plafond moins dépense de la séance | 409 chiffré, rien n'est envoyé (égalité : acceptée) |
| Langue, modèle ou corpus changés entre la vérification et la prise de `index_build` | revérifiés une fois l'état pris : 409, retour à `idle` |
| « Mes documents » (Q1) | jamais dans l'index de la brique (test) |

Composant réutilisable par Q3 : `cloud.figure_rows` rend des rangées de même forme que
`provider_rows`, affichées par le tableau existant (`cloudWarningTable`, `warningTable`) ; Q3 y
ajoute les siennes.

## Fréquence des confirmations (critères 2 et 3)

Décision d'Anaël du 2027-01-02 : un seul accord par séance pour le même modèle, la même langue et
les mêmes documents ; redemandé si l'un change ou après un redémarrage. « Documents, modèle,
langue » s'entend du `consent_id` tel quel, qui couvre aussi les titres, le prix et le taux de
change (ajout de l'orchestrateur).

| Cas | Résultat |
|---|---|
| Accords | `_rag_consents` (`consent_id` → id du modèle), posé dans `_init_cloud_rag`, en mémoire seule |
| Construction confirmée | enregistrée après la seconde vérification, état pris ; échec ou « Arrêter » la gardent |
| « Rendre actif » confirmé | vaut accord pour la construction du même contenu : pas deux fenêtres à la suite |
| Contenu déjà accepté, y compris après un retour en arrière | ni `warning` (brique, cartes), ni confirmation dans la carte (`consented`) ; les routes passent sans `acknowledged` |
| Page restée ouverte, sans fenêtre, et contenu changé | 409 « ce que montrait l'avertissement a changé », rien n'est envoyé |
| Confirmation reçue pour un contenu déjà accepté | ignorée, jamais enregistrée : seul ce que la fenêtre montrait l'est |
| « Réinitialiser », « Annuler » | ni effacé ni créé |
| Plafond de la séance | contrôlé à chaque construction |

Conséquence : « Rendre actif » sur un contenu déjà accepté agit au clic ; ce que le choix change
(index à reconstruire ou déjà construit) est écrit sous le bouton, sur la carte. Le champ
`consented` d'une carte (`GET /api/other_models`) distingue ce cas de l'absence d'avertissement
d'un modèle local ou d'un corpus illisible.

## Revue

### Passe 1 (2027-01-02, SHA revu 96b2345f, CI verte)

- Important, medium, second avis, corrigé : le refus pouvait afficher deux montants identiques ; autant de décimales qu'il en faut pour les distinguer.
- Important, low, second avis, corrigé : un échec de la seconde vérification laissait l'état `index_build` ; `idle` est rendu dans tous les cas.
- Important, low, second avis, corrigé : le titre part avec l'extrait, mais `consent_id` l'ignorait ; il le couvre. `corpus_digest` inchangé, aucun index périmé.
- Nit, low, second avis, corrigé en partie : plafond 0, prix 0 ou plafond atteint étaient déjà refusés à l'entrée de `build_rag_index` ; seule la seconde vérification ne les voyait pas, elle applique maintenant la même règle.
- Nit, low, second avis, corrigé : le message de changement cite le taux de change.
- Nit, low, second avis, corrigé : « 1 extrait » au singulier, en trois langues.
- Nit, low, auteur, corrigé : destinataire nommé une fois quand l'hébergement commence par son nom.
- Nit, low, revue, corrigé : la langue du fil de construction est lue avant la seconde vérification, non après.
- Nit, low, revue, corrigé : `harness-lab.toml` dit de changer la date avec le taux (un taux changé seul garderait l'ancienne date).
- Pre-existing, low, reporté : `corpus_digest` ignorant le titre, un titre changé seul ne périme pas l'index construit ; le couvrir périmerait les index livrés.
- Complexité : 0 constat (avertissement calculé en moins de 10 ms, hors de la boucle web).

### Passe 2 (2027-01-02, SHA revu ea47c3a6, CI rouge : un test, corrigé dans la passe)

- Important, medium, second avis (1), reporté à L4 : après un redémarrage, l'index cloud valide sert sans nouvel accord, comme le modèle principal cloud (`_hand_out_cloud`, AD-21) : même règle, gardée. Mais il est moins visible : la barre dit « Réseau » pour le modèle principal, alors que la ligne de la brique RAG ne dit rien tiroir fermé (seule la note du tiroir le dit). Le correctif est dans `brickLine` (`app.js`), que L4 modifie : ajouter à la condition de la marque « Sort du poste » `|| (brick.id === "rag" && brick.index_notes?.length && !brickIsOff(brick))`, avec une vérification E2E dans `rag_cloud` après le redémarrage, tiroir fermé. `index_notes` est vide avec un embedding local ; sa présence après un redémarrage est testée.
- Important, medium, CI, corrigé : le nouveau champ `consented` manquait à la liste exacte de `test_web_app.py` ; ajouté, avec sa valeur.
- Nit, low, revue, corrigé : un changement de langue en cours pouvait remplacer le corpus entre sa lecture et la seconde vérification ; la construction refuse si modèle, corpus ou langue ne sont plus ceux vérifiés (test).
- Nit, low, second avis (2), corrigé : une seule demande à la fois pour « Reconstruire l'index » et « Rendre actif » (E2E, double clic). L'ancien garde de « Rendre actif » pouvait aussi laisser le bouton inerte après deux refus identiques.
- Nit, low, second avis (3), corrigé : la conséquence du choix n'était visible nulle part ailleurs sur la carte ; elle est écrite sous « Rendre actif », sans redemander.
- Nit, low, second avis (4), corrigé : `_rag_consents` lu et écrit sous `self._lock`.
- Nit, low, second avis (5), rejeté pour l'essentiel : le cas « cap » atteint déjà le vrai plafond (le deuxième lot facture plus que l'estimation, le troisième est refusé avant l'envoi) ; un plafond sous l'estimation ne laisse plus partir la construction. L'assertion nomme maintenant le plafond.
- Chemins d'envoi du corpus vérifiés, sans constat : `build_rag_index` est le seul ; page périmée et second onglet refusés (409) si le contenu n'est pas accepté ; modèle retiré de la configuration : brique bloquée, sans repli ; script de construction : refuse le cloud ; serveur MCP et atelier RAG : embedding déclaré, local ; scénarios : aucune construction.
- Complexité : 0 constat.
