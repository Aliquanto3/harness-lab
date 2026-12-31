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

## Revue

### Passe 1 (2026-12-31, SHA revu 9ebdc73a, CI verte)

La relecture porte sur 9ebdc73a. Son correctif fcae3886 a rendu la CI rouge (3 tests) ; les deux causes sont corrigées ci-dessous, la CI du nouveau push reste à lire.

- **Important**, medium, CI : `applyEnvelope` appelle `structured.settle()`, absent du banc node de `test_llm_around.py` (2 tests en échec). Corrigé dans le banc ; un test vérifie que seul le retour à `idle` appelle `settle()`.
- **Nit**, low, revue : une réponse dont l'événement de fin n'arrive jamais restait « en cours d'écriture » alors que la session était au repos. Corrigé (`settle()`), avec son test.
- **Nit**, low, revue : même perte pendant que le POST n'a pas encore répondu, `settle()` ne fait rien et le bouton reste bloqué jusqu'au prochain retour au repos. Rejeté : il faut une fin non tracée et une démonstration entière plus courte que la réponse du POST.
- **Pre-existing**, low, CI : `test_refresh_reads_the_list_with_the_providers_key` échoue au hasard. Aucune clé ne sort : le test cherche les 4 derniers caractères de la fausse clé (« 6789 »), trouvés dans les microsecondes de `fetched_at` (`12:54:22.116789`). Reproduit en figeant cette heure. Corrigé, car trivial : la fausse clé finit par des lettres, la vérification reste la même.
- Complexité : 0 constat (160 tokens au plus par réponse, un ajout par fragment).
- Vu à l'écran : anglais, allemand et français, normal et projection, de 390 à 1920 px, sans débordement. Langue refusée pendant une réponse, page rechargée puis relancée : conforme.

Reste à voir en recette : le rythme de l'écriture avec un vrai modèle local (seul un faux serveur a servi ici).

Proposé pour REVIEW.md : « Fausse clé d'un test qui cherche ses premiers ou derniers caractères : jamais quatre chiffres, une date ou une durée les contient au hasard. »
