---
title: 'Budget mémoire adapté au poste et à la carte graphique'
type: 'feature'
created: '2026-12-18'
status: 'review'
baseline_revision: '440b4592'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/deferred-work.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-lot-e-modeles-memoire-refus-arret.md'
  - '{project-root}/CLAUDE.md'
---

# Budget mémoire adapté au poste et à la carte graphique

Origine : demande d'Anaël du 2026-12-18 (entrée correspondante de `deferred-work.md`). Sur un
poste à 32 Go de RAM, dont 15,5 Go libres, avec une carte graphique NVIDIA, HarnessLab refuse
NVIDIA-Nemotron-3.5-Bolt-E4B servi par Ollama : « demande environ 5,0 Go […] pour un budget de
4,0 Go (= plafond [memory] budget_mb) ».

## Partie 1 — Spec fonctionnelle

### Problème

Le budget mémoire protège le PC cible de la formation (16 Go, sans GPU, NFR-2) : HarnessLab ne
doit jamais le faire ramer ni planter. Il vaut aujourd'hui
`min(4 096 Mo ; 60 % de la RAM disponible au lancement)`. Deux défauts sur un poste mieux doté :

1. **Plafond fixe.** 4 096 Mo, quelle que soit la RAM du poste. Un poste à 32 ou 64 Go est
   traité comme le PC cible ; seul un réglage à la main (`budget_mode = "fixed"`) débloque un
   modèle de 5 Go, et ce réglage reste ensuite fixe, même sur un poste plus petit.
2. **Carte graphique ignorée.** Un modèle servi par Ollama ou llama-server sur GPU loge tout
   ou partie de ses poids en mémoire vidéo. HarnessLab compte pourtant toute sa taille en RAM :
   le refus est faux, et le formateur ne voit nulle part que la carte graphique existe.

### Utilisateurs et situations

- **Formateur sur le PC cible (16 Go, sans GPU).** Rien ne change : mêmes budget, refus et
  messages qu'aujourd'hui.
- **Formateur ou développeur sur un poste puissant (32 Go ou plus).** Il charge un modèle
  de 5 à 8 Go sans toucher au fichier de réglages, tant que la RAM libre le permet.
- **Poste avec carte graphique et modèle servi.** La part du modèle en mémoire vidéo ne pèse
  pas sur le budget RAM ; elle est montrée à part.

### Comportement attendu

- **F1. Plafond proportionnel à la RAM totale.** En mode `dynamic`, le plafond suit la RAM
  totale du poste au lieu de 4 096 Mo fixes, avec 4 096 Mo minimum : un poste de 16 Go garde
  4 096 Mo. Le budget reste borné par la part de RAM disponible au lancement (60 %).
- **F2. Mémoire vidéo vue.** Au diagnostic, HarnessLab dit s'il voit une carte graphique,
  laquelle et sa mémoire vidéo (totale et libre), ou qu'il n'en voit pas. La détection ne doit
  jamais bloquer ni ralentir le lancement, ni demander d'installer quoi que ce soit.
- **F3. Part GPU d'un modèle servi.** Pour un modèle servi déjà chargé, HarnessLab sépare ce
  que le serveur loge en RAM de ce qu'il loge en mémoire vidéo. Seule la part RAM est comparée
  au budget. La part vidéo est comparée à la mémoire vidéo libre : au-delà, le serveur
  déborde en RAM, et c'est alors cette part débordée qui compte.
- **F4. Modèle servi pas encore chargé.** Sans répartition connue (Ollama ne la donne
  qu'une fois le modèle chargé), HarnessLab suppose que tout tient en RAM, comme aujourd'hui,
  sauf si la mémoire vidéo libre suffit à tout le modèle : il l'accepte alors et le dit
  (« estimé en mémoire vidéo »). Le refus reste possible au premier appel réel.
- **F5. Fichier GGUF chargé par HarnessLab.** Inchangé : le moteur intégré est la version CPU
  de llama-cpp-python, tout est en RAM.
- **F6. Messages.** La ligne `mémoire` du diagnostic dit la règle appliquée (« plafond de
  8 192 Mo = 25 % des 32 Go de RAM ») et la mémoire vidéo vue. Un refus dit quelle mémoire
  manque (RAM ou vidéo). Fiche modèle : « Mémoire du modèle servi : ≈ 5,4 Go, dont 4,9 Go en
  mémoire vidéo ». En français, anglais et allemand.
- **F7. Réglages respectés.** `budget_mode = "fixed"` garde sa valeur exacte. Un `budget_mb`
  écrit par l'utilisateur en mode `dynamic` reste un plafond imposé (pas de plafond
  proportionnel au-dessus). Un nouveau réglage `[memory] gpu = "auto" | "off"` permet
  d'ignorer la carte graphique (`off` = comportement actuel).

