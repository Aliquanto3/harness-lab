---
status: review
---
# E3 — Avertissement cloud lisible : tableau et pictogrammes

Retour de recette du 2026-12-19, validé par Anaël (« Lancer la refonte »). L'avertissement affiché avant de choisir un modèle cloud a les bonnes informations, mais sa deuxième puce colle l'offre, les règles pour l'Europe, l'usage des données et la clé dans un seul paragraphe.

## Constat dans le code
- `cloud.warning_fr` (src/harness_lab/cloud.py) assemble trois points : `sent_text`, `provider_text` et `unseen_text`. `provider_text` est obtenu en ajoutant `notes_text` au bout de « Ce qu'en fait le fournisseur : entraînement {entrainement}.{essai} ».
- `notes_text` est un texte libre saisi par l'opérateur dans `[[cloud.providers]]` ou `[[cloud.models]]` (harness-lab.toml). Il est hérité du fournisseur (`_INHERITED_NAMES`, `_with_provider` dans config.py). Il n'est pas traduit : les textes d'opérateur restent en français, seuls les libellés le sont.
- Le rendu se fait dans deux fenêtres :
  - dans l'atelier : `openCloudWarning` (web/static/app.js), avec `<ul id="cloud-warning-points">` dans index.html ;
  - sur la page Modèles : web/static/diagnostic.html vers la ligne 1823.
- `notes_text` s'affiche aussi dans deux cartes de la page Modèles (diagnostic.html vers 975 et 1616), et dans `disclosure()`, qui sert à l'infobulle de l'indicateur.

## Objectif
Le deuxième point devient un tableau à deux colonnes : pictogramme et libellé, puis valeur. Chaque point porte un pictogramme. Les faits ne changent pas ; seule leur présentation change.

## Maquette (fr)
```
☁️ Ce modèle tourne hors de votre poste
📤 Ce qui part        <texte sent_text inchangé>
🏢 Ce qu'en fait le fournisseur
   🎓 Entraînement    Non — <training_note_text>
   🗄️ Conservation    <retention_text>
   💳 Offre           <offer_text> [+ « Offre d'essai : pas conçue pour un usage durable. » si trial]
   🇪🇺 Europe          <region_text>
   🔑 Clé             <key_note_text>
   ⚠️ Avant le 1er appel <before_text>
   📝 À savoir        <notes_text>   (reste, s'il en reste)
   📅 Conditions relues le <terms_checked>
👁️ Ce que le harnais ne voit plus   <unseen_text inchangé>
```
Une ligne dont la valeur est vide n'est pas affichée. La ligne « Entraînement » est toujours là : elle reprend `training_text[training]`, suivi de « — » et de `training_note_text` quand cette note existe.

## Contrat
- **Nouveaux champs facultatifs** sur `CloudModel` et `CloudProvider` : `training_note_text`, `retention_text`, `offer_text`, `region_text`, `key_note_text`, `before_text`, ainsi que `terms_checked`, une date `AAAA-MM-JJ` en chaîne, facultative.
  - Ils utilisent `_text_alias` comme `notes_text` et s'héritent du fournisseur comme lui (`_INHERITED_NAMES` et `_with_provider`).
  - Un `notes_text` existant continue de se charger et s'affiche dans la ligne « À savoir ». C'est la compatibilité des `harness-lab.toml` et `settings.json` d'opérateur, et de la fixture `tests/fixtures/cloud_models_effective_v2_2_0.json`.
- **`warning_fr`** renvoie en plus `provider_rows: [{"key", "icon", "label_text", "value_text"}]`, dans l'ordre de la maquette, sans les lignes vides, ainsi que `icons: {"sent", "provider", "unseen"}`.
  - `provider_text` reste un texte plat, une phrase par ligne sous la forme « libellé : valeur. ». Il sert à l'infobulle et à tout appelant existant.
- **Libellés et pictogrammes** dans `content/cloud.yaml`, sous `warning.rows.<key>.label_text` et `warning.rows.<key>.icon`, traduits dans `content/i18n/en/cloud.yaml` et `content/i18n/de/cloud.yaml`. Les valeurs, elles, restent des textes d'opérateur.
- **Les deux fenêtres** affichent les trois points avec leur pictogramme. Le point fournisseur contient un tableau sémantique (`<table>`, avec un `<th scope="row">` par libellé). Les pictogrammes sont dans un `<span aria-hidden="true">`. Le libellé texte reste lisible par les lecteurs d'écran.
  - Mêmes règles CSS dans les deux pages, avec les variables de thème existantes (clair, sombre, projection). La fenêtre fait au plus 40rem de large, et la colonne des libellés ne passe pas à la ligne.
- **Les cartes de la page Modèles** (diagnostic.html, vers 975 et 1616) affichent les mêmes lignes, sous forme de liste de définitions, à la place du paragraphe `notes_text`. Elles s'appuient sur les champs renvoyés par `/api/diagnostic` (à ajouter à côté de `notes_text`, diagnostic.py:1305 et l'équivalent des modèles).
- **`disclosure()`** gagne les mêmes champs, pour l'infobulle de l'indicateur. L'infobulle reste en texte : une ligne par champ.

