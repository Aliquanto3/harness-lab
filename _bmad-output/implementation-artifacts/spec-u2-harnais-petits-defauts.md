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

## Vérification (2026-12-31)

- pytest ciblés et garde-fous après fusion de `main` : 828 passés.
- E2E avant la fusion : `effacement_annulable context_window bare_llm brick_colours system_prompt` (167), `h5 linked_view barre_du_bas local_server model_catalog` (301), sans échec.
- E2E après la fusion : `rag rag_rerank panes compression` (128), sans échec.
- « Cache KV » avec le vrai Ollama (`granite4:350m`) : phrase affichée, 112, 224 et 448 Mo pour 4 096, 8 192 et 16 384 tokens.
- À l'œil : sombre, projection, 390 px (panneau « Fenêtre », Compression, bandeau).