### Hors périmètre

- Charger un GGUF sur GPU dans le processus de HarnessLab (version CUDA ou Vulkan de
  llama-cpp-python) : autre story, contraire à l'installation sans droits administrateur.
- Piloter Ollama ou llama-server (nombre de couches sur GPU, relance) : HarnessLab lit, il
  ne commande pas (lot E).
- Cartes AMD et Intel : détection « carte vue, mémoire inconnue » au mieux ; mesure fine plus
  tard.

### Critères d'acceptation

- **CA1.** Given un poste de 16 Go sans GPU, réglages par défaut, When HarnessLab démarre,
  Then le budget et la ligne `mémoire` du diagnostic sont identiques à la version 2.1.1.
- **CA2.** Given un poste de 32 Go dont 15,5 Go libres, sans réglage `budget_mb`, When on
  choisit un modèle de 5 Go, Then il est accepté et la ligne `mémoire` dit le plafond
  proportionnel appliqué.
- **CA3.** Given un modèle Ollama chargé dont `/api/ps` donne `size` = 5,4 Go et
  `size_vram` = 4,9 Go, When on le choisit avec un budget RAM de 4 Go, Then il est accepté
  (0,5 Go en RAM) et sa fiche montre la part en mémoire vidéo.
- **CA4.** Given `[memory] gpu = "off"`, When on refait CA3, Then il est refusé comme
  aujourd'hui.
- **CA5.** Given un poste sans `nvidia-smi` ni pilote NVIDIA, When HarnessLab démarre, Then
  le diagnostic dit « aucune carte graphique vue », sans erreur ni délai visible (moins de
  2 s de plus).
- **CA6.** Given `budget_mode = "fixed"` et `budget_mb = 6144`, When HarnessLab démarre,
  Then le budget vaut 6 144 Mo, quels que soient la RAM et le GPU.

### Décisions d'Anaël (2026-12-18)

Les trois recommandations sont retenues : 25 % de la RAM totale ; pas de plafond absolu ;
modèle servi pas encore chargé accepté sur la mémoire vidéo libre estimée.

1. **Taux du plafond proportionnel** : 25 % de la RAM totale (16 Go → 4 096 Mo, 32 Go →
   8 192 Mo, 64 Go → 16 384 Mo) ; recommandé, car il redonne exactement 4 096 Mo sur le PC
   cible.
2. **Plafond absolu** au-dessus du proportionnel (par exemple 16 384 Mo) : recommandé non,
   la part de RAM disponible (60 %) protège déjà le poste.
3. **Modèle servi pas encore chargé sur GPU (F4)** : accepter sur la seule estimation de la
   mémoire vidéo libre (recommandé, le serveur décide de toute façon), ou refuser tant que
   la répartition n'est pas connue.

## Partie 2 — Spec technique

### Code concerné

| Fichier | Rôle aujourd'hui | Changement |
|---|---|---|
| `src/harness_lab/config.py` | `DEFAULT_BUDGET_MB`, `MemoryBudget`, `compute_memory_budget(mode, cap_mb, ratio)`, `Config.memory_budget` | Plafond proportionnel, champs GPU, réglage `[memory] gpu` |
| `src/harness_lab/models/gpu.py` (nouveau) | — | Détection de la carte graphique et de sa mémoire vidéo |
| `src/harness_lab/models/servers.py` | `ServedModel.resident_size`, `_served_by` lit `/api/ps` (`size`), `served_bytes` | Lire `size_vram`, rendre la part RAM et la part vidéo |
| `src/harness_lab/models/load_registry.py` | `check`, `_budget_fr`, `_Grant` | Comparer la part RAM au budget, la part vidéo à la VRAM libre ; refus nommant la mémoire qui manque |
| `src/harness_lab/session/diagnostic.py` | ligne `mémoire` (`MemoryBudget.calc_fr`) | Ajout de la mémoire vidéo vue |
| `content/messages.yaml`, `content/ui.yaml` (fr) et `content/i18n/{en,de}/` | `config.budget.calc.*`, `config.budget.short.*`, `models.load_registry.*` | Nouveaux textes |
| Fiche modèle (`web/static/app.js`, texte `ui.yaml` « Mémoire du modèle servi ») | taille seule | « dont X en mémoire vidéo » |

