---
title: 'Page Modèles : mettre en avant ce qui marche, éditeurs et logos'
type: 'feature'
created: '2026-12-18'
status: 'ready-for-dev'
baseline_revision: '440b4592'
---

# Page Modèles : mettre en avant ce qui marche, éditeurs et logos

Origine : retour d'Anaël du 2026-12-18 (décisions validées le même jour). Sur un poste avec
beaucoup de modèles Ollama, la page Modèles affiche une longue liste de lignes rouges
« erreur — Modèle incompatible… » dans « Contrôles », ouvert d'office, et des cartes rouges
« Incompatible » mêlées aux modèles utilisables. Nemotron 3.5 Bolt E4B (NVIDIA, architecture
`gemma4`) est rangé sous « Gemma (Google) ». Liquid AI et OpenBMB n'ont pas de logo.

## Objectif

Le formateur voit d'abord les modèles qui marchent. Les modèles non utilisables restent
consultables, repliés, pour qui cherche un modèle manquant.

## Comportement attendu

1. **Contrôles du poste seulement.** Le panneau « Contrôles » ne liste plus l'échec de la sonde
   d'un fichier (événement `error` émis par `DiagnosticSession` après `probe.incompatible`,
   `session/diagnostic.py` vers la ligne 366) ; ces échecs ne comptent plus dans le résumé
   (`renderChecksSummary`) et n'ouvrent plus le panneau. Les autres erreurs du harnais
   (chargement, tour, brique) restent dans le panneau comme aujourd'hui.
2. **Cartes : les utilisables d'abord.** Les cartes à l'état agrégé `incompatible` (toutes
   leurs sources incompatibles) sortent de leur groupe d'éditeur. Une carte qui a au moins une
   source utilisable reste dans son groupe (inchangé). Une carte « Erreur » (dernier
   chargement en échec, modèle utilisable) reste dans son groupe.
3. **Section repliée « Modèles non utilisables (N) ».** En bas de la liste des modèles, un
   `<details>` fermé par défaut ; une ligne par modèle : nom, éditeur, raison courte (celle de
   la carte) ; le message technique du chargeur (`Failed to load model from file: …`) en petit
   sous la raison. Absente quand N = 0. Le choix ouvert ou fermé de l'utilisateur tient le
   temps de la page (comme `panelChosen`).
4. **Résumé.** En tête de la liste des modèles (ou dans le résumé existant de la recherche),
   « 14 modèles utilisables · 9 non utilisables ». Sans modèle non utilisable : la première
   partie seule.
5. **Éditeur.** `content/models/publishers.yaml` : `names_first: true` sur `nemotron`, pour
   que le nom l'emporte sur une architecture empruntée (`gemma4`). Mêmes surcouches
   `content/i18n/{en,de}/models/publishers.yaml` si elles redéclarent l'entrée.
6. **Logos.** `logo: liquid.png` sur `lfm`, `logo: openbmb.png` sur `minicpm`. Fichiers déjà
   préparés (fond transparent, détourés, 128 px au plus) :
   `C:\Users\Utilisateur\AppData\Local\Temp\claude\s\763335156961\scratchpad\logos-dl\liquid-128.png`
   et `…\openbmb-128.png`, à copier en `src/harness_lab/web/static/logos/liquid.png` et
   `openbmb.png`. Provenance à ajouter dans `logos/SOURCES.md` (le tableau) : avatar de
   l'organisation GitHub officielle, `https://avatars.githubusercontent.com/u/134113674`
   (Liquid4All, Liquid AI) et `https://avatars.githubusercontent.com/u/89920203` (OpenBMB),
   relevé le 2026-12-18, marque de son propriétaire, usage nominatif, diffusion interne ;
   retirer LFM et MiniCPM de la phrase « Sans logo ». `scripts/crop_logos.py` copie depuis la
   banque-visuels : y ajouter ces deux entrées seulement si le script échoue sans elles (ne
   pas le relancer).
7. **Textes** en français dans `content/ui.yaml`, puis `content/i18n/en/ui.yaml` et
   `content/i18n/de/ui.yaml`, mêmes clés.

## Contraintes

- Ne pas changer ce que fait le diagnostic côté serveur (sonde, mémorisation des échecs,
  journal) : l'événement `error` reste émis et journalisé. Pour le distinguer côté page, un
  champ ajouté à son payload (par exemple `source: "probe"` et `path`) est permis ; aucun
  autre schéma d'événement ne change.
- Le sélecteur de modèle de l'atelier (option « (incompatible) » grisée) ne change pas.
- Accessibilité : la section repliée est un vrai `<details>`/`<summary>`, atteignable au
  clavier ; contraste à la charte v2.1, clair et sombre.
- Code en anglais, textes en français puis en, de. `uv`, `ruff`, `pytest`.

## Critères d'acceptation

- **CA1.** Given une sonde qui échoue sur deux fichiers et tous les contrôles du poste OK,
  When la page Modèles finit le diagnostic, Then « Contrôles » est replié, son résumé dit
  « contrôles OK », et aucune ligne « Modèle incompatible » n'y figure.
