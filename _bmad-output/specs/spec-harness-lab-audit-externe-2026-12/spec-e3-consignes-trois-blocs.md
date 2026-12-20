---
title: E3 - Consignes en trois blocs
status: review
lot: E
story: E3
date: 2026-12-20
---

# E3 - Consignes en trois blocs (H-10, décision 1 B)

Témoins validés par Anaël le 2026-12-20 (`docs/audit-externe/e3-consignes-temoins-2026-12-20.md`).

## Décisions d'Anaël (2026-12-20)
1. Ton et longueur des trois témoins validés (« LLM nu », « RAG », « Hooks »).
2. La phrase « L'agent tient en quelques lignes, le reste est le harnais » va dans « Pour le formateur ».
3. « À retenir » est visible tout de suite (aucun masquage avant l'envoi du prompt).
4. Structure : `brief: {see_text, do_text, remember_text}` remplace `description_text` ; `trainer_notes_text` (détail replié) ; `do_steps_text` facultatif (pour H1) ; `todo_text` inchangé (ligne « À faire » de A1).

## Réalisation
- `scenarios.py` : `ScenarioBrief`, `Scenario.brief`, `trainer_notes_text`, `do_steps_text`, propriété `full_text` (les trois blocs et les notes, pour les tests). `description_text` disparaît ; la charge utile `scenario_changed.program` (et `ScenarioEntry`, `trace/catalog.py`) porte `brief`, `trainer_notes_text`, `do_steps_text`, après remplissage de `{candidates}` et `{keep}`.
- `content/scenarios.yaml` et surcouches `en`, `de` : les 32 scénarios migrés. Consigne de 69 à 120 mots en français (69 à 105 en anglais, 68 à 105 en allemand), lexique B2. Réglages, notes d'animation, secours de rejeu et limites du petit modèle dans `trainer_notes_text`.
- `app.js` (`renderScenarioInfo`) : la bulle `scenario-info` montre trois blocs titrés (`main.scenario.e3_*_title` dans `ui.yaml`, fr, en, de) puis un `<details>` « Pour le formateur » fermé par défaut ; nœuds DOM et `textContent`. Styles dans `app.css`.
- Tests réalignés : `test_scenarios`, `test_program`, `test_content_language`, `test_i18n` (lisent `full_text`) ; nouveau test de bornes de mots, de blocs non vides, d'absence de `description_text` et de termes bannis du lexique B2. E2E : `content_language` et `rag_rerank` lisent `brief`.

## Reports
- `do_steps_text` n'est renseigné pour aucun scénario (H1 l'ajoutera) ; le mode formateur (H4) affichera `trainer_notes_text` hors de la bulle.
- L'E2E `rag_rerank` échoue dans un worktree sans modèle d'embedding ni index (environnement, sans lien avec E3) : ses vérifications de consigne passent.

## Points ouverts
- Les notes du formateur sont rendues dans la bulle de l'apprenant, dans un détail fermé par défaut, en attendant le mode formateur (H4) : décision d'Anaël, encadré fermé par défaut.

## Revue

### Passe 1 (2026-12-20, SHA revu 12268370, CI absente)
- Important · medium · second avis · corrigé : `compression` demande désormais d'envoyer le second prompt dans `do_text`.
- Important · medium · second avis · corrigé : `eval_case` porte le mode opératoire dans `do_text` (Symptôme, Assertion, les deux vérifications, retrait de la première pour voir « Ce cas ne peut pas échouer sur ce tour. ») ; 120 mots.
- Important · medium · second avis · corrigé : `rag_rerank` et `rag` : « Télécharger » dans `do_text` (demi-phrase).
- Important · medium · relecture des autres scénarios · corrigé : le secours « ⋯ › Rejouer le dernier prompt » n'était que dans les notes de `soc` et `sovereignty`, et `mcp_lazy` disait « rejouez le dernier prompt » sans le chemin ; « Vider la conversation » de `sovereignty` n'était pas nommé comme bouton. Tout est dans `do_text`, en fr, en, de.
- Nit · low · second avis · corrigé : nouveau `Scenario.visible_text` ; les gardes de secours, de vidage et de `soc` portent dessus (`test_program`, `test_content_language`) ; nouveau test des gestes de l'apprenant. `test_scenarios.py:76-77` reste sur `full_text` : l'avertissement « environ deux minutes » est une note d'animation par conception.
- Nit · low · second avis · corrigé : en-têtes périmés (`AD-9`, `description_text` de la surcouche de) mis à jour.
- Nit · low · second avis · reporté : notes du formateur dans la bulle (voir Points ouverts).
- Nit · low · second avis · conforme : « AD-9 » retiré des consignes.
- Traductions en/de des scénarios corrigés relues : mêmes libellés d'interface, mêmes gestes, longueur 96 à 120 mots.
