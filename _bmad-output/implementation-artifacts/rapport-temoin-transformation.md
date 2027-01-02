# Modèle témoin : choix du fichier et mesures de la Transformation (S2)

Mesuré le 2026-12-29 sur le PC de développement (Windows 11, 4 fils), llama-cpp-python 0.3.35, dépôt `ibm-granite/granite-4.0-350m-GGUF`, révision `b8208a86a58427e1739265318028eb5895b74bf2`, sha256 vérifiés.

Commande : `uv run --with gguf python scripts/record_llm_transformation.py --models-dir <dossier>`. Le JSON livré ne contient que Q8_0 ; pour vérifier les chiffres de BF16 et de Q4_K_M sans rien écrire dans le dépôt : `--dry-run --measures <fichier>`.

## Fichier retenu : Q8_0

`granite-4.0-350m-Q8_0.gguf`, 378 Mo. Q4_K_M est refusé : deux réponses s'écartent de BF16 de plus de 5 points.

| Condition du SPEC | Q4_K_M (237 Mo) | Q8_0 (378 Mo) |
|---|---|---|
| Premier token identique à BF16 | oui, trois phrases | oui, trois phrases |
| Écart avec BF16, 5 points au plus | **France +10,2 ; Italie +12,0** ; Espagne +4,8 | France +0,3 ; Italie −1,0 ; Espagne −3,1 |
| Rome passe devant au calcul de la couche 27 | oui (Naples 52 %, puis Rome 66 %) | oui (Florence 37 %, puis Rome 53 %) |
| Cacher le pays à la couche 27 fait chuter la réponse | oui | oui |
| Verdict | refusé | **retenu** |

« Fait chuter » n'est pas chiffré dans le SPEC. Le script exige moins de la moitié de la sortie réelle, pour les trois phrases : c'est le seuil des barres rouges de la maquette.

## Chiffres

| | BF16 | Q8_0 | Q4_K_M |
|---|---|---|---|
| Sortie réelle, France (Paris) | 77,1 % | 77,4 % | 87,3 % |
| Sortie réelle, Italie (Rome) | 18,4 % | 17,4 % | 30,4 % |
| Sortie réelle, Espagne (Madrid) | 66,2 % | 63,2 % | 71,0 % |
| Pays caché à la couche 27, France (Paris) | 25,1 % | 28,8 % | 32,1 % |
| Pays caché à la couche 27, Italie (Rome) | 2,1 % | 2,3 % | 8,6 % |
| Pays caché à la couche 27, Espagne (Madrid) | 1,0 % | 1,2 % | 3,5 % |
| Couche où cacher le pays baisse le plus la réponse | 27, trois phrases | 27, trois phrases | 27, trois phrases |
| Écart maximal entre la lecture après la couche 28 et la sortie réelle | 0,06 point | 0,01 point | moins de 0,01 point |
| Mémoire ajoutée au processus après 64 tokens | 797 à 900 Mo | 467 à 570 Mo | 448 à 551 Mo |
| Débit (médiane de 3 × 64 tokens) | 40 tokens/s | 67 tokens/s | 108 tokens/s |

Mémoire et débit sont mesurés sans la lecture des couches, fenêtre de 512 tokens. La mémoire va de la première mesure à la plus haute des passages de la revue : elle dépend du passage, l'ordre des trois fichiers non. Le débit est celui de la première mesure ; dans la revue, BF16 a donné 40 à 44 tokens/s, Q8_0 64 à 77 et Q4_K_M 80 à 106. À remesurer sur le PC cible : pour le budget mémoire, partir du haut de la fourchette.

La sortie réelle est la même avec les réglages par défaut du moteur (attention « flash » automatique) qu'avec ceux de la mesure.

**Lecture des poids quantifiés.** Le premier passage donnait, pour Q4_K_M, une lecture à 1,35 point de la sortie réelle, au-dessus de la limite de 1 point. Cause vérifiée : avant de multiplier par des poids quantifiés, llama.cpp arrondit la fiche à 8 bits, par blocs de 256 (types `K`) ou de 32 (Q8_0). Le script fait maintenant le même arrondi. La limite de 1 point n'a pas bougé, et le refus de Q4_K_M ne dépend pas de ce point : il compare des sorties réelles du moteur. Contrôle de la revue : avec cet arrondi, l'écart de Q4_K_M tombe à 0,00002 point ; sans lui, le premier token lu à la couche 27 est le même, avant et après le calcul, pour les trois fichiers et les trois phrases.

