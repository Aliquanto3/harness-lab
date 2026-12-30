---
title: T4 - Titres, gras et sections repliées dans les textes des briques
status: review
lot: T
story: T4
date: 2026-12-30
---

# T4 - Titres, gras et sections repliées dans les textes des briques

Story : entrée `T4` de `stories.yaml` ; contrat « Texte structuré » de `SPEC.md` ; maquette `docs/retours-2026-12-30/maquettes.html`.

## Choix

- Contrat : `ExplanationSection {title_text, blocks, fold}` (`bricks/contract.py`), une clé inconnue ou une section dans une section est refusée. Même forme dans `trace/catalog.py`, qui relit les anciens journaux.
- Rendu : `static/structured-text.js`, nœuds DOM seulement. `**` non fermé et HTML restent du texte. Le motif du gras est le même qu'en Python (`guide_search.BOLD`), vérifié par un test.
- Section repliée : `<details>` natif avec `data-focus-key`, donc gardée ouverte par `detail-drawer.js` au nouveau rendu.
- Une liste de deux puces qui commencent toutes deux par du gras s'affiche en deux cartes côte à côte (Gain, Coût).
- « Peuvent sortir du poste » (`outbound_text`) n'est jamais replié : placé avant la première section repliée, il compte dans les 150 mots.
- Ordre fixe des titres ; une section dont l'ancien texte ne disait rien est omise, plutôt qu'inventée : pas de « Gain et coût » pour guardrails, hooks, system_prompt et tools ; pas de « Limites » pour hooks, short_memory, system_prompt et tools.
- L'explication est le dernier élément du tiroir, après la mémoire et le bouton du prompt système.

## Mots visibles sans déplier

Titres et `outbound_text` compris, noms réels des outils et serveurs, `test_what_shows_without_unfolding_holds_in_150_words` : au plus 150 par brique et par langue.

| Brique | fr | en | de |
|---|---|---|---|
| reasoning | 136 | 126 | 121 |
| system_prompt | 51 | 54 | 55 |
| short_memory | 62 | 64 | 63 |
| global_memory | 140 | 145 | 138 |
| rag | 137 | 136 | 130 |
| tools | 122 | 123 | 117 |
| mcp | 127 | 133 | 121 |
| skills | 140 | 139 | 132 |
| hooks | 86 | 96 | 97 |
| subagent | 133 | 127 | 127 |
| guardrails | 86 | 82 | 74 |
| compression | 90 | 81 | 71 |

## Faits gardés

Comparaison avec les textes de `origin/main` avant T4 : aucun lien de glossaire ou de documentation, nombre, variable ni identifiant perdu. Les noms « Modifier la mémoire », « Edit the memory » et « Gedächtnis bearbeiten » sont remplacés par « le tiroir de cette brique » : le bouton disparaît avec T3.

| Brique | Visible | Replié |
|---|---|---|
| reasoning | réflexion avant la réponse, activation locale et cloud, où la lire, gain, coût, indisponible ou imposé | réserve 512 → 1 536 tokens, budget 768 et `budget_tokens`, fermeture par le harnais, gabarit |
| system_prompt | consigne avant la conversation, invisible dans le fil, relue à chaque appel, à essayer | fichiers de contexte hiérarchiques des agents de code |
| short_memory | dernier message seul sans mémoire, renvoi à chaque appel, segment Historique, contexte qui grossit | (rien) |
| global_memory | `memory.json`, `remember`, écriture par le harnais, gestion à la main, coût, information périmée, fournisseur cloud, aucun secret | message système, prise d'effet, suppression immédiate, cache, « Réinitialiser » |
| rag | le harnais cherche, trois étapes, gain, coût, question de relance, ce qui part ou reste | sémantique, index, cosinus et bornes, aucun seuil, corpus Exemplia, installation, reranking (`{candidates}`, `{keep}`), recherche agentique |
| tools | texte seul, demande puis exécution, réinjection, ce qui sort du poste | cinq étapes, recherche sans index, coût en appels |
| mcp | programme séparé, coût en contexte, connexion, `serveur__outil`, données reçues, ce qui sort du poste | sens de MCP, ressources et prompts, documentation complète ou lazy loading, devenir d'une documentation chargée |
| skills | mode d'emploi, `load_skill`, gain, coût, essai Caveman, skill tiers à vérifier | ni outil, ni MCP, ni prompt système ; placement et cache, option, source |
| hooks | moments fixes, effets, garde-fou, journalisation, validation humaine, à essayer | lien vers la documentation |
| subagent | même modèle, contexte propre, `delegate`, gain, 4 appels au plus, ce qu'il ne voit pas, pas de raisonnement | mesure de l'économie, second nœud, outils, hooks |
| guardrails | ce qui est contrôlé et ne l'est pas, réglages, NeuralTrust ou Prompt Guard 2 et sa licence, à essayer | lien vers la documentation |
| compression | Headroom et Caveman, gain, coût, hors ligne, prose inchangée, à essayer | lien vers la documentation |

## Relecture de l'anglais et de l'allemand

Faite contre le français. Corrigé au passage : anglais « clean context » devenu « a context of its own », « finds poorly » devenu « finds the wrong excerpts » ; allemand « Werkzeug » et « Durchlauf » alignés sur « Tool » et « Runde ».

## Suite

- T3 modifie la même fin de `brickDetail` : garder son éditeur en premier et l'explication en dernier.

## Revue

### Passe 1 (2026-12-30, SHA revu 56865ed6, CI verte)

Branche en retard d'un commit sur `main` (T6, sans conflit) ; pas de rebase, branche poussée.

- Important, medium, reviewer, corrigé : les titres ne sont pas indexés, et « économie » (subagent) et « injecté » (rag) n'étaient plus que dans le titre d'une section repliée. « économie du sous-agent » et « RAG injecté » ne trouvaient plus le passage, contre le troisième critère. Mots remis dans le texte replié, en fr, en et de ; test ajouté.
- Pre-existing, low, reviewer, corrigé (un mot) : reasoning en français citait « toujours active pour ce modèle », l'écran dit « Imposé par ce modèle » ; test ajouté dans les trois langues.
- Nit, low, second avis 2, corrigé pour le titre : un titre blanc est refusé. Paragraphe vide : rejeté, l'ancien format l'accepte déjà, et les contenus sont dans le dépôt.
- Nit, low, second avis 3, rejeté : indexer les titres donnerait des passages sans contenu (« En bref ») ; la perte réelle est corrigée ci-dessus.
- Second avis 4, rejeté : `brickDetail` pose `data-discipline` sur `.brick-detail`, donc `--discipline` est définie ; vu à l'écran en clair et en sombre, contraste AA mesuré (E2E `brick_text`).
- Second avis 1, rejeté : « le tiroir de cette brique » suppose T3 (PR 387), fusionnée avant toute release ; voulu.
- Second avis 5, rejeté : la précision sur le modèle d'embedding est gardée en section repliée. Comparaison mot à mot des 12 textes avec `origin/main`, en trois langues : aucun fait, nombre ni lien de glossaire perdu. Les sections absentes correspondent à des textes qui n'en disaient rien.
- Anglais et allemand relus contre le français : sens identique. Complexité : aucun constat.
