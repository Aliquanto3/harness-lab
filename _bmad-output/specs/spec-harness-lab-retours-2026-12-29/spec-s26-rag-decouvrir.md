---
title: S26 - RAG, onglet « 0 Découvrir »
status: review
lot: S
story: S26
date: 2026-12-29
---

# S26 - RAG : onglet « 0 Découvrir »

Story : entrée `S26` de `stories.yaml`.

## Fait

- `static/rag-discover.js` (`registerTab("discover")`) ; panneau `#rag-panel-discover`, textes `discover.*` de `content/rag_lab.yaml`.
- `GET /api/rag_lab/corpus` (sans les textes) et `/{doc_id}` : l'identifiant est cherché dans la déclaration, jamais assemblé en chemin.
- `topic` obligatoire dans `content/rag.yaml` (six thèmes).
- `#build` est une adresse ; `/rag` sans ancre ouvre Découvrir ; une ancre K11 ouvre Construire.
- `intro_text` de l'atelier retiré ; ses contrôles de texte portent sur `discover.lead_text`.

## Écarts à la maquette

- Phrase ajoutée au chapeau : « La génération augmentée par la recherche (RAG) la lui apporte. » (le sigle reste présenté, F1).
- La liste montre `title_text` de la déclaration, sans le raccourcir.
- Pas d'encadré « À faire / À retenir » : la maquette n'en met pas sur cet onglet.

## Acceptation

| Critère | Vérification |
|---|---|
| Première visite : Découvrir ; `/rag#build` : Construire | E2E `rag_lab_discover` |
| Un des 27 fichiers : nom, titre, texte, sans défilement de page | E2E `rag_lab_discover` |
| Identifiant inconnu ou avec `..` : 404, aucun document lu | `tests/test_rag_lab.py` |

## Revue

### Passe 1 (2026-12-29, SHA revu c062ba17, CI rouge sur 12426279, échec corrigé dans la passe)

La CI du correctif n'a pas été attendue (consigne du run) : l'orchestrateur la surveille.

- **Important**, high, CI : `test_rag_erasure.py::test_nothing_is_written_nor_changed` (fr, en, de) lisait `rag.yaml` ligne à ligne et ne connaissait pas `topic`. Corrigé : la ligne `topic` est attendue.
- **Important**, medium, revue : « Aller au contenu » (`#main-content`) depuis Construire ouvrait Découvrir, toute ancre inconnue menant à l'onglet par défaut. Corrigé dans `rag.js` : une ancre inconnue laisse l'onglet ouvert ; contrôle ajouté à `rag_lab_discover`.
- **Important**, medium, second avis 2 : `clavier_lecteur` lisait « Mode focus : Séquence » dans un panneau caché. Corrigé : `/rag#build`, bouton visible exigé. Même cas trouvé dans `projection_pages`, qui ne mesurait plus Construire : `/rag#build` ajouté. Les autres passages par `/rag` (glossaire, retour au Harnais, premier arrêt de Tab) portent sur la barre commune et restent valables.
- **Important**, medium, second avis 3 (relevé, low à l'origine) : `render` est appelé à chaque événement d'une exécution ; le corpus (27 fichiers) était relu et le bouton « 1 Construire » recréé, focus perdu. Le focus de la liste, lui, était déjà rendu. Corrigé : lecture à l'ouverture de l'onglet seulement (donc plus sur `/rag#build`), liste redessinée si elle a changé, bouton dessiné une fois.
- **Nit**, low, second avis 1 : écarté pour `scenarios.yaml` et `bricks/rag.yaml`. Les boutons cités par le texte du formateur (« Télécharger », « Construire l'index ») sont ceux de la carte RAG du Harnais, pas de l'atelier ; « Pour aller plus loin : Atelier RAG » mène à l'entrée voulue, Découvrir. Barre de navigation : `/rag` aussi. Démo filmée : déjà `/rag#build`. Documentation : `installation.md`, `modeles.md`, `guide-testeur.md` et `guide.md` décrivaient Construire sans nommer l'onglet, `README.md` comptait cinq onglets ; corrigé.
- **Nit**, low, second avis 4 : rejeté. Le titre au-dessus de la liste dit « fichiers d'une entreprise fictive, Exemplia » dans les trois langues, et les trois documents RH portent « réservé aux RH » dans la liste et au-dessus du texte.
- **Nit**, low, revue : la liste était plus basse que le document (marges intérieures différentes). Corrigé (`box-sizing`).
- Anglais et allemand regardés à l'écran à 1600 px : textes traduits, passage marqué, rien qui déborde. Contrôles ajoutés à `rag_lab_discover`.
- `rag_lab`, `.rag-chain-refusal` absent une fois : rien dans S26 ne l'explique. Le refus vient de `validateChains` et `renderRefusals`, non modifiés ; l'onglet Découvrir n'écrit que dans son panneau, et l'ouverture de Construire redessine les refus.
- Complexité : 1 constat (relecture du corpus à chaque événement), corrigé.
