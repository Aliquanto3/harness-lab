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
- La liste du tour remplace la précédente, vit dans `AppSession._todos`, est vidée avec la conversation, la réinitialisation et un scénario, et revient par « Annuler ». Le harnais numérote les tâches, émet `todo_updated` et répond « 3 tâches, 1 en cours ».
- Items mal formés (pas un objet, texte vide ou non texte, statut inconnu ou absent, plus de 12) : `ToolSpec.validate`, donc `tool_call_malformed` et nouvel essai (AD-10). Une liste vide est acceptée ; une clé en trop est ignorée.
- Avertissement (`BrickOption.note_text`) quand l'option est allumée avec un modèle local ; texte sous `write_todos.note_text` de `content/tools.yaml`.
- Le sous-agent ne reçoit pas l'outil (méta-outil).

## Reports
- Vue avec cases à cocher : P2.
- Texte de l'avertissement à remplacer quand le banc P0 sera mesuré.
