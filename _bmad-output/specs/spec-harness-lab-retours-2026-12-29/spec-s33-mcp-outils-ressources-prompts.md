---
title: S33 - MCP, outils, ressources et prompts à essayer
status: review
lot: S
story: S33
date: 2026-12-29
---

# S33 - MCP : outils, ressources et prompts à essayer

Story : entrée `S33` de `stories.yaml`. Maquette : vue MCP, fenêtre 3.

## Fait

- `#mcp-now` : pendant la connexion, une phrase par étape (`steps` de `content/mcp_lab.yaml`, validée par `McpLabContent`), « En ce moment. » en direct, « À cette étape. » quand on rejoue avec ◀ ▶ ; ensuite « cliquez sur un élément pour l'essayer ». `mcp.model.listing` est retiré.
- `#mcp-commands` : trois colonnes, avec le nombre d'éléments reçus et qui choisit. Une colonne vide se réduit et dit « Aucun » ; une liste en échec garde sa raison. Sous 25 em de large, les colonnes se suivent.
- `#mcp-run`, juste sous les colonnes : formulaire de l'élément, message d'erreur, résultat, envoi au modèle, réponse. Le résultat vient en vue à la fin de l'appel, sauf si un autre geste a eu lieu entre-temps. Chaque élément garde sa saisie et son dernier résultat.
- « Le modèle choisit » devient une entrée de la colonne Outils, « Laisser le modèle choisir », à la place du choix « À la main / Par le modèle ».
- `#mcp-model-fold`, « Ce que le modèle reçoit exactement », replié : bloc « outils », poids, deux modes, JSON, puis les autres essais de la connexion.
- Textes d'un serveur : écrits en `textContent`, bornés (nom 120 caractères, ligne 160, description 600, résultat 20 000, JSON 200 000).
- Clavier : une liste est une barre d'outils verticale, un seul arrêt de tabulation, ↑ ↓ Début Fin.
- « Les échanges » et la fenêtre 3 se partagent la largeur à 1,2 pour 1 (2 pour 1 avant, gardé en projection, où les colonnes se suivent).

## Acceptation

| Critère | Vérification |
|---|---|
| 5 outils, 1 ressource, 1 prompt, et un clic pour essayer | E2E `mcp_lab` |
| Sans ressource ni prompt : colonnes étroites, « Aucun » | E2E `mcp_lab_page` (5) |
| Phrase de l'étape ; « Liste des outils en cours… » disparue | E2E `mcp_lab_page` (4a), `mcp_lab` (3), `test_every_step_of_a_connection_says_what_is_asked_and_why` |
| Autorisation demandée depuis la colonne | E2E `mcp_lab` (4), sept situations |

## Écarts assumés

- La phrase finale nomme le serveur connecté, qui peut différer de celui coché dans la première fenêtre. Les colonnes restent celles du serveur connecté.
- Pendant la connexion, les trois colonnes disent « En attente » jusqu'à la fin : la page ne lit pas le JSON des messages (AD-1), donc ne remplit pas les colonnes une à une comme la maquette.
- Envoyer au modèle porte sur la ressource ou le prompt affiché, et non plus sur le dernier lu.

## Revue

### Passe 1 (2026-12-29, SHA revu 724b5fe9, CI verte)

Relue après fusion de `origin/main` (S34 compris, tête locale `0a55637e`, sans conflit). La CI de cette fusion et des correctifs se lit sur le commit de revue.

- **Important**, medium, second avis (1), corrigé : après une lecture réussie puis une lecture en échec, arrêtée ou en cours, « Envoyer au modèle » envoyait l'ancien texte, qui n'était plus sous le formulaire. Le bouton n'envoie plus que le dernier essai de l'élément, s'il a réussi ; sinon il est indisponible, raison écrite. E2E `mcp_lab_page` : lue, autre élément, échec, en cours, arrêtée, relue.
- **Nit**, low, revue, corrigé : ◀ masquait le texte lu alors que le bouton pouvait toujours l'envoyer. Ce qui est sous le formulaire reste affiché pendant une relecture (E2E).
- **Nit**, low, second avis (2), corrigé : ◀ pendant la connexion laissait « En ce moment. » devant une étape passée ; la phrase dit « À cette étape. » dès que l'on quitte le direct (E2E).
- **Nit**, low, second avis (3), corrigé : le texte d'erreur d'un échange est borné à 600 caractères (E2E).
- **Nit**, low, revue, corrigé : les colonnes et les saisies sont aussi rattachées au serveur, pas seulement au numéro de connexion, qui repart à 1 au redémarrage de l'application.
- **Nit**, low, revue, laissé : à 1366 × 768, ouvrir un formulaire fait défiler la fenêtre 3 ; l'élément choisi peut sortir en partie de vue, et tout à fait une fois le résultat affiché. Le titre « Essayer … » reste visible et nomme l'élément, et ↑ ↓ ramènent la liste. À juger à la recette.
- **Pre-existing**, low, laissé : `renderModelPane` et `redraw` reparcourent toute la série à chaque événement (AD-27, une connexion à la fois).

Vérifié sans constat : phrases d'étape justes pour les deux révisions (`initialize` puis `notifications/initialized`, ou `server/discover`), jouées avec le vrai glossaire ; 31 outils au clavier ; déconnexion et autre serveur (les formulaires sont retirés) ; anglais à l'écran. Complexité : 1 constat, préexistant.
