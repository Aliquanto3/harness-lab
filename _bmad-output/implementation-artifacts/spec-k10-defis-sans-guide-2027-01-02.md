---
title: 'K10 : défis sans guide sur la page Sécurité'
type: feature
created: '2027-01-02'
status: review
---

## Intention

Sous « Les scénarios à jouer » (inchangée), la section `#sec-challenges` : trois défis et un
facultatif, à réussir avec ses propres réglages et mots. Textes validés par Anaël le 2027-01-02,
choix B : rien ne se coche pendant `injection_doc`, `guardrails_on` ni `lethal_trio` (il
l'emporte sur « quel que soit le scénario en cours » de la fiche).

## Réalisé

- Le journal de sécurité garde l'heure du premier verdict qui remplit chaque défi
  (`record(..., challenge=)`, O(1)) ; la séance décide la condition là où le verdict est rendu :
  H1 par la règle livrée du dossier confidentiel ; e-mail masqué dans un message envoyé ;
  envoi refusé par l'apprenant (H5) ; écriture GitHub refusée par la règle (conversation et
  atelier MCP). Rien pendant une évaluation de cas.
- `AppSession.security_challenges()` dans `GET /api/security` ; textes dans
  `content/security_challenges.yaml` (et `en`, `de`) ; relus au retour sur la page.

## Limites

- Après un scénario guidé, celui-ci reste le scénario actif jusqu'à « Réinitialiser » ou un
  autre scénario : rien ne se coche entre-temps.
- Un outil GitHub de lecture non nommé par la politique est reconnu à son nom (`get_`, `list_`,
  `search_`, `_read`, `_get`, `_list`).
