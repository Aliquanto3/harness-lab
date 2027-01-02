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

## À faire : fréquence des confirmations (critères 2 et 3)

Décision d'Anaël du 2027-01-02 : un seul accord par séance pour le même modèle, la même langue et
les mêmes documents (et le même prix, le même taux : le `consent_id`) ; redemandé si l'un change ou
après un redémarrage. Plafond contrôlé à chaque construction. Implémentée après la passe 1, pas
dans celle-ci : `CloudRag._rag_confirmation_needed` rend toujours `True`. Ce seul point ne suffit
pas : mémoire de l'accord, `_select_embedding` et `warning` des cartes (`models/other_models.py`)
sont à réaligner.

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