### T1. Plafond proportionnel (`config.py`)

- Nouvelles constantes : `DEFAULT_BUDGET_TOTAL_RATIO = 0.25` (point 1), `BUDGET_MIN_CAP_MB =
  DEFAULT_BUDGET_MB` (4 096).
- `Config.memory_budget` distingue un `budget_mb` **écrit** par l'utilisateur d'un défaut :
  `self.get("memory", "budget_mb", default=None)`. Écrit : plafond imposé, comportement actuel
  (F7). Absent : `cap = max(BUDGET_MIN_CAP_MB, total_ratio × RAM totale)`.
- `compute_memory_budget` reçoit `cap_mb: int | None` ; si `None`, il calcule le plafond
  depuis `total` (lu par `system_memory()`, déjà appelé) ; RAM illisible : 4 096 Mo.
- `MemoryBudget` gagne `cap_source: Literal["setting", "default", "ram_total"]` ; `calc_fr`
  et `short_fr` disent « plafond de 8 192 Mo = 25 % des 32 Go de RAM » pour `ram_total`.
- Formule finale inchangée par ailleurs : `min(cap, max(floor, ratio × disponible))`.
- Réglage optionnel `[memory] budget_total_ratio`, borné à [0,1 ; 0,5], pour ajuster le 25 %.

### T2. Détection de la carte graphique (`models/gpu.py`)

- `@dataclass(frozen=True) class GpuInfo: name: str; total_bytes: int | None;
  free_bytes: int | None; source: Literal["nvml", "nvidia-smi"]`.
- `detect_gpus(timeout: float = 1.5) -> list[GpuInfo]`, appelé une fois au lancement
  (comme `system_memory`), jamais pendant un tour :
  1. NVML par `pynvml` **s'il est importable** (aucune dépendance ajoutée au projet) ;
  2. sinon `nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader,nounits`
     par `subprocess.run(..., timeout=timeout)`, binaire cherché par `shutil.which` ;
  3. toute erreur (absent, délai, sortie illisible) : liste vide, jamais d'exception.
- `[memory] gpu = "off"` : `detect_gpus` n'est pas appelé.
- Résultat rangé dans `MemoryBudget.gpus: tuple[GpuInfo, ...]` (frozen) ; `vram_free_bytes`
  = somme des `free_bytes` connus, ou `None`.

### T3. Répartition RAM / VRAM d'un modèle servi (`servers.py`)

- `ServedModel` gagne `resident_vram: int | None`. `_served_by` (Ollama) lit
  `size_vram` dans chaque entrée de `/api/ps`, à côté de `size` (déjà lu en `resident_size`).
- Nouvelle fonction `served_split(model, path, window) -> tuple[int | None, int]` :
  `(part_ram, part_vram)`. Ollama chargé : `(size - size_vram, size_vram)`. llama-server :
  `(_server_rss, 0)` (la RSS du processus ne compte que la RAM ; la VRAM de llama-server
  n'est pas exposée par `/props` : 0, prudent). Pas chargé : `(served_bytes(...), 0)`.
- `served_bytes` reste la somme, pour l'affichage et les appelants actuels.

### T4. Contrôle du budget (`load_registry.py`)

- `check(label, cost_bytes, slot, vram_bytes: int = 0)` : la part RAM (`cost_bytes`) est
  comparée au budget comme aujourd'hui ; si `vram_bytes > 0` et la VRAM libre est connue,
  `vram_bytes > vram_free` reporte l'excédent en RAM (`cost_bytes += vram_bytes - vram_free`)
  avant la comparaison.
- F4 (point 3, option recommandée) : modèle Ollama non chargé, `gpu` actif, VRAM libre ≥
  coût estimé : `check` appelé avec `cost_bytes = 0, vram_bytes = coût` ; un `_Grant` marqué
  `estimated_vram=True` ; au premier `/api/ps` qui donne la vraie répartition, le registre
  remplace l'estimation.
- `_Grant` gagne `vram: int = 0` ; `_without` n'en tient pas compte (la RSS ne contient
  jamais la VRAM).
