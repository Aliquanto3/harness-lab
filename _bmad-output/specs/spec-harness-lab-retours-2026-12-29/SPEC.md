---
id: SPEC-harness-lab-retours-2026-12-29
status: 'prête ; maquettes validées par Anaël le 2026-12-29 ; une décision ouverte (S11), qui ne bloque pas les autres stories'
created: '2026-12-29'
companions:
  - stories.yaml
sources:
  - docs/retours-2026-12-29/retours.md
  - docs/retours-2026-12-29/maquettes.html
  - docs/retours-2026-12-29/essai-couches.txt
  - docs/retours-2026-12-29/essai-cacher-un-mot.txt
---

> **Contrat canonique.** Ce SPEC et `stories.yaml` disent quoi construire, tester et valider pour le **lot S**. La maquette fait foi pour la disposition et les textes français, `retours.md` pour les constats et les mesures. Points de départ relus le 2026-12-29 sur `main` 9f9f7c75 (v2.8.0) : chaque story les relit avant de coder.

# Lot S : retours d'Anaël du 29 décembre 2026

## Why

Trois écrans gênent la démonstration. Dans l'atelier LLM, l'étape Transformation ne dit pas ce que fait une couche, et les étapes n'emploient pas le même texte. Le panneau des briques noie les interrupteurs sous les explications. La page Modèles cache ses deux onglets et mêle détails et choix. À cela s'ajoutent des commandes `uv sync` montrées à l'apprenant, un jeton Hugging Face demandé pour un garde-fou et une clé OpenRouter à saisir deux fois.

## Décisions appliquées

| Source | Décision | Effet |
|---|---|---|
| Anaël, 2026-12-29 | Transformation en six pas, avec film et « Pour aller plus loin » replié. Variantes A, B et C refusées. | S2, S9, S10 |
| Anaël, 2026-12-29 | Granite 4 350M imposé dans « Dans le modèle » ; modèle actif dans « Autour du modèle ». | S3 à S8 |
| Anaël, 2026-12-29 | Installation complète par défaut, repli sur la base. | S12, S13 |
| Anaël, 2026-12-29 | Même tiroir à droite et résumé au survol pour les briques et les modèles. | S16, S17, S19, S20 |
| Choix technique | La Transformation affiche des **mesures enregistrées** du modèle témoin, sur trois phrases fixes. Les écrans validés n'ont besoin de rien d'autre, et l'application n'appelle pas l'interface bas niveau du moteur. | S2, S9, S10. Le calcul en direct sur un texte libre est S11. |
| Choix technique | Le texte par défaut de l'Entrée devient « La capitale de la France est la ville de », la phrase de la Transformation. « Janvier, février, mars, », montré dans la maquette, reste un exemple proposé d'un clic. | S5. Les quatre étapes partent du même texte. |

## Contrats partagés

