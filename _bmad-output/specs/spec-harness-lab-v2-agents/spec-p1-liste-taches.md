---
title: P1 - Méta-outil write_todos et événement todo_updated
status: review
lot: P
story: P1
date: 2027-01-02
---

# P1 - Liste de tâches

## Livré
- Sous-option `tools.todos` de la brique Outils, éteinte par défaut ; méta-outil `write_todos(items)` offert seulement si la brique est effective et le modèle sait appeler un outil (comme `remember`).
- Chaque appel remplace la liste de la séance. Elle vit dans `AppSession._todos`, est vidée avec la conversation, la réinitialisation et un scénario, et revient par « Annuler » ; « Rejouer » reprend celle d'avant le tour rejoué. Le harnais numérote les tâches, émet `todo_updated` et répond « 3 tâches, 1 en cours ».
- Items mal formés (pas un objet, texte vide ou non texte, statut inconnu ou absent, plus de 12) : `ToolSpec.validate`, donc `tool_call_malformed` et nouvel essai (AD-10). Une liste vide est acceptée ; une clé en trop est ignorée.
- Avertissement (`BrickOption.note_text`) quand l'option est allumée avec un modèle local ; texte sous `write_todos.note_text` de `content/tools.yaml`.
- Le sous-agent ne reçoit pas l'outil (méta-outil).

## Reports
- Vue avec cases à cocher : P2.
- Texte de l'avertissement à remplacer quand le banc P0 sera mesuré.

## Revue

### Passe 1 (2027-01-02, SHA revu 1d91846d, CI verte)
- Important, medium, second avis 1 : un cas d'évaluation nommant `write_todos` (ou `remember`, trou antérieur) offrait l'outil à option éteinte. Corrigé : `apply_case` n'accepte que les sous-options, comme un scénario ; le reste est ignoré et affiché. Test : `test_an_evaluation_case_offers_the_list_by_its_option_only`.
- Important, medium, reviewer : « En faire un cas » proposait `todos` comme nom d'outil, donc une vérification « Outil non appelé » toujours réussie. Corrigé dans `agent-case-form.js` ; contrôlé par l'E2E `todo_option`.
- Point pour P2, medium, second avis 2 : sans mémoire courte ou après compaction, le modèle ne revoit pas sa liste. La fiche P1 demande seulement le remplacement et une ligne de confirmation : rien à corriger ici ; P2, ou une décision à part, dit si la liste est réinjectée.
- Rejeté, low, second avis 3 : un appel mal formé au-delà des nouveaux essais finit le tour en « limit » ; c'est la règle d'AD-10, commune à tous les outils.
- Nit, low, second avis 4 : messages faux (texte non-chaîne, statut absent). Corrigé, trois langues.
- Nit, low, second avis 5 : « Rejouer » gardait la liste du tour rejoué. Corrigé (`LastTurn.todos`), testé. Aucun `todo_updated` n'est émis à ce moment ni par « Annuler » : P2 devra relire l'état de la liste.
- Nit, low, second avis 6 : le test « option éteinte » compare maintenant le corps envoyé (local et cloud) ; l'E2E montre deux appels, puis aucun à option éteinte.
- Complexité : 0 constat (12 tâches au plus, liste remplacée à chaque appel).
