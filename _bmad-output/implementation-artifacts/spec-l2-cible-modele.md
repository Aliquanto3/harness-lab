---
title: 'L2 : cible de modèle par appel (socle, sans interface)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

Le rendu et l'appel au modèle prennent une `ModelTarget` : le modèle actif par défaut, ou un modèle cloud déclaré, ouvert par la fabrique de la séance. Le sous-agent porte la sienne. Rien de visible tant qu'aucune cible n'est choisie (L3, L5). Contrat : SPEC `spec-harness-lab-v2-agents`, « Contrats partagés » § 1.

## Ce qui est posé

| Point | Comportement |
|---|---|
| `session/targets.py` | `TargetKind`, `ModelTarget`, `ACTIVE`, `parse_target` ; un modèle cloud désactivé est reconnu, puis refusé avec sa raison |
| `_target_available` | rend `no_key`, `disabled`, `two_local` ou `budget`, ou la raison de quota trop petit déjà existante. `no_tools`, `no_vision` et `unconfirmed` dépendent de l'usage : textes posés, contrôle à l'appelant (L3, L5, L9) |
| `_target_engine` | moteur gardé dans `_aux_engines` par `target_id` ; clé relue à chaque appel ; le modèle cloud déjà actif partage son moteur |
| `_targeted(state, target)` | règle la cible d'un `TurnState` et le renvoi du raisonnement au format du modèle appelé |
| Jauge, réserve, ratio, comptage | ceux de la cible : `window`, sinon `context`, bornés par `tpm` comme pour le modèle actif |
| Sous-agent | `_subagent_target` (séance, `ACTIVE`) est lu par `_delegate` ; aucune copie de l'état local pour une autre cible ; cible indisponible : la délégation échoue avec sa raison, rien ne part, le tour continue |
| Fermeture | `_close_aux_engines` : réinitialisation, changement de langue, changement de modèle, fermeture |

## Pour les stories suivantes

- L3 écrit `_subagent_target`, émet `subagent_started.model` et change le nœud du schéma.
- L5 passe son état par `_targeted`, puis donne `target=state.target` à `_render` et à `_call_model`. Sans argument, `_render` rend pour le modèle actif.

## Reports

- `subagent_ended.saved_tokens` compare des tokens comptés par la cible à un résultat compté par le modèle principal : à dire à l'écran (L4).
- `architecture-view.html` garde l'ancien titre d'AD-11.

## Tests

`tests/test_model_targets.py` : faux moteur local, adaptateurs cloud réels sur `httpx.MockTransport`.

## Revue

### Passe 1 (2027-01-02, SHA revu 9c76ee91, CI verte)

Branche à jour de `origin/main` (0 commit de retard). Chaque correctif a un test qui échoue sans lui.

| Étiquette | Sévérité | Source | Constat | Suite |
|---|---|---|---|---|
| Important | low | second avis 1 | `reset()` laissait `_subagent_target`, alors qu'il promet l'état de lancement | corrigé : remis à `ACTIVE`, rendu par « Annuler » (`undo.ATTRS`). Un changement de modèle la garde : une cible cloud reste valable, et le retour à « même modèle » d'une cible locale est à L3 |
| Important | low | second avis 2 | cible cloud égale au modèle actif : deux fenêtres pour un même modèle | corrigé : `_is_active` décide du moteur, de l'entrée et de la fenêtre |
| Important | low | second avis 3 | aucun test ne voyait la cible perdue entre `_run_tool` et `_bound_result` | corrigé : test par `_run_tool`, doublure à la signature réelle |
| Nit | low | second avis 4 | `_target_model` sans appelant | rejeté : nom du contrat partagé, testé, appelé par L3 |
| Nit | low | second avis 5 | `no_tools` non contrôlé dans `_run_subagent` | reporté à L3 : dépend de l'usage |
| Important | low | second avis 6 | clé retirée entre deux appels du sous-agent : la délégation échouait sans rendre la raison au modèle principal | corrigé : `harness_error` avec la raison (cause `target_unavailable`), `_ModelOutput` en erreur |
| Important | low | revue | moteur auxiliaire gardé par identifiant : une entrée relue (liste du fournisseur actualisée) gardait les anciens prix ; pour un hôte changé (pas possible en cours de séance aujourd'hui), la nouvelle clé serait partie vers l'ancien | corrigé : moteur rouvert quand son entrée change |
| Nit | low | revue | arbre de trace et OTel nomment les appels du sous-agent d'après le modèle du tour | reporté à L3 (sa fiche réaligne `test_turn_otel.py`) : aucune cible ne peut être choisie avant |

Complexité : 0 constat.