- Refus : nouveau message `models.load_registry.refused_vram` quand c'est la VRAM qui manque
  (après débordement, la RAM ne suffit pas non plus), avec les deux chiffres.

### T5. Diagnostic et interface

- Ligne `mémoire` : après la phrase actuelle, « Carte graphique : NVIDIA GeForce RTX 4070,
  12 282 Mo de mémoire vidéo, dont 10 950 Mo libres. » ou « Aucune carte graphique vue. »
  (`config.budget.gpu.*`). Avec `gpu = "off"` : « Carte graphique ignorée ([memory] gpu =
  off). »
- Événement de catalogue des modèles : le champ de mémoire d'une source servie gagne
  `vram_bytes` ; `app.js` affiche « dont X en mémoire vidéo » quand il est positif.
- Textes fr, puis en et de sous `content/i18n/{en,de}/`, mêmes clés.

### T6. Tests

- `tests/test_memory_budget.py` : plafond
  proportionnel à 16, 32 et 64 Go (`system_memory` simulé) ; `budget_mb` écrit gardé ;
  `fixed` inchangé (CA1, CA2, CA6) ; RAM illisible → 4 096 Mo.
- `tests/test_gpu.py` : `nvidia-smi` simulé (sortie normale, deux cartes, sortie vide,
  délai dépassé, binaire absent) ; `pynvml` absent ; `gpu = "off"` n'appelle rien (CA5).
- `tests/test_model_servers.py` : `/api/ps` avec `size_vram` par `httpx.MockTransport` →
  `served_split` (CA3) ; sans `size_vram` → tout en RAM.
- `tests/test_model_switch.py` : acceptation CA3, refus CA4, débordement VRAM → RAM, refus
  `refused_vram`.
- Textes : les tests de couverture des langues existants doivent trouver les nouvelles clés
  en, de.
- E2E : la fiche modèle d'un modèle servi avec part vidéo (faux serveur Ollama du parcours
  E2E, `size_vram` ajouté), une capture.

### T7. À vérifier sur PC

- Poste du 2026-12-18 (32 Go, NVIDIA) : Nemotron 3.5 Bolt E4B via Ollama accepté, fiche
  avec la part vidéo, ligne `mémoire` du diagnostic.
- PC cible (16 Go, sans GPU) : CA1, durée du lancement inchangée.

### Découpage proposé

Une story par couche, dans cet ordre (chacune au plus 3 fichiers source) :
1. T1 plafond proportionnel (config, textes, tests) ;
2. T2 détection GPU et ligne du diagnostic (gpu.py, diagnostic, textes) ;
3. T3 + T4 répartition et contrôle (servers, load_registry, textes) ;
4. T5 fiche modèle (app.js, E2E).

Story 3 à risque moyen (règle de refus) : fiche relue avant le code. Les autres : voie
légère (`dev-story` → `second-avis` → `reviewer`).

## Story B1 livrée (T1, plafond proportionnel)

