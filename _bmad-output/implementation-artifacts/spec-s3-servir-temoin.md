---
title: 'S3 : servir le modèle témoin à côté du modèle actif'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Faire calculer Granite 4.0 350M dans l'atelier LLM quel que soit le modèle actif, sans appel réseau et sans dépasser le budget mémoire. Rien ne change à l'écran : S5 et S6 emploient ce contrat.

## Réalisation

- `config.py` : `WitnessModel` et `Config.llm_witness`, lecture stricte. `settings.json` ne peut pas surcharger `[llm_lab.witness]`.
- `session/llm_witness.py` : `Witness` charge le fichier au premier calcul (sha256 vérifié une fois par version du fichier), le prête à un calcul (`lease`) et le ferme (`release`). Un verrou empêche de le fermer pendant un calcul.
- `LoadRegistry` : emplacement `llm_lab.witness`. `check` et `check_window` comptent sans le témoin ; `make_room` (chargement d'un modèle, sur le worker) et `check_component` (composants) le libèrent seulement si la place manque et que son départ suffit, puis revérifient sur la mémoire réelle. `preview=True` ne libère rien.
- `app_session.py` : paramètre `engine` de `llm_tokenize`, `llm_generate`, `llm_compare` et `llm_step`, clé `witness` de `lab_state()`, cible `llm_witness`.
- Fenêtre de 2 048 tokens, coût de 640 Mo : 570 Mo mesurés par S2 à 512 tokens, plus le cache.

## Contrat pour S5 et S6

`lab_state().witness` : `state`, `reason_text`, `id`, `label_text`, `license`, `size_mb`, `download`.

| `state` | `reason_text` | `download` |
|---|---|---|
| `ready`, `loaded` | `null` | `null` |
| `absent` | fichier et dossier manquants | `{target: "llm_witness", label_text}` |
| `downloading` | progression | `null` |
| `refused` | mémoire en chiffres, fichier abîmé ou déclaration invalide | `null` |

- Absent, refusé ou séance occupée : 409, `detail` = « Refusé pour l'instant : {raison} ».
- Ce qui n'est connu qu'au calcul (fichier abîmé au premier chargement, échec du moteur, mémoire prise entre-temps, id hors du vocabulaire) : `llm_generation_ended` avec `status: "error"` et `message_text`, sans `llm_generation_started`. Pour `llm_tokenize`, un `harness_error`.
- `reasoning` et `candidates` sont ignorés avec le témoin : jamais de raisonnement, toujours des candidats.
- Une libération n'émet pas d'événement : relire `GET /api/llm_lab` à `session_state`.

## Reports

- S20 : le témoin n'est pas dans la liste « Autres modèles » (ce serait visible à l'écran).
- S5, S6 : `lab_state().sampling`, `candidates` et `twice_zero` décrivent toujours le modèle actif ; le témoin accepte les quatre réglages.
- Une génération du témoin s'arrête à 512 tokens ou à la fin de texte ; un texte continué peut aller au bout.

## Revue

### Passe 1 (2026-12-29, SHA revu daef454f, CI verte sauf windows 4, encore en cours à la lecture)

- Important, medium, second avis 1, corrigé : les garde-fous se chargent hors budget sans libérer le témoin. `GuardrailsManager` appelle `before_load` juste avant le chargement d'un classifieur (premier message contrôlé, ou « Installer ») ; la séance y appelle `make_room` pour 500 Mo, d'après la mesure de `docs/securite.md` (Toxicité et Données personnelles ensemble). Leur chargement n'est toujours ni refusé ni compté : seul le témoin part.
- Important, medium, revue, corrigé : le fichier du témoin, à la racine des modèles, était listé comme modèle de conversation ; il pouvait devenir le modèle par défaut d'un poste neuf, ou un juge local de l'atelier RAG. **Tranché : il n'y apparaît pas** (`discovery._rag_model_files`), comme les modèles du RAG. `granite-4.0-350m-Q4_K_M.gguf`, modèle de conversation facultatif, reste listé. Un chemin donné explicitement reste accepté.
- Nit, low, second avis 2, corrigé : `_make_room` revérifie aussi au rechargement avec une autre fenêtre (`check_window`) ; en cas de refus, le modèle revient avec sa fenêtre.
- Nit, low, second avis 3, corrigé : « Zeugen-Modell » partout en allemand, forme imposée par les messages communs `{noun}-Modell`.
- Nit, low, second avis 4, rejeté : le test raccourcit un délai (`RELEASE_WAIT_S`) pour ne pas attendre 5 s ; aucun module interne n'est remplacé.
- Verrous, vérifié, sans défaut : le calcul et la fermeture prennent le même verrou `_busy`. Le calcul prend `_busy` puis le verrou de séance ; aucun chemin ne libère le témoin en tenant le verrou de séance (les contrôles faits sous ce verrou sont `check`, `check_window` ou `preview=True`).
- Nit, low, revue, reporté : si la mémoire manque pendant la préparation de CodeCarbon en fond et qu'un calcul du témoin démarre, chacun attend l'autre 5 s au plus (`RELEASE_WAIT_S`), puis CodeCarbon est refusé et redemandé à l'appel suivant.
- `lab_state().witness` suffit à S5 et S6 : nom, état, raison, taille et cible de téléchargement. À savoir : `llm_tokenize` ne change pas l'état de la séance, donc S5 doit montrer lui-même l'attente du premier chargement ; S6 ne doit pas griser ses réglages d'après `sampling`, `candidates` ou `twice_zero`, qui décrivent le modèle actif.
- Complexité : 0 constat.
