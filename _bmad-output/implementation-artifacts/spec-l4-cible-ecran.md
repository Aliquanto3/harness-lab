---
title: 'L4 : sous-agent sur un autre modèle (tiroir, avertissement, Orchestration)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

L'écran de L3 : choisir le modèle du sous-agent dans le tiroir de la brique, confirmer l'avertissement cloud, lire dans Orchestration, Contexte LLM et le schéma quel modèle a travaillé et ce qui est parti. Fiche L4 de `spec-harness-lab-v2-agents`, réalignement compris. Un seul code serveur, demandé par l'orchestrateur : la raison `back_to_same` nomme le modèle mis de côté et dit qu'il reviendra.

## Comportement

| Point | Règle |
|---|---|
| Sélecteur | `static/targets.js` (`renderTargetPicker`, `confirmCloudTarget`), réutilisable par L6 et M2 : le menu de `model-menu.js` paramétré (préfixe d'ids, mots, lignes listées). Les indisponibles restent listés, grisés, raison écrite, atteints par les flèches ; le bouton fermé entre deux tours par `setUnavailable` |
| Choix | `POST subagent_model {confirmed: false}` ; sur 409 `unconfirmed`, l'avertissement cloud, dont le point « ce qui part » est celui du sous-agent (texte de la tâche compris) ; « Utiliser ce modèle » renvoie `confirmed: true`. Autres refus : `detail` écrit sous le sélecteur. Rien n'est tenu côté page : la cible, les raisons et `note_text` viennent de la brique |
| Cible en défaut | `note_text`, puis « la délégation échoue et rien n'est envoyé » |
| Ligne | Rien si « même modèle » ; sinon le nom, et « Sort du poste » si cloud |
| Chargement | `model_load_*` de `brick = subagent` : nommés « Sous-agent » dans la barre du haut (« Arrêter » reste), ignorés par la page LLM |
| Orchestration | Modèle du sous-agent ; s'il diffère, tokens restés ou partis, par fournisseur. Les appels du sous-agent et la phrase sous le schéma suivent son modèle |
| Contexte LLM, schéma | Modèle du sous-agent nommé ; son nom sous son robot |

## Écart

La fiche cite `setUnavailable` pour les options ; le réalignement demande le clavier du menu de modèle, où une ligne grisée porte `aria-disabled` et sa raison. `setUnavailable` sert au bouton.

## Reports (contrat serveur de L3)

- `AppSession._last_load` rend le dernier chargement, sous-agent compris : après un tel chargement, la page LLM n'a plus les temps du modèle principal.
- `_note_load_outcome` retient un refus propre au sous-agent (`no_tools`) comme un échec du modèle, montré sur la page Modèles.

## Tests

E2E `subagent_model` (nouveau), `subagent` réaligné, `model_switch` et `model_menu` rejoués ; `tests/test_subagent_target.py` pour la raison.