## Réécriture des notes (harness-lab.toml)
Répartir le `notes_text` actuel de chaque `[[cloud.providers]]` et de chaque `[[cloud.models]]` actif (groq, mistral, google, anthropic, openai, openrouter, gemini, gemma) dans les nouveaux champs.
- **Mêmes faits et mêmes dates**, rien d'inventé ni de supprimé. Tout ce qui n'entre dans aucun champ reste dans `notes_text`.
- **Date de relecture :** « conditions relues le 2026-09-30 » ou « relevées le 2026-10-03 » deviennent `terms_checked`.
- **Exemples commentés :** les exemples en commentaire du même fichier (vers les lignes 759, 819, 840, 873 et 887) suivent le même modèle.
- **Gemma :** `training = "no"` et `training_note_text = "règles de l'offre payante pour l'EEE, la Suisse et le Royaume-Uni, quota gratuit compris"`. La phrase « la page tarifaire dit que l'offre gratuite sert à améliorer les produits Google » reste, dans la valeur de `region_text`, sans contradiction apparente.

## Contraintes
- AD-20 : aucune clé dans ces champs ni dans les réponses.
- AD-21 : la fenêtre ne s'ouvre jamais sans son texte, et rien ne change avant « Utiliser ce modèle ».
- Textes d'interface en français par défaut ; libellés en en et de. Le guillemet propre à chaque langue est vérifié par `test_translation_quotes_as_its_language`.
- Pas de nouvelle dépendance.

## Critères d'acceptation
- **Étant donné** le modèle cloud gemma, **quand** sa fenêtre s'ouvre (atelier et page Modèles), **alors** le point fournisseur est un tableau qui contient les lignes Entraînement (« Non — règles de l'offre payante… »), Offre, Europe, Clé et Conditions relues le 2026-09-30, et pas de ligne vide.
- **Étant donné** une entrée d'opérateur qui n'a que `notes_text`, **quand** elle se charge, **alors** la fenêtre montre Entraînement et « À savoir » avec ce texte, et l'ancien `provider_text` plat existe toujours.
- **Étant donné** la langue en ou de, **alors** les libellés et l'en-tête sont traduits et les valeurs restent celles de l'opérateur.
- **Étant donné** un lecteur d'écran, **alors** chaque ligne se lit « libellé, valeur », sans le pictogramme.
- **Étant donné** la fixture `cloud_models_effective_v2_2_0.json`, **alors** elle se charge toujours.

## Tests à réaligner
- `tests/test_cloud.py` (lignes 1291 à 1294 : les faits de gemma et gemini lus dans les nouveaux champs), `tests/test_cloud_providers.py`, `tests/test_cloud_provider_cards.py`, `tests/test_text_fields.py` et `tests/test_ui_texts.py` (nouvelles clés en, de et fr).
- `tools/e2e/stack.py` (faux fournisseurs avec quelques champs) et les scénarios E2E qui ouvrent la fenêtre cloud ou lisent les cartes fournisseurs.

## Précisions après relecture de la spec (second avis, 2026-12-19) — elles priment sur ce qui précède
1. **Fixture v2.2.0** (`tests/test_cloud_providers.py:54-62`, égalité exacte) : le test compare désormais les `model_dump` **sans** les nouveaux champs ni `notes_text`. Un test ajouté vérifie que, pour chaque modèle de la fixture, chaque date et chaque nom de variable d'environnement de l'ancien `notes_text` se retrouve dans les nouveaux champs (aucun fait perdu).
2. **Carte mistral** (`tests/test_cloud_provider_cards.py:162-180`) : réaligner le dict attendu sur les nouveaux champs.
3. **Héritage** : `training_note_text` n'est hérité que si `training` l'est aussi, donc jamais pour un agrégateur (`training = unknown`). Les autres champs s'héritent un par un, comme `notes_text`. Chaque modèle migré (gemini, gemma…) déclare explicitement les champs qui le concernent. Une valeur `""` bloque l'héritage, comme aujourd'hui.
4. **Gemma** : « la page tarifaire dit que l'offre gratuite sert à améliorer les produits Google » concerne les utilisateurs hors EEE. La phrase va dans `notes_text` (« À savoir »), formulée « Hors EEE, Suisse et Royaume-Uni : … », et non dans `region_text`.
5. **`disclosure(entry, content)`** : nouvelle signature, avec ses trois appelants (`cloud.py:176`, `diagnostic.py:1194` et `1438`). Sans contenu lisible, les champs bruts restent et les lignes sont omises.
6. **Pas d'alias `*_fr`** sur les nouveaux champs (convention « 2/5 » de config.py:85-93) : ce sont des champs simples `*_text`.
7. **Noms dans le code** : la classe est `WarningText` (cloud.py:17), qui déclare `rows` et `icons`. Les clés YAML sont `warning.icons.{sent,provider,unseen}` et `warning.rows.<key>.{icon,label_text}`. `warning_fr` est typé `dict[str, Any]`.
8. **Parité des langues** : ajouter, dans `tests/test_i18n.py`, la parité des clés `warning.rows` et `warning.icons` en fr, en et de, sur le modèle de `training_text` (vers 363-365). La remarque sur `test_translation_quotes_as_its_language` est retirée : ce test ne lit que ui.yaml.
9. **Divers** :
   - mettre à jour le bloc de commentaires de harness-lab.toml (lignes 393-425) qui décrit les champs hérités ;
   - `trial_text` commence par une espace : la ligne « Offre » le prend après `strip()` ;
   - `terms_checked` est validé par `^\d{4}-\d{2}-\d{2}$`.
