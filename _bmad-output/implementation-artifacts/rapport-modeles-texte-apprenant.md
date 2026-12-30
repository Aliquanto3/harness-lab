# Modèles plus grands pour le texte de l'apprenant (S24)

Mesuré le 2026-12-29 sur le PC de développement (Windows 11, AMD, 16 fils logiques, 32 Go), llama-cpp-python 0.3.35, avec `models/layer_reader.py` de S11 (001249bf). Tailles et sha256 vérifiés. Résultats bruts : `tools/bench/results/2026-12-29-s24-modeles/`.

## Verdict

**Moyen : Granite 4.0 1B. Grand : Granite 4.2 3B.** Fichiers Q4_K_M des dépôts d'IBM, Apache-2.0, sans condition d'accès.

| Candidat | Couches | Architecture, table des mots | Lecture de 20 / 64 tokens | Tokens/s | Écart maximal | Capitales | Sort |
|---|---|---|---|---|---|---|---|
| Granite 4.0 350M Q8_0 (témoin, repère) | 28 | `granite`, Q8_0 | 0,37 / 0,43 s | 79,5 | 0,014 point | 3 sur 3 | reste le choix par défaut |
| **Granite 4.0 1B** | 40 | `granite`, Q6_K | 0,79 / 1,04 s | 30,3 | moins de 0,001 point | 3 sur 3 | **retenu, moyen** |
| **Granite 4.2 3B** | 40 | `granite`, Q6_K séparée | 1,21 / 1,51 s | 16,7 | moins de 0,001 point | 3 sur 3 | **retenu, grand** |
| Ministral 3 3B, fichier de Mistral | — | `mistral3` | — | — | — | — | **écarté : aucune couche lisible**, le moteur refuse le fichier |
| MiniCPM5 2B (essai précédent, non revérifié) | 42 | — | non mesurée | 18 | non relevé | non relevé | écarté : un seul grand modèle |

Chaque couche a rendu son attention et son état entre les deux gestes : le lecteur de S11 refuse la lecture sinon.

## Mémoire et chargement

Ajout au processus, en Mo, fenêtre de 2 048 tokens : RSS / mémoire privée. Le pic est relevé toutes les 20 ms.

| Modèle | Modèle chargé | En plus pendant les lectures, pic | Pic total | Chargement |
|---|---|---|---|---|
| Granite 4.0 350M Q8_0 | 95 / 533 | 412 / 115 | 507 / 648 | 0,3 s |
| Granite 4.0 1B | 1 529 / 1 341 | 391 / 147 | 1 920 / 1 488 | 1,2 s |
| Granite 4.0 1B, sans mmap | 1 174 / 1 649 | 78 / 147 | **1 252** / 1 796 | 1,1 s |
| Granite 4.2 3B | 3 098 / 2 118 | 647 / 149 | 3 745 / 2 267 | 2,2 s |
| Granite 4.2 3B, sans mmap | 2 337 / 2 803 | 95 / 150 | **2 432** / 2 953 | 2,0 s |

