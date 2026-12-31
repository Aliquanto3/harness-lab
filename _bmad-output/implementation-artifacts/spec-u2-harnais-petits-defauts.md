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

## Revue

### Passe 1 (2026-12-31, SHA revu 1d536efa, CI verte)

Relu et corrigé après fusion de `origin/main` (U13), sans conflit.

- Important, medium (second avis 1, confirmé et élargi) : le bandeau couvrait les raisons des commandes grisées et le message d'état. Après chaque « Réinitialiser », à 390 px, il cachait en entier « Aucun scénario choisi… » et « HarnessLab réinitialisé ». Corrigé : `placeUndoBanner` se pose au-dessus des textes qu'il croiserait, y compris s'ils arrivent après lui.
- Important, low (second avis 4, plus large que dit) : la croix cliquée pendant la requête d'annulation perdait le brouillon du prompt système. Corrigé. La réponse (« Annulé ») s'affiche encore 4 s : c'est la seule confirmation.
- Nit, low (second avis 2) : l'E2E du bandeau vérifie les raisons, un volet lié avec « Dépense » et un tour lancé d'un autre onglet. Corrigé.
- Nit, low (second avis 5) : « Cache KV », « KV cache », « KV-Cache » partout : page Modèles, ligne de réemploi d'un appel (« Mémoire de contexte » avant), `docs/modeles.md`, `docs/securite.md`. Corrigé.
- Nit, low (second avis 6) : README des E2E réaligné. Le cahier de recette du lot T reste tel quel, U15 en fait un nouveau.
- Nit, low (second avis 7) : la raison de la variante choisie s'affiche si l'avertissement dit autre chose (id inconnu dans `settings.json`). Corrigé, sans test dédié.
- Rejeté (second avis 3) : une brique indisponible reçoit « La brique … est indisponible », jamais le renvoi à l'interrupteur.
- Rejeté (second avis 8) : la barre est sous les volets ; le bandeau ne passe dessous que si elle touche le haut de la fenêtre, cas non atteint de 390 à 1920 px.
- Pre-existing, low : changer d'onglet (« RAG », puis retour) perd le bandeau, alors que le serveur accepte encore l'annulation pendant 10 s. Non corrigé.
- Pre-existing, low : à 390 px, la raison et le message d'état se chevauchent entre eux. Non corrigé.
- Vérifié : changer de scénario ferme le bandeau, et la route refuse ensuite (409). Les briques disponibles s'allument par l'interrupteur de l'en-tête, au clavier, et leurs réglages se débloquent.
- Nit, low : cinq captures `u2-*.jpg` commitées sans que la story le demande. Retirées.
- Tests : pytest ciblés et garde-fous 821, puis 619 et 69 après les derniers textes ; E2E `effacement_annulable panes bare_llm compression` 114, `linked_view barre_du_bas` 129, sans échec (tours de compression sautés : headroom absent du poste). Sans les correctifs, les deux vérifications ajoutées échouent.
- Complexité : 0 constat.

Proposé pour REVIEW.md : « Élément flottant près de la barre du bas : il ne couvre ni ses commandes, ni les raisons et messages dessinés sur son bord (`.d1-reason`, `.top-status`), à 390 px aussi. »
