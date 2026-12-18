---
title: 'Fournisseurs cloud, story C5a : cartes fournisseurs (back)'
type: 'feature'
created: '2026-12-18'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/implementation-artifacts/spec-fournisseurs-cloud-catalogue.md']
---

## Intent

Section 2 de la « Fiche C5 relue avant le code » de la spec mère, (a) à (f) : le back des
cartes fournisseurs. Une clé par fournisseur, une intention de lecture de liste par carte, le
résumé de chaque fournisseur dans `/api/diagnostic` (sans réseau), le menu d'une carte et
l'enregistrement de la clé d'un fournisseur. Pas de HTML ni de `ui.yaml` (C5b).

## C5a livrée

### Contrats JSON (C5b les consomme tels quels)

**`GET /api/diagnostic` → `cloud.providers[]`** (un par fournisseur activé, ordre de
déclaration ; aucun appel réseau, aucune liste) :

```json
{
  "id": "mistral", "name": "Mistral AI",
  "logo": "mistral.png",            // fichier de static/logos/, ou null (pastille d'initiales)
  "initials": "MA",                 // capitales du nom, 2 au plus
  "host": "api.mistral.ai",
  "aggregator": false,              // true : OpenRouter (afficher « Éditeur », décision 9)
  "key_required": true,             // false : liste publique, lue sans clé
  "key_state": "absent|stored|env|refused|reenter",
  "key_source": "provider|file|env|null",   // file : ancien emplacement d'un modèle déclaré
  "key_env": "MISTRAL_API_KEY",     // le nom, jamais la valeur
  "hosting_text": "…", "training": "yes|no|unknown|…", "training_text": "…", "notes_text": "…",
  "count": 3,                       // null : liste jamais lue
  "fetched_at": "2026-12-18T09:12:00+00:00",   // ou null
  "stale": false,                   // liste absente, plus vieille que le TTL, ou dernière lecture en échec
  "error_text": null,               // raison de la dernière lecture de la séance (langue de séance, masquée)
  "last_model": "codestral-mamba"   // cloud_last_models[id] de settings.json, ou null
}
```

`key_state` : `refused` si la dernière lecture de la séance a eu 401/403 et qu'une clé
existe ; sinon `stored` (clé enregistrée), `env`, `reenter` (enregistrée pour un autre hôte),
`absent`. Sans lecture dans la séance, `count`/`fetched_at` viennent du cache
(`cached_summary`, relu seulement si mtime ou taille changent) et `error_text` vaut null.
`cloud.models[]` gagne `provider_id` (null : entrée autonome, pseudo-fournisseur, décision 4)
et `recommended`.

**`POST /api/intentions/cloud_catalog_refresh`** `{"provider": "mistral", "force": false}` →
`200 {"provider": <carte ci-dessus>}`. Pas de classe (b) (lisible pendant un tour). Dans le TTL
et sans `force` : aucun appel. Clé exigée absente : aucun appel, liste gardée,
`error_text` = « Clé absente : … », pas d'événement. Sinon `refresh_catalog` (événement
`cloud_catalog_updated {provider_id, fetched_at, count, error_text}`). `404` si fournisseur
inconnu ou désactivé, `detail` = `web.unknown.cloud_provider`. `422` sans `provider`.

**`GET /api/cloud/catalog/{provider}`** (aucun appel réseau, liste gardée) → `200` :

```json
{
  "provider": "mistral", "fetched_at": "…|null", "count": 3,   // null : jamais lue
  "recommended": [<option>], "others": [<option>],
  "saved": "…|null",          // modèle du choix enregistré s'il est de ce fournisseur
  "last_model": "…|null",
  "preselected": "…|null"     // saved > last_model (s'ils sont proposés) > 1er recommandé > 1er autre
}
```