- `config.py` : `DEFAULT_BUDGET_TOTAL_RATIO`, `BUDGET_MIN_CAP_MB`, `compute_memory_budget(mode, cap_mb | None, ratio, total_ratio)`, `MemoryBudget.cap_source` et `total_ratio`, réglage `[memory] budget_total_ratio` borné à [0,1 ; 0,5].
- CA1 : `cap_source` reste `"default"` quand 25 % de la RAM totale ne dépasse pas 4 096 Mo, donc les textes du PC 16 Go sont ceux de 2.1.1. `"ram_total"` seulement au-dessus.
- `harness-lab.toml` : `budget_mb` mis en commentaire (écrit, il imposerait le plafond et neutraliserait T1).
- Reports : GPU (B2), part vidéo des modèles servis (T3 à T5).
- Note de version : un `harness-lab.toml` local qui garde `budget_mb = 4096` actif (copie
  modifiée de l'ancien fichier) reste plafonné à 4 096 Mo, comme le veut F7 ; le mettre en
  commentaire pour profiter du plafond proportionnel.

## Revue B1

### Passe 1 (2026-12-18, SHA revu 5ad92dd0, CI absente)

Base : origin/main 02edf7cc, à jour (pas de rebase). CI de branche non lancée (branche non
poussée, consigne de l'orchestrateur) : jugement sur tests ciblés locaux.

- Important · medium · second avis 1 · corrigé : RAM totale lue mais RAM disponible à 0, le
  `MemoryBudget` n'avait pas `total_bytes`, donc un plafond `ram_total` de 8 192 Mo était
  annoncé « plafond [memory] budget_mb de 8 192 Mo » alors que l'utilisateur n'a rien écrit.
  `total_bytes` passé dans cette branche ; test `test_ram_total_cap_said_when_the_available_ram_reads_zero`.
- Nit · low · second avis 2 · corrigé : tests ajoutés pour un `budget_mb` invalide (`inf`,
  `true`, -5, texte) qui retombe sur le plafond proportionnel, et pour `budget_total_ratio`
  sans effet quand `budget_mb` est écrit.
- Nit · low · second avis 3 · corrigé (doc) : note de version ci-dessus (budget_mb local
  gardé actif). Pas de section « non publiée » dans le CHANGELOG : à reprendre à la release.
- Constats confirmés sans défaut : aucun écrivain de `budget_mb` dans l'application ; CA1
  (textes 2.1.1 sur 16 Go), CA2 (8 192 Mo, modèle de 5 Go accepté, ligne `mémoire` ok) et
  CA6 (fixed 6 144 Mo) couverts par des tests à valeurs littérales ; textes fr/en/de présents ;
  arrondi du plafond au Mo jamais sous 4 096 Mo ; budget calculé une seule fois (pas d'état
  partagé nouveau). Complexité : 0 constat.


## Story B2 livrée (T2, détection GPU, diagnostic)

- `models/gpu.py` : `GpuInfo`, `detect_gpus(timeout=1.5)` (pynvml si importable, sinon `nvidia-smi` ; toute erreur : `[]`).
- `MemoryBudget.gpus`, `gpu_mode`, `vram_free_bytes`, `gpu_fr(lang)` ; `[memory] gpu = "auto" | "off"` (inconnu : auto) ; clés `config.budget.gpu.*` (fr, en, de ; la clé « ignored », car `off` est un booléen en YAML).
- La phrase s'ajoute à la fin de la ligne `mémoire` du diagnostic. `conftest.py` fixe la détection à « aucune carte » pour tous les tests.
- Reports : part vidéo des modèles servis (T3 à T5).

## Revue B2

### Passe 1 (2026-12-18, SHA revu c62adb13, CI absente)

Branche empilée sur B1 (1d67a661, PR #187 en CI), non poussée (consigne de l'orchestrateur) :
jugement sur tests ciblés locaux. Diff relu : `1d67a661..c62adb13`.

- Nit · low · second avis 1 · corrigé · `nvidia-smi` décodé selon la locale (cp1252 sous
  Windows FR) : `encoding="utf-8", errors="replace"`, vérifié par le test à une carte.
- Nit · low · second avis 2 · corrigé · `nvmlInit` sans délai propre : toute la détection
  tourne dans un fil démon borné par `timeout` (1,5 s), `nvidia-smi` reçoit le temps que NVML a
  laissé ; test `test_hanging_nvml_is_cut_at_the_timeout` (NVML bloqué, retour `[]` en moins
  de 1 s pour 0,3 s). Un fil bloqué reste en démon, sans effet sur la suite.
- Nit · low · second avis 3 · corrigé · test `test_detected_once_per_config` : budget,
  diagnostic et `memory_budget_bytes` ne lancent la détection qu'une fois.
- Nit · low · relecture · non corrigé · CA1 (« ligne mémoire identique à la 2.1.1 ») et CA5/T5
  (« Aucune carte graphique vue. » ajouté) se contredisent ; le code suit CA5/T5, à acter.
- Nit · low · relecture · non corrigé · `gpu = false` (booléen TOML) vaut `auto`, comme toute
  valeur inconnue : conforme au contrat `"auto" | "off"`, le commentaire du TOML le montre.
- Vérifié : branchement (`cli.py` évalue `memory_budget` au lancement, partagé par les deux
  sessions ; `load_config` de `discovery`/`probe` ne lit pas le budget), `gpu = off` n'appelle
  rien, aucune exception possible, `CREATE_NO_WINDOW`, clés fr/en/de, fixture autouse qui ne
  masque pas `test_gpu.py`. Détection réelle sur ce poste (RTX 3050, `nvidia-smi`) : 0,39 s.
  Complexité : 0 constat (liste de cartes lue une fois).
- Pre-existing · low · relecture · reporté · `test_memory_budget.py::test_run_probe_kills_the_child_when_stopped`
  instable sur ce poste : échoue puis passe au même SHA, sur B1 (1d67a661) comme sur B2 (le fil
  de la sonde reste vivant après 5 s) ; B2 ne touche pas `_run_probe`. À surveiller en CI.
- Tests : ciblés (gpu, memory_budget, cli_diagnostic, backend_messages, i18n, greenops) :
  6 022 passés, 1 sauté, 1 échec instable ci-dessus ; contrôle rapide vert.

## Fiche B3 relue avant le code (2026-12-18)

Relecture de T3/T4 contre le code (second avis, 12 constats dont 5 high). Constat clé :
un modèle servi déjà en mémoire n'est jamais refusé (`AppSession._checked`, AD-8). Le refus
du 2026-12-18 portait donc sur un modèle Ollama **pas encore chargé** : c'est F4 qui le lève.
Règles de l'orchestrateur, qui priment sur T3/T4 (décisions d'Anaël inchangées) :

1. **Modèle servi résident** : toujours accepté (AD-8, inchangé). Son `_Grant` ne compte que
   la part RAM (`size - size_vram`), pour ne pas refuser à tort un autre chargement (RAG).
   CA3 se lit ainsi : accepté, compté 0,5 Go en RAM, part vidéo connue pour la fiche (B4).
   Jamais de comparaison d'un modèle résident à la VRAM libre (elle l'exclut déjà).
2. **VRAM libre relue** à chaque contrôle de chargement ou de rechargement (changement de
   modèle, `check_window`), jamais pendant un tour : fonction de `models/gpu.py` (même
   délai, même absence d'exception), pas la valeur figée de `MemoryBudget`.
3. **Carte la plus libre** : le test « tient en mémoire vidéo » prend le maximum de
   `free_bytes` par carte, pas la somme.
4. **F4, Ollama non chargé, `gpu = "auto"`** : si VRAM libre (règle 3) ≥ coût estimé, accepté
   sans compter de RAM, `_Grant(estimated_vram=True)`, raison « estimé en mémoire vidéo » ;
   sinon tout le coût en RAM, exactement comme aujourd'hui (pas de calcul de débordement
   partiel). La garde `cost_bytes <= 0` ne court-circuite pas ce chemin.
5. **Rechargement d'un Ollama à une autre fenêtre** (`check_window`, `_reload_cost`) : même
   règle 4.
6. **llama-server** : inchangé (`served_bytes` en RAM, 0 en VRAM, pas de partage par RSS).
7. **Lecture de `size_vram`** : sans `_positive` (0 = tout en RAM), bornée à [0 ; `size`],
   absente = tout en RAM ; ignorée quand `gpu = "off"` (comportement actuel, CA4 : avec
   `off`, le cas F4 est refusé comme aujourd'hui).
8. **Pas de remplacement de l'estimation** au premier `/api/ps` ni de « refus au premier appel
   réel » : si Ollama manque de mémoire, son erreur remonte comme aujourd'hui. Passer d'un
   Ollama sur GPU à un autre : la VRAM de l'ancien est encore occupée à la relecture, donc
   repli prudent sur la règle RAM actuelle ; documenté, pas de `_without_vram`.
9. **Refus** : le texte RAM actuel, plus, quand une carte est vue, la phrase
   `models.load_registry.vram_insufficient` (« Mémoire vidéo libre : X Mo, pas assez pour
   le modèle entier (Y Mo). »), fr, en, de.

## Story B3 livrée (T3, T4 selon la fiche relue)

- `models/servers.py` : `ServedModel.resident_vram` (`size_vram` de `/api/ps` par `_vram_part` :
  borné à [0 ; `size`], absent, illisible ou booléen = `None`, tout en RAM) ;
  `served_split(model, path, window) -> (part RAM, part VRAM)` ; `served_bytes` inchangé (somme).
- `models/gpu.py` : `free_vram_per_card(timeout=1.5) -> list[int] | None` (relit `detect_gpus` ;
  `None` sans carte ; une carte sans mémoire libre lisible est omise).
- `models/load_registry.py` : `VramFit(cost, free)` (`free` = maximum par carte), `vram_fit(cost,
  fresh=True)` (`None` avec `gpu = "off"` ou sans carte), `check(..., vram=)` et
  `check_window(..., vram=)` acceptent sans RAM un `VramFit` qui tient, sinon règle RAM ;
  `_Grant.vram`, `_Grant.estimated_vram`, `granted(slot)`. Refus : `{vram}` ajouté aux gabarits
  `refused` et `window_refused` (vide sans carte vue : texte inchangé), phrase
  `models.load_registry.vram_insufficient` ; étape `session.load.steps.budget_vram`
  (« estimé en mémoire vidéo ») ; fr, en, de.
- `models/discovery.py` : `ModelCandidate.served_vram_bytes` (exclu du payload, B4 l'affichera).
- `session/app_session.py` : `_cost` d'un modèle servi résident = part RAM (`_served_vram`, 0 avec
  `gpu = "off"`) ; `_vram_fit` (Ollama non résident, ou rechargement d'un Ollama) relu avant le
  verrou ; `_vram_pending` porte l'acceptation jusqu'au `grant` (`cost = 0`, `vram = coût`,
  `estimated_vram=True`) ; `_window_check` ; l'aperçu des fenêtres (`fresh=False`) lit la valeur
  du lancement, jamais `nvidia-smi`.
- Écarts avec la fiche : (a) carte vue mais mémoire libre illisible : refus sans la phrase VRAM
  (pas de chiffre à donner) ; (b) l'aperçu des fenêtres de l'écran contexte juge la VRAM sur la
  valeur du lancement pour ne pas lancer `nvidia-smi` à chaque ligne ; le rechargement, lui,
  relit ; (c) fichier `discovery.py` touché en plus (le candidat porte la part VRAM jusqu'à la
  session).
- Reports : B4 (fiche modèle « dont X en mémoire vidéo », champ du catalogue).

## Revue B3

### Passe 1 (2026-12-18, SHA revu f5dab7e7, CI absente)

Branche rebasée sur `main` (`cab775a5`, D2) sans conflit ; branche non poussée (consigne de
l'orchestrateur), donc pas de CI de branche : jugement sur tests ciblés locaux. Sécurité du
poste vérifiée d'abord : le budget RAM n'est relâché que pour un Ollama non résident (ou son
rechargement) dont la carte la plus libre tient le coût entier ; llama-server, GGUF, cloud,
embeddings, `gpu = "off"` et carte illisible gardent la règle RAM (lecture du code et tests F4).

- Nit, low, second avis 1 : rejeté (fiche amendée par ce motif). `_vram_fit` relit la VRAM
  même quand l'actif est un Ollama sur la carte. La règle 8 ne demande pas de forcer la règle
  RAM : la VRAM relue inclut encore l'ancien modèle, donc le nouveau n'est accepté que s'il
  tient **en plus** de lui ; sinon repli RAM naturel. Forcer le repli refuserait à tort une
  grande carte qui tient les deux. Lecture retenue de la règle 8.
- Nit, low, second avis 2 : corrigé. `_vram_pending` vidé sur échec et sur « Arrêter ».
  Sans effet observable avant (tout chemin de retour passe par `_install`, qui le vide, et
  sa clé `ref` diffère du précédent), mais une valeur périmée ne survit plus.
- Nit, low, second avis 3 : corrigé. `switch_model` refuse (`SendRefused`) ou répond « déjà
  actif » avant de lire la carte (jusqu'à 1,5 s) ; contrôle final inchangé sous le verrou.
- Nit, low, second avis 4 : corrigé (écart de quelques centaines de Mo, admis par la règle 4). En F4, la marge (tokenizer `vocab_only` dans
  HarnessLab) n'était plus pesée en RAM : un budget déjà plein acceptait le chargement.
  `VramFit.ram` (la marge) est pesée par `check` et `check_window` même quand la carte tient
  le modèle ; le `_Grant` compte la marge en RAM et `coût - marge` en VRAM. Le test VRAM
  garde le coût entier (prudent).
- Nit, low, second avis 5 : corrigé. `detect_gpus` ne lance plus de second fil tant qu'une
  détection précédente pend (NVML sans délai) : « aucune carte vue », donc règle RAM.
  Un seul fil bloqué au plus, quel que soit le nombre de chargements.
- Nit, low, second avis 6 : corrigé. Tests ajoutés : échec du moteur et « Arrêter » après
  acceptation F4 (A revient, attribué en RAM, rien en attente), marge pesée en F4, pas de
  lecture de carte si occupé ou déjà actif, fil de détection unique.
- Complexité : 0 constat (aucune structure qui grossit ; une lecture de carte par contrôle).
- Tests : ciblés (model_servers, model_switch, gpu, memory_budget, backend_messages,
  context_window_setting) 5 971 passés ; appelants de `switch_model` (compression, rag_rerank,
  rag_review, scenarios, cli_diagnostic) 179 passés, 8 sautés ; contrôle rapide vert. Les deux
  tests « marge » et « pas de lecture » échouent sans le correctif.
- Report : vérification sur PC avec carte NVIDIA (T7) : charger un Ollama non résident plus
  gros que le budget RAM, voir « estimé en mémoire vidéo » puis la fiche B4.

## B4 livrée (fiche modèle : part en mémoire vidéo)

- `ModelCandidate.vram_bytes` (champ calculé du payload, = `served_vram_bytes`, 0 avec `[memory] gpu = "off"`) ; `diagnostic.html` (`servedMemory`) ajoute « , dont X Go en mémoire vidéo » (clé `diagnostic.served.vram`, fr/en/de) pour un modèle servi en mémoire, en vue détaillée et dans la carte dépliée de la vue compacte.
- E2E : second modèle du faux Ollama (`faux-ollama-gpu`, GGUF écrit par `stack.py`, `size_vram` dans `/api/ps`), vérifié dans `local_server`, capture `01e-diagnostic-memoire-video`. L'affichage ne dépend que de `size_vram`, pas de la carte du poste.
- Report : les captures 01b/01c/01d/43/44 changent avec ce nouveau modèle de la pile E2E ; à régénérer au prochain passage de recette.

### Revue B4

#### Passe 1 (2026-12-18, SHA revu f0791229, CI absente : branche non poussée, tests ciblés et E2E `diagnostic` sur le poste)

Rebasée sur `origin/main` (C2 e09d462e) sans conflit.

- Nit · low · second avis 1 (`_density_shown`, 15 cartes à 1600 × 900) · rejeté · non avéré : E2E `diagnostic` rejoué après rebase, CA9 « 15 cartes visibles sur 15 », 22/22.
- Nit · low · second avis 2 (`/api/ps` du faux Ollama annonce `faux-ollama-gpu` résident pour toute la pile) · rejeté · voulu par la story ; `model_switch` et `local_server` rejoués par le dev (159/159).
- Nit · low · second avis 3 (deux lectures de `[memory] gpu`) · corrigé · propriété `Config.gpu_off`, utilisée par `memory_budget` et `discovery._server_candidates`.
- Nit · low · second avis 4 (pas de test « modèle non chargé → `vram_bytes` 0 ») · corrigé · ajouté à `test_discovery_keeps_the_video_memory_part_apart`.
- Constat propre : aucun défaut Important. Complexité : 0 constat. Captures 01/01b/01c/01d bougent au run E2E (nouveau modèle), non commitées (report déjà noté).
