---
id: SPEC-J5-modele-actif-par-categorie
status: review
story: J5 (lot J, cadrage AM-5, § 2) ; dépend de J4 (page), J2 (garde-fous) ; contrat 3 du SPEC ; D1 A
---

# J5 : modèle actif par catégorie (reranking, décision)

## Objectif
Depuis la carte d'un modèle de l'onglet « Autres modèles », l'apprenant rend actif le modèle que sert la brique, après avoir lu la conséquence. Le choix est écrit dans `settings.json` (`active_models`) ; sans valeur, le toml vaut, comme avant.

## Contrat (intention, classe b)
- `POST /api/intentions/select_other_model` `{category: "reranking"|"decision", id: str}` ; autre catégorie : 422 (embedding = J6, garde-fous = D5, compression = lot J-compression).
- Accepté en `idle` seulement (même garde que `select_model`, `_diagnostic_class_b` + état de la séance) ; sinon 409 `web.refused_now` avec la raison de la séance.
- Réponse 200 : `{category, id, active: true, message_text}` ; la page relit `GET /api/other_models` (carte BGE : plus « Actif »).
- Refus (409, texte chiffré, `settings.json` inchangé, ancien modèle toujours chargé) : budget mémoire (« Pas assez de mémoire pour <modèle> : N Mo demandés, M Mo libres. <ancien> reste actif. ») ; modèle absent du disque (fichiers manquants nommés) ; id inconnu (422).
- Écriture : `SettingWrite(key="active_models", value={category: id}, merge=True)` via `apply_setting` (`session/effects.py`), **après** le chargement réussi du nouveau modèle.
- Registre : `OtherModel.activable` vaut `true` pour un modèle local présent sur le disque, de catégorie reranking, non actif ; `state="active"` pour l'actif (aujourd'hui `_local` rend toujours `available`).

## Où se lit `active_models`, et l'ordre
`config.py` : propriété `active_models` (dict `{catégorie: id}`, lecture tolérante comme `selected_model` : non-dict, clé inconnue ou valeur non-chaîne ignorés ; `guardrail_*` ignorés, réservés D5). Ordre de résolution du reranker de la brique : `active_models.reranking` (cherché dans `[rag.reranker]` puis `[[rag_lab.rerankers]]`) > `[rag.reranker]`. Même ordre pour `decision` (classifieur `[rag_lab.decision.classifier]`).
Point de lecture : `_load_rag` (`self._rerank_model`, ~l. 3549) via une fonction pure de `session/active_models.py` (`resolve(cfg, settings, category) -> (modèle, avertissement | None)`) ; `Config.values` est figé au démarrage, la valeur est donc lue dans `read_settings()` (voir Q1).

