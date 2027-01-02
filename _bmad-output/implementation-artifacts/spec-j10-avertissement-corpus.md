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

## En attente

Fréquence des confirmations (critères 2 et 3 de la fiche) : décision d'Anaël en cours. Le
comportement de J9 reste (à chaque construction), décidé par la seule condition
`CloudRag._rag_confirmation_needed`. Si elle rend un jour `False`, la page des « Autres
modèles », qui pose la fenêtre dès que la carte a un `warning`, sera à réaligner.