`<option>` = `{"id": "<nom chez le fournisseur, à envoyer en select_model.model>", "ref":
"<CloudModel.id, loaded.ref, set_api_key.id>", "label", "window": int|null, "tools":
bool|null, "reasoning": bool|null, "price": {"input_usd_per_mtok", "output_usd_per_mtok"}|null,
"publisher": "<préfixe OpenRouter>"|null, "declared": bool, "gone": bool}` ; une option `gone`
(modèle mémorisé absent de la liste lue, jamais quand la liste n'a jamais été lue) a `ref`
null et `gone_text`. `recommended` = déclarés `recommended = true` ; `others` = autres
déclarés, puis la liste (le déclaré gagne, une déclaration désactivée masque la ligne), puis
les `gone`.

`?model=<nom>` → `200 {"provider", "model": {"id", "ref", "label", "window", "tools",
"reasoning", "from_catalog", "recommended", "price_text"|null, "price_unknown", "disabled_text"|null,
"key_set", "disclosure", "training_text", "test_hint_text", "warning": {title_text, sent_text,
provider_text, unseen_text, confirm_text, cancel_text, "catalog_text": "Réglages par défaut… Prix
inconnu…"|null}|null, "last_test"}}`. Modèle refusé (`CloudChoiceRefused`) : `200 {"provider",
"model": {"id", "ref": null, "disabled_text"}}`. `404` fournisseur inconnu.

**`POST /api/intentions/set_provider_key`** `{"provider": "mistral", "key": "<SecretStr>"}` →
`200 {"key_set": true, "message_text": "Clé enregistrée pour Mistral AI…", "provider": <carte>}`.
Classe (b) (`409` hors `idle`/`diagnostic`). Clé rognée, `ApiKeySet(id="provider:<id>",
host=provider.host)` → événement `effect_applied {effect: api_key_set, id: "provider:<id>",
key_set: true}` ; modèle cloud actif de ce fournisseur : `use_api_key` ; puis lecture `force`.
`409` clé vide (`diagnostic.cloud.key_empty`) ou non enregistrée ; `404` fournisseur inconnu ;
`422 {"detail", "errors": [{"loc", "type"}]}` sans la valeur.

### Livré

- `config.py` : `provider_key(provider, cfg=None)`, `provider_key_source`,
  `provider_key_host_changed` ; ordre `provider:<id>` > anciens emplacements des modèles
  déclarés (activés ou non) du fournisseur, même hôte > `key_env`. `cloud_key(entry)` lit
  aussi, en dernier recours avant `key_env`, les emplacements des modèles frères (même
  fournisseur, même hôte) : un modèle de catalogue et Gemma prennent une clé saisie avant C5
  pour Gemini. La configuration n'est relue que si une telle clé peut exister.
  `Config.cloud_models_disabled`.
- `models/cloud_catalog.py` : `cached_summary(provider_id)`, mémo par mtime et taille.
- `session/diagnostic.py` : `UnknownProvider`, `PROVIDER_LOGOS`, cartes, `refresh_provider_catalog`
  (dernier `CatalogState` par fournisseur, perdu au redémarrage), `provider_catalog`,
  `set_provider_key`, `catalog_transport` (tests).
- `web/app.py` : les trois routes ci-dessus.
- `harness-lab.toml` : commentaires de clé (:388, :430, Gemma, Anthropic), exemple OpenRouter.
- `content/messages.yaml` + en/de : `diagnostic.cloud.gone`, `web.unknown.cloud_provider`.
- Tests : `tests/test_cloud_provider_cards.py` (33 cas). Aucun réalignement nécessaire
  (`test_web_app`, `test_cloud_providers`, `test_model_catalog` passent tels quels).

## Reports

- C5b : `diagnostic.html`, `ui.yaml`, E2E (fiche C5, section 5). Le front actuel garde
  `cloud.models`, `set_api_key{id}`, `select_model`, `test_cloud_model`.
- `GET /api/cloud/catalog/{provider}` relit la liste gardée à chaque appel (OpenRouter
  ~1 Mo) ; à mémoriser comme `cached_summary` si la page l'appelle souvent.
- `cloud_key(entry)` d'un modèle sans clé propre relit `harness-lab.toml` quand
  `api_keys.json` contient une clé du même hôte hors emplacement fournisseur ; coût borné.
- Logos : table `PROVIDER_LOGOS` en code (4 logos déjà sourcés) ; à déplacer en contenu si
  C5b ajoute des logos.

## Revue

### Passe 1 (2026-12-18, SHA revu 1baa664f, CI absente : branche non poussée, consigne de l'orchestrateur)

Base à jour (main 18825305). Contrats JSON de « C5a livrée » inchangés.

- Important · medium · second avis 2 · corrigé : une lecture de liste lancée avec l'ancienne clé (401) qui finit après `set_provider_key` écrasait l'état de la lecture faite avec la nouvelle clé (carte « refusée » avec une clé bonne). Jeton de génération par fournisseur (`_key_generations`, levé par `set_provider_key` sous `_catalog_lock`) : une lecture n'écrit son état que si la génération n'a pas bougé. Test `test_a_reading_with_the_former_key_never_overwrites_the_new_keys_state` (échoue sans le correctif).
- Nit · low · second avis 3 · corrigé : `set_provider_key` vérifie le fournisseur avant la classe (b) (404 avant 409). Test `test_an_unknown_provider_is_404_even_while_the_session_is_busy`.
- Nit · low · second avis 1 · corrigé : test de l'ordre clé d'un modèle frère > `key_env` (`test_a_siblings_former_key_comes_before_the_variable`).
- Nit · low · second avis 5 · corrigé : `cloud_key`, `api_key_host_changed` (et `_file_key`) prennent un `cfg` facultatif ; le diagnostic passe `self.cfg` (plus de relecture de `harness-lab.toml`, ~3,4 ms, par modèle sans clé propre). Le chemin d'envoi garde `load_config()` (une lecture par envoi, seulement si une clé d'un frère peut exister).
- Nit · low · second avis 4 · rejeté : `self.cfg` sert aux fournisseurs et modèles déclarés, `load_config()` au seul `cloud_last_models` (une lecture par requête), comme le veut la fiche (la photo `session.cfg` ne voit pas le dernier choix). Pas de divergence à corriger.
- Nit · low · second avis (tests manquants) · corrigé : `test_a_refused_key_never_reaches_the_logs` (caplog DEBUG sur le chemin 401, la clé absente des logs).
- Complexité : 0 constat (`_catalog_states` borné par le nombre de fournisseurs ; `cached_summary` mémorisé par mtime et taille).

