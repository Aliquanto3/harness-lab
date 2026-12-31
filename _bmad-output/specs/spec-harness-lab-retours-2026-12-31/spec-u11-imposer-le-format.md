---
title: U11 - Atelier LLM, Imposer le format
status: review
lot: U
story: U11
date: 2026-12-31
---

# U11 - Atelier LLM, Imposer le format

Story : section U11 de `SPEC.md`.

## Choix

- Diffusion : le journal et le flux SSE de la page, comme les comparaisons. `POST /api/llm_lab/structured` rend `{request_id}` tout de suite ; les réponses arrivent en `llm_generation_started`, `llm_token`, `llm_generation_ended`, avec les identifiants `llm{n}.free` puis `llm{n}.bound`. Aucun type d'événement nouveau.
- Un seul travail : un seul passage par l'état `llm_lab`, l'état du moteur principal remis une fois à la fin.
- Verdict : `llm_generation_ended.format_check`, calculé par la session sur le texte entier. Absent si la réponse est arrêtée ou en erreur. Une réponse coupée à 160 tokens est jugée telle qu'elle a été reçue, et la coupe est dite.
- « Arrêter » pendant la réponse libre : la contrainte ne part pas, et la page le dit. Une erreur sur la réponse libre n'empêche pas la contrainte, comme pour A et B dans une comparaison.
- Relance : l'écran est vidé au clic ; seuls les événements de l'identifiant rendu par le POST sont affichés.
- Lecteur d'écran : seuls le verdict et la ligne d'état sont annoncés, jamais les fragments.
- Le titre « Imposer le format de la réponse » est retiré : il répétait celui de la section, juste sous un trait qui le faisait paraître souligné.

## Effet de bord assumé

Les deux réponses apparaissent dans le journal des événements de l'atelier, une ligne par réponse, comme les autres générations de cet écran. Elles n'y figuraient pas avant.

## Reports

- Coût et empreinte de ces deux appels : toujours non mesurés (aucun `model_call_*`).
- Le mot « fiche » de la demande (« Invente la fiche d'un chat ») n'est pas le vocabulaire des vecteurs : laissé tel quel.
