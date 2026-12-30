---
title: 'Retours du 29/12, S9 : Transformation, les cinq premiers pas'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

L'étape Transformation de `/llm` montre ce que fait une couche en cinq pas (Des fiches, Regarder, Calculer, 28 fois, Le test), sur des valeurs mesurées à l'avance dans le modèle témoin, à la place du schéma illustratif.

## Réalisation

- `session/llm_transformation.py` lit `content/llm_transformation.json` et ajoute ce que la page dessine (AD-1) : `layers[].look` (part prise dans chaque mot, premier token écarté, pays regroupé) et `phases` (tranches de couches). `GET /api/llm_lab/transformation` le sert ; fichier illisible : 404, la page le dit et le reste fonctionne.
- `static/llm-transfo.js` réécrit. Un pas est une entrée de `STEPS` (`key`, `draw`) et un bloc `stages.transfo.steps.<key>`.
- Textes `stages.transfo` (fr, en, de) : nombres et mots du modèle arrivent par accolades. Un test refuse un chiffre ou un mot du modèle écrit en dur. `words` traduit les mots du modèle.
- « fiche » se dit « sheet » en anglais et « Steckbrief » en allemand ; « regarder », « look » et « schauen » ; « calculer », « compute » et « rechnen ».
- Lecture : « � » s'affiche « (caractère incomplet) », les blancs et espaces de largeur nulle « (blanc) ». Deux tokens qui ne diffèrent que par l'espace de tête sont distingués.

## Écarts à la maquette

- « Caché ailleurs, presque rien ne bouge » devient « reste entre {min} et {max} » ; pour « ville », même forme.
- Pas 3 : la phrase dépend des mesures, pas du pays choisi.
- Barre basse hachurée, pas seulement colorée ; les 28 barres sont lues une à une par un lecteur d'écran.

## Retiré

Dessin SVG, bandeau d'architecture (D4), dimensions du modèle actif et leurs textes ; les contrôles E2E qui les lisaient suivent. La session calcule toujours `dimensions` et `architecture`.

## Reports

- S10 : une entrée de plus dans `STEPS`, `placeArcs` et `drawPhrase` réutilisables, `film` déjà servi ; le bloc replié se pose sous `#transfo-stage` (repère dans `llm.html`).
- `stages.transfo.example_tokens` et `example_ids` ne servent plus qu'à l'exemple de l'Entrée : à déplacer avec S5.
- `dimensions.architecture` n'est plus lu par aucune page : à garder ou retirer dans une story de nettoyage.

## Revue

### Passe 1 (2026-12-29, SHA revu 144f4c18, CI verte sur e670593e ; 144f4c18, fusion locale de main avec S3, sans run)

Phrases comparées aux mesures des trois pays. Sources : R = revue, A = second avis.

- **Important**, medium (R), corrigé : « Une autre phrase […] donnerait une autre couche décisive » est contredit à l'écran, les trois phrases ont la même (27). « Pourrait donner », pour une phrase d'un autre genre.
- **Important**, medium (R), corrigé : « Le pays est arrivé dans la fiche » (couches 27 et 28) n'est pas mesuré, et le pays reçoit déjà le trait le plus épais à des couches antérieures (17, 23, 24 pour la France). Le texte dit ce qui est lu et renvoie au test.
- **Important**, medium (R), corrigé : « elle en prend surtout dans le pays : 38 % », alors que le premier token reçoit 73 %. Le texte dit « le trait le plus épais » et « sans compter le tout premier token ».
- **Important**, medium (R), corrigé : « le premier geste avait déjà presque tout fait » (Madrid baisse de 90 à 84 % au calcul) devient « était déjà en tête ». « Le modèle ne dépend pas de tous les mots de la même façon » se limite à ce test. « C'est là que le pays compte » devient « que regarder le pays compte ».
- **Important**, medium (A1), corrigé : « la seule dont les mesures existent », en trois langues ; trois phrases sont mesurées.
- **Important**, medium (A2), corrigé en partie : tous les mots affichables sont passés en revue, avec un test. « zdarma » et « vida » traduits. « habit » reste tel quel : token sans espace devant, lu ici comme un morceau (« habitants ») ; le traduire dirait plus que la mesure. Le pas 4 rappelle maintenant qu'une ligne peut être un morceau de mot.
- **Nit**, low (R), corrigé : « aucun rapport » devient « aucune ressemblance » ; préliminaire, « se construit peu à peu » (la bonne ville passe en tête d'un coup) ; guide, pas 2 et premier token.
- **Nit**, low (A3), rejeté : la valeur par mot est dans la maquette validée ; l'acceptance vise les lignes de nombres d'une fiche, absentes du pas 1.
- **Nit**, low (A4), corrigé : lecture des mesures bornée à 4 s. Essai avec une route muette : page prête en 4,9 s, message affiché.
- **Nit**, low (A5), corrigé : commentaires périmés de `llm_lab.yaml` (trois langues) et de `llm.js`.
- **Nit**, low (A6), rejeté : ces affirmations sont vérifiées sur les mesures livrées par `test_shipped_measures_hold_what_the_steps_say`, complété.
- **Nit**, low (A7), corrigé : repères du graphique calculés d'après le nombre de couches.
- **Nit**, low (A8), corrigé en partie : tests des mots affichables, des couches 1 à 16 et du premier token. La route muette n'a pas de test E2E.
- **Pre-existing** (S5) : Sortie à 791 px à 1366 × 768.
- Complexité : 0 constat.
