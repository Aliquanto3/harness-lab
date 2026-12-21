---
title: P7 - Jauge à deux paliers et choix dans « Compacter ▾ »
status: review
lot: P
story: P7
date: 2026-12-21
---

# P7 - Jauge à deux paliers et choix dans « Compacter ▾ »

## Décisions
1. `context/window.py` : `gauge()` ajoute `gauge_tier` (`none`, `clear` dès `clear_ratio`, `near` dès `near_limit_ratio`) quand `clear_ratio` est donné, déclaré dans `ContextWindowPayload`. Le JS n'affiche que ce que la session dit.
2. Jauge : un repère en pointillé à `clear_ratio` près du repère plein de `near_limit_ratio` ; entre les deux, texte « Premier palier atteint (60 %) : … » avec le pictogramme `info` ; au second palier, le texte et le pictogramme `warn` existants.
3. « Compacter ▾ » : le retrait (`clear_tool_results`) passe en tête, avec `saved_tokens` de `compaction_state` (« Gain estimé : environ N tokens ») et sa raison grisée sinon ; en bas, l'option automatique (`short_memory.auto_clear`), cochable par la même route que la carte.
4. Jauge du cache : « · début du contexte relu » quand une cause de préfixe précède l'appel (moteur local seulement ; le faux fournisseur cloud n'en émet pas).
5. Le marqueur « [résultat retiré : N tokens] » vient de P6 : rien de plus côté Contexte LLM.

## Critères
- Jauge à 65 % : texte, pictogramme, deux repères ; retrait en tête de « Compacter ▾ » (E2E `clear_tool_results`).
- Retrait fait : marqueur dans le contexte rendu (E2E) ; palier testé aux bornes dans `tests/test_clear_tool_results.py`.

## Reports
- Jauge du cache « relue » vérifiée seulement avec un moteur local : à rejouer par Anaël avec llama-server.
- Retrait automatique dans un tour puis « Rejouer » (report de P6) : non rejoué ici.
