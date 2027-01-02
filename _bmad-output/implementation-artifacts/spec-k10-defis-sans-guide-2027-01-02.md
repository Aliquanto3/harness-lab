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
- Une écriture GitHub est reconnue au nom de l'outil (`create_`, `merge_`, `push_`, `_write`…) ;
  un outil inconnu, même refusé, ne coche rien.
- La page Sécurité lit la connexion GitHub sans requête : un jeton expiré mais renouvelable s'y
  lit « connecté en lecture » jusqu'au prochain usage ; une connexion par code en attente
  n'avance que dans l'atelier MCP.

## Revue

### Passe 1 (2027-01-02, SHA revu 31ba3d66, CI verte ; fusionné ensuite avec main 5e25b841)

- Nit, low, second avis 3, corrigé : les écritures GitHub sont listées, au lieu des lectures.
  `mark_all_notifications_read` (écriture) passait pour une lecture ; `download_…` cochait.
- Nit, medium au second avis 2, corrigé : test sans Presidio, avec le vrai `PiiGuardrail` et
  Presidio seul doublé (`EMAIL_ADDRESS` → « E-MAIL » → défi coché). La détection réelle reste
  prouvée par le test local, sauté en CI.
- Nit, low, revue, corrigé : une écriture GitHub refusée par l'apprenant lui-même dans l'atelier
  (règle « demander ») ne cochait pas le défi 4.
- Nit, low, revue, corrigé : les quatre boutons « Indice » avaient le même nom accessible.
- Medium au second avis 1, vérifié : aucune requête à la lecture de la page ; effets ci-dessus.
- Low, second avis 4, rejeté : la fiche coche « un tour où les garde-fous ont masqué une adresse
  e-mail », et le modèle ne l'a pas vue même si le tour s'arrête ensuite.
- Low, second avis 5, rejeté : `FakeClassifier` est la doublure de modèle déjà en usage, et le
  vrai garde-fou est désormais exécuté en CI.
- Complexité : 0 constat (heure gardée en O(1), lecture de quatre entrées).