**Modèle témoin** (S2 le choisit, S3 le sert, S12 l'installe).
- Déclaration `[llm_lab.witness]` dans `harness-lab.toml` : `id`, `label_text`, `load_path`, `files` (url à révision épinglée, taille, sha256), `license`. Dépôt `ibm-granite/granite-4.0-350m-GGUF`, Apache-2.0. Cible de téléchargement : `llm_witness`.
- Quantification fixée par S2 : Q4_K_M (237 Mo, déjà dans la table de l'installateur) si, sur les trois phrases, le premier token est celui de BF16 et si sa probabilité s'en écarte de 5 points au plus, **et** si les deux effets montrés à l'écran sont là : Rome passe devant après le calcul de la couche 27, et cacher le pays à cette couche fait chuter la réponse. Sinon Q8_0 (378 Mo), aux mêmes conditions. Si Q8_0 échoue aussi, S2 s'arrête et le signale à Anaël. BF16 sert seulement de référence.
- Les intentions `llm_tokenize`, `llm_step`, `llm_generate` et `llm_compare` acceptent `engine: "active" | "witness"` (défaut : `active`, comportement d'aujourd'hui).
- Avec `witness`, le texte est continué tel quel, sans gabarit de conversation (comme `llm_step`), sans raisonnement, candidats toujours lus.
- Il est chargé au premier calcul, sous le budget de `LoadRegistry` (emplacement `llm_lab.witness`), sans toucher au modèle actif ni à la conversation. Il est libéré avant tout autre chargement qui manquerait de mémoire.
- Absent, ou refusé faute de mémoire : la page garde les exemples enregistrés, marqués « Exemple », dit pourquoi et propose « Télécharger le modèle témoin (n Mo) ». Aucun téléchargement silencieux.

**Mesures de la Transformation** (S2 écrit, S9 et S10 lisent) : `content/llm_transformation.json`, sans texte d'interface, donc hors des surcouches.
- En-tête : modèle, fichier, sha256, version de llama-cpp-python, date.
- Par phrase (France, Italie, Espagne) : `tokens`, `country_tokens`, `city_tokens`, `layers[28]` (`attention` du dernier token, `after_look` et `after_compute` en 5 candidats, 6 nombres avant et après chaque geste), `hidden` (sortie finale si le pays ou « ville » est caché à la couche n), `output` (sortie réelle), `film[57]`.
- `similarity` : ressemblances entre fiches de départ (« Paris », « Monday », « dog »).
- Les phrases restent en français dans les trois langues, avec leur traduction écrite dessous.

**Tiroir de détail** (S16 crée, S17, S19 et S20 emploient) : module `detail-drawer.js`.
- `openDetail(items, index, opener)` : tiroir à droite, par-dessus la page, sans décaler le contenu ; boutons ◀ ▶ et ✕ ; touches Gauche, Droite et Échap ; le focus entre dans le tiroir et revient à `opener`.
- Les flèches du clavier ne changent pas d'élément quand le focus est dans un champ, un curseur ou une liste.
- Un seul tiroir ouvert à la fois ; il se ferme quand `edit-drawer` ou `memory-drawer` s'ouvre (`floating.js`).
- `bindSummary(element, text)` : résumé au survol **et au focus clavier**, posé par-dessus.
- Un nouveau rendu (événement de la séance) garde le tiroir ouvert, son élément, son défilement et le focus.

**Vocabulaire à l'écran** : « fiche » (vecteur), « regarder » (attention), « calculer » (feed-forward). Les vrais noms ne sont que dans « Pour aller plus loin ». Aucun token coloré.

## Constraints

- Textes fr, en et de dans la même story ; mêmes clés dans `content/i18n/{en,de}/`.
- **Deux exceptions décidées par Anaël** aux règles du lot K : le tiroir passe par-dessus la page, et un résumé apparaît au survol. Ce résumé est donc aussi la première ligne du tiroir. Une raison de blocage, un état ou une sortie réseau restent écrits dans la ligne, jamais au seul survol.
- Rien n'est présenté comme calculé en direct s'il est enregistré.
- Couleurs par jetons de `tokens.css` ; clair, sombre, projection, 390 px et mouvement réduit vérifiés.
- Pas de dépendance nouvelle dans `pyproject.toml` ou `uv.lock`. Les scripts de mesure passent par `uv run --with`.
- `REVIEW.md` s'applique, dont l'invariant de licence de Prompt Guard. Seule S15 peut le modifier.
- Chaque story met à jour les E2E et les tests qu'elle déplace, sans supprimer une vérification, et écrit `changes/<ID>.md`.

## Fichiers partagés

| Fichier | Stories, dans l'ordre |
|---|---|
| `static/llm.js`, `llm.html`, `llm.css` | S4, S5, S6, S7, S8 |
| `static/llm-transfo.js` (créé par S4) | S9, S10, S11 |
| `content/llm_lab.yaml`, `session/llm_lab.py` | S4, S5, S9, S6, S10, S7, S8 : sections distinctes, rebase avant revue |
| `static/app.js`, `app.css` | S17, S13 |
| `static/diagnostic.html` | S19, S21 |
| `static/other-models.js` | S20 |
| `session/app_session.py` | S3, S8, S11, S13, S15, S20 : régions distinctes, rebase avant revue |
| `harness-lab.toml` | S2, S3, S15, S21 : une à la fois |
| `config.py` | S1, S3, S15, S21 : une à la fois |
| `content/bricks/*.yaml` | S16, S18, S15 |

## Ordre conseillé

Au plus 3 stories en développement à la fois.

| Vague | Stories | Après |
|---|---|---|
| V0 | S1 · S2 ★ (mixte) · S16 | — |
| V1 | S4 · S12 ★ · S17 ★ | S12 ← S2 ; S17 ← S16 |
| V2 | S3 ★ · S9 ★ · S19 ★ | S3 ← S2 ; S9 ← S2, S4 ; S19 ← S16 |
| V3 | S5 · S13 · S14 (mixte) | S5 ← S3, S4 ; S13 ← S12, S17 |
| V4 | S6 · S10 · S20 | S6 ← S5 ; S10 ← S9 ; S20 ← S1, S16 |
| V5 | S7 · S18 · S21 | S7 ← S6 ; S18 ← S17 ; S21 ← S19 |
| V6 | S8 · S15 (sous condition) | S8 ← S7 ; S15 ← S14 lu, S13, S18 |
| V7 | S11 (sous condition) | S11 ← S3, S10, décision 1 |
| V8 | S22 (mixte) | toutes |

★ : story à risque ou multi-couches, sur Opus. Chemin critique : S2 → S3 → S5 → S6 → S7 → S8.

**Avec le run J à Q, en pause.** Le lot S passe avant sa reprise : S17 refait le panneau des briques, que K8, L4, L6, M2, P2, P4 et Q4 doivent encore modifier dans `app.js`. Le cahier de recette C1 à C37 décrit la 2.8.0 : le jouer sur cette version, ou avant la fusion de S4, S17 et S19.

## Correspondance avec les retours

| Retour | Story |
|---|---|
| Commandes `uv sync` pour Compression et Garde-fous | S12, S13 |
| Jeton Hugging Face pour l'injection | S14, S15 |
| Briques compactes, résumé au survol, détail à droite avec flèches | S16, S17 |
| Hooks, Garde-fous et Compression trop verbeux | S18 |
| LLM § 1 : découpage sans effet visible, compteur sur 2 000 | S5 |
| LLM § 2 : Transformation | S2, S9, S10 (S11 en option) |
| LLM § 3 : texte choisi, où trouver top-k, top-p et min-p | S5 |
| LLM § 4 : flèches, ordre, second sous-onglet | S4, S7 |
| LLM § 5 : ce qui lance la lecture | S7 |
| LLM § 6 : deux réglages côte à côte, même texte, petit modèle, candidats au survol | S3, S6 |
| LLM § 7 : raisonnement | S8 |
| Modèles : deux sous-onglets visibles, tiroir, chemin caché, GGUF et Ollama | S19 |
| Modèles : « Prix à revérifier » | S21 |
| Modèles : « Tout télécharger » | S20 |
| Modèles : clé OpenRouter pour l'API de décision | S1, S20 |
| Modèles dans l'image Docker | Aucune story, voir ci-dessous |

## Non-goals

- **Modèles dans une image Docker.** La seule image prévue est celle du serveur partagé (I9, AD-39), qui exclut les modèles locaux. L'idée d'un volume rempli au premier démarrage vaudra pour une image locale, si elle est décidée un jour.
- Le premier lancement long avec beaucoup de modèles Ollama, constaté pendant l'étude mais hors des retours : inscrit dans `deferred-work.md`.
- Une Transformation pour un autre modèle que le témoin.
- Le changement de version de llama-cpp-python (N5). S2 enregistre la version employée ; une nouvelle version ne périme pas les mesures.

## Décision à trancher

**1. Transformation sur le texte de l'apprenant (S11) : la faire ?**
*Contexte.* Les six pas validés montrent trois phrases mesurées à l'avance. Si l'apprenant tape un autre texte dans l'Entrée, la Transformation garde sa phrase d'exemple et le dit.
*Options.* a. En rester là : écran identique pour tous, aucun risque technique ; mais l'apprenant ne voit pas les couches agir sur ses mots. b. Ajouter S11 : un bouton « Essayer avec mon texte » dans « 28 fois » et « Le film », calculé en environ une seconde sur le PC de développement. Elle s'appuie sur une interface bas niveau du moteur, qui peut casser à une mise à jour, et Granite 350M donne souvent une suite faible en français.
*Recommandation.* **a** maintenant, et reprendre S11 après avoir vu les six pas en démonstration.

## Success signal

- Un non-informaticien explique avec ses mots « regarder » et « calculer » après les six pas, film compris.
- Sur un poste neuf, `install.ps1` donne toutes les briques sans autre commande ; avec un composant bloqué, l'application démarre quand même.
- Toutes les briques tiennent sans défilement dans le panneau à 1600 × 900.
- Lot livré : version mineure suivante, tag et release.
