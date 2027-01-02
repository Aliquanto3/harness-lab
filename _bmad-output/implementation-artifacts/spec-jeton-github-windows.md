---
title: 'Jeton GitHub : fichier laissé sur le disque sous Windows'
type: 'bugfix'
created: '2027-01-02'
status: 'review'
---

## Défaut

`mcp/github_auth._save` avalait toute `OSError`. Sous Windows, `unlink` et `os.replace` échouent quand un autre programme lit le fichier : le jeton restait sur disque après la déconnexion et revenait au redémarrage ; à l'écriture, il pouvait rester en clair dans un `.tmp`.

## Correctif

- Écriture : `config._replace_file` (PR 452, inchangé). Un refus garde le nouveau jeton en mémoire, et le fichier, périmé, est traité comme une suppression.
- Suppression : `unlink`, sinon fichier vidé, essais répétés (1,05 s en tout, tous fichiers confondus). Refusée : fichier témoin vide `github_token.json.removed`, écrit avant l'attente ; au démarrage, témoin présent = jeton non repris, effacement retenté. Pendant l'enregistrement d'une nouvelle connexion, le témoin porte la date d'obtention du nouveau jeton (rien de secret), seul repris au démarrage. Il est retiré après l'effacement ou une nouvelle connexion enregistrée. Si tout échoue, `state()` et la route donnent `token_file`, l'atelier MCP affiche l'avertissement (fr, en, de) et garde « Se déconnecter ». La mémoire est vidée avant tout accès au disque.
- `.tmp` restés (`github_token.tmp` et ceux de `_replace_file`) : effacés au chargement (18 ms au plus en tout) et à la déconnexion.
- `_write_lock` ordonne les écritures et les suppressions, jamais pris par la lecture d'un jeton valide ; une écriture en retard ne ramène pas un jeton retiré.

## Tests

`tests/test_mcp_github_token_file.py` : vrai fichier tenu sous Windows, refus simulés ailleurs ; les 11 premiers échouent sur l'ancien code, 7 des 8 ajoutés en revue sur `ecb77e4f`. E2E `github_jeton` (Windows seulement).

## Reports

Autres écritures de même forme : liste dans `spec-cles-remplacement-windows.md`.
Si le fichier et le témoin sont tous deux refusés (dossier protégé), le jeton peut revenir au démarrage : l'écran le dit (`token_resumes`).

## Revue

### Passe 1 (2027-01-02, SHA revu ecb77e4f, CI verte)

