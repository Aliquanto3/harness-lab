---
title: 'Z6 : défauts RAG et Sécurité relevés pendant le run'
type: 'bugfix'
created: '2026-12-29'
status: 'review'
---

## Intent

Cinq défauts relevés pendant le run du lot S : pièges des juges dits « enregistrés » alors qu'ils sont écrits à la main, nom « Tableau » non traduit, « 1 Construire » qui déborde sur un écran étroit, exécution de l'ancienne langue redessinée après un changement de langue, focus perdu après « Reconstruire » (Sécurité). Contenu livré : `changes/Z6.md`.

## Revue

### Passe 1 (2026-12-29, SHA revu f6f6a5b4 : f1ae99ac et `origin/main` fusionné, CI verte sur f1ae99ac)

Complexité : 0 constat (`rag_lab_state` parcourt le journal une fois de plus, à la lecture de la page seulement).

- Important, medium, second avis, corrigé : fr, en, fr perdait l'exécution faite en français et le coût de la dernière mise à jour. La session note ses changements de langue ; seuls les événements de la langue en cours sont relus. Les langues ne se mélangent jamais.
- Important, medium, second avis, corrigé (test) : « les trois réponses données » lisait sans attendre. Cause : le piège ouvert est relu au serveur après la réponse, et sa phrase « Répondez-y d'abord » reste jusque-là. Tableau et moyennes sont dessinés d'un seul coup au clic : aucune valeur incomplète n'est montrée. Le test attend le piège.
- Important, medium, revue, corrigé : à 390 px, l'architecture commence 60 px après le bord du cadre et rien ne disait de faire défiler. Une phrase au-dessus du cadre le dit, seulement quand il défile (fr, en, de). Rétrécir la colonne ne suffisait pas : le cadre fait 292 px.
- Nit, medium ramené à low, second avis, non reproduit : ouverte directement à 390 px, la page pose bien `tabindex` (le dessin change la hauteur du cadre, donc l'observateur se déclenche). Les vues sont observées aussi, et l'E2E ouvre la page étroite.
- Nit, low, second avis, non reproduit : pas de `tabindex` de 899 à 1600 px, en projection ou non. Garde ajoutée : il faut `overflow-x: auto`.
- Nit, low, second avis, corrigé : `r.check(True, …)` et attente en double dans `rag_lab_rights`.
- Nit, low, second avis, rejeté : risque de la fiche S30, déjà accepté par l'orchestrateur.
- Nit, low, second avis, corrigé : sélecteur `data-architecture` échappé (`CSS.escape`) ; les identifiants viennent du serveur, sans risque réel.
- Pre-existing, low, revue, corrigé (test) : dans `rag_lab`, « après rechargement » ne rechargeait pas la page (même adresse, même ancre) et lisait sans attendre la copie de travail : un échec sur deux parcours. La page est vraiment rechargée.
- Pre-existing, hors de ce lot : phrase française sur `/llm` (E2E `annex_language`).