- **CA2.** Given ces deux fichiers incompatibles, When la liste s'affiche, Then ils ne sont
  dans aucun groupe d'éditeur, la section « Modèles non utilisables (2) » est fermée, et une
  fois ouverte elle montre pour chacun la raison et le message technique.
- **CA3.** Given un contrôle du poste en avertissement (réseau), When la page s'ouvre, Then
  « Contrôles » s'ouvre d'office comme aujourd'hui, en vue détaillée. Amendé par C4 (F12,
  `spec-c4-densite-page-modeles.md`) : en vue compacte, la vue par défaut, « Contrôles » reste
  replié avec son résumé d'une ligne (compte et signe ⚠), et ne s'ouvre d'office qu'à un échec
  bloquant.
- **CA4.** Given une carte à deux sources, une active et une incompatible, When la liste
  s'affiche, Then elle reste dans son groupe avec la pastille « Actif ».
- **CA5.** Given un GGUF d'architecture `gemma4` nommé `NVIDIA-Nemotron-3.5-Bolt-E4B`, When
  le catalogue le range, Then il est sous « Nemotron (NVIDIA) » ; un `gemma-3-4b` reste
  sous « Gemma (Google) ».
- **CA6.** Given les groupes LFM et MiniCPM, When la page s'affiche, Then leurs cartes
  montrent les logos Liquid AI et OpenBMB servis par la page, pas l'initiale.

## Tests à écrire ou réaligner

- `tests/test_model_catalog.py` : cas CA5 dans la table paramétrée existante (vers la
  ligne 453), et en/de comme le test de `names_first` de LFM (vers la ligne 497).
- Test des logos existant (chercher `logo` dans `tests/`) : les deux nouveaux fichiers
  existent et sont servis.
- Payload d'erreur de la sonde, si un champ est ajouté : test dans
  `tests/test_diagnostic*.py`.
- E2E (`tools/e2e/run_e2e.py`) à réaligner : `s_diagnostic` / `_diagnostic_cards` (vers la
  ligne 497 : panneau ouvert d'office seulement sur un contrôle du poste), `s_local_server`
  (vers la ligne 9806 : la ligne Ollama incompatible, `is-unusable`), `s_model_catalog`
  (vers les lignes 10404 à 10445 : carte à sources mixtes, carte « Erreur », panneau en
  avertissement). Ajouter les contrôles CA1 et CA2 à `s_model_catalog` (le faux serveur
  local `tools/e2e/fake_local_server.py` produit déjà un modèle incompatible), avec une
  capture `tools/e2e/screenshots/` de la section dépliée.
- Lancer les E2E par tranches : `uv run --with playwright==1.56.0 python
  tools/e2e/run_e2e.py --channel msedge --only diagnostic,local_server,model_catalog`.

## Revue

### Passe 1 (2026-12-18, SHA revu bd7d7e09, CI absente)

Base origin/main 440b4592 à jour (fetch du jour). Branche non poussée (push exclu par l'orchestrateur) : pas de run CI ; tests ciblés et E2E locaux à la place.

- **Important**, high, second avis 1 : corrigé. Une sonde transitoire (mémoire, délai) ou en exception rend la carte `incompatible` mais son erreur n'avait ni `source` ni `path` : elle restait dans « Contrôles », comptait en échec et ouvrait le panneau. `probe_path` passé aux deux branches ; `source`/`path` déclarés dans `HarnessErrorPayload`.
- **Important**, medium, second avis 2 : corrigé. Ajout de `test_every_probe_failure_is_tagged_for_the_card` (transitoire, délai, réponse illisible), qui échoue sans le correctif.
- **Nit**, low, second avis 3 : rejeté. Le résumé compte tout le diagnostic, comme le compteur « N modèles » ; la section suit les filtres, comme les groupes.
- **Nit**, low, second avis 4 : rejeté. `probeErrors` est borné par le nombre de fichiers, et le message n'est affiché que pour une carte `incompatible` ; une nouvelle sonde l'écrase.
- **Nit**, low, second avis 5 : corrigé. `open` est lu sur la section affichée, sinon sur `unusableOpen`.
- **Nit**, low, second avis 6 : corrigé. Le contrôle CA1 lit `textContent` de `#checks`.
- **Nit**, low, second avis 7 : corrigé. `models.unusable.hint` est affiché sous le titre de la section (`.unusable-hint`).
- **Nit**, low, second avis 8 : rejeté. 120 à 128 px est plus strict que la règle (côté max ≤ 128) ; les logos ne descendent pas sous 120.
- **Nit**, low, consigne (a) : corrigé. Le test touché par la story cherche l'erreur par son `path`, pas par `errors[0]`.
- **Pre-existing**, E2E `diagnostic` (« Test réussi » absent sur le faux modèle cloud) : échoue aussi sur origin/main 440b4592, rejoué le 2026-12-18. Hors story.