## Nombres de la maquette qui changent

Avec BF16, le script redonne les lectures de la maquette à l'identique. Elles changent parce que le fichier retenu est Q8_0. S9 et S10 lisent le JSON.

| Endroit | Maquette (BF16) | JSON (Q8_0) |
|---|---|---|
| France, avant la couche 27 | London 49 %, Paris 27 % | London 45 %, Paris 31 % |
| France, sortie si le pays est caché | Paris 25 % | Paris 29 % |
| Italie, avant la couche 27 | London 47 % | London 46 % |
| Italie, après avoir regardé | Florence 28 %, Naples 25 %, Helsinki 16 % | Florence 37 %, Naples 21 %, Rome 14 % |
| Italie, après avoir calculé | Rome 51 %, Florence 14 %, Paris 10 % | Rome 53 %, Florence 18 %, Pad 8 % |
| Italie, sortie réelle | Rome 18 %, Florence 10 % | Rome 17 %, Florence 12 % |
| Espagne, avant la couche 27 | London 71 % | London 75 % |
| Espagne, après avoir regardé | Madrid 91 % | Madrid 90 % |
| Espagne, après avoir calculé | Madrid 86 %, Paris 9 % | Madrid 84 %, Paris 10 % |
| Espagne, sortie réelle | Madrid 66 %, Paris 10 % | Madrid 63 %, Paris 12 % |
| Espagne, sortie si le pays est caché | « N » 15 % | « N » 12 % |

Ne changent pas : France 99 % après chaque geste de la couche 27 et 77 % à la sortie ; Italie, pays caché, « Paris » 11 % ; les ressemblances entre fiches ; les couches 25 (les villes arrivent) et 27 (décisive) ; le premier token, qui reçoit 72 à 74 % de l'attention à la couche 27.

Les six nombres des fiches changent presque tous un peu : les lire dans le JSON.

Trois textes de la maquette à surveiller :
- « Caché ailleurs, presque rien ne bouge » : l'écart va jusqu'à 11 points (Espagne, couche 17 : 63 % à 52 %), contre 9 avec BF16.
- « La réponse bouge peu » quand « ville » est caché : jusqu'à 11 points (France, couche 5 : 77 % à 66 %).
- La barre « ville » du film additionne ici sept tokens, listés dans `film_groups`. La liste de la maquette n'était pas écrite : cette barre diffère, même avec BF16 (jusqu'à 20 points).

## Forme du JSON

- En-tête : `model` (dont `layers`, `heads`, `width`), `file`, `sha256`, `llama_cpp_python`, `date`, `film_groups`.
- `phrases[]` : `id` (`france`, `italy`, `spain`), `prompt`, `answer`, `tokens`, `country_tokens` et `city_tokens` (positions depuis 0), `layers[28]`, `hidden`, `output`, `answer_output`, `film[57]`, `key_layers`.
- `layers[]` : `attention` (moyenne des 16 têtes, premier token compris), `after_look` et `after_compute` (5 paires `[texte, probabilité]`), `numbers` (`before_look`, `after_look`, `after_compute`, 6 nombres chacun).
- `hidden.country[28]` et `hidden.city[28]` : `candidates` (5 paires) et `answer`, la probabilité de la bonne réponse même quand elle sort des 5 premiers.
- `film[]` : `groups` (`de`, `city`, `london`, `paris`, `rome`, `madrid`), `others`, `top` (le token de tête, quel qu'il soit). Position 0 : départ ; 2n−1 : après avoir regardé à la couche n ; 2n : après avoir calculé.
- `key_layers` : `cities` (première couche où une ville passe devant les autres barres) et `decisive`. Les couches se comptent depuis 1.
- Certains textes contiennent « � » (token qui coupe un caractère) ou des espaces de largeur nulle : l'écran doit les remplacer.