- Avec mmap, réglage actuel de l'application, la RSS compte deux fois une partie des poids : le fichier projeté et la copie réorganisée par llama.cpp. Sans mmap, elle baisse de 1,3 Go pour le 3B, la mémoire privée monte de 0,7 Go, la lecture garde la même durée à 0,2 s près, et le débit du 3B passe de 16,7 à 14,8 tokens/s (charge du PC différente).
- « Pendant les lectures » comprend le second contexte, les lectures et six tokens générés dans le contexte principal.
- Chargement avec le fichier déjà en cache disque (son sha256 venait d'être lu : 1,5 s pour le 3B). Le premier chargement après un démarrage du PC n'est pas mesuré.

## Ce que montrent les lectures

| Modèle | Réponse à la sortie (France, Italie, Espagne) | En tête sans interruption depuis la couche |
|---|---|---|
| Granite 4.0 350M | Paris 77 %, Rome 17 %, Madrid 63 % | 27 sur 28, trois phrases |
| Granite 4.0 1B | Paris 92 %, Rome 68 %, Madrid 34 % | 35 sur 40, trois phrases |
| Granite 4.2 3B | Paris 90 %, Rome 59 %, Madrid 59 % | 36 sur 40, trois phrases |

## Pourquoi Granite 4.2 3B plutôt que MiniCPM5 2B

Choix d'Anaël, le 2026-12-29.

La story donnait MiniCPM5 2B comme grand par défaut, avant ces mesures. Granite 4.2 3B a une meilleure note de rédaction en français (84 contre 69), sa réponse apparaît quatre couches avant la fin (à la dernière seulement pour MiniCPM5), et son architecture est déjà couverte par la sonde de S11. En contrepartie, son fichier est plus gros (2,2 Go contre 1,6 Go), et son débit plus bas : 14,8 tokens/s sans mmap, le réglage retenu (16,7 avec), contre 18 pour MiniCPM5, mesuré avec mmap, lors du premier essai. Il pèse aussi plus : 2 432 Mo de pic, contre 1 900 Mo environ supposés pour MiniCPM5 d'après la taille de son fichier. Sur un PC de 16 Go, il serait donc grisé plus souvent. En texte brut, un des trois débuts de phrase (« Le petit déjeuner… ») a dérivé vers une consigne en anglais.

**Non revérifié pour MiniCPM5 2B** : 42 couches, débit, lecture complète et notes viennent de `docs/retours-2026-12-29/retours.md`. L'écart de sa dernière lecture et ses trois capitales n'y sont pas écrits, et le lecteur de S11 ne l'a jamais lu. Les notes de rédaction (slm-quality-bench) sont reprises aussi, sans être rejouées.

## Ministral 3 3B

llama.cpp 0.3.35 répond « invalid gguf type for tokenizer.ggml.scores » : le fichier de Mistral écrit cette liste en entiers, le moteur attend des décimaux. L'application ne peut donc pas le charger, et il est écarté.

Pour savoir si le modèle lui-même est en cause, une copie locale temporaire a été corrigée (quatre octets, la liste ne contient que des zéros ; aucun poids changé), puis supprimée. Elle tient les critères : 26 couches, écart de 0,0001 point, trois capitales, 1,43 / 1,72 s, 15,5 tokens/s, pic de 3 823 Mo de RSS. **C'est un diagnostic, pas une admission** : ce fichier n'est publié nulle part. Aucun autre fichier de ce modèle ne sera essayé (décision d'Anaël du 2026-12-29).

## Méthode et limites

- Durées : meilleur de 8 passages. Débit : meilleur de 4 passages de trois textes de 40 tokens, dans les conditions du premier essai (4 fils, fenêtre de 512, lecture active).
- D'autres agents travaillaient sur le PC, E2E compris. Chaque passage note la part du processeur prise par les autres programmes : de 8 à 42 % selon les passages. Au calme, les chiffres seraient au moins aussi bons.
- Capitale bonne : le token le plus probable est la capitale ou son début, et la suite la plus probable l'écrit en entier.
- Non mesuré : PC cible de 16 Go, Linux, macOS, autres quantifications.

## Commandes

```bash
D=<dossier des modèles, hors du dépôt>
uv run python tools/bench/larger_layer_model_bench.py download --models-dir $D
uv run python tools/bench/larger_layer_model_bench.py measure --passes 8 --rate-passes 4 --models-dir $D
uv run python tools/bench/larger_layer_model_bench.py measure granite-4.0-1b granite-4.2-3b --no-mmap --passes 8 --rate-passes 4 --models-dir $D
uv run python tools/bench/larger_layer_model_bench.py measure ministral-3-3b --diagnose --passes 8 --rate-passes 4 --models-dir $D
uv run python tools/bench/larger_layer_model_bench.py report
```