## Cas d'erreur
| Cas | Comportement |
|---|---|
| id retiré du toml (au démarrage ou à la lecture) | le modèle du toml sert ; `reason_text`/avertissement écrit dans la carte du modèle du toml (« Le modèle choisi n'existe plus : <id>. Retour à <toml>. ») ; la valeur périmée n'est pas effacée de `settings.json` (Q4) |
| modèle absent du disque | refus 409 avant tout chargement ; la carte propose « Télécharger », pas « Rendre actif » (`activable=false`) |
| budget mémoire insuffisant | `LoadRegistry.check_component` avant de libérer l'ancien ; refus chiffré ; ancien chargé, rien écrit |
| hors `idle` (tour, téléchargement, chargement) | 409, raison de la séance ; le bouton est grisé avec la raison écrite (`setUnavailable`) |
| même id que l'actif | 200 sans effet, sans écriture |
| écriture impossible après chargement | le modèle reste actif pour la séance, message « non enregistré » (modèle de `claude_cache`) |

## Interface
Bouton « Rendre actif » dans `drawCard` (`other-models.js`) quand `activable`, gabarit de bouton commun. Clic : confirmation en ligne dans la carte (pas de `confirm()`), avec la conséquence écrite avant : « Le prochain tour avec reranking passera par ce modèle. Rien à refaire. » ; `aria-live="polite"` pour le résultat ou le refus. Textes `other_models.active.*` (messages.yaml) et `diagnostic.other_models.cards.*` pour la page, surcouches `en` et `de` réelles.

## Pas touché
Atelier RAG (D1 A) : ses étapes, `[[rag_lab.rerankers]]` comme options, sa route « declared » (`_rag_lab_declared_reranker`, ~l. 14215) gardent le reranker du **toml**, pas l'actif (Q2). Embedding (J6), garde-fous, compression. Cibles `download_model`. `app_session.py` ne gagne que les appels ; la logique va dans `session/active_models.py`.

## Fichiers et tests
`config.py`, `session/active_models.py` (nouveau), `session/app_session.py`, `models/other_models.py` (`activable`, `active`, avertissement), `web/app.py` (route + modèle Pydantic), `web/static/other-models.js` (+ css), `content/messages.yaml`, `content/ui.yaml`, surcouches, `changes/J5.md`.
- `tests/test_active_models.py` (nouveau) : lecture tolérante et ordre `active_models > toml` ; intention (422 catégorie, 409 hors idle, 409 absent du disque, 409 budget chiffré avec ancien gardé et fichier inchangé, 200 + fichier + trace du tour suivant) ; id retiré avec avertissement ; même id ; échec d'écriture. Faux reranker de `tests/fake_reranker.py`, `tmp_path`, pas de mock interne.
- `tests/test_rag_rerank.py` et `tests/test_rag_lab_decision.py` : réaligner ce qui lit `_rerank_model` / le classifieur (label du filtre, étape « declared » de l'atelier inchangée).
- `tests/test_other_models.py` : `activable`, état `active`. `tests/test_ui_texts.py` et gardes de textes : parité des clés.
- E2E `rag_rerank` (le tour passe par Qwen3 après « Rendre actif », trace) et `other_models` (bouton, confirmation, refus, carte BGE non active), fr et de, 1280 × 720 ; aussi `diagnostic` (CA9).

## Questions ouvertes (recommandation)
1. **Où lire `active_models` ?** `Config.values` est figé au démarrage. Reco : relire `config.read_settings()` à chaque `_load_rag` et à chaque appel du registre (comme `claude_cache`), sans recharger le `Config`.
2. **D1 A et `_rerank_model`.** L'atelier utilise `self._rerank_model` pour son option « declared », son filtre local (l. 13254) et le téléchargement `rag_reranker`. Si `_rerank_model` devient l'actif, l'atelier change. Reco : garder `_rerank_model` = actif de la brique (carte RAG, cible `rag_reranker`) et ajouter `_declared_rerank_model` (toml) pour l'atelier.
3. **Catégorie `decision`.** Le classifieur (`[rag_lab.decision.classifier]`) et l'API OpenRouter ne servent que System One, donc l'atelier (`used_by` = atelier seul) : la brique n'a aucun consommateur de décision, et D1 A interdit de toucher l'atelier. Le texte de la story (« _rag_lab_decision_states lit le classifieur actif ») contredit D1 A. Reco : J5 livre le reranking ; `decision` accepté par l'intention mais `activable=false` partout (il n'y a qu'un local et un cloud, et rien à servir), à rouvrir quand la brique aura un routeur. Alternative : retirer `decision` du contrat de J5.
4. **Valeur périmée.** Reco : la laisser dans `settings.json` (le modèle peut revenir au toml), avertissement affiché à chaque lecture ; elle s'efface au prochain « Rendre actif ».
5. **Retour au toml.** Rendre actif le modèle du toml écrit son id (explicite) plutôt que d'effacer la clé. Reco : écrire l'id, plus simple et testable.
6. **Reranking éteint** (brique RAG ou sous-option off). Reco : le choix est écrit sans chargement, le budget est contrôlé au prochain chargement, et le refus chiffré d'alors laisse « Reranking indisponible » avec la raison (comportement existant) ; l'intention ne renvoie « refus budget » que si l'ancien est chargé.
7. **Rebase J7** (boutons de téléchargement, `other-models.js`/`pages.css`) avant le code. Reco : rebaser, puis ajouter le bouton dans la même zone `om-foot`.
8. **Numéros de lignes de `invoke_dev_with`** périmés (config.py 1843→~1969, `_load_rag` 3291→~3549, `_load_reranker` 4007→~4274, `_rag_lab_decision_states` 12184→~13232, `select_model` app.py 1326→~1447) : repérés par symbole.

## Décisions (orchestrateur, 2026-12-21)
1. `active_models` relu par `read_settings()` à chaque `_load_rag` et chaque appel du registre ; pas de cache figé.
2. `_rerank_model` = actif de la brique ; `_declared_rerank_model` (toml) pour l'atelier (option « declared », filtre local, cible `rag_reranker`) : l'atelier ne change pas de comportement (testé).
3. `decision` accepté par le contrat mais `activable=false` partout, raison écrite dans la carte : « Aucun tour du Harnais ne passe par un modèle de décision pour l'instant. » **Écart à faire confirmer par Anaël.**
4. Valeur périmée gardée ; avertissement sur la carte du modèle du toml ; effacée au prochain « Rendre actif ».
5. Revenir au toml : écrire l'id explicite.
6. Reranking éteint : choix écrit sans chargement ; refus « budget » seulement si l'ancien est chargé.
7. Backend et tests d'abord ; rebase sur J7 avant `other-models.js` si fusionnée, sinon à la fin.
8. Écriture dans `settings.json` après les contrôles disque et budget ; le chargement du nouveau modèle se fait sur le worker (son refus éventuel s'affiche comme aujourd'hui sur la sous-option).
9. (Revue, passe 1) Un fichier abîmé ne fait pas perdre l'ancien reranker : la bascule libère l'ancien et charge le nouveau sur le worker ; si ce chargement échoue (sha256, chargeur), l'ancien redevient le reranker de la brique, est rechargé et réécrit dans `active_models`, avec un `harness_error` écrit (« <nouveau> n'a pas pu être chargé. » / « Le choix est annulé : <ancien> sert de nouveau le reranking de la brique. »). Retenu plutôt que « charger avant de libérer » : le budget, compté en remplacement, n'autorise pas les deux modèles à la fois.

## Revue

### Passe 1 (2026-12-21, SHA revu e3d08046, CI absente)
Rebase sur origin/main (203aea1d, Q14) sans conflit, 3 commits gardés ; J7 non fusionnée, non prise. CI de branche absente (`ci.yml` : PR et push sur main seulement).
- Important, medium, second avis 1 : course réelle (test rouge sur l'ancien code) : un chargement de l'ancien reranker en cours sur le worker se posait après la bascule. Corrigé : `_sync_reranker` ne garde un chargement que si `_rerank_model` a toujours le même id ; test `test_a_load_in_flight_of_the_old_reranker_is_not_kept_after_the_swap`.
- Important, medium, second avis 2 : après échec d'écriture, la carte relisait settings.json (ancien « Actif ») et un `_load_rag` revenait à l'ancien ; le « déjà actif » comparait au fichier. Corrigé : choix non enregistré gardé par la séance (`_active_unsaved`), passé à `resolve_reranker` et au registre ; « déjà actif » comparé au modèle servi ; test de la carte et du rechargement.
- Important, medium, second avis 3 : un fichier corrompu faisait perdre l'ancien. Corrigé par retour à l'ancien sur échec de chargement (décision 9) ; test avec sha256 faux.
- Nit, low, second avis 4 : confirmé, le refus budget au chargement suivant (reranking éteint au moment du choix) est écrit sur la sous-option et en `harness_error` ; test ajouté.
- Nit, low, second avis 5 : en partie : refus « absent », refus budget et écriture sortis dans `session/active_models.py` ; `app_session.py` reste à +146 lignes (bascule sous verrou et retour à l'ancien manipulent l'état de la séance).
- Nit, low, second avis 6 : docstring corrigée.
- Important, low, second avis 7 : réel ; contrôle `idle`, budget et bascule (`_reranker`, `_rerank_model`) sous un seul `_lock`, fermeture de l'ancien hors verrou sur un objet que plus personne ne peut emprunter.
- Nit, low, second avis 9 : rejeté : `harness_lab_e2e.py` n'est lancé que par `tools/e2e/stack.py` (aucun import ailleurs), comme ses autres greffes.
- Nit, low, second avis 10 : corrigé : le test d'échec d'écriture utilise un vrai settings.json illisible, plus de monkeypatch.
- Pre-existing activé par J5, low, second avis 11 : corrigé (petit, perte de données) : `save_setting` et `merge_setting` refusent (OSError) d'écrire par-dessus un settings.json existant illisible ; `test_an_unreadable_settings_file_is_never_rewritten`.
- Second avis 8 : à confirmer par Anaël, non traité.
- Complexité : 0 constat.

### Passe 2 (2026-12-21, SHA revu 5215f787, CI absente)
- Aucun constat Important. Relu et confirmé : `_sync_reranker` ferme le modèle chargé pour rien (`_close_reranker(loaded)` si l'id n'est plus `_rerank_model`) ; `_active_unsaved` est lu par la carte, `resolve_reranker` et `other_models_view`, et vidé par `record` au premier enregistrement réussi ; le retour à l'ancien réécrit `active_models` et écrit le message, `_rerank_fallback` remis à `None` avant le retour, donc pas de boucle si l'ancien échoue aussi ; un seul `_lock`, l'ancien est détaché sous verrou (`_reranker = None`) puis fermé dehors, aucun tour ne peut l'emprunter (état `idle` exigé).
- `save_setting` / `merge_setting` (OSError sur fichier illisible) : tous les appelants rattrapent (`_persist` des sondes, `set_language`, route `settings`, `apply_setting` dans `_save_choice`, `_save_window`, cache Claude, `_forget_choice`, `diagnostic_shown`, `active_models.record`) ; les clés cloud passent par `write_api_key`, fichier distinct. Aucun appelant à corriger.