- Important, high, second avis 1 : jeton tenu relu au redémarrage. Corrigé : fichier témoin sans secret, textes fr, en, de.
- Important, medium, second avis 2 : écriture refusée, ancien jeton et avertissement oubliés. Corrigé : le fichier périmé est effacé, sinon témoin et `_left`.
- Important, medium, second avis 3 : attente en série par fichier. Corrigé : une seule attente de 1,05 s. Les routes sont des `def` (pool de fils) et le renouvellement passe par `to_thread` : la boucle web n'attend pas. Un tour dont le jeton vient d'être renouvelé peut attendre cette durée, bornée.
- Important, medium, second avis 4 : effacement sauté si l'on se reconnecte aussitôt. Le saut est voulu (la dernière écriture règle le fichier) ; le défaut était l'écriture refusée, corrigée au point 2. Test ajouté.
- Nit, low, second avis 5 : `.tmp` d'un autre processus. Rejeté : deux HarnessLab partagent déjà le même fichier ; l'autre garde son jeton en mémoire.
- Nit, low, second avis 6 : handle non vérifié, corrigé. Saut hors Windows gardé : il est affiché, et seul Windows refuse ainsi.
- Nit, low, second avis 7 : test d'attente vert sans `_write_lock` (vérifié par mutation). Corrigé ; redémarrages et point 2 testés, E2E avec redémarrage fichier tenu.
- Important, medium, revue : arrêt de l'application pendant l'attente, jeton repris ensuite. Corrigé : témoin écrit avant l'attente.
- Pre-existing, low, revue : `githubDisconnect` (mcp.js) affiche « non connecté » même si la requête échoue (serveur arrêté). Non corrigé.
- Vérifié sans défaut : ordre des verrous (`_write_lock` puis `_lock`, jamais l'inverse), déconnexion pendant un renouvellement ou une interrogation, aucun jeton ni chemin complet dans les réponses. Complexité : 0 constat.

Proposé pour REVIEW.md : Secret effacé du disque : tester le redémarrage avec le fichier encore tenu, et une écriture refusée après l'effacement.

### Passe 2 (2027-01-02, SHA revu 520350ad, CI non jouée sur ce SHA)

CI verte sur `ecb77e4f` ; celle de `3e0aefd4` en file, `520350ad` (fusion de main, K10) non poussé avant les correctifs. Le prompt demande de ne pas attendre.

- Important, medium, revue : arrêt entre l'enregistrement du nouveau jeton et le retrait du témoin, ou témoin tenu : le bon jeton était effacé au démarrage suivant. Corrigé : le témoin nomme le nouveau jeton avant l'écriture ; tests d'arrêt avant et après le remplacement, et témoin tenu.
- Important, medium, revue : connexion ou renouvellement non enregistré, « Connecté » sans dire que la connexion serait perdue au redémarrage. Corrigé : `unsaved` dans `state()`, phrase fr, en, de, E2E par l'écran (connexion GitHub simulée dans `harness_lab_e2e.py`). L'attente de 1,05 s est gardée : un blocage plus long est désormais dit.
- Nit, low, revue : jeton tenu un instant à la lecture du démarrage, ou illisible avec un témoin qui nomme un jeton. Corrigé avec le premier point : lecture retentée (18 ms), rien d'effacé si le fichier reste illisible.
- K10 : `local_state()` suit la mémoire, puis le témoin ; aucun défaut. Test ajouté : déconnexion fichier tenu, puis redémarrage.
- Verrous : ordre `_write_lock` puis `_lock` respecté, aucune attente sous `_lock`, routes en `def`, renouvellement par `to_thread`. Aucun défaut. Complexité : 0 constat.
- Pre-existing, low, revue : le code de connexion (`#mcp-github-code`) reste affiché une fois connecté, `.mcp-code-box` l'emporte sur `hidden`. Non corrigé.

### Passe 3 (2027-01-02, SHA revu c61d735c, CI en file)

Le prompt et les consignes du run demandent de ne pas attendre la CI. Delta relu : `520350ad..c61d735c`. 70 états du disque joués sous Windows (jeton ancien, nouveau, absent, tronqué ; témoin absent, vide, daté, tenu ; `.tmp` ; jeton tenu), chacun suivi d'un second démarrage.

- Important, medium, revue : témoin tenu au démarrage, lu comme un témoin vide : un jeton bien enregistré (arrêt juste après l'enregistrement, ou témoin resté) était effacé. Corrigé : témoin illisible = jeton ni repris ni effacé, dit à l'écran (`token_file`, `token_resumes`), le démarrage suivant tranche. Après une déconnexion, un témoin illisible ne fait plus promettre que le jeton ne sera pas repris. Test dans les deux sens.
- Dates : seule l'égalité compte, donc un recul d'horloge est sans effet ; JSON et `repr` rendent le même flottant ; l'intervalle d'interrogation de GitHub écarte deux jetons de même date. Aucun défaut.
- Jeton d'une version antérieure, sans témoin : repris. `unsaved` s'efface après une écriture réussie, une déconnexion ou une expiration. Connexion simulée : seulement dans `tools/e2e/`, hors du paquet. Aucun défaut. Complexité : 0 constat.
- Nit, low, revue : forme plus simple possible, non réécrite. Le témoin nommerait le jeton retiré, et non le nouveau : rien à écrire avant un enregistrement, et un témoin resté ne condamnerait jamais le nouveau jeton. Reste à traiter : le jeton retiré sans avoir pu être lu (date inconnue).
