---
title: 'U2 : petits défauts du Harnais'
type: 'bugfix'
created: '2026-12-31'
status: 'review'
---

## Fait

- « Volets » : la liste prend `--color-ink` (elle héritait du texte clair de la barre) et passe au-dessus du bandeau « Annuler ».
- Brique éteinte : plus de bouton « Activer… » dans le panneau ; la phrase renvoie à l'interrupteur de l'en-tête.
- Compression : chaque variante garde son titre et sa description ; raison ou coût s'ajoutent dessous (`title_text`, `description_text`).
- Bandeau « Annuler » : croix de fermeture (focus rendu), placé au-dessus de la barre du bas (`placeUndoBanner`).
- Fenêtre de contexte : « Cache KV » et sa phrase (`kv_help_text`), tue pour le cloud et llama-server.
- Envoyer un message ferme le bandeau (règle D2 de `postIntention`, inchangée) : il ne coexiste jamais avec un tour. L'E2E le vérifie au lieu de mesurer le bandeau pendant un tour.

## Reports

Aucun.