### Passe 2 (2026-12-18, SHA revu f239d9ae, CI absente : vérifiée après push)
Passe 2 : rien d'Important. Revue limitée au correctif de la passe 1 (`git diff 1baa664f..f239d9ae`).
- Nit · low · reviewer · corrigé : le compteur de génération montait avant l'écriture de la clé ; une lecture lancée dans cet intervalle lisait le compteur neuf avec l'ancienne clé et pouvait encore écrire un « clé refusée ». Le compteur monte désormais après `apply_setting` (sous `_catalog_lock`) : toute lecture lancée avant l'écriture est écartée, toute lecture lancée après lit la nouvelle clé. Un échec d'écriture (`OSError`) ne touche plus au compteur.
- Vérifié, sans constat : compteur lu sous verrou avant `provider_key`, comparaison et écriture sous le même verrou, réseau hors verrou ; une lecture réussie tardive avec l'ancienne clé est écartée de la même façon. Pas de chemin « clé effacée » côté fournisseur (clé vide refusée). Le `cfg` passé ne sert qu'à la liste des modèles déclarés : les clés sont relues dans `api_keys.json` à chaque appel, une clé saisie après le lancement reste vue. AD-20 tenu (aucune valeur de clé dans les réponses ni les logs).
- Nit · low · reviewer · reporté : `set_cloud_key` (clé d'un modèle, ancien emplacement lu par `provider_key` en repli) ne monte pas le compteur ni ne relit la liste ; un état « clé refusée » du fournisseur peut rester affiché jusqu'à la lecture suivante. À reprendre si C5b garde la saisie par modèle.
- Complexité : 0 constat.