10. **E2E** : `run_e2e.py:449` et `9667` lisent « Faux fournisseur (e2e) » dans la fenêtre ; garder `{fournisseur}` dans `sent_text`. Ajouter à `tools/e2e/stack.py` un `offer_text` et un `terms_checked` au faux fournisseur, et une vérification E2E que la fenêtre contient un `<table>` avec la ligne « Offre ».

## Réalisation (dev-story, 2026-12-19)
- `warning.provider_text` (cloud.yaml) devient l'intitulé du point fournisseur, renvoyé aussi en `provider_heading_text` ; le `provider_text` renvoyé reste plat : l'intitulé, puis une ligne « libellé : valeur. » par ligne du tableau (`warning.row_text`, et `rows.terms_checked.row_text` pour « Conditions relues le 2026-09-30. »).
- `config.POLICY_FIELDS` liste les champs de politique de données ; `cloud.policy_rows` construit les lignes pour un modèle comme pour un fournisseur ; la carte fournisseur de `/api/diagnostic` gagne ces champs et `policy_rows`.
- `disclosure(entry, content)` gagne les champs bruts et `lines_text` (une ligne par champ, `None` sans contenu lisible).
- Règles CSS communes dans pages.css (chargé par les deux pages) plutôt qu'app.css ; la fenêtre fait au plus 40rem.
- Cartes de la page Modèles : les lignes en `<dt>`/`<dd>` sans pictogramme (les clés des faits lues par l'E2E restent du texte), « Entraînement » garde son libellé de carte et prend la valeur avec sa note.
- Le titre de la fenêtre n'a pas de pictogramme (☁️ de la maquette) : le contrat ne prévoit que `icons.{sent,provider,unseen}`.
- E2E : `_cloud_warning_table` vérifie le tableau dans `diagnostic` et `model_switch` ; capture `22a-avertissement-cloud-atelier.jpg`.

## Revue

### Passe 1 (2026-12-19, SHA revu 0cba352f, CI absente)
Base origin/main 05c2ce86 inchangée, pas de rebase. CI absente : le workflow ne part que sur une PR (`pull_request`) et la branche n'en a pas encore ; elle jouera la suite complète à l'ouverture de la PR.
- Nit, low, second avis 1 (`lines_text` lu par aucune interface) : rejeté. La précision 5 et le § « disclosure() » le demandent (une ligne par champ, `None` sans contenu lisible) ; il fait partie du contrat `active_model.disclosure` (AD-20), testé.
- Nit, low, second avis 2 (note d'entraînement d'un agrégateur affichée « Inconnu — note » sur sa carte) : corrigé. `policy_rows` n'ajoute la note que si l'entraînement affiché est celui de la source ; test `test_a_training_note_is_never_shown_with_another_training`.
- Nit, low, second avis 3 (test « aucun fait perdu » limité aux dates et variables) : corrigé. Il vérifie aussi les nombres (« 30 », « 429 », « 3.6 »), les segments « entre guillemets » et les chemins de menu (« Admin Console > Privacy »).
- Nit, low, second avis 4 (pas de contrôle contre une clé collée dans les nouveaux champs) : rejeté. `notes_text` n'a jamais eu ce contrôle (aucun dans config.py) ; ces champs viennent de harness-lab.toml, écrit par l'opérateur.
- Nit, low, second avis 5 (gemma : « Entraînement : Non », réserve hors EEE dans « À savoir ») : rejeté, choix de la précision 4.
- Nit, low, reviewer (carte de modèle d'essai, gemma) : la ligne « Offre » reprend la mention d'essai et la carte garde aussi « Essai : Oui ». Redondance visible, pas fausse ; reporté.
- Ajouts hors contrat (`provider_heading_text`, `row_text`, `lines_text`, `policy_rows`) : relus, cohérents avec la Réalisation, aucun constat. CSS : couleurs par jetons (`--color-line`, `--color-ink-soft`) définis en clair et en sombre, police `body-sm` agrandie en projection ; libellés `nowrap` au plus « Bedingungen geprüft am », tient dans 40rem.
- Complexité : 0 constat (aucune structure qui grossit à l'exécution).
